"""Full-Control Continuous Piecewise-Policy Checkpointed Tree Search (inside Athena).

Every continuous control (industry, laws, Day-1 military/air/naval production weights,
continuous naval simplex Delta^2, continuous paradrops & spearhead concentration, tactics,
AND 1936 early-rush manual justifications on minor countries such as HOL/POL/BEL/YUG/SWE/CZE)
is active from t_0 = 1936-01-01 and can be smoothly re-tuned via trust-region perturbations
at each short checkpoint t_k:
  Phase 1: 1936-01-01 -> 1938-01-01  (full Day-1 continuous vector + optional 1936 early rush)
  Phase 2: 1938-01-01 -> 1939-09-01  (continuous trust-region re-tuning before general war)
  Phase 3: 1939-09-01 -> 1941-06-01  (continuous re-tuning for Western campaign / Sea Lion / paras)
  Phase 4: 1941-06-01 -> 1944-06-01  (continuous re-tuning for Barbarossa & endgame)

At each checkpoint t_k, a diversified Beam of B=4 world states is retained (including
early-rush conquest, total industry, air/military readiness, and overall score), followed
by end-to-end held-out multi-seed domain-randomized CVaR validation of the top tree paths.
"""

import warnings as _warnings

_warnings.warn(
    "hoi.continuous_tree est déprécié (PLAN_V3 V3-9) : l'arbre de checkpoints à score à six piliers est remplacé par "
    "hoi.loop (boucle emboîtée) + hoi.objective (objectif ω). Conservé car les checkpoints existants et les anciens "
    "outils en dépendent ; rien n'y est supprimé.", DeprecationWarning, stacklevel=2)

import copy
import datetime as dt
import json
import multiprocessing
import os
import pickle
import time

import numpy as np

from . import air, athena_v2, calibration
from .ai import AI
from .engine import Engine
from .replay_identity import ckpt_key
from .player import Player
from .plots import OUTPUT
from .setup import new_world
from .world import Settings

TREE_CACHE_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "cache", "continuous_tree")

PHASES = (
    ("p1_1936_1938", "1936-01-01", "1938-01-01"),
    ("p2_1938_1939", "1938-01-01", "1939-09-01"),
    ("p3_1939_1941", "1939-09-01", "1941-06-01"),
    ("p4_1941_1944", "1941-06-01", "1944-06-01"),
)

EARLY_RUSH_TARGETS = (None, "HOL", "POL", "BEL", "YUG", "SWE", "CZE")


def _sample_full_day1(n, seed=101):
    """Sample n full continuous strategies active from 1936-01-01 (including 1936 early-rush options)."""
    rng = np.random.default_rng(seed)
    out = []

    def _mk_prod(rng_l, p_share):
        t_w = round(0.8 + 4.0 * p_share, 2) if p_share > 0.02 else 0.0
        return {
            "infantry_equipment": round(float(rng_l.uniform(2.2, 5.5)), 2),
            "artillery_equipment": round(float(rng_l.uniform(0.6, 2.2)), 2),
            "support_equipment": round(float(rng_l.uniform(0.6, 1.8)), 2),
            "anti_air_equipment": round(float(rng_l.uniform(0.1, 0.8)), 2),
            "motorized_equipment": round(float(rng_l.uniform(0.6, 2.4)), 2),
            "mechanized_equipment": round(float(rng_l.uniform(0.1, 1.2)), 2),
            "medium_tank_chassis": round(float(rng_l.uniform(0.2, 2.4)), 2),
            "small_plane_airframe": round(float(rng_l.uniform(3.5, 8.5)), 2),
            "small_plane_cas_airframe": round(float(rng_l.uniform(0.8, 3.2)), 2),
            "small_plane_naval_bomber_airframe": round(float(rng_l.uniform(0.0, 1.6)), 2),
            "transport_plane_equipment": t_w,
        }

    # 6 diverse structured anchors (historical, HOL 1936 rush, POL 1936 rush, BEL 1936 rush, YUG 1936 rush, Sea Lion air+paras)
    anchor_specs = [
        ("hist_mil36", None, None, "ai", "1936-01-01", 0.0),
        ("rush36_HOL", "HOL", "1936-02-01", "ai", "1936-01-01", 0.08),
        ("rush36_POL", "POL", "1936-02-01", "ai", "1936-01-01", 0.0),
        ("rush36_BEL", "BEL", "1936-02-01", "growth", "1937-01-01", 0.10),
        ("rush36_YUG", "YUG", "1936-03-01", "growth", "1937-07-01", 0.05),
        ("sealion_para", None, None, "growth", "1937-07-01", 0.20),
    ]
    for idx, (lbl, rush_t, rush_d, eco, civ_u, p_sh) in enumerate(anchor_specs[:n]):
        nmw = rng.dirichlet([1.2, 1.2, 0.8])
        out.append({
            "economy": eco,
            "civ_until": civ_u,
            "refineries": int(rng.integers(4, 16)) if rush_t != "HOL" else 2,
            "refineries_from": "1938-07-01",
            "silos": int(rng.integers(2, 5)),
            "dockyards_build": int(rng.integers(4, 12)),
            "advisor_focus": str(rng.choice(["industry", "pp", "army", "air"])),
            "trade_law_peace": str(rng.choice(["free_trade", "export_focus", "limited_exports"])),
            "trade_law_war": "export_focus",
            "agency_start_year": round(float(rng.uniform(1936.0, 1945.0)), 2),
            "early_justify_target": rush_t,
            "early_justify_date": rush_d,
            "production_weights": _mk_prod(rng, p_sh),
            "naval_mix_weights": [round(float(x), 3) for x in nmw],
            "naval_doctrine": str(rng.choice(["new_convoy_raiding", "new_fleet_in_being", "new_base_strike"])),
            "paradrop_share": p_sh,
            "paradrop_air_threshold": round(float(rng.uniform(0.58, 0.78)), 3),
            "spearhead_concentration": round(float(rng.uniform(0.2, 0.9)), 3),
            "attack_exchange_ratio": round(float(rng.uniform(1.3, 2.8)), 2),
            "min_attack_ready": round(float(rng.uniform(0.45, 0.65)), 2),
            "tactical_doctrine": str(rng.choice(["broad_front", "armored_pincers", "elastic_trap", "deep_infiltration"])),
            "occupation_law": str(rng.choice(["local_police_force", "military_governor_occupation", "martial_law"])),
            "coastal_garrison_share": round(float(rng.uniform(0.0, 0.10)), 3),
            "training_cap_factor": round(float(rng.uniform(1.2, 2.1)), 2),
            "armor_training_weight": round(float(rng.uniform(0.9, 1.9)), 2),
            "adaptive_production_gain": round(float(rng.uniform(0.7, 2.0)), 2),
            "research_priorities": {"industry": 2.5, "armor": 2.2, "air_equipment": 2.2},
            "law_priorities": {"war_economy": 10.0, "extensive_conscription": 6.0, "service_by_requirement": 5.0},
            "inf_support": ["anti_air", "artillery", "engineer", "recon"],
            "special_forces_focus": "paratrooper" if p_sh > 0.05 else None,
            "upgrade_panzer_to_medium": True,
            "upgrade_mot_to_mech": True,
            "ussr_date": str(rng.choice(["1941-06-22", "1942-05-01"])),
        })

    # Remaining continuous random draws covering full Day-1 space + ~45% early-rush trials
    while len(out) < n:
        m_off = int(rng.integers(0, 31))
        yr, mo = 1936 + m_off // 12, 1 + m_off % 12
        rush_t = str(rng.choice(EARLY_RUSH_TARGETS[1:])) if rng.random() < 0.45 else None
        rush_m = int(rng.integers(2, 12))
        rush_d = f"1936-{rush_m:02d}-01" if rush_t else None
        p_sh = round(float(rng.uniform(0.0, 0.28)), 3) if rng.random() < 0.65 else 0.0
        nmw = rng.dirichlet([1.0, 1.0, 1.0])
        out.append({
            "economy": str(rng.choice(["ai", "growth"])),
            "civ_until": f"{yr:04d}-{mo:02d}-01",
            "refineries": int(rng.integers(2, 18)),
            "refineries_from": str(rng.choice(["1938-01-01", "1938-07-01", "1939-01-01"])),
            "silos": int(rng.integers(1, 6)),
            "dockyards_build": int(rng.integers(2, 14)),
            "advisor_focus": str(rng.choice(["industry", "pp", "army", "air", "balanced"])),
            "trade_law_peace": str(rng.choice(["free_trade", "export_focus", "limited_exports"])),
            "trade_law_war": str(rng.choice(["free_trade", "export_focus", "limited_exports"])),
            "agency_start_year": round(float(rng.uniform(1936.0, 1945.0)), 2),
            "early_justify_target": rush_t,
            "early_justify_date": rush_d,
            "production_weights": _mk_prod(rng, p_sh),
            "naval_mix_weights": [round(float(x), 3) for x in nmw],
            "naval_doctrine": str(rng.choice(["new_convoy_raiding", "new_fleet_in_being", "new_base_strike"])),
            "paradrop_share": p_sh,
            "paradrop_air_threshold": round(float(rng.uniform(0.55, 0.85)), 3),
            "spearhead_concentration": round(float(rng.uniform(0.0, 1.0)), 3),
            "attack_exchange_ratio": round(float(rng.uniform(1.1, 3.2)), 2),
            "min_attack_ready": round(float(rng.uniform(0.40, 0.72)), 2),
            "tactical_doctrine": str(rng.choice(["broad_front", "armored_pincers", "elastic_trap", "deep_infiltration"])),
            "occupation_law": str(rng.choice(["civilian_oversight", "local_police_force", "military_governor_occupation", "martial_law"])),
            "coastal_garrison_share": round(float(rng.uniform(0.0, 0.14)), 3),
            "training_cap_factor": round(float(rng.uniform(1.0, 2.3)), 2),
            "armor_training_weight": round(float(rng.uniform(0.7, 2.1)), 2),
            "adaptive_production_gain": round(float(rng.uniform(0.5, 2.3)), 2),
            "research_priorities": {
                "industry": round(float(rng.uniform(1.5, 3.2)), 2),
                "armor": round(float(rng.uniform(1.0, 3.0)), 2),
                "air_equipment": round(float(rng.uniform(1.5, 3.2)), 2),
            },
            "law_priorities": {"war_economy": 10.0, "extensive_conscription": 6.0, "service_by_requirement": 5.0},
            "inf_support": ["anti_air", "artillery", "engineer", "recon"],
            "special_forces_focus": "paratrooper" if p_sh > 0.05 else None,
            "upgrade_panzer_to_medium": True,
            "upgrade_mot_to_mech": bool(rng.random() < 0.75),
            "ussr_date": str(rng.choice(["1941-06-22", "1941-09-01", "1942-05-01"])),
        })
    return out


def _retune_continuous(parent_strat, n, phase_idx, seed):
    """Trust-region continuous re-tuning around parent_strat for phase [t_k, t_{k+1}]."""
    rng = np.random.default_rng(seed)
    scale = 0.28 if phase_idx == 1 else (0.24 if phase_idx == 2 else 0.20)
    out = []
    for i in range(n):
        s = copy.deepcopy(parent_strat)
        if i == 0:
            # Keep 1 unperturbed continuation branch per parent node
            out.append(s)
            continue
        # Smooth multiplicative perturbation of all production weights
        pw = dict(s.get("production_weights") or {})
        for k, v in pw.items():
            pw[k] = round(max(0.0, float(v) * float(np.exp(rng.normal(0.0, scale)))), 2)
        p_sh = float(np.clip(float(s.get("paradrop_share") or 0.0) + rng.normal(0.0, 0.08), 0.0, 0.30))
        s["paradrop_share"] = round(p_sh, 3)
        pw["transport_plane_equipment"] = round(0.8 + 4.0 * p_sh, 2) if p_sh > 0.02 else 0.0
        s["production_weights"] = pw
        s["paradrop_air_threshold"] = round(float(np.clip(float(s.get("paradrop_air_threshold") or 0.70) + rng.normal(0.0, 0.07), 0.55, 0.88)), 3)
        s["spearhead_concentration"] = round(float(np.clip(float(s.get("spearhead_concentration") or 0.5) + rng.normal(0.0, 0.22), 0.0, 1.0)), 3)
        s["attack_exchange_ratio"] = round(float(np.clip(float(s.get("attack_exchange_ratio") or 1.8) + rng.normal(0.0, 0.45), 1.0, 3.5)), 2)
        s["min_attack_ready"] = round(float(np.clip(float(s.get("min_attack_ready") or 0.52) + rng.normal(0.0, 0.08), 0.38, 0.78)), 2)
        s["adaptive_production_gain"] = round(float(np.clip(float(s.get("adaptive_production_gain") or 1.2) + rng.normal(0.0, 0.35), 0.3, 2.5)), 2)
        # Simplex perturbation for naval mix
        nmw = np.array(s.get("naval_mix_weights") or [0.4, 0.35, 0.25], dtype=float)
        nmw = np.clip(nmw + rng.normal(0.0, 0.15, size=3), 0.02, 1.0)
        nmw /= nmw.sum()
        s["naval_mix_weights"] = [round(float(x), 3) for x in nmw]
        if rng.random() < 0.35:
            s["tactical_doctrine"] = str(rng.choice(["broad_front", "armored_pincers", "elastic_trap", "deep_infiltration"]))
        if rng.random() < 0.30:
            s["trade_law_war"] = str(rng.choice(["free_trade", "export_focus", "limited_exports"]))
        if phase_idx >= 3:
            s["ussr_date"] = str(rng.choice(["1941-06-22", "1941-09-01", "1942-03-01", "1942-05-01", "1942-06-22"]))
            s["conscription_trigger_k"] = round(float(rng.uniform(250.0, 900.0)), 1)
        out.append(s)
    return out


def _phase_metrics(w, tag):
    c = w.countries[tag]
    civ = float(c.eco.get("civ", 0))
    mil = float(c.eco.get("mil", 0))
    dock = float(c.eco.get("dock", 0))
    fighters = float(c.air.get(air.FIGHTER, 0.0))
    cas = float(c.air.get(air.CAS, 0.0))
    transp = float(c.air.get(air.TRANSPORT, 0.0))
    divs = float(len(c.divisions))
    dead_k = float(c.casualties) / 1000.0
    ships = float(sum(c.fleet.values()))
    states = float(len(w.owned.get(tag, ())))
    return {
        "civ": civ, "mil": mil, "dock": dock, "total_fac": civ + mil + dock,
        "fighters": round(fighters, 1), "cas": round(cas, 1), "transport": round(transp, 1),
        "divs": divs, "dead_k": round(dead_k, 1), "ships": round(ships, 1), "states": states,
    }


def _compute_z(eng, tag, end_date):
    w = eng.w
    survived = not w.countries[tag].capitulated and bool(w.owned.get(tag))
    caps = {loser: d.isoformat() for d, loser, _ in eng.capitulations}
    final_x = athena_v2.extract_state_features(w, eng.theatre, tag)
    end_month = (end_date - dt.date(1936, 1, 1)).days / 30.4375
    peace_month = None
    if survived and not w.enemies(tag):
        req = ("POL", "FRA", "ENG", "SOV") if tag == "GER" else ()
        if req and all((t in caps) or (not w.exists(t)) or w.countries[t].capitulated for t in req):
            peace_month = (w.date - dt.date(1936, 1, 1)).days / 30.4375
    z_full = athena_v2.victorious_peace_outcome(
        final_x, survived=survived, peace_month=peace_month, end_month=end_month,
        states=None, target_month=None, war_start_month=44.0, lam=0.30, tag=tag,
    )
    return survived, caps, final_x, float(z_full)


def _run_segment(args):
    """Run one phase segment [start -> end] from an optional checkpoint and save the next checkpoint."""
    node_id, tag, strat, seed, end_iso, ckpt_in, ckpt_out, psi, prev_patches = args
    end_date = dt.date.fromisoformat(end_iso)

    if ckpt_out and ckpt_in is None and os.path.exists(ckpt_out):
        with open(ckpt_out, "rb") as f:
            eng = pickle.load(f)
        w = eng.w
    else:
        if ckpt_in and os.path.exists(ckpt_in):
            with open(ckpt_in, "rb") as f:
                eng = pickle.load(f)
            w = eng.w
            if tag in eng.policies and hasattr(eng.policies[tag], "update_strategy"):
                eng.policies[tag].update_strategy(strat)
        else:
            w = new_world(Settings(seed=seed, historical=True), journal=False)
            if psi is not None:
                calibration.apply(w, psi)
            ai = AI(w)
            eng = Engine(w, ai, {tag: Player(ai, dict(strat))})
            eng.start()

        while w.date < end_date:
            eng.day()
            if w.countries[tag].capitulated or not w.owned.get(tag):
                break

        if ckpt_out:
            os.makedirs(os.path.dirname(ckpt_out), exist_ok=True)
            with open(ckpt_out, "wb") as f:
                pickle.dump(eng, f, protocol=pickle.HIGHEST_PROTOCOL)

    m = _phase_metrics(w, tag)
    survived, caps, _, z_full = _compute_z(eng, tag, end_date)
    return {
        "node_id": node_id,
        "end_date": w.date.isoformat(),
        "survived": survived,
        "z": round(float(z_full), 5),
        "metrics": m,
        "caps": caps,
        "early_rush": strat.get("early_justify_target"),
        "ckpt_path": ckpt_out,
        "patches": list(prev_patches) + [strat],
    }


def _select_diverse_beam(nodes, phase_idx, beam_width=4):
    """Select B diverse surviving nodes at checkpoint t_k (including early-rush conquests!)."""
    alive = [n for n in nodes if n["survived"]]
    if not alive:
        alive = list(nodes)
    chosen = {}

    def _pick(key_fn, subset=None):
        pool = subset if subset is not None else alive
        for n in sorted(pool, key=key_fn, reverse=True):
            if n["node_id"] not in chosen:
                chosen[n["node_id"]] = n
                return

    if phase_idx == 0:  # 1938-01: best early-rush conquest, best total industry, best air/mil, best civ growth
        rush_nodes = [n for n in alive if n.get("early_rush")]
        if rush_nodes:
            _pick(lambda n: n["metrics"]["total_fac"] + 2.0 * n["metrics"]["states"] + 15.0 * len(n["caps"]), rush_nodes)
        _pick(lambda n: n["metrics"]["total_fac"] + 0.03 * n["metrics"]["fighters"])
        _pick(lambda n: n["metrics"]["mil"] + 0.05 * n["metrics"]["fighters"] + 0.4 * n["metrics"]["divs"])
        _pick(lambda n: n["metrics"]["civ"])
    elif phase_idx == 1:  # 1939-09: prewar readiness (overall industry+air, rush/territory, air/paras, divs)
        _pick(lambda n: n["metrics"]["total_fac"] + 0.04 * n["metrics"]["fighters"] + 10.0 * len(n["caps"]))
        _pick(lambda n: n["metrics"]["fighters"] + n["metrics"]["cas"] + 4.0 * n["metrics"]["transport"])
        _pick(lambda n: n["metrics"]["divs"] + 0.5 * n["metrics"]["mil"])
        _pick(lambda n: n["metrics"]["states"] * 2.0 + n["metrics"]["total_fac"])
    elif phase_idx == 2:  # 1941-06: ENG cap / overall Z / low-casualty conquest / industry
        _pick(lambda n: (1.0 if "ENG" in n["caps"] else 0.0) + n["z"])
        _pick(lambda n: n["z"])
        _pick(lambda n: 0.2 * len(n["caps"]) - 0.001 * n["metrics"]["dead_k"] + n["z"])
        _pick(lambda n: n["metrics"]["total_fac"] + 0.03 * n["metrics"]["fighters"])
    else:
        for _ in range(beam_width):
            _pick(lambda n: n["z"])

    while len(chosen) < min(beam_width, len(alive)):
        _pick(lambda n: n["z"] + 0.001 * n["metrics"]["total_fac"])
    return list(chosen.values())[:beam_width]


def _eval_piecewise_full(args):
    """Replay a full piecewise-continuous policy (strat_1, ..., strat_4) from 1936-01 -> 1944-06 on a held-out seed."""
    name, tag, patches, seed, psi = args
    w = new_world(Settings(seed=seed, historical=True), journal=False)
    if psi is not None:
        calibration.apply(w, psi)
    ai = AI(w)
    player = Player(ai, dict(patches[0]))
    eng = Engine(w, ai, {tag: player})
    eng.start()

    switch_dates = [dt.date.fromisoformat(p[2]) for p in PHASES[:-1]]
    applied_idx = 0
    end_date = dt.date.fromisoformat(PHASES[-1][2])
    while w.date < end_date:
        if applied_idx < len(switch_dates) and w.date >= switch_dates[applied_idx]:
            applied_idx += 1
            if applied_idx < len(patches):
                player.update_strategy(patches[applied_idx])
        eng.day()
        if w.countries[tag].capitulated or not w.owned.get(tag):
            break

    survived, caps, x_final, z = _compute_z(eng, tag, end_date)
    return {
        "name": name, "seed": seed, "z": round(float(z), 5),
        "survived": survived,
        "dead_k": round(float(x_final["casualties_k"]), 1),
        "total_fac": round(float(x_final["total_factories"]), 1),
        "caps": caps,
    }


def run_continuous_tree(
    tag="GER",
    workers=6,
    beam_width=4,
    branch_counts=(18, 5, 4, 3),
    seed=104729,
    search_seed=20261208,
    val_seeds=athena_v2.DEFAULT_VAL_SEEDS,
    psi_path=None,
    domain_randomize=True,
):
    """Execute the 4-phase Full-Control Continuous Piecewise-Policy Checkpointed Tree Search + CVaR."""
    t0 = time.perf_counter()
    os.makedirs(OUTPUT, exist_ok=True)
    os.makedirs(TREE_CACHE_DIR, exist_ok=True)
    psi_hat, sigma_hat = calibration.load_calibrated(psi_path) if psi_path else (None, None)

    beam = [{"node_id": "root", "ckpt_path": None, "patches": []}]
    history = []

    for p_idx, (pname, p_start, p_end) in enumerate(PHASES):
        n_branch = branch_counts[p_idx]
        jobs = []
        if p_idx == 0:
            strats = _sample_full_day1(n_branch, seed=search_seed + 10)
            for j, st in enumerate(strats):
                nid = f"p1_{j:02d}" + (f"_{st['early_justify_target']}" if st.get("early_justify_target") else "")
                ck = os.path.join(TREE_CACHE_DIR, f"{tag.lower()}_{ckpt_key(tag, seed, psi_hat, [st], p_end)}.pkl")
                jobs.append((nid, tag, st, seed, p_end, None, ck, psi_hat, []))
        else:
            for b_i, parent in enumerate(beam):
                strats = _retune_continuous(parent["patches"][-1], n_branch, p_idx, seed=search_seed + 100 * (p_idx + 1) + b_i)
                for j, st in enumerate(strats):
                    nid = f"{parent['node_id']}_p{p_idx+1}_{j:02d}"
                    ck = (os.path.join(TREE_CACHE_DIR, f"{tag.lower()}_{ckpt_key(tag, seed, psi_hat, list(parent['patches']) + [st], p_end)}.pkl")
                          if p_idx < len(PHASES) - 1 else None)
                    jobs.append((nid, tag, st, seed, p_end, parent["ckpt_path"], ck, psi_hat, parent["patches"]))

        tp = time.perf_counter()
        print(f"[Tree Phase {p_idx+1}/4 · {pname}] {p_start} -> {p_end}: {len(jobs)} branches on {workers} workers...", flush=True)
        with multiprocessing.Pool(processes=min(workers, len(jobs))) as pool:
            res = pool.map(_run_segment, jobs)

        beam = _select_diverse_beam(res, p_idx, beam_width=beam_width)
        history.append({
            "phase": pname, "start": p_start, "end": p_end, "n_branches": len(jobs),
            "elapsed_s": round(time.perf_counter() - tp, 1),
            "beam": [{k: v for k, v in b.items() if k != "ckpt_path"} for b in beam],
        })
        for b in beam:
            print(f"  Beam {b['node_id']:28s} Z={b['z']:.3f} fac={b['metrics']['total_fac']:.0f} air={b['metrics']['fighters']:.0f} dead={b['metrics']['dead_k']:.0f}k caps={b['caps']}", flush=True)

    # Final held-out multi-seed domain-randomized CVaR validation on Top 2 tree paths + baseline
    top_paths = sorted(beam, key=lambda n: -n["z"])[:2]
    val_jobs = []
    for item in top_paths:
        for vs in val_seeds:
            psi_vs = calibration.sample_psi(psi_hat, sigma_hat, seed=int(vs)) if (domain_randomize and psi_hat) else psi_hat
            val_jobs.append((item["node_id"], tag, item["patches"], int(vs), psi_vs))
    base_patches = [{"economy": "ai", "civ_until": "1937-07-01"}]
    for vs in val_seeds:
        psi_vs = calibration.sample_psi(psi_hat, sigma_hat, seed=int(vs)) if (domain_randomize and psi_hat) else psi_hat
        val_jobs.append(("01_baseline_ai", tag, base_patches, int(vs), psi_vs))

    print(f"[Tree CVaR Validation] {len(val_jobs)} end-to-end runs (Top 2 paths + baseline x {len(val_seeds)} seeds)...", flush=True)
    with multiprocessing.Pool(processes=min(workers, len(val_jobs))) as pool:
        val_res = pool.map(_eval_piecewise_full, val_jobs)

    grouped = {}
    for r in val_res:
        grouped.setdefault(r["name"], []).append(r)

    cvar_summary = []
    for name, runs in grouped.items():
        zs = [r["z"] for r in runs]
        row = {
            "name": name,
            "z_values": zs,
            "mean_z": round(float(np.mean(zs)), 4),
            "cvar_objective": round(athena_v2.cvar_score(zs, alpha=0.25, eta=0.30), 4),
            "mean_dead_k": round(float(np.mean([r["dead_k"] for r in runs])), 1),
            "mean_fac": round(float(np.mean([r["total_fac"] for r in runs])), 1),
            "caps": [r["caps"] for r in runs],
        }
        cvar_summary.append(row)
        print(f"  CVaR {name:28s} mean={row['mean_z']:.3f} CVaR={row['cvar_objective']:.3f} dead={row['mean_dead_k']:.0f}k fac={row['mean_fac']:.0f}", flush=True)

    cvar_summary.sort(key=lambda r: -r["cvar_objective"])
    best_name = next((r["name"] for r in cvar_summary if r["name"] != "01_baseline_ai"), cvar_summary[0]["name"])
    best_node = next((n for n in top_paths if n["node_id"] == best_name), top_paths[0])

    out_data = {
        "method": "full_control_continuous_piecewise_checkpointed_tree",
        "tag": tag,
        "phases": PHASES,
        "beam_width": beam_width,
        "branch_counts": list(branch_counts),
        "total_phase_segments": sum(h["n_branches"] for h in history),
        "total_elapsed_s": round(time.perf_counter() - t0, 1),
        "best_name": best_name,
        "best_cvar": next(r["cvar_objective"] for r in cvar_summary if r["name"] == best_name),
        "best_patches": best_node["patches"],
        "cvar_summary": cvar_summary,
        "phase_history": history,
    }
    out_path = os.path.join(OUTPUT, f"continuous_tree_{tag.lower()}_results.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(out_data, f, indent=2)
    print(f"[Continuous Tree DONE] Saved {out_path} in {out_data['total_elapsed_s']}s | Best: {best_name} (CVaR={out_data['best_cvar']:.3f})", flush=True)
    return out_data
