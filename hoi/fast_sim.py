"""Fast sector-level German campaign simulator (1936-1948) and ranking concordance check.

Covers Lot 6.4: simulates Germany's macroeconomic build-up (MEFO vs growth branch,
civilian/military conversion, synthetic refineries, fuel silos, production shares,
research, training, reactive rules) and aggregated European war theatres (Poland,
Western Front/France, UK/Atlantic, Eastern Front/USSR) in monthly steps in < 10 ms.
"""
import calendar
import datetime as dt
import math
import random

from .defensibility import compare_rankings
from .optimise import DEADLINE, campaign_objective, mode_of, score as campaign_score
from .player import DEFAULT, Player

_START = dt.date(1936, 1, 1)


def _to_date(value):
    if isinstance(value, dt.date):
        return value
    return dt.date.fromisoformat(str(value))


def _add_months(day, months):
    total_m = (day.year * 12 + day.month - 1) + months
    year, month0 = divmod(total_m, 12)
    return dt.date(year, month0 + 1, 1)


def _days_in_month(day):
    return calendar.monthrange(day.year, day.month)[1]


def _clamp(val, low, high):
    return low if val < low else (high if val > high else val)


def _active_schedule_shares(schedule, day):
    """Return (air_share, armor_share) from dated production_schedule if active."""
    if not schedule:
        return None, None
    chosen = None
    for s_day, weights in schedule:
        if s_day <= day:
            chosen = weights
        else:
            break
    if not chosen:
        return None, None
    air = 0.0
    armor = 0.0
    for item, w in chosen.items():
        low = item.lower()
        if "plane" in low or "fighter" in low or "bomber" in low or "cas" in low:
            air += w
        elif "tank" in low or "armor" in low or "mechanized" in low or "motorized" in low:
            armor += w
    return _clamp(air, 0.0, 0.8), _clamp(armor, 0.0, 0.6)


_EARLY_JUSTIFY_REWARDS = {
    "HOL": dict(civ=7.0, mil=3.0, refs=2.0, cas=14000.0, threat=0.12),
    "BEL": dict(civ=5.0, mil=4.0, refs=0.0, cas=16000.0, threat=0.10),
    "DEN": dict(civ=3.0, mil=2.0, refs=0.0, cas=6000.0, threat=0.06),
    "SWE": dict(civ=5.0, mil=4.0, refs=0.0, cas=12000.0, threat=0.09),
    "CZE": dict(civ=8.0, mil=8.0, refs=0.0, cas=28000.0, threat=0.14),
    "YUG": dict(civ=4.0, mil=3.0, refs=0.0, cas=20000.0, threat=0.09),
    "POL": dict(civ=9.0, mil=6.0, refs=0.0, cas=35000.0, threat=0.15),
}

_FAST_TECH_TRACKS = {
    "industry": [
        "basic_machine_tools", "construction1", "concentrated_industry", "improved_machine_tools",
        "construction2", "concentrated_industry2", "advanced_machine_tools", "construction3",
        "concentrated_industry3", "assembly_line_production", "construction4",
    ],
    "armor": [
        "gwtank", "basic_light_tank_chassis", "improved_light_tank_chassis", "basic_medium_tank_chassis",
        "improved_medium_tank_chassis", "advanced_medium_tank_chassis", "mechanized_infantry",
    ],
    "air": [
        "iw_small_airframe", "basic_small_airframe", "improved_small_airframe", "advanced_small_airframe",
        "aa_lmg", "engines_2", "engines_3", "engines_4",
    ],
    "infantry": [
        "infantry_weapons1", "support_weapons", "infantry_weapons2", "interwar_artillery",
        "artillery1", "artillery2", "improved_infantry_weapons",
    ],
}


def run_fast(args):
    """Run monthly sector-level German campaign simulation matching `optimise.run` schema.

    Accepts `(strategy, seed, end)` or `(strategy, seed, end, historical, ...)` with any
    optional trailing arguments ignored cleanly.
    """
    raw_strategy, seed, raw_end = args[:3]
    historical = mode_of(args[3]) if len(args) > 3 else True
    end = _to_date(raw_end)
    stop = min(end, DEADLINE)

    player = Player(None, raw_strategy)
    s = player.strategy
    schedule = player.production_schedule
    rules = s["reactive_rules"] or {}

    rng = random.Random((int(seed) * 1000003) ^ (1 if historical else 0))
    # Paired seed perturbations (common random numbers across strategies)
    allied_var = 1.0 + rng.uniform(-0.06, 0.06) * (1.0 if historical else 1.8)
    soviet_var = 1.0 + rng.uniform(-0.07, 0.07) * (1.0 if historical else 2.0)
    weather_seed_bias = rng.uniform(-0.04, 0.04)

    # Strategy parameters
    economy = s["economy"]
    growth_after = s["growth_after"]
    civ_until = _to_date(s["civ_until"])
    target_refs = 8.0 if s["refineries"] is None else float(s["refineries"])
    target_silos = 2.0 if s["silos"] is None else float(s["silos"])
    target_dock_extra = 0.0 if s["dockyards_build"] is None else float(s["dockyards_build"])
    upgrade_med = bool(s["upgrade_panzer_to_medium"])
    pw = s["production_weights"]
    if pw:
        pw_tot = max(1e-6, sum(float(v) for v in pw.values()))
        w_f = float(pw.get("small_plane_airframe", 0.0)) / pw_tot
        w_cas = float(pw.get("small_plane_cas_airframe", 0.0)) / pw_tot
        w_tac = float(pw.get("medium_plane_airframe", 0.0)) / pw_tot
        w_lt = float(pw.get("light_tank_chassis", 0.0)) / pw_tot
        w_mt = float(pw.get("medium_tank_chassis", 0.0)) / pw_tot
        w_mot = float(pw.get("motorized_equipment", 0.0)) / pw_tot
        w_inf = float(pw.get("infantry_equipment", 0.0)) / pw_tot
        w_art = float(pw.get("artillery_equipment", 0.0)) / pw_tot
        w_sup = float(pw.get("support_equipment", 0.0)) / pw_tot
        base_air_share = _clamp(w_f + w_cas + w_tac, 0.0, 0.8)
        base_armor_share = _clamp(w_lt + w_mt + w_mot, 0.0, 0.6)
        # Fighters & CAS outperform medium bombers in air superiority & battle support
        air_quality_mult = (1.15 * w_f + 1.05 * w_cas + 0.45 * w_tac) / max(1e-6, w_f + w_cas + w_tac)
        # Artillery + support + infantry mix quality
        inf_quality_mult = 0.88 + 0.32 * min(1.0, (w_art + w_sup) / max(0.05, w_inf + 1e-6))
    else:
        base_air_share = 0.18 if s["air_share"] is None else float(s["air_share"])
        base_armor_share = 0.12 if s["armor_share"] is None else float(s["armor_share"])
        w_lt = base_armor_share * 0.6
        w_mt = base_armor_share * 0.4
        air_quality_mult = 1.0
        inf_quality_mult = 1.0
    prod_retain = s["production"] == "retain"
    train_cap = 1.0 if s["training_cap_factor"] is None else float(s["training_cap_factor"])
    armor_train_w = 1.0 if s["armor_training_weight"] is None else float(s["armor_training_weight"])
    ussr_date = _to_date(s["ussr_date"]) if s["ussr_date"] is not None else None

    r_prio = s["research_priorities"] or {}
    res_ind = float(r_prio.get("industry", 1.0))
    res_arm = float(r_prio.get("armor", 1.0))
    res_air = float(r_prio.get("air", 1.0))
    res_inf = float(r_prio.get("infantry", 1.0))

    laws = s["law_priorities"] or {}
    war_eco_w = float(laws.get("war_economy", 1.0))
    advisors = s["advisors"] or []

    # Initial German economic & military state (1936-01-01)
    civ = 32.0
    mil = 28.0
    dock = 10.0
    refs = 1.0
    silos = 1.0
    fuel_stock = 12000.0
    divisions = 36.0
    army_power = 42.0
    armor_power = 6.0
    air_power = 12.0
    naval_power = 14.0
    eff = 0.55
    casualties = 0.0
    military_days = 0.0
    dockyard_days = 0.0
    tension = 0.0

    # Diplomatic & theatre state
    war_start = dt.date(1939, 9, 1) if historical else _add_months(dt.date(1939, 5, 1), rng.randint(0, 8))
    at_war_west = False
    at_war_pol = False
    at_war_sov = False
    pol_fallen = False
    fra_fallen = False
    eng_fallen = False
    sov_fallen = False
    france_cap_date = None

    pol_progress = 0.0
    fra_progress = 0.0
    eng_progress = 0.0
    sov_progress = 0.0
    ger_pressure = 0.0

    # Opponent power trajectories
    pol_strength = 36.0 * allied_var
    fra_strength = 82.0 * allied_var
    eng_air_def = 48.0 * allied_var
    eng_land_def = 68.0 * allied_var
    sov_strength = 105.0 * soviet_var

    # Focus milestones
    focuses = []
    focus_queue = list(s["focus_priorities"] or [])
    if economy == "growth":
        growth_branch = [
            "GER_prioritize_economic_growth",
            "GER_currency_reforms",
            "GER_lower_taxes",
            "GER_abolish_price_controls",
        ]
        if growth_after is not None and growth_after not in focus_queue:
            focus_queue.append(growth_after)
        for fn in growth_branch:
            if fn not in focus_queue:
                focus_queue.append(fn)
    else:
        for fn in ("GER_the_four_year_plan", "GER_autarky", "GER_hermann_goring_werke"):
            if fn not in focus_queue:
                focus_queue.append(fn)
    for fn in ("GER_remilitarize_the_rhineland", "GER_anschluss", "GER_demand_sudetenland", "GER_danzig_or_war"):
        if fn not in focus_queue:
            focus_queue.append(fn)

    growth_done_month = 9 if (economy == "growth" and growth_after is None) else (12 if economy == "growth" else 999)
    eco_advisor_bonus = 0.04 if any("schacht" in a or "funk" in a or "speer" in a for a in advisors) else 0.0
    ind_research_bonus = 1.0 + 0.06 * math.tanh((res_ind - 1.0) * 0.6)
    arm_research_bonus = 1.0 + 0.08 * math.tanh((res_arm - 1.0) * 0.6)
    air_research_bonus = 1.0 + 0.08 * math.tanh((res_air - 1.0) * 0.6)

    events = []
    series = []
    techs = []
    tech_progress = {k: 0.0 for k in _FAST_TECH_TRACKS}
    tech_idx = {k: 0 for k in _FAST_TECH_TRACKS}
    tech_weights = {
        "industry": max(0.2, res_ind),
        "armor": max(0.2, res_arm),
        "air": max(0.2, res_air),
        "infantry": max(0.2, res_inf),
    }
    manual_jobs = []
    if s["early_justify_target"]:
        manual_jobs.append((s["early_justify_target"], _to_date(s["early_justify_date"] or "1936-02-01")))
    for item in s["manual_justifications"] or ():
        if item.get("declare", True):
            manual_jobs.append((item["target"], _to_date(item["date"])))
    manual_done = set()
    manual_tension = 0.0
    victory_costs = None
    ended_on_majors = False
    last_costs = dict(
        german_casualties=0.0,
        military_factory_days=0.0,
        dockyard_days=0.0,
        industrial_factory_days=0.0,
    )
    survived = True
    switched_to_mil = False
    last_day = _START

    total_months = (stop.year - _START.year) * 12 + (stop.month - _START.month)
    if stop.day > 1:
        total_months += 1

    for m in range(total_months):
        day = _add_months(_START, m)
        if day >= stop:
            break
        last_day = day
        days_m = min(_days_in_month(day), (stop - day).days)
        if days_m <= 0:
            break

        # Focus progression (~every 2-3 months)
        if m >= 2 and m % 2 == 1 and focus_queue:
            focuses.append((str(day), focus_queue.pop(0)))

        # Dated research milestones aligned with research_priorities
        slots_rate = 4.0 * (1.0 + 0.15 * (len(focuses) >= 6))
        w_sum = sum(tech_weights[k] for k, tr in _FAST_TECH_TRACKS.items() if tech_idx[k] < len(tr))
        if w_sum > 0:
            for k, tr in _FAST_TECH_TRACKS.items():
                if tech_idx[k] < len(tr):
                    tech_progress[k] += (slots_rate * (tech_weights[k] / w_sum)) * 0.28
                    if tech_progress[k] >= 1.0:
                        tech_progress[k] -= 1.0
                        techs.append((str(day), tr[tech_idx[k]]))
                        tech_idx[k] += 1

        # World tension & pre-war German territorial gains
        if day < war_start:
            tension = _clamp((m / 44.0) * 0.65 + manual_tension, 0.0, 0.85)
            if day == dt.date(1938, 3, 1):
                civ += 6.0
                mil += 4.0
                divisions += 6.0
            elif day == dt.date(1939, 3, 1):
                civ += 8.0
                mil += 6.0
                divisions += 4.0
        else:
            tension = 1.0

        # Non-historical manual war justifications (early annexations vs Allied guarantees at >= 25% tension)
        for j_target, j_start in manual_jobs:
            if (j_target, j_start) in manual_done:
                continue
            j_ready = j_start + dt.timedelta(days=210)
            if day < j_ready:
                continue
            manual_done.add((j_target, j_start))
            if j_target in ("FRA", "ENG"):
                at_war_west = True
                manual_tension += 0.20
                continue
            if j_target == "POL" and not pol_fallen:
                at_war_pol = True
                if tension >= 0.25:
                    at_war_west = True
                manual_tension += 0.15
                continue
            reward = _EARLY_JUSTIFY_REWARDS.get(j_target)
            if reward is not None and not at_war_west:
                if tension >= 0.25:
                    # Guarantee / Allied intervention triggers full Western war prematurely
                    at_war_west = True
                    manual_tension += reward["threat"] + 0.15
                else:
                    civ += reward["civ"]
                    mil += reward["mil"]
                    refs += reward["refs"]
                    casualties += reward["cas"]
                    manual_tension += reward["threat"]
                    events.append(dict(date=str(day), loser=j_target, victor="GER", credited=True))

        # War start (Poland + Western Allies)
        if not at_war_pol and day >= war_start:
            at_war_pol = True
            at_war_west = True

        # Switch decision: civ -> mil
        if not switched_to_mil:
            if day >= civ_until or at_war_pol:
                switched_to_mil = True
            elif rules.get("civ_switch_tension") is not None and tension >= rules["civ_switch_tension"]:
                switched_to_mil = True

        # Consumer goods & economy regime (growth vs MEFO)
        if economy == "growth":
            if m >= growth_done_month:
                cg_ratio = 0.25 if at_war_pol else 0.29
                eco_mult = 1.08 + eco_advisor_bonus
            else:
                cg_ratio = 0.34
                eco_mult = 1.00 + eco_advisor_bonus
        else:
            # MEFO bills escalate CG until war or severe drag
            mefo_drag = min(0.24, 0.0045 * m) if not at_war_pol else min(0.16, 0.0022 * m)
            cg_ratio = 0.31 + mefo_drag
            eco_mult = 0.90 + eco_advisor_bonus

        if war_eco_w > 1.5 and (tension >= 0.30 or at_war_pol):
            cg_ratio = max(0.18, cg_ratio - 0.04)

        consumer = civ * cg_ratio
        free_civ = max(4.0, (civ - consumer) * eco_mult * ind_research_bonus)

        # Monthly construction (refineries/silos vs civ vs mil)
        if day >= dt.date(1937, 1, 1) and refs < target_refs:
            built = min(target_refs - refs, free_civ * 0.045)
            refs += built
            free_civ = max(0.0, free_civ - built / 0.045)
        if day >= dt.date(1937, 6, 1) and silos < target_silos and free_civ > 1.0:
            built_s = min(target_silos - silos, free_civ * 0.06)
            silos += built_s
            free_civ = max(0.0, free_civ - built_s / 0.06)
        if dock < 10.0 + target_dock_extra and free_civ > 1.0:
            built_d = min(10.0 + target_dock_extra - dock, free_civ * 0.05)
            dock += built_d
            free_civ = max(0.0, free_civ - built_d / 0.05)

        if free_civ > 0.0:
            if not switched_to_mil:
                civ += free_civ * 0.058
            else:
                mil += free_civ * 0.086

        # Production shares & efficiency
        sched_air, sched_armor = _active_schedule_shares(schedule, day)
        air_share = base_air_share if sched_air is None else sched_air
        armor_share = base_armor_share if sched_armor is None else sched_armor
        inf_share = max(0.05, 1.0 - air_share - armor_share)
        inf_balance = min(1.0, (inf_share / 0.35) ** 0.75)

        eff_cap = (0.86 + 0.05 * ind_research_bonus) * (1.04 if prod_retain else 1.0)
        eff = eff + (eff_cap - eff) * 0.08
        mil_output = mil * eff * eco_mult * ind_research_bonus

        # Rubber & oil/fuel sufficiency
        needed_rubber_refs = 2.0 + 9.0 * (air_share + 0.65 * armor_share)
        if at_war_west:
            rubber_factor = _clamp(0.55 + 0.45 * min(1.0, (refs + 1.0) / max(1.0, needed_rubber_refs)), 0.45, 1.0)
        else:
            rubber_factor = 1.0

        fuel_cap = 25000.0 + silos * 18000.0
        fuel_income = 2200.0 + refs * 1850.0 + (2400.0 if (at_war_west and not at_war_sov and m >= 48) else 0.0)
        if at_war_west or at_war_sov:
            fuel_use = 1200.0 + air_power * 48.0 + armor_power * 62.0 + naval_power * 30.0
        else:
            fuel_use = 400.0 + air_power * 10.0 + armor_power * 12.0
        fuel_stock = _clamp(fuel_stock + fuel_income - fuel_use, 0.0, fuel_cap)
        fuel_ratio = _clamp(fuel_stock / max(1.0, 0.18 * fuel_cap), 0.25, 1.0) if fuel_use > fuel_income else 1.0
        fuel_combat_mult = 0.48 + 0.52 * fuel_ratio

        # Force accumulation (air, armor, army, navy)
        # Medium tanks + template upgrade significantly outperform obsolete Panzer II light tanks after 1940
        armor_quality = 1.0
        if pw:
            med_ratio = w_mt / max(1e-6, w_mt + w_lt)
            if day >= dt.date(1940, 1, 1):
                armor_quality = (0.76 + 0.36 * med_ratio) * (1.10 if upgrade_med else 0.94)
            else:
                armor_quality = 1.02 if upgrade_med else 0.98
        air_gain = mil_output * air_share * rubber_factor * air_research_bonus * air_quality_mult * 0.115
        armor_gain = mil_output * armor_share * rubber_factor * arm_research_bonus * armor_quality * 0.105 * (0.85 + 0.15 * min(2.0, armor_train_w))
        inf_gain = mil_output * inf_share * inf_quality_mult * 0.095
        navy_gain = dock * 0.035

        train_eff = 1.0 - 0.12 * abs(train_cap - 1.25)
        divisions = max(20.0, divisions + (inf_gain + armor_gain * 0.8) * 0.18 * _clamp(train_cap, 0.4, 2.0))
        army_power = army_power * 0.985 + (inf_gain * 1.15 + armor_gain * 1.4) * _clamp(train_eff, 0.65, 1.05) * inf_balance
        armor_power = armor_power * 0.975 + armor_gain * 1.25
        air_power = air_power * 0.97 + air_gain * 1.30
        naval_power = naval_power * 0.985 + navy_gain

        # Opponent build-up
        pol_strength *= 1.008
        fra_strength *= 1.011
        eng_air_def *= 1.015 if day < dt.date(1942, 6, 1) else 1.018
        eng_land_def *= 1.013 if day < dt.date(1942, 1, 1) else 1.019
        sov_growth = 1.022 if m < 66 else (1.020 if m < 96 else 1.012)
        if at_war_west and m >= 60:
            sov_growth += 0.003  # Allied lend-lease scaling
        sov_strength *= sov_growth

        # USSR war declaration trigger (strategy / reactive rules / AI fallback)
        if not at_war_sov and not sov_fallen:
            want_sov = False
            if ussr_date is not None and day >= ussr_date:
                want_sov = True
            after_fra = rules.get("ussr_after_france_days")
            if after_fra is not None and france_cap_date is not None:
                if (day - france_cap_date).days >= after_fra:
                    want_sov = True
            if ussr_date is None and after_fra is None and fra_fallen and day >= dt.date(1941, 6, 1):
                want_sov = True
            if want_sov and rules.get("ussr_min_army_ratio") is not None:
                est_sov = max(1.0, sov_strength * 0.95)
                est_ger = army_power + armor_power * 1.3
                if est_ger / est_sov < rules["ussr_min_army_ratio"]:
                    want_sov = False
            if not want_sov and day >= dt.date(1942, 7, 1):
                # Soviet preventive war if Germany delays past mid-1942
                want_sov = True
            if want_sov:
                at_war_sov = True

        # Active fronts & theatre resolution
        active_fronts = (
            (1 if (at_war_pol and not pol_fallen) else 0)
            + (1 if (at_war_west and not fra_fallen) else 0)
            + (1 if (at_war_sov and not sov_fallen) else 0)
        )
        front_split = 1.0 if active_fronts <= 1 else (0.58 if active_fronts == 2 else 0.40)

        ger_eff_land = (army_power + armor_power * 1.65 * fuel_combat_mult) * front_split
        ger_eff_air = air_power * fuel_combat_mult
        air_sup_west = _clamp(ger_eff_air / max(1.0, ger_eff_air + eng_air_def * 0.85), 0.15, 0.85)

        month_cas = 0.0

        # Theatre 1: Poland
        if at_war_pol and not pol_fallen:
            ratio = (ger_eff_land * (0.85 + 0.35 * air_sup_west)) / max(1.0, pol_strength)
            pol_progress += max(0.0, 0.42 * ratio - 0.10)
            month_cas += 18000.0 / max(0.4, ratio)
            if pol_progress >= 1.0:
                pol_fallen = True
                events.append(dict(date=str(day), loser="POL", victor="GER", credited=True))
                civ += 9.0
                mil += 6.0

        # Theatre 2: France / Western Front
        if at_war_west and not fra_fallen and (pol_fallen or day >= dt.date(1940, 4, 1)):
            armor_bonus = 1.0 + 0.35 * min(1.0, armor_power / 22.0)
            ratio = (ger_eff_land * armor_bonus * (0.80 + 0.45 * air_sup_west)) / max(1.0, fra_strength)
            fra_progress += max(-0.04, 0.28 * (ratio - 0.55))
            month_cas += 32000.0 / max(0.35, ratio)
            if fra_progress >= 1.0:
                fra_fallen = True
                france_cap_date = day
                events.append(dict(date=str(day), loser="FRA", victor="GER", credited=True))
                civ += 18.0
                mil += 12.0
            elif fra_progress < -0.5:
                ger_pressure += 0.08

        # Theatre 3: UK / Atlantic (Sealion + Air/Naval attrition)
        if at_war_west and fra_fallen and not eng_fallen:
            channel_air = ger_eff_air / max(1.0, eng_air_def)
            sea_barrier = (naval_power + ger_eff_air * 0.35) / max(1.0, eng_land_def * 0.85)
            if not at_war_sov or sov_fallen:
                uk_pressure = 0.55 * channel_air + 0.45 * sea_barrier
            else:
                # Two-front strain while fighting USSR reduces Sealion capacity
                uk_pressure = 0.35 * channel_air + 0.25 * sea_barrier
            if uk_pressure > 0.82:
                eng_progress += 0.095 * (uk_pressure - 0.78) * fuel_combat_mult
                eng_air_def *= 0.985
                eng_land_def *= 0.992
            else:
                eng_progress = max(0.0, eng_progress - 0.03)
                if uk_pressure < 0.55 and m >= 72:
                    ger_pressure += 0.035 * (0.65 - uk_pressure)
            month_cas += 14000.0 * (1.2 - min(0.9, air_sup_west))
            if eng_progress >= 1.0:
                eng_fallen = True
                events.append(dict(date=str(day), loser="ENG", victor="GER", credited=True))
                civ += 14.0
                mil += 10.0

        # Theatre 4: Eastern Front / USSR
        if at_war_sov and not sov_fallen:
            # Seasonal modifier (summer blitz vs harsh Russian winter)
            if day.month in (12, 1, 2):
                season = 0.78 + weather_seed_bias
            elif day.month in (6, 7, 8, 9):
                season = 1.14 + weather_seed_bias
            else:
                season = 1.00 + weather_seed_bias

            air_sup_east = _clamp(ger_eff_air / max(1.0, ger_eff_air + sov_strength * 0.42), 0.20, 0.82)
            combined_arms = 1.0 + 0.30 * min(1.0, armor_power / max(1.0, 0.25 * army_power))
            ger_east = ger_eff_land * combined_arms * (0.78 + 0.44 * air_sup_east) * season
            ratio = ger_east / max(1.0, sov_strength)

            if ratio >= 0.85:
                gain = 0.088 * (ratio - 0.75) * fuel_combat_mult
                sov_progress += gain
                sov_strength *= max(0.94, 1.0 - 0.022 * min(2.0, ratio))
                army_power *= 0.988
                armor_power *= 0.982
            else:
                sov_progress -= 0.065 * (0.95 - ratio)
                ger_pressure += 0.055 * (0.95 - ratio)
                army_power *= 0.975
                armor_power *= 0.968
            month_cas += 65000.0 / max(0.30, ratio)

            if sov_progress >= 1.0:
                sov_fallen = True
                events.append(dict(date=str(day), loser="SOV", victor="GER", credited=True))
                civ += 22.0
                mil += 16.0
            elif sov_progress < -0.55:
                ger_pressure += 0.08

        # Check German collapse / capitulation
        if ger_pressure >= 1.0:
            survived = False
            victor = "SOV" if (at_war_sov and not sov_fallen) else "ENG"
            events.append(dict(date=str(day), loser="GER", victor=victor, credited=False))

        # Accumulate costs & record monthly series
        casualties += month_cas
        military_days += mil * days_m
        dockyard_days += dock * days_m
        measured = dict(
            german_casualties=float(casualties),
            military_factory_days=float(military_days),
            dockyard_days=float(dockyard_days),
            industrial_factory_days=float(military_days + dockyard_days),
        )
        last_costs = measured

        series.append(dict(
            date=str(day),
            civ=int(round(civ)),
            mil=int(round(mil)),
            consumer=float(round(consumer, 2)),
            fuel=float(fuel_stock),
            divisions=int(round(divisions)),
            **measured,
        ))

        obj_now = campaign_objective(events, survived, end, observed_until=day)
        if obj_now["won"] and victory_costs is None:
            victory_costs = dict(measured)

        if not survived:
            break
        if obj_now["won"]:
            ended_on_majors = True
            break

    if survived:
        observed_until = stop if not ended_on_majors else min(stop, last_day + dt.timedelta(days=1))
    else:
        observed_until = min(stop, last_day + dt.timedelta(days=1))

    objective = campaign_objective(events, survived, end, observed_until=observed_until, early_victory=ended_on_majors)
    if survived:
        threat_strength = max(
            1.0,
            (0.0 if eng_fallen else eng_land_def + eng_air_def * 0.5)
            + (0.0 if sov_fallen else sov_strength * 0.8),
        )
        our_strength = civ + mil + divisions * 1.5 + air_power / 4.0 + armor_power * 1.2
        if eng_fallen and sov_fallen:
            hold_prob = _clamp(0.5 + 0.45 * math.tanh((our_strength - 150.0) / 120.0), 0.5, 0.99)
        else:
            ratio = max(1e-6, our_strength) / threat_strength
            z = _clamp(5.0 * math.log(ratio), -20.0, 20.0)
            hold_prob = 1.0 / (1.0 + math.exp(-z))
        objective["defensibility"] = dict(
            defensible=hold_prob >= 0.90,
            min_hold_prob=hold_prob,
            threshold=0.90,
            margin=hold_prob - 0.90,
        )

    costs = victory_costs if objective["won"] else last_costs
    return dict(
        seed=seed,
        historical=historical,
        mode="historical" if historical else "non_historical",
        end=str(end),
        observed_until=str(observed_until),
        objective=objective,
        costs=costs,
        survived=objective["survived"],
        capitulations=events,
        series=series,
        focuses=focuses,
        techs=techs,
    )


def verify_concordance(strategies, seeds, end, detailed_runner, historical=True, min_rho=0.6):
    """Run fast and detailed runners on paired (strategies, seeds) and check Spearman rank concordance."""
    strategies = list(strategies)
    seeds = list(seeds)
    if not strategies:
        raise ValueError("strategies must be nonempty")
    if not seeds:
        raise ValueError("seeds must be nonempty")

    fast_scores = []
    detailed_scores = []
    for strategy in strategies:
        fast_results = [run_fast((strategy, seed, end, historical)) for seed in seeds]
        det_results = [detailed_runner((strategy, seed, end, historical)) for seed in seeds]
        fast_scores.append(campaign_score(fast_results))
        detailed_scores.append(campaign_score(det_results))

    cmp = compare_rankings(strategies, fast_scores, detailed_scores, min_rho=min_rho)
    return dict(
        rho=cmp["rho"],
        concordant=cmp["concordant"],
        n=cmp["n"],
        fast_scores=fast_scores,
        detailed_scores=detailed_scores,
    )
