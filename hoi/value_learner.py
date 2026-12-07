"""Learned value function V_phi(x_t, t) ≈ E[Z | x_t, t] from real simulator trajectories.

Instead of hand-crafting intermediate reward weights (which induces reward hacking),
the only training label is the pure terminal war outcome Z of full simulations.
Monthly state vectors x_t are extracted from the engine and mapped to Z via a
grouped-by-episode cross-validated ensemble, providing:
  - an objective medium-term evaluator V_hat(x_t, t) with epistemic uncertainty sigma_hat,
  - learned feature importances & signed linear effects showing what actually drives victory,
  - a closed-loop anti-Goodhart search (short runs scored by V_hat -> top candidates
    validated to full horizon -> re-injected into V_phi).

CLI:
    python -m hoi.value_learner --brief --workers 6
"""
import argparse
import datetime as dt
import json
import math
import multiprocessing
import os
import time
from collections import Counter

import numpy as np
from scipy.stats import spearmanr
from sklearn.ensemble import GradientBoostingRegressor
from sklearn.linear_model import Ridge
from sklearn.model_selection import GroupKFold
from sklearn.preprocessing import StandardScaler

from .plots import OUTPUT


# ------------------------------------------------------------------ state extractor
def extract_state_features(w, theatre, tag="GER"):
    """Extract a rich numeric state vector x_t from the live World and Theatre."""
    from . import defensibility, forces, fuel, intel, navy, operations

    c = w.countries[tag]
    eco = c.eco or {}
    civ = float(eco.get("civ", 0.0))
    mil = float(eco.get("mil", 0.0))
    dock = float(eco.get("dock", 0.0))
    consumer = float(eco.get("consumer", 0.0))
    free_civ = max(0.0, civ - consumer)

    lines = c.lines or []
    total_line_fac = sum(line.get("factories", 0) for line in lines)
    avg_line_eff = (
        sum(line.get("factories", 0) * line.get("efficiency", 0.0) for line in lines) / total_line_fac
        if total_line_fac > 0 else 0.0
    )

    cap = max(0.0, float(fuel.capacity(w, c)))
    if cap > 0.0:
        default_fr = float(w.c.defines.get("NCountry", {}).get("STARTING_FUEL_RATIO", 0.5))
        stk = default_fr * cap if c.fuel is None else max(0.0, min(cap, float(c.fuel)))
        fuel_ratio = stk / cap
    else:
        fuel_ratio = 1.0

    divs = c.divisions or []
    n_divs = len(divs)
    armor_divs = sum(
        1 for d in divs
        if any(tok in d.get("template", "").lower() for tok in ("panzer", "tank", "armor", "motor", "mech"))
    )
    avg_str = sum(d.get("str", 1.0) for d in divs) / n_divs if n_divs else 0.0
    avg_org = sum(d.get("org", 1.0) for d in divs) / n_divs if n_divs else 0.0
    avg_lack = sum(d.get("lack", 0.0) for d in divs) / n_divs if n_divs else 0.0

    # Air
    air_map = c.air or {}
    fighters = float(air_map.get("small_plane_airframe", 0.0))
    cas_planes = float(air_map.get("small_plane_cas_airframe", 0.0))
    nav_bombers = float(air_map.get("small_plane_naval_bomber_airframe", 0.0))
    med_bombers = float(air_map.get("medium_plane_airframe", 0.0))
    total_planes = float(sum(air_map.values()))

    # Navy
    surf_p, sub_p = navy.power(c.fleet, w, c)
    convoys = float(c.equipment.get("convoy", 0.0))
    safety_fn = getattr(navy, "safety", None)
    ger_safety = float(safety_fn(w, tag, w.enemies(tag))) if callable(safety_fn) else 1.0
    eng_safety = float(safety_fn(w, "ENG", w.enemies("ENG"))) if callable(safety_fn) and w.exists("ENG") else 1.0

    # Intel & occupation
    has_ag = 1.0 if intel.has_agency(c) else 0.0
    n_ops = float(len(intel.state(c).get("operatives", [])))
    occ_y = c.occupation_yield or {}
    occ_civ = float(occ_y.get("civ", 0.0))
    occ_mil = float(occ_y.get("mil", 0.0))
    occ_ids = w.occupied_by.get(tag, [])
    if occ_ids:
        mean_com = sum(w.occupied[i]["com"] for i in occ_ids if i in w.occupied) / len(occ_ids)
        mean_res = sum(w.occupied[i]["res"] for i in occ_ids if i in w.occupied) / len(occ_ids)
    else:
        mean_com = mean_res = 0.0
    collab_pol = float(operations.collaboration_bonus(w, tag, "POL"))
    collab_fra = float(operations.collaboration_bonus(w, tag, "FRA"))
    collab_eng = float(operations.collaboration_bonus(w, tag, "ENG"))
    collab_sov = float(operations.collaboration_bonus(w, tag, "SOV"))

    # Territorial & coastal security
    ctrl = theatre.ctrl if theatre is not None and theatre.ctrl else {}
    div_provs = {d["province"] for d in divs if d.get("province") is not None}
    coast_provs = [p for p in (theatre.sea.coast if theatre is not None else ()) if ctrl.get(p) == tag]
    coastal_total = len(coast_provs)
    coastal_guarded = sum(1 for p in coast_provs if p in div_provs)
    coastal_guard_ratio = coastal_guarded / coastal_total if coastal_total else 1.0

    core_lost = 0
    if ctrl:
        for sid in w.owned.get(tag, ()):
            st = w.states[sid]
            if tag in st.cores:
                for p in st.provinces:
                    if p in ctrl and ctrl[p] != tag:
                        core_lost += 1

    # Enemy progress & capitulations (incl. USA + country-agnostic major-opponent metrics)
    enemies = w.enemies(tag)
    vp_prog = {}
    cap_flag = {}
    for target in ("POL", "FRA", "ENG", "SOV", "USA"):
        tc = w.countries.get(target)
        if tc is None or not w.owned.get(target):
            cap_flag[target] = 1.0
            vp_prog[target] = 1.0
        elif tc.capitulated:
            cap_flag[target] = 1.0
            vp_prog[target] = 1.0
        else:
            cap_flag[target] = 0.0
            vp_prog[target] = float(theatre.surrender_progress(target)) if (theatre is not None and ctrl) else 0.0

    usa_engaged = 1.0 if ("USA" in enemies or cap_flag["USA"] >= 1.0) else 0.0
    major_enemies_now = [e for e in enemies if w.is_major(e)]
    # Count major powers currently at war with tag that are already capitulated vs active
    n_maj_active = sum(1 for e in major_enemies_now if not w.countries[e].capitulated and w.owned.get(e))
    n_maj_cap_now = len(major_enemies_now) - n_maj_active
    if major_enemies_now:
        majors_cap_ratio = float(n_maj_cap_now) / float(len(major_enemies_now))
        majors_vp_prog = sum(
            1.0 if (w.countries[e].capitulated or not w.owned.get(e))
            else (float(theatre.surrender_progress(e)) if (theatre is not None and ctrl) else 0.0)
            for e in major_enemies_now
        ) / float(len(major_enemies_now))
    else:
        majors_cap_ratio = 1.0 if (not enemies and w.date.year >= 1940) else 0.0
        majors_vp_prog = 0.0
    lives_score = math.exp(-max(0.0, float(c.casualties)) / 1_500_000.0)

    # Relative military & industrial balance against remaining belligerents / external majors
    def_res = defensibility.evaluate_defensibility(w, tag=tag)
    our_m = def_res.get("our_metrics") or {}
    our_fac = float(our_m.get("factories", civ + mil + dock))
    our_str = float(our_m.get("strength", 1.0))
    threats_map = def_res.get("threats") or {}
    threat_fac = sum(float(t.get("factories", 0.0)) for t in threats_map.values())
    threat_str = sum(float(t.get("strength", 0.0)) for t in threats_map.values())
    if threat_fac > 0.0:
        rel_ind_ratio = our_fac / threat_fac
        rel_ind_prob = 1.0 / (1.0 + math.exp(-max(-20.0, min(20.0, 3.0 * math.log(max(1e-6, rel_ind_ratio))))))
    else:
        rel_ind_ratio = 5.0
        rel_ind_prob = 1.0
    if threat_str > 0.0:
        rel_mil_ratio = our_str / threat_str
        rel_mil_prob = 1.0 / (1.0 + math.exp(-max(-20.0, min(20.0, 3.0 * math.log(max(1e-6, rel_mil_ratio))))))
    else:
        rel_mil_ratio = 5.0
        rel_mil_prob = 1.0

    months = (w.date.year - 1936) * 12 + (w.date.month - 1) + (w.date.day - 1) / 30.0
    return {
        "months": float(months),
        "at_war": 1.0 if enemies else 0.0,
        "n_enemies": float(len(enemies)),
        "tension": float(w.tension),
        "civ": civ,
        "mil": mil,
        "dock": dock,
        "consumer": consumer,
        "free_civ": free_civ,
        "total_factories": civ + mil + dock,
        "avg_line_eff": float(avg_line_eff),
        "fuel_ratio": float(fuel_ratio),
        "manpower_k": max(0.0, float(forces.manpower_free(w, c))) / 1000.0,
        "divisions": float(n_divs),
        "armor_divisions": float(armor_divs),
        "avg_div_str": float(avg_str),
        "avg_div_org": float(avg_org),
        "avg_div_lack": float(avg_lack),
        "casualties_k": float(c.casualties) / 1000.0,
        "fighters": fighters,
        "cas_planes": cas_planes,
        "nav_bombers": nav_bombers,
        "med_bombers": med_bombers,
        "total_planes": total_planes,
        "surface_power": float(surf_p),
        "submarines": float(sub_p),
        "convoys": convoys,
        "ger_navy_safety": ger_safety,
        "eng_navy_safety": eng_safety,
        "has_agency": has_ag,
        "n_operatives": n_ops,
        "occ_civ": occ_civ,
        "occ_mil": occ_mil,
        "occ_states": float(len(occ_ids)),
        "mean_compliance": float(mean_com),
        "mean_resistance": float(mean_res),
        "collab_pol": collab_pol,
        "collab_fra": collab_fra,
        "collab_eng": collab_eng,
        "collab_sov": collab_sov,
        "coastal_guarded": float(coastal_guarded),
        "coastal_guard_ratio": float(coastal_guard_ratio),
        "core_provinces_lost": float(core_lost),
        "vp_prog_pol": vp_prog["POL"],
        "vp_prog_fra": vp_prog["FRA"],
        "vp_prog_eng": vp_prog["ENG"],
        "vp_prog_sov": vp_prog["SOV"],
        "vp_prog_usa": vp_prog["USA"],
        "cap_pol": cap_flag["POL"],
        "cap_fra": cap_flag["FRA"],
        "cap_eng": cap_flag["ENG"],
        "cap_sov": cap_flag["SOV"],
        "cap_usa": cap_flag["USA"],
        "usa_engaged": float(usa_engaged),
        "majors_cap_ratio": float(majors_cap_ratio),
        "majors_vp_prog": float(majors_vp_prog),
        "lives_score": float(lives_score),
        "rel_ind_ratio": float(min(10.0, rel_ind_ratio)),
        "rel_ind_prob": float(rel_ind_prob),
        "rel_mil_ratio": float(min(10.0, rel_mil_ratio)),
        "rel_mil_prob": float(rel_mil_prob),
    }


def peace_instantaneous_score(x, tag="GER"):
    """Country-agnostic instantaneous score s_c(x_t) in [0, 1] for Victorious-Peace objective."""
    if tag == "GER":
        if x.get("usa_engaged", 0.0) > 0.5:
            vp_score = (
                0.10 * max(x["cap_pol"], x["vp_prog_pol"])
                + 0.20 * max(x["cap_fra"], x["vp_prog_fra"])
                + 0.25 * max(x["cap_eng"], x["vp_prog_eng"])
                + 0.25 * max(x["cap_sov"], x["vp_prog_sov"])
                + 0.20 * max(x.get("cap_usa", 0.0), x.get("vp_prog_usa", 0.0))
            )
            maj_cap = (
                float(x["cap_fra"]) + float(x["cap_eng"]) + float(x["cap_sov"]) + float(x.get("cap_usa", 0.0))
            ) / 4.0
        else:
            vp_score = (
                0.15 * max(x["cap_pol"], x["vp_prog_pol"])
                + 0.25 * max(x["cap_fra"], x["vp_prog_fra"])
                + 0.30 * max(x["cap_eng"], x["vp_prog_eng"])
                + 0.30 * max(x["cap_sov"], x["vp_prog_sov"])
            )
            maj_cap = (float(x["cap_fra"]) + float(x["cap_eng"]) + float(x["cap_sov"])) / 3.0
        pi_peace = max(maj_cap, float(x.get("majors_cap_ratio", 0.0)))
    else:
        vp_score = float(x.get("majors_vp_prog", 0.0))
        pi_peace = float(x.get("majors_cap_ratio", 0.0))

    p_ind = float(x.get("rel_ind_prob", 0.5))
    p_mil = float(x.get("rel_mil_prob", 0.5))
    p_lives = float(x.get("lives_score", math.exp(-max(0.0, float(x.get("casualties_k", 0.0))) / 1500.0)))
    p_core = math.exp(-max(0.0, float(x.get("core_provinces_lost", 0.0))) / 10.0)
    p_health = float(
        0.40 * min(1.0, max(0.0, float(x.get("avg_div_str", 1.0))))
        + 0.30 * max(0.0, 1.0 - float(x.get("avg_div_lack", 0.0)))
        + 0.30 * min(1.0, max(0.0, float(x.get("fuel_ratio", 0.5))))
    )
    return float(
        0.30 * vp_score + 0.18 * pi_peace + 0.17 * p_ind + 0.12 * p_mil
        + 0.09 * p_lives + 0.08 * p_core + 0.06 * p_health
    )


def victorious_peace_outcome(final_x, survived, peace_month, end_month, states=None,
                             target_month=None, war_start_month=44.0, lam=0.30, tag="GER"):
    """6-Pillar Victorious-Peace Bolza objective Z_bar_T(theta, S | H) in [0, 1] (Section 4.2).

    - Defeat (player capitulated) -> 0.0
    - Victorious peace achieved at tau_peace <= T -> [0.68, 1.00] (4x sharper speed gradient):
        0.68 + 0.20 * speed + 0.05 * p_lives + 0.04 * p_ind + 0.03 * horizon_accuracy
    - Ongoing war at horizon T -> strictly capped at 0.65:
        0.65 * ((1 - lam) * s_c(x_T) + lam * mean_{t in T_war} s_c(x_t))
    """
    if not survived:
        return 0.0
    if peace_month is not None:
        span = max(12.0, float(end_month) - float(war_start_month))
        speed = max(0.0, min(1.0, (float(end_month) - float(peace_month)) / span))
        p_lives = float(final_x.get("lives_score", math.exp(-max(0.0, float(final_x.get("casualties_k", 0.0))) / 1500.0)))
        p_ind = float(final_x.get("rel_ind_prob", 0.5))
        if target_month is not None:
            h_acc = math.exp(-abs(float(peace_month) - float(target_month)) / 12.0)
        else:
            h_acc = 1.0
        return float(0.68 + 0.20 * speed + 0.05 * p_lives + 0.04 * p_ind + 0.03 * h_acc)

    z_t = peace_instantaneous_score(final_x, tag=tag)
    if states and lam > 0.0:
        war_scores = [peace_instantaneous_score(x, tag=tag) for _, x in states if x.get("at_war", 0.0) > 0.5]
        if war_scores:
            return float(0.65 * ((1.0 - lam) * z_t + lam * (sum(war_scores) / len(war_scores))))
    return float(0.65 * z_t)


def six_pillar_vector(ep, tag="GER"):
    """Return the 6-pillar dimensionless vector f(theta) = (peace_speed, p_lives, p_core, p_ind, p_mil, p_health)."""
    if not ep.get("survived", True):
        return (0.0, 0.0, 0.0, 0.0, 0.0, 0.0)
    fx = ep.get("final_x") or {}
    pm = ep.get("peace_month")
    em = float(ep.get("end_month", 132.0))
    ws = float(ep.get("war_start_month") or 44.0)
    if pm is not None:
        peace_speed = 0.5 + 0.5 * max(0.0, min(1.0, (em - float(pm)) / max(12.0, em - ws)))
    else:
        peace_speed = 0.5 * peace_instantaneous_score(fx, tag=tag)
    p_lives = float(fx.get("lives_score", math.exp(-max(0.0, float(fx.get("casualties_k", 0.0))) / 1500.0)))
    p_core = math.exp(-max(0.0, float(fx.get("core_provinces_lost", 0.0))) / 10.0)
    p_ind = float(fx.get("rel_ind_prob", 0.5))
    p_mil = float(fx.get("rel_mil_prob", 0.5))
    p_health = float(
        0.40 * min(1.0, max(0.0, float(fx.get("avg_div_str", 1.0))))
        + 0.30 * max(0.0, 1.0 - float(fx.get("avg_div_lack", 0.0)))
        + 0.30 * min(1.0, max(0.0, float(fx.get("fuel_ratio", 0.5))))
    )
    return (round(peace_speed, 4), round(p_lives, 4), round(p_core, 4), round(p_ind, 4), round(p_mil, 4), round(p_health, 4))


def pareto_front(episodes, tag="GER"):
    """Non-dominated Pareto front over the 6-pillar vector f(theta) (no arbitrary scalar weights)."""
    scored = [(ep, six_pillar_vector(ep, tag=tag)) for ep in episodes if ep.get("survived", True)]
    front = []
    for i, (ep_i, vi) in enumerate(scored):
        dominated = False
        for j, (_, vj) in enumerate(scored):
            if i == j:
                continue
            if all(b >= a for a, b in zip(vi, vj)) and any(b > a for a, b in zip(vi, vj)):
                dominated = True
                break
        if not dominated:
            front.append((ep_i, vi))
    front.sort(key=lambda item: -item[0].get("z", 0.0))
    return front


def instantaneous_score(x):
    """Instantaneous strategic state score s(x_t) in [0, 1]: VP progress + relative military & industrial balance."""
    vp_score = (
        0.15 * max(x["cap_pol"], x["vp_prog_pol"])
        + 0.25 * max(x["cap_fra"], x["vp_prog_fra"])
        + 0.30 * max(x["cap_eng"], x["vp_prog_eng"])
        + 0.30 * max(x["cap_sov"], x["vp_prog_sov"])
    )
    p_mil = float(x.get("rel_mil_prob", 0.5))
    p_ind = float(x.get("rel_ind_prob", 0.5))
    return float(0.50 * vp_score + 0.25 * p_mil + 0.25 * p_ind)


def terminal_outcome(final_x, survived, won_joint, states=None, lam=0.30):
    """Bolza-type strategic outcome Z_bar_T in [0, 1] combining terminal state and wartime trajectory average.

    - German capitulation -> 0.0
    - Joint ENG + SOV capitulation -> 1.0
    - Otherwise: (1 - lam) * s(x_T) + lam * mean_{t in T_war} s(x_t).
    """
    if not survived:
        return 0.0
    if won_joint:
        return 1.0
    z_t = instantaneous_score(final_x)
    if states and lam > 0.0:
        war_scores = [instantaneous_score(x) for _, x in states if x.get("at_war", 0.0) > 0.5]
        if war_scores:
            return float((1.0 - lam) * z_t + lam * (sum(war_scores) / len(war_scores)))
    return z_t


def cvar_score(values, alpha=0.25, eta=0.30):
    """Risk-sensitive mean-CVaR criterion (1 - eta) * E[Z] + eta * CVaR_alpha(Z) (lower-tail Expected Shortfall)."""
    arr = np.sort(np.asarray(values, dtype=float))
    if arr.size == 0:
        return 0.0
    mean_v = float(arr.mean())
    k = max(1, int(math.ceil(alpha * arr.size)))
    cvar_v = float(arr[:k].mean())
    return float((1.0 - eta) * mean_v + eta * cvar_v)


# ------------------------------------------------------------------ simulation worker
def is_domination_victory(w, x_t, tag="GER", min_mil_ratio=1.5, min_ind_ratio=1.8):
    """True once GER has defeated all active enemies and holds clear military & industrial domination."""
    enemies = w.enemies(tag)
    if enemies and any(not w.countries[e].capitulated and w.owned.get(e) for e in enemies):
        return False
    return (
        x_t.get("cap_pol", 0.0) >= 1.0
        and x_t.get("cap_fra", 0.0) >= 1.0
        and x_t.get("rel_mil_ratio", 0.0) >= min_mil_ratio
        and x_t.get("rel_ind_ratio", 0.0) >= min_ind_ratio
    )


def simulate_trajectory(args):
    """Run one Engine simulation and collect monthly x_t + Bolza outcome Z_bar_T.

    Optional 6th tuple item `record_stride` (> 0) captures lightweight consultative video frames
    in the same single pass so the winning strategy's video can be rendered without re-simulating.
    """
    name, strategy, seed, end_iso, historical = args[:5]
    record_stride = int(args[5]) if len(args) > 5 and args[5] else 0
    t0 = time.perf_counter()
    end = dt.date.fromisoformat(end_iso) if isinstance(end_iso, str) else end_iso

    from . import animate, dashboard
    from .ai import AI
    from .engine import Engine
    from .player import Player
    from .setup import new_world
    from .world import Settings

    w = new_world(Settings(seed=seed, historical=historical, player="GER"), journal=bool(record_stride))
    ai = AI(w)
    policy = Player(ai, strategy)
    engine = Engine(w, ai, {"GER": policy})
    engine.start()

    ger = w.countries["GER"]
    states = []
    cap_dates = {}
    survived = True
    dominated = False
    frames, last_f = [], None
    theatre_eth = dashboard.east_africa(w, engine.theatre.geo) if record_stride else None

    while w.date < end:
        before = len(engine.capitulations)
        engine.day()
        for c_date, loser, victor in engine.capitulations[before:]:
            if loser == "GER":
                survived = False
            if loser in ("POL", "FRA", "ENG", "SOV") and loser not in cap_dates:
                cap_dates[loser] = str(c_date)
        if ger.capitulated or not w.owned.get("GER"):
            survived = False
        if w.date.day == 1:
            x_now = extract_state_features(w, engine.theatre, "GER")
            states.append((str(w.date), x_now))
            if survived and is_domination_victory(w, x_now, "GER"):
                dominated = True
        if record_stride:
            war = bool(w.enemies("GER"))
            war_tick = war and (last_f is None or (w.date - last_f).days >= record_stride)
            if last_f is None or war_tick or w.date.day == 1 or not survived or dominated:
                ctrl = dict(engine.theatre.ctrl)
                troops = {}
                for tag, c in w.countries.items():
                    for d in c.divisions:
                        p = d.get("province")
                        if p is not None and not d.get("sea"):
                            cur = troops.get(p)
                            troops[p] = (tag, (cur[1] if cur and cur[0] == tag else 0) + 1)
                now = dashboard.state(w)
                now["air"] = dashboard.air_state(w)
                now["battles"] = dashboard.battles_state(w, "GER")
                now["armor"] = dashboard.armor_positions(w)
                now["navy"] = dashboard.naval_state(w, "GER")
                now["enemy_intel"] = dashboard.enemy_intel_state(w, "GER")
                now["ethiopia"] = w.at_war("ITA", "ETH") and dict(
                    ITA=w.countries["ITA"].casualties, ETH=w.countries["ETH"].casualties
                )
                frames.append((w.date, ctrl, troops, animate.sides(w), now))
                last_f = w.date
        if not survived or dominated:
            break
        if "ENG" in cap_dates and "SOV" in cap_dates:
            break

    final_x = extract_state_features(w, engine.theatre, "GER")
    if not states or states[-1][0] != str(w.date):
        states.append((str(w.date), final_x))

    won_joint = bool(survived and (("ENG" in cap_dates and "SOV" in cap_dates) or dominated))
    z = terminal_outcome(final_x, survived, won_joint, states=states, lam=0.30)
    elapsed = time.perf_counter() - t0

    video_pkl = None
    if record_stride and frames:
        import pickle
        geo = engine.theatre.geo
        names_fr = animate.french_names()
        factions = {
            f.id: next(
                (animate.FACTION_NAMES[kind] for tag, kind in (("GER", "axis"), ("ENG", "allies"), ("SOV", "comintern")) if tag in f.members),
                "faction de " + names_fr.get(f.leader, f.leader),
            )
            for f in w.factions.values()
        }
        events = [
            (r[0], animate.EVENTS[r[3]].format(names_fr.get(r[1], r[1]), factions.get(r[4], names_fr.get(r[4], r[4]))))
            for r in w.journal.rows if r[3] in animate.EVENTS
        ]
        rec_data = dict(
            frames=frames, events=events, end=end,
            policy=dict(kind="learned_value_best", mode="historical" if historical else "non_historical", label=f"Athena ({name})"),
            aliases={t: (c.cosmetic or c.original_tag, c.government) for t, c in w.countries.items() if c.original_tag != t},
            region_of={p: r for r, ps in dashboard.air_regions().items() for p in ps},
            provinces=dict(w.c.provinces), land=set(geo.land), centre=dict(geo.centre),
            journal=list(w.journal.rows), ethiopia=theatre_eth,
            regions={r: (float(x), float(y)) for r, (x, y) in engine.theatre.air.centre.items()},
        )
        os.makedirs(OUTPUT, exist_ok=True)
        video_pkl = os.path.join(OUTPUT, f"_tmp_{name}.pickle")
        with open(video_pkl, "wb") as f:
            pickle.dump(rec_data, f, protocol=pickle.HIGHEST_PROTOCOL)

    return {
        "name": name,
        "strategy": strategy,
        "seed": seed,
        "historical": historical,
        "end": str(end),
        "final_date": str(w.date),
        "elapsed_s": round(elapsed, 2),
        "survived": survived,
        "won_joint": won_joint,
        "capitulations": cap_dates,
        "z": round(z, 5),
        "final_x": final_x,
        "states": states,
        "video_pkl": video_pkl,
    }


# ------------------------------------------------------------------ learned value function
class ValueModel:
    """Ensemble V_phi(x_t, t) ≈ E[Z | x_t, t] with GroupKFold CV and bootstrap uncertainty."""

    def __init__(self, n_boot=12, seed=42):
        self.n_boot = n_boot
        self.seed = seed
        self.feature_names = []
        self.models = []
        self.scaler = None
        self.ridge = None
        self.best_params = {}
        self.cv_metrics = {}
        self.importances = []

    def _build_dataset(self, episodes, min_month=6.0):
        rows, y, groups = [], [], []
        feat_names = sorted(episodes[0]["final_x"].keys())
        for ep_idx, ep in enumerate(episodes):
            z = float(ep["z"])
            for _, x in ep["states"]:
                if x["months"] < min_month:
                    continue
                rows.append([float(x[k]) for k in feat_names])
                y.append(z)
                groups.append(ep_idx)
        return feat_names, np.asarray(rows, dtype=float), np.asarray(y, dtype=float), np.asarray(groups, dtype=int)

    def fit(self, episodes, min_month=6.0, calibrate=True):
        feat_names, X, y, groups = self._build_dataset(episodes, min_month=min_month)
        self.feature_names = feat_names
        n_eps = len(set(groups))
        if n_eps < 3:
            raise ValueError("Need at least 3 episodes to fit ValueModel with GroupKFold CV")

        # 1. Episode-grouped GroupKFold hyperparameter calibration (strictly no temporal leakage)
        n_splits = min(5, n_eps)
        gkf = GroupKFold(n_splits=n_splits)
        grid = (
            [
                dict(max_depth=d, learning_rate=lr, n_estimators=ne, min_samples_leaf=msl)
                for d in (2, 3)
                for lr in (0.04, 0.07, 0.10)
                for ne in (40, 70)
                for msl in (3, 6)
            ]
            if calibrate
            else [dict(max_depth=3, learning_rate=0.07, n_estimators=60, min_samples_leaf=3)]
        )
        best_rmse = float("inf")
        best_oof = None
        best_cfg = grid[0]
        for cfg in grid:
            oof = np.zeros_like(y)
            for tr, va in gkf.split(X, y, groups):
                m = GradientBoostingRegressor(subsample=0.8, random_state=self.seed, **cfg)
                m.fit(X[tr], y[tr])
                oof[va] = np.clip(m.predict(X[va]), 0.0, 1.0)
            rmse_cfg = float(np.sqrt(np.mean((oof - y) ** 2)))
            if rmse_cfg < best_rmse:
                best_rmse = rmse_cfg
                best_oof = oof
                best_cfg = cfg

        self.best_params = dict(best_cfg)
        oof = best_oof
        rmse = best_rmse
        var_y = float(np.var(y))
        r2 = float(1.0 - np.mean((oof - y) ** 2) / var_y) if var_y > 1e-12 else 0.0

        # Episode-level rank correlation at last observed state
        ep_true, ep_pred = [], []
        for ep_idx in sorted(set(groups)):
            mask = groups == ep_idx
            ep_true.append(float(y[mask][-1]))
            ep_pred.append(float(oof[mask][-1]))
        rho = float(spearmanr(ep_true, ep_pred).statistic) if len(set(ep_true)) > 1 else 0.0
        if not math.isfinite(rho):
            rho = 0.0

        # Calibrate Ridge regularization alpha on the same GroupKFold splits
        best_alpha, best_r_rmse = 25.0, float("inf")
        for alpha in (5.0, 25.0, 100.0):
            oof_r = np.zeros_like(y)
            for tr, va in gkf.split(X, y, groups):
                sc = StandardScaler().fit(X[tr])
                rm = Ridge(alpha=alpha).fit(sc.transform(X[tr]), y[tr])
                oof_r[va] = np.clip(rm.predict(sc.transform(X[va])), 0.0, 1.0)
            r_rmse = float(np.sqrt(np.mean((oof_r - y) ** 2)))
            if r_rmse < best_r_rmse:
                best_r_rmse, best_alpha = r_rmse, alpha
        self.best_params["ridge_alpha"] = best_alpha

        self.cv_metrics = {
            "n_episodes": n_eps,
            "n_states": int(len(y)),
            "oof_rmse": round(rmse, 4),
            "oof_r2": round(r2, 4),
            "oof_episode_spearman": round(rho, 4),
            "best_params": self.best_params,
        }

        # 2. Bootstrap ensemble (resampled by episode!) for mean + epistemic std
        rng = np.random.default_rng(self.seed)
        ep_ids = np.array(sorted(set(groups)))
        self.models = []
        imp_acc = np.zeros(len(feat_names), dtype=float)
        for b in range(self.n_boot):
            sampled = rng.choice(ep_ids, size=len(ep_ids), replace=True)
            idx = np.concatenate([np.where(groups == eid)[0] for eid in sampled])
            m = GradientBoostingRegressor(subsample=0.8, random_state=self.seed + b, **best_cfg)
            m.fit(X[idx], y[idx])
            self.models.append(m)
            imp_acc += m.feature_importances_
        imp_acc /= max(1, len(self.models))

        # 3. Standardized Ridge with calibrated alpha for clean signed directional effects
        self.scaler = StandardScaler().fit(X)
        self.ridge = Ridge(alpha=best_alpha).fit(self.scaler.transform(X), y)

        self.importances = sorted(
            [
                {
                    "feature": k,
                    "gbdt_importance": round(float(imp), 4),
                    "linear_coef": round(float(coef), 4),
                }
                for k, imp, coef in zip(feat_names, imp_acc, self.ridge.coef_)
            ],
            key=lambda row: -row["gbdt_importance"],
        )
        return self

    def predict(self, x_dict):
        """Return (mean_V, std_V) in [0, 1] for a state dict x_t."""
        vec = np.asarray([[float(x_dict[k]) for k in self.feature_names]], dtype=float)
        preds = np.array([float(np.clip(m.predict(vec)[0], 0.0, 1.0)) for m in self.models])
        return float(preds.mean()), float(preds.std())


# ------------------------------------------------------------------ brief portfolio & loop
def brief_seed_portfolio():
    """8 contrasted German strategies exercising all new engine levers."""
    base_prod_modern = {
        "infantry_equipment": 2.5,
        "artillery_equipment": 1.2,
        "support_equipment": 0.6,
        "motorized_equipment": 0.6,
        "medium_tank_chassis": 2.2,
        "light_tank_chassis": 0.0,
        "small_plane_airframe": 3.0,
        "small_plane_cas_airframe": 1.8,
        "small_plane_naval_bomber_airframe": 0.6,
        "medium_plane_airframe": 0.0,
    }
    prod_air_sea = dict(base_prod_modern, small_plane_airframe=3.8, small_plane_naval_bomber_airframe=1.5, medium_tank_chassis=1.5)
    prod_armor_heavy = dict(base_prod_modern, medium_tank_chassis=3.5, motorized_equipment=1.0, small_plane_airframe=2.2, small_plane_cas_airframe=1.5)
    prod_inf_art = dict(base_prod_modern, infantry_equipment=3.8, artillery_equipment=2.2, medium_tank_chassis=1.2, small_plane_airframe=2.2)

    intel_collab = dict(base=1.0, war=1.5, front=1.0, occupied=3.0, resistance=1.0, counter=1.0, operations=3.0)

    return [
        ("01_baseline_ai", dict(economy="ai", civ_until="1937-07-01", production="ai")),
        ("02_growth_modern_panzer3", dict(
            economy="growth", civ_until="1937-07-01", refineries=12,
            production_weights=base_prod_modern, upgrade_panzer_to_medium=True,
            research_priorities=dict(industry=2.5, armor=2.5, air_equipment=2.0),
            law_priorities=dict(war_economy=10.0, extensive_conscription=5.0),
        )),
        ("03_collab_coastal_guard", dict(
            economy="growth", civ_until="1938-01-01", refineries=12,
            production_weights=base_prod_modern, upgrade_panzer_to_medium=True,
            create_agency=True, intel_priorities=intel_collab,
            occupation_law="civilian_oversight",
            coastal_garrison_share=0.12, neutral_threat_floor=0.35,
            research_priorities=dict(industry=2.5, armor=2.5, air_equipment=2.0),
            law_priorities=dict(war_economy=10.0, extensive_conscription=5.0),
        )),
        ("04_harsh_occ_early_mil", dict(
            economy="growth", civ_until="1936-10-01", refineries=8,
            production_weights=prod_armor_heavy, upgrade_panzer_to_medium=True,
            create_agency=True, intel_priorities=intel_collab,
            occupation_law="harsh_quotas",
            coastal_garrison_share=0.08, neutral_threat_floor=0.25,
            research_priorities=dict(armor=3.0, industry=2.0, air_equipment=2.0),
            law_priorities=dict(war_economy=10.0, extensive_conscription=6.0),
        )),
        ("05_late_civ_boom_air_sea", dict(
            economy="growth", civ_until="1938-07-01", refineries=14, dockyards_build=12,
            production_weights=prod_air_sea, upgrade_panzer_to_medium=True,
            create_agency=True, intel_priorities=intel_collab,
            occupation_law="civilian_oversight",
            coastal_garrison_share=0.15, neutral_threat_floor=0.40,
            research_priorities=dict(industry=3.0, air_equipment=2.5, armor=2.0),
            law_priorities=dict(war_economy=10.0, extensive_conscription=5.0),
        )),
        ("06_early_ussr_1940", dict(
            economy="growth", civ_until="1937-01-01", refineries=10,
            ussr_date="1940-09-01",
            production_weights=prod_inf_art, upgrade_panzer_to_medium=True,
            create_agency=True, intel_priorities=intel_collab,
            occupation_law="local_police_force",
            coastal_garrison_share=0.10, neutral_threat_floor=0.45,
            research_priorities=dict(industry=2.0, infantry_weapons=2.0, armor=2.0, air_equipment=2.0),
            law_priorities=dict(war_economy=10.0, extensive_conscription=6.0),
        )),
        ("07_late_ussr_1942_sealion", dict(
            economy="growth", civ_until="1938-01-01", refineries=12, dockyards_build=16,
            ussr_date="1942-06-01",
            production_weights=prod_air_sea, upgrade_panzer_to_medium=True,
            create_agency=True, intel_priorities=intel_collab,
            occupation_law="civilian_oversight",
            coastal_garrison_share=0.15, neutral_threat_floor=0.35,
            research_priorities=dict(industry=2.5, air_equipment=3.0, naval_equipment=1.5, armor=2.0),
            law_priorities=dict(war_economy=10.0, extensive_conscription=5.0),
        )),
        ("08_four_year_plan_collab", dict(
            economy="ai", civ_until="1937-07-01", refineries=16,
            production_weights=base_prod_modern, upgrade_panzer_to_medium=True,
            create_agency=True, intel_priorities=intel_collab,
            occupation_law="civilian_oversight",
            coastal_garrison_share=0.12, neutral_threat_floor=0.35,
            research_priorities=dict(industry=2.5, armor=2.5, air_equipment=2.0),
            law_priorities=dict(war_economy=10.0, extensive_conscription=5.0),
        )),
    ]


def propose_refinements(best_ep):
    """Create 6 targeted variations around the best Phase 1 strategy."""
    base = dict(best_ep["strategy"])
    pw = dict(base.get("production_weights") or {
        "infantry_equipment": 2.5, "artillery_equipment": 1.2, "support_equipment": 0.6,
        "motorized_equipment": 0.6, "medium_tank_chassis": 2.2, "light_tank_chassis": 0.0,
        "small_plane_airframe": 3.0, "small_plane_cas_airframe": 1.8,
        "small_plane_naval_bomber_airframe": 0.6, "medium_plane_airframe": 0.0,
    })
    return [
        ("r1_more_fighters_cas", dict(base, production_weights=dict(pw, small_plane_airframe=4.0, small_plane_cas_airframe=2.5))),
        ("r2_more_panzers_motor", dict(base, production_weights=dict(pw, medium_tank_chassis=3.8, motorized_equipment=1.2))),
        ("r3_more_dockyards_nav", dict(base, dockyards_build=18, production_weights=dict(pw, small_plane_naval_bomber_airframe=1.8))),
        ("r4_earlier_mil_switch", dict(base, civ_until="1937-01-01")),
        ("r5_later_civ_switch", dict(base, civ_until="1938-07-01")),
        ("r6_strong_coastal_intel", dict(
            base, create_agency=True, occupation_law="civilian_oversight",
            coastal_garrison_share=0.18, neutral_threat_floor=0.45,
            intel_priorities=dict(base=1.0, war=1.5, front=1.0, occupied=3.5, resistance=1.0, counter=1.0, operations=3.5),
        )),
    ]


def run_brief_learning(workers=6, full_end="1943-06-01", short_end="1941-07-01", historical=True, seed=1,
                       n_init=8, n_refine=6, n_val=2, render_best_video=False):
    """Run a brief end-to-end value-learning pass: collect -> fit V_phi -> refine -> validate."""
    t_start = time.perf_counter()
    full_portfolio = brief_seed_portfolio()
    if n_init < len(full_portfolio):
        # Pick the most contrasted representative strategies (baseline, growth+Pz3, late civ+air/sea, 4YP+collab, ...)
        pick_idx = [0, 1, 7, 4, 5, 2, 6, 3][:max(3, n_init)]
        portfolio = [full_portfolio[i] for i in sorted(pick_idx)]
    else:
        portfolio = full_portfolio
    n_workers = max(1, min(workers, len(portfolio)))
    rec_stride = 3 if render_best_video else 0

    print(f"[Phase 1] Running {len(portfolio)} contrasted full simulations up to {full_end} on {n_workers} workers...", flush=True)
    jobs = [(name, strat, seed, full_end, historical, rec_stride) for name, strat in portfolio]
    with multiprocessing.Pool(processes=n_workers) as pool:
        episodes = pool.map(simulate_trajectory, jobs)

    episodes.sort(key=lambda e: -e["z"])
    for ep in episodes:
        print(f"  {ep['name']:26s} Z={ep['z']:.3f} won={ep['won_joint']} caps={ep['capitulations']} ({ep['elapsed_s']:.0f}s)", flush=True)

    print("[Phase 2] Fitting learned value function V_phi(x_t, t) with episode-grouped CV...", flush=True)
    vm = ValueModel(n_boot=12, seed=42).fit(episodes)
    print(f"  CV metrics: {vm.cv_metrics}", flush=True)
    print("  Top 8 learned features:", flush=True)
    for row in vm.importances[:8]:
        print(f"    {row['feature']:22s} imp={row['gbdt_importance']:.4f}  linear={row['linear_coef']:+.4f}", flush=True)

    scored = []
    val_eps = []
    if n_refine > 0 and n_val > 0:
        # Phase 3: short runs scored by V_phi + UCB, then full validation of top n_val (anti-Goodhart)
        all_cands = propose_refinements(episodes[0])
        if n_refine < len(all_cands):
            c_idx = [3, 0, 2, 1, 4, 5][:max(1, n_refine)]
            cands = [all_cands[i] for i in c_idx]
        else:
            cands = all_cands
        print(f"[Phase 3] Scoring {len(cands)} refinements on short horizon ({short_end}) via V_phi...", flush=True)
        short_jobs = [(name, strat, seed, short_end, historical, 0) for name, strat in cands]
        with multiprocessing.Pool(processes=min(n_workers, len(short_jobs))) as pool:
            short_eps = pool.map(simulate_trajectory, short_jobs)

        for ep in short_eps:
            v_mean, v_std = vm.predict(ep["final_x"])
            ucb = v_mean + 0.5 * v_std
            scored.append({"name": ep["name"], "strategy": ep["strategy"], "v_mean": round(v_mean, 4),
                           "v_std": round(v_std, 4), "ucb": round(ucb, 4), "short_elapsed_s": ep["elapsed_s"]})
            print(f"  {ep['name']:26s} V_hat={v_mean:.3f} +/- {v_std:.3f}  UCB={ucb:.3f} ({ep['elapsed_s']:.0f}s)", flush=True)

        scored.sort(key=lambda r: -r["ucb"])
        top_k = scored[:max(1, n_val)]
        print(f"[Phase 4] Anti-Goodhart full validation of top {len(top_k)} ({[r['name'] for r in top_k]}) up to {full_end}...", flush=True)
        val_jobs = [(r["name"], r["strategy"], seed, full_end, historical, rec_stride) for r in top_k]
        with multiprocessing.Pool(processes=min(n_workers, len(val_jobs))) as pool:
            val_eps = pool.map(simulate_trajectory, val_jobs)

        for ep in val_eps:
            print(f"  VALIDATED {ep['name']:20s} Z={ep['z']:.3f} won={ep['won_joint']} caps={ep['capitulations']} ({ep['elapsed_s']:.0f}s)", flush=True)

    all_eps = episodes + val_eps
    all_eps.sort(key=lambda e: -e["z"])
    vm_final = ValueModel(n_boot=12, seed=42).fit(all_eps) if val_eps else vm
    best = all_eps[0]

    # Render winning video directly from recorded pickle (zero re-simulation!) and clean all temp pickles
    if render_best_video and best.get("video_pkl") and os.path.exists(best["video_pkl"]):
        from . import dashboard
        mp4_path = os.path.join(OUTPUT, "athena_optimale_eco.mp4")
        print(f"[Video] Rendering economic video (< 10 MB) for {best['name']} without re-simulating...", flush=True)
        dashboard.video(best["video_pkl"], mp4_path, seconds=140, hold=3, workers=4, peace_repeat=4, fast_preview=True, max_mb=9.5)
        print(f"[Video] Saved {mp4_path} ({os.path.getsize(mp4_path)/1e6:.2f} MB)", flush=True)
    for ep in all_eps:
        vp = ep.get("video_pkl")
        if vp and os.path.exists(vp):
            os.remove(vp)

    os.makedirs(OUTPUT, exist_ok=True)
    out_path = os.path.join(OUTPUT, "value_learning_brief.json")
    artifact = {
        "mode": "historical" if historical else "non_historical",
        "full_end": full_end,
        "short_end": short_end,
        "seed": seed,
        "total_elapsed_s": round(time.perf_counter() - t_start, 1),
        "cv_metrics_initial": vm.cv_metrics,
        "cv_metrics_final": vm_final.cv_metrics,
        "top_features": vm_final.importances[:15],
        "short_candidates": scored,
        "episodes": [
            {k: v for k, v in ep.items() if k not in ("states", "video_pkl")}
            for ep in all_eps
        ],
        "best_name": best["name"],
        "best_z": best["z"],
        "best_strategy": best["strategy"],
    }
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(artifact, f, ensure_ascii=False, indent=2)
    print(f"Saved {out_path} in {artifact['total_elapsed_s']}s. Best: {best['name']} (Z={best['z']:.3f})", flush=True)
    return artifact


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--brief", action="store_true", help="Run brief end-to-end value-learning pass")
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--full-end", default="1943-06-01")
    ap.add_argument("--short-end", default="1941-07-01")
    ap.add_argument("--non-historical", action="store_true")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--n-init", type=int, default=8)
    ap.add_argument("--n-refine", type=int, default=6)
    ap.add_argument("--n-val", type=int, default=2)
    ap.add_argument("--render-best-video", action="store_true", help="Record frames during sim and render winning video without re-simulating")
    ns = ap.parse_args()
    if ns.brief:
        run_brief_learning(
            workers=ns.workers,
            full_end=ns.full_end,
            short_end=ns.short_end,
            historical=not ns.non_historical,
            seed=ns.seed,
            n_init=ns.n_init,
            n_refine=ns.n_refine,
            n_val=ns.n_val,
            render_best_video=ns.render_best_video,
        )
