"""Athena V2: Country-agnostic multi-fidelity optimization funnel.

Combines:
  - 24 extreme/diagnostic archetypes + Sobol/Latin-Hypercube space-filling design
  - 4-pass checkpointed funnel (1941-01 -> 1943-06 -> 1947-01 -> 4-seed CVaR)
  - Hybrid parameter surrogate (MLP + GBDT) predicting (J_hat, sigma_hat, tau_peace_hat)
  - CEM + MAP-Elites generator indexed by target war-end horizon (Short / Medium / Long)
  - Victorious-Peace Bolza-CVaR objective with USA, industrial dominance, and casualty preservation
"""
import argparse
import datetime as dt
import json
import math
import multiprocessing
import os
import random
import shutil
import time

import numpy as np
from scipy.stats import qmc
from sklearn.ensemble import GradientBoostingRegressor
from sklearn.neural_network import MLPRegressor
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from . import calibration
from .checkpoints import CheckpointTree, load_checkpoint, save_checkpoint
from .plots import OUTPUT
from .value_learner import (
    ValueModel,
    cvar_score,
    extract_state_features,
    pareto_front,
    peace_instantaneous_score,
    victorious_peace_outcome,
)

DEFAULT_VAL_SEEDS = (104729, 224737, 350377, 479909)
CACHE_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "cache", "v2_checkpoints")

COUNTRY_PROFILES = {
    "GER": {
        "economies": ("ai", "growth"),
        "ussr_dates": (None, "1940-09-01", "1941-06-22", "1942-05-01", "1943-05-01"),
    },
}

DEFAULT_PROFILE = {
    "economies": ("ai",),
    "ussr_dates": (None,),
}

EQUIP_KEYS = (
    "infantry_equipment",
    "artillery_equipment",
    "support_equipment",
    "anti_air_equipment",
    "anti_tank_equipment",
    "rocket_artillery_equipment",
    "motorized_equipment",
    "mechanized_equipment",
    "light_tank_chassis",
    "medium_tank_chassis",
    "heavy_tank_chassis",
    "small_plane_airframe",
    "small_plane_cas_airframe",
    "small_plane_naval_bomber_airframe",
    "medium_plane_airframe",
    "large_plane_airframe",
    "transport_plane_equipment",
)

CIV_SWITCH_DATES = ("1936-01-01", "1937-01-01", "1937-07-01", "1938-01-01", "1938-07-01", "1939-01-01")
REF_FROM_DATES = (None, "1937-07-01", "1938-01-01", "1938-07-01", "1939-01-01", "1939-09-01")
SUPPORT_PRESETS = (
    None,
    ["anti_air", "artillery", "engineer"],
    ["anti_air", "artillery", "engineer", "recon"],
    ["anti_air", "anti_tank", "artillery", "logistics_company"],
    ["anti_air", "rocket_artillery", "engineer", "logistics_company"],
    ["anti_air", "engineer", "logistics_company", "maintenance_company"],
)
LINE_EXTRA_CHOICES = (None, "artillery_brigade", "anti_air_brigade", "anti_tank_brigade", "rocket_artillery_brigade", "heavy_armor")
SF_CHOICES = (None, "paratrooper", "mountaineers", "marine")
OCC_LAWS = (
    None,
    "civilian_oversight",
    "local_police_force",
    "secret_police",
    "military_governor_occupation",
    "martial_law",
    "harsh_quotas",
)
TRADE_PEACE_CHOICES = (None, "free_trade", "export_focus", "limited_exports")
TRADE_WAR_CHOICES = (None, "free_trade", "export_focus", "limited_exports", "closed_economy")
ECO_LAW_CHOICES = (None, "partial_economic_mobilisation", "war_economy", "tot_economic_mobilisation")
CONSCRIPTION_CAP_CHOICES = (None, "extensive_conscription", "service_by_requirement", "all_adults_serve", "scraping_the_barrel")
ADVISOR_FOCUS_CHOICES = (None, "industry", "pp", "army", "air", "balanced")
LAND_DOCTRINE_CHOICES = (None, "new_mobile_warfare", "superior_firepower", "grand_battleplan", "mass_assault")
AIR_DOCTRINE_CHOICES = (None, "new_battlefield_support", "new_operational_integrity", "new_strategic_destruction")
NAVAL_DOCTRINE_CHOICES = (None, "new_convoy_raiding", "new_fleet_in_being", "new_base_strike")
NAVAL_MIX_CHOICES = (None, "subs", "surface", "carriers", "balanced")
TACTICAL_DOCTRINE_CHOICES = ("broad_front", "armored_pincers", "elastic_trap", "deep_infiltration")
RESEARCH_PRESETS = (
    None,
    {"industry": 2.5, "armor": 2.5, "air_equipment": 2.0},
    {"industry": 3.0, "air_equipment": 3.0},
    {"infantry_weapons": 2.5, "artillery": 2.0, "armor": 2.0},
    {"industry": 2.5, "naval_equipment": 2.5, "air_equipment": 2.0},
)
LAW_PRESETS = (
    None,
    {"war_economy": 10.0, "extensive_conscription": 6.0, "service_by_requirement": 5.0, "all_adults_serve": 4.0},
)

HORIZON_NICHES = {
    "short": 78.0,   # <= 1942-06
    "medium": 102.0, # 1942-06 .. 1944-06
    "long": 132.0,   # 1944-06 .. 1947-01
}


def _intel_dict(create_ag, collab_heavy=False):
    if not create_ag:
        return None
    if collab_heavy:
        return dict(base=1.0, war=1.2, front=0.8, occupied=3.0, resistance=1.0, counter=0.8, operations=5.0)
    return dict(base=1.0, war=1.5, front=1.0, occupied=3.0, resistance=1.0, counter=1.0, operations=3.0)


def _base_pw(**overrides):
    pw = {k: 0.0 for k in EQUIP_KEYS}
    pw.update(
        infantry_equipment=2.0,
        artillery_equipment=0.8,
        support_equipment=0.4,
        motorized_equipment=0.4,
        medium_tank_chassis=1.5,
        small_plane_airframe=2.5,
        small_plane_cas_airframe=1.2,
    )
    pw.update(overrides)
    return {k: round(float(v), 2) for k, v in pw.items()}


def _make_strat(tag="GER", **kw):
    prof = COUNTRY_PROFILES.get(tag, DEFAULT_PROFILE)
    eco = kw.pop("economy", prof["economies"][0])
    if eco not in prof["economies"]:
        eco = prof["economies"][0]
    create_ag = bool(kw.pop("create_agency", True))
    collab_heavy = bool(kw.pop("collab_heavy", False))
    strat = dict(
        economy=eco,
        civ_until=kw.pop("civ_until", "1937-07-01"),
        refineries=kw.pop("refineries", 4),
        refineries_from=kw.pop("refineries_from", None),
        dockyards_build=kw.pop("dockyards_build", 6),
        production_weights=kw.pop("production_weights", _base_pw()),
        nav_bomber_cap=kw.pop("nav_bomber_cap", 250),
        upgrade_panzer_to_medium=kw.pop("upgrade_panzer_to_medium", True),
        upgrade_panzer_to_heavy=kw.pop("upgrade_panzer_to_heavy", False),
        upgrade_mot_to_mech=kw.pop("upgrade_mot_to_mech", False),
        create_agency=create_ag,
        intel_priorities=_intel_dict(create_ag, collab_heavy),
        occupation_law=kw.pop("occupation_law", "civilian_oversight"),
        coastal_garrison_share=kw.pop("coastal_garrison_share", 0.10),
        neutral_threat_floor=kw.pop("neutral_threat_floor", 0.25),
        attack_exchange_ratio=kw.pop("attack_exchange_ratio", 1.6),
        armor_spearhead=kw.pop("armor_spearhead", False),
        min_attack_ready=kw.pop("min_attack_ready", 0.65),
        use_paradrops=kw.pop("use_paradrops", False),
        inf_support=kw.pop("inf_support", None),
        inf_line_extra=kw.pop("inf_line_extra", None),
        special_forces_focus=kw.pop("special_forces_focus", None),
        ussr_date=kw.pop("ussr_date", None) if tag == "GER" else None,
        research_priorities=kw.pop("research_priorities", RESEARCH_PRESETS[1]),
        law_priorities=kw.pop("law_priorities", LAW_PRESETS[1]),
        trade_law_peace=kw.pop("trade_law_peace", None),
        trade_law_war=kw.pop("trade_law_war", None),
        trade_import_civ_ratio=kw.pop("trade_import_civ_ratio", None),
        economy_law_target=kw.pop("economy_law_target", None),
        tot_mob_min_manpower_k=kw.pop("tot_mob_min_manpower_k", None),
        conscription_law_cap=kw.pop("conscription_law_cap", None),
        conscription_trigger_k=kw.pop("conscription_trigger_k", None),
        advisor_focus=kw.pop("advisor_focus", None),
        silos=kw.pop("silos", None),
        training_cap_factor=kw.pop("training_cap_factor", None),
        armor_training_weight=kw.pop("armor_training_weight", None),
        land_doctrine=kw.pop("land_doctrine", None),
        air_doctrine=kw.pop("air_doctrine", None),
        naval_doctrine=kw.pop("naval_doctrine", None),
        naval_mix=kw.pop("naval_mix", None),
        tactical_doctrine=kw.pop("tactical_doctrine", "broad_front"),
        adaptive_production_gain=kw.pop("adaptive_production_gain", None),
    )
    strat.update(kw)
    return strat


def build_archetypes(tag="GER"):
    """24 extreme & thematic archetypes probing every corner of the engine."""
    specs = [
        ("arch_01_full_fighters", dict(economy="ai", civ_until="1937-07-01", refineries=4, dockyards_build=6,
            production_weights=_base_pw(small_plane_airframe=10.0, small_plane_cas_airframe=0.5, medium_tank_chassis=1.0),
            research_priorities=RESEARCH_PRESETS[2])),
        ("arch_02_full_cas", dict(economy="ai", civ_until="1937-01-01", refineries=6, dockyards_build=0,
            production_weights=_base_pw(small_plane_cas_airframe=9.0, small_plane_airframe=3.0, medium_tank_chassis=1.2))),
        ("arch_03_doomsday_bombers", dict(economy="ai", civ_until="1938-01-01", refineries=6, dockyards_build=6,
            production_weights=_base_pw(medium_plane_airframe=4.0, large_plane_airframe=3.0, small_plane_airframe=4.0, small_plane_cas_airframe=0.5))),
        ("arch_04_no_air_aa", dict(economy="growth", civ_until="1936-01-01", refineries=0, dockyards_build=0,
            production_weights=_base_pw(small_plane_airframe=0.0, small_plane_cas_airframe=0.0, anti_air_equipment=2.5, infantry_equipment=4.5, artillery_equipment=2.5, medium_tank_chassis=4.0),
            armor_spearhead=True, attack_exchange_ratio=2.0)),
        ("arch_05_heavy_tank", dict(economy="ai", civ_until="1937-07-01", refineries=8, dockyards_build=0,
            production_weights=_base_pw(heavy_tank_chassis=5.0, medium_tank_chassis=0.0, small_plane_airframe=3.0, infantry_equipment=2.5),
            upgrade_panzer_to_medium=False, upgrade_panzer_to_heavy=True, armor_spearhead=True, attack_exchange_ratio=2.2)),
        ("arch_06_light_blitz39", dict(economy="ai", civ_until="1936-01-01", refineries=4, dockyards_build=0,
            production_weights=_base_pw(light_tank_chassis=4.5, motorized_equipment=2.5, medium_tank_chassis=0.0, small_plane_cas_airframe=3.5, small_plane_airframe=3.5),
            upgrade_panzer_to_medium=False, attack_exchange_ratio=1.2)),
        ("arch_07_medium_panzer_mass", dict(economy="growth", civ_until="1937-01-01", refineries=6, dockyards_build=0,
            production_weights=_base_pw(medium_tank_chassis=6.5, motorized_equipment=2.0, small_plane_airframe=3.5, small_plane_cas_airframe=2.0),
            armor_spearhead=True, attack_exchange_ratio=2.0)),
        ("arch_08_inf_art_wall", dict(economy="growth", civ_until="1936-01-01", refineries=0, dockyards_build=0,
            production_weights=_base_pw(infantry_equipment=6.5, artillery_equipment=4.0, support_equipment=1.2, medium_tank_chassis=0.0, small_plane_airframe=3.0),
            upgrade_panzer_to_medium=False, attack_exchange_ratio=2.4, min_attack_ready=0.75)),
        ("arch_09_mechanized_roll", dict(economy="ai", civ_until="1937-07-01", refineries=8, dockyards_build=0,
            production_weights=_base_pw(motorized_equipment=4.0, artillery_equipment=2.5, medium_tank_chassis=3.0, small_plane_cas_airframe=3.0, small_plane_airframe=3.0),
            armor_spearhead=True)),
        ("arch_10_plan_z_navy", dict(economy="growth", civ_until="1938-01-01", refineries=6, dockyards_build=24,
            production_weights=_base_pw(small_plane_airframe=4.5, small_plane_naval_bomber_airframe=2.5, medium_tank_chassis=1.5),
            nav_bomber_cap=None, research_priorities=RESEARCH_PRESETS[4])),
        ("arch_11_nav_bomber_wolves", dict(economy="ai", civ_until="1938-01-01", refineries=4, dockyards_build=18,
            production_weights=_base_pw(small_plane_naval_bomber_airframe=4.5, small_plane_airframe=4.5, medium_tank_chassis=1.5),
            nav_bomber_cap=None, coastal_garrison_share=0.12)),
        ("arch_12_sealion_paradrop", dict(economy="growth", civ_until="1936-01-01", refineries=8, refineries_from="1938-07-01", dockyards_build=0,
            production_weights=_base_pw(small_plane_airframe=6.5, transport_plane_equipment=1.2, medium_tank_chassis=2.5, infantry_equipment=2.8, anti_air_equipment=0.8),
            use_paradrops=True, special_forces_focus="paratrooper", inf_support=["anti_air", "artillery", "engineer"],
            attack_exchange_ratio=1.8, armor_spearhead=True, ussr_date=None)),
        ("arch_13_anti_usa_atlantic", dict(economy="growth", civ_until="1938-07-01", refineries=8, dockyards_build=24,
            production_weights=_base_pw(small_plane_airframe=5.0, small_plane_naval_bomber_airframe=2.0, medium_tank_chassis=2.5, infantry_equipment=2.5),
            nav_bomber_cap=500, coastal_garrison_share=0.20, neutral_threat_floor=0.35, attack_exchange_ratio=2.2, armor_spearhead=True)),
        ("arch_14_growth_mil_j1_clean", dict(economy="growth", civ_until="1936-01-01", refineries=0, dockyards_build=0,
            production_weights=_base_pw(infantry_equipment=3.0, artillery_equipment=1.2, medium_tank_chassis=2.5, small_plane_airframe=4.5, small_plane_cas_airframe=2.5),
            coastal_garrison_share=0.12, neutral_threat_floor=0.25, attack_exchange_ratio=1.8, armor_spearhead=True, min_attack_ready=0.70)),
        ("arch_15_civ_greed_39", dict(economy="growth", civ_until="1939-01-01", refineries=4, dockyards_build=12,
            production_weights=_base_pw(small_plane_airframe=5.0, medium_tank_chassis=3.0, small_plane_cas_airframe=2.0),
            coastal_garrison_share=0.14, attack_exchange_ratio=2.2, armor_spearhead=True)),
        ("arch_16_oil_autarky", dict(economy="ai", civ_until="1937-07-01", refineries=20, dockyards_build=6,
            production_weights=_base_pw(medium_tank_chassis=3.5, motorized_equipment=1.5, small_plane_airframe=4.5, small_plane_cas_airframe=3.0))),
        ("arch_17_mefo_blitz", dict(economy="ai", civ_until="1936-01-01", refineries=4, dockyards_build=6,
            production_weights=_base_pw(infantry_equipment=3.2, medium_tank_chassis=2.5, small_plane_airframe=4.5, small_plane_cas_airframe=3.5),
            attack_exchange_ratio=1.1, ussr_date="1941-06-22")),
        ("arch_18_collab_master", dict(economy="ai", civ_until="1938-01-01", refineries=4, dockyards_build=12,
            create_agency=True, collab_heavy=True, occupation_law="civilian_oversight",
            production_weights=_base_pw(small_plane_airframe=5.0, medium_tank_chassis=2.5, small_plane_cas_airframe=2.0, small_plane_naval_bomber_airframe=1.0),
            armor_spearhead=True, attack_exchange_ratio=2.0)),
        ("arch_19_harsh_occupation", dict(economy="ai", civ_until="1937-07-01", refineries=6, dockyards_build=6,
            occupation_law="harsh_quotas", coastal_garrison_share=0.14, attack_exchange_ratio=1.8)),
        ("arch_20_secret_police", dict(economy="growth", civ_until="1937-07-01", refineries=4, dockyards_build=12,
            occupation_law="secret_police", create_agency=True, collab_heavy=True, attack_exchange_ratio=2.0)),
        ("arch_21_early_barbarossa_40", dict(economy="ai", civ_until="1936-01-01", refineries=8, dockyards_build=0,
            ussr_date="1940-09-01", production_weights=_base_pw(infantry_equipment=3.5, medium_tank_chassis=2.5, small_plane_cas_airframe=4.5, small_plane_airframe=4.5),
            attack_exchange_ratio=1.4)),
        ("arch_22_late_barbarossa_43", dict(economy="ai", civ_until="1938-07-01", refineries=4, dockyards_build=18,
            ussr_date="1943-05-01", production_weights=_base_pw(small_plane_airframe=5.5, small_plane_naval_bomber_airframe=1.5, medium_tank_chassis=2.0),
            nav_bomber_cap=250, coastal_garrison_share=0.14, attack_exchange_ratio=2.0)),
        ("arch_23_fortress_surgical", dict(economy="growth", civ_until="1937-07-01", refineries=6, dockyards_build=12,
            coastal_garrison_share=0.22, neutral_threat_floor=0.40, attack_exchange_ratio=2.8, armor_spearhead=True, min_attack_ready=0.80,
            production_weights=_base_pw(medium_tank_chassis=3.5, small_plane_airframe=5.0, small_plane_cas_airframe=2.0, anti_air_equipment=1.0))),
        ("arch_24_hybrid_champions", dict(economy="ai", civ_until="1938-01-01", refineries=6, refineries_from="1938-07-01", dockyards_build=14,
            production_weights=_base_pw(infantry_equipment=2.8, artillery_equipment=0.9, motorized_equipment=1.2, medium_tank_chassis=1.8, small_plane_airframe=5.5, small_plane_cas_airframe=2.8, small_plane_naval_bomber_airframe=1.0),
            nav_bomber_cap=250, coastal_garrison_share=0.12, neutral_threat_floor=0.35, attack_exchange_ratio=1.8, armor_spearhead=True, min_attack_ready=0.70,
            create_agency=True, collab_heavy=True, occupation_law="civilian_oversight")),
        # --- 2025-2026 Gotterdammerung community meta archetypes ---
        ("meta_25_space_marines", dict(economy="growth", civ_until="1937-07-01", refineries=8, refineries_from="1938-07-01", dockyards_build=6,
            production_weights=_base_pw(infantry_equipment=3.5, heavy_tank_chassis=3.2, anti_air_equipment=1.2, artillery_equipment=1.2, small_plane_airframe=4.5, small_plane_cas_airframe=1.5),
            inf_line_extra="heavy_armor", inf_support=["anti_air", "artillery", "engineer", "logistics_company"],
            upgrade_panzer_to_medium=False, upgrade_panzer_to_heavy=True, attack_exchange_ratio=2.2, min_attack_ready=0.75, coastal_garrison_share=0.12)),
        ("meta_26_1940_clean_sweep", dict(economy="ai", civ_until="1937-07-01", refineries=10, refineries_from="1938-01-01", dockyards_build=6,
            production_weights=_base_pw(infantry_equipment=2.5, artillery_equipment=1.0, medium_tank_chassis=3.0, small_plane_airframe=6.0, small_plane_cas_airframe=2.5, transport_plane_equipment=1.2),
            use_paradrops=True, special_forces_focus="paratrooper", create_agency=True, collab_heavy=True, occupation_law="civilian_oversight",
            inf_line_extra="artillery_brigade", inf_support=["anti_air", "artillery", "engineer", "recon"],
            armor_spearhead=True, attack_exchange_ratio=1.8, ussr_date="1941-06-22")),
        ("meta_27_gotterdammerung_9_1_pz30", dict(economy="growth", civ_until="1937-07-01", refineries=8, refineries_from="1938-07-01", dockyards_build=12,
            production_weights=_base_pw(infantry_equipment=2.8, artillery_equipment=1.2, anti_air_equipment=0.9, motorized_equipment=1.6, medium_tank_chassis=4.5, small_plane_airframe=5.0, small_plane_cas_airframe=2.2, small_plane_naval_bomber_airframe=1.0),
            inf_line_extra="artillery_brigade", inf_support=["anti_air", "artillery", "engineer", "recon"],
            nav_bomber_cap=250, armor_spearhead=True, attack_exchange_ratio=2.0, min_attack_ready=0.70, coastal_garrison_share=0.12)),
        ("meta_28_mountain_elite", dict(economy="growth", civ_until="1937-01-01", refineries=6, refineries_from="1938-07-01", dockyards_build=6,
            production_weights=_base_pw(infantry_equipment=4.0, artillery_equipment=2.2, anti_air_equipment=1.0, support_equipment=1.0, small_plane_airframe=4.5, small_plane_cas_airframe=3.0),
            special_forces_focus="mountaineers", inf_line_extra="artillery_brigade", inf_support=["anti_air", "artillery", "engineer", "logistics_company"],
            attack_exchange_ratio=2.3, min_attack_ready=0.75)),
        ("meta_29_meatshield_air_tank", dict(economy="ai", civ_until="1937-01-01", refineries=10, refineries_from="1938-01-01", dockyards_build=0,
            production_weights=_base_pw(infantry_equipment=1.8, anti_air_equipment=0.8, medium_tank_chassis=5.0, motorized_equipment=1.8, small_plane_airframe=6.5, small_plane_cas_airframe=3.5, transport_plane_equipment=1.0),
            use_paradrops=True, inf_support=["anti_air", "engineer"], armor_spearhead=True, attack_exchange_ratio=2.4, coastal_garrison_share=0.14)),
        ("meta_30_growth_urban_snowball", dict(economy="growth", civ_until="1938-01-01", refineries=12, refineries_from="1938-07-01", dockyards_build=12,
            production_weights=_base_pw(infantry_equipment=2.6, artillery_equipment=1.0, anti_air_equipment=0.8, rocket_artillery_equipment=1.2, medium_tank_chassis=3.8, small_plane_airframe=5.5, small_plane_cas_airframe=2.5, transport_plane_equipment=1.0),
            use_paradrops=True, create_agency=True, collab_heavy=True, occupation_law="civilian_oversight",
            inf_support=["anti_air", "rocket_artillery", "engineer", "logistics_company"], armor_spearhead=True, attack_exchange_ratio=2.0)),
    ]
    return [(name, _make_strat(tag=tag, **cfg)) for name, cfg in specs]


def _u_pick(u, choices):
    idx = min(len(choices) - 1, int(u * len(choices)))
    return choices[idx]


def unit_point_to_strategy(u, tag="GER"):
    """Map a point u in [0, 1]^25 to a complete, unconstrained strategy dict."""
    prof = COUNTRY_PROFILES.get(tag, DEFAULT_PROFILE)
    eco = _u_pick(u[0], prof["economies"])
    civ_until = _u_pick(u[1], CIV_SWITCH_DATES)
    refineries = _u_pick(u[2], (0, 0, 4, 8, 12, 16, 20))
    dockyards = _u_pick(u[3], (0, 0, 6, 12, 18, 24))
    pw = {
        "infantry_equipment": round(0.5 + 5.5 * (u[4] ** 1.3), 2),
        "artillery_equipment": round(0.2 + 3.0 * (u[5] ** 1.4), 2),
        "support_equipment": round(0.1 + 1.2 * u[6], 2),
        "anti_air_equipment": round(2.0 * max(0.0, u[7] - 0.50), 2),
        "anti_tank_equipment": round(1.8 * max(0.0, u[7] - 0.65), 2),
        "rocket_artillery_equipment": round(2.2 * max(0.0, u[5] - 0.70), 2),
        "motorized_equipment": round(0.1 + 2.5 * (u[8] ** 1.5), 2),
        "mechanized_equipment": round(3.0 * max(0.0, u[8] - 0.55), 2),
        "light_tank_chassis": round(3.5 * max(0.0, u[9] - 0.60), 2),
        "medium_tank_chassis": round(0.2 + 5.5 * (u[10] ** 1.3), 2),
        "heavy_tank_chassis": round(4.5 * max(0.0, u[11] - 0.72), 2),
        "small_plane_airframe": round(0.2 + 7.5 * (u[12] ** 1.2), 2),
        "small_plane_cas_airframe": round(0.1 + 5.5 * (u[13] ** 1.4), 2),
        "small_plane_naval_bomber_airframe": round(3.0 * max(0.0, u[14] - 0.45), 2),
        "medium_plane_airframe": round(2.5 * max(0.0, u[15] - 0.68), 2),
        "large_plane_airframe": round(2.0 * max(0.0, u[15] - 0.80), 2),
        "transport_plane_equipment": round(1.5 * max(0.0, u[14] - 0.60), 2),
    }
    use_para = bool(pw["transport_plane_equipment"] >= 0.35 or u[16] > 0.72)
    ref_from = _u_pick((u[2] + u[1]) % 1.0, REF_FROM_DATES)
    inf_sup = _u_pick((u[6] + u[7]) % 1.0, SUPPORT_PRESETS)
    inf_ext = _u_pick((u[5] + u[7]) % 1.0, LINE_EXTRA_CHOICES)
    sf_foc = _u_pick((u[14] + u[20]) % 1.0, SF_CHOICES)
    nav_cap = _u_pick(u[16], (None, 0, 250, 500))
    if pw["heavy_tank_chassis"] >= 1.5 and u[17] > 0.5:
        up_med, up_heavy = False, True
    else:
        up_med, up_heavy = bool(u[17] > 0.35), False
    up_mech = bool(pw["mechanized_equipment"] >= 0.35)
    create_ag = bool(u[18] > 0.35)
    collab_heavy = bool(u[18] > 0.70)
    occ_law = _u_pick(u[19], OCC_LAWS)
    coast = _u_pick(u[20], (0.0, 0.06, 0.12, 0.18, 0.24))
    neut = _u_pick(u[21], (0.0, 0.20, 0.35, 0.45))
    exch = round(1.0 + 2.2 * float(u[22]), 2)
    spear = bool(u[23] > 0.50)
    min_r = round(0.50 + 0.35 * ((float(u[23]) * 2.0) % 1.0), 2)
    ussr = _u_pick(u[24], prof["ussr_dates"])
    res_p = _u_pick((u[0] + u[12]) % 1.0, RESEARCH_PRESETS)
    law_p = _u_pick((u[1] + u[22]) % 1.0, LAW_PRESETS)
    # Full closed-loop political policies (trade peace/war + import threshold, economy, conscription, advisors)
    n_u = len(u)
    t_peace = _u_pick(u[25] if n_u > 25 else (u[0] + u[1]) % 1.0, TRADE_PEACE_CHOICES)
    t_war = _u_pick(u[26] if n_u > 26 else (u[1] + u[2]) % 1.0, TRADE_WAR_CHOICES)
    t_ratio = _u_pick(u[27] if n_u > 27 else (u[2] + u[3]) % 1.0, (None, 0.15, 0.25, 0.35, 0.50))
    eco_law = _u_pick(u[28] if n_u > 28 else (u[3] + u[4]) % 1.0, ECO_LAW_CHOICES)
    tot_mp = _u_pick(u[29] if n_u > 29 else (u[4] + u[5]) % 1.0, (None, 300.0, 600.0, 1000.0))
    con_cap = _u_pick(u[30] if n_u > 30 else (u[5] + u[6]) % 1.0, CONSCRIPTION_CAP_CHOICES)
    con_trig = _u_pick(u[31] if n_u > 31 else (u[6] + u[7]) % 1.0, (None, 200.0, 400.0, 700.0, 1000.0))
    adv_foc = _u_pick(u[32] if n_u > 32 else (u[7] + u[8]) % 1.0, ADVISOR_FOCUS_CHOICES)
    # Doctrines, naval mix, tactical encirclement/bait, silos, training mix, adaptive production
    l_doc = _u_pick(u[33] if n_u > 33 else (u[8] + u[9]) % 1.0, LAND_DOCTRINE_CHOICES)
    a_doc = _u_pick(u[34] if n_u > 34 else (u[9] + u[10]) % 1.0, AIR_DOCTRINE_CHOICES)
    n_doc = _u_pick(u[35] if n_u > 35 else (u[10] + u[11]) % 1.0, NAVAL_DOCTRINE_CHOICES)
    n_mix = _u_pick(u[36] if n_u > 36 else (u[11] + u[12]) % 1.0, NAVAL_MIX_CHOICES)
    t_doc = _u_pick(u[37] if n_u > 37 else (u[12] + u[13]) % 1.0, TACTICAL_DOCTRINE_CHOICES)
    adapt_g = round(2.0 * float(u[38] if n_u > 38 else (u[13] + u[14]) % 1.0), 2)
    silos_n = _u_pick(u[39] if n_u > 39 else (u[14] + u[15]) % 1.0, (None, 0, 2, 4, 8))
    tr_cap = round(0.5 + 1.5 * float(u[40] if n_u > 40 else (u[15] + u[16]) % 1.0), 2)
    arm_tr = round(0.5 + 2.5 * float(u[41] if n_u > 41 else (u[16] + u[17]) % 1.0), 2)
    return _make_strat(
        tag=tag,
        economy=eco,
        civ_until=civ_until,
        refineries=refineries,
        refineries_from=ref_from,
        dockyards_build=dockyards,
        production_weights=pw,
        nav_bomber_cap=nav_cap,
        upgrade_panzer_to_medium=up_med,
        upgrade_panzer_to_heavy=up_heavy,
        upgrade_mot_to_mech=up_mech,
        create_agency=create_ag,
        collab_heavy=collab_heavy,
        occupation_law=occ_law,
        coastal_garrison_share=coast,
        neutral_threat_floor=neut,
        attack_exchange_ratio=exch,
        armor_spearhead=spear,
        min_attack_ready=min_r,
        use_paradrops=use_para,
        inf_support=inf_sup,
        inf_line_extra=inf_ext,
        special_forces_focus=sf_foc,
        ussr_date=ussr,
        research_priorities=res_p,
        law_priorities=law_p,
        trade_law_peace=t_peace,
        trade_law_war=t_war,
        trade_import_civ_ratio=t_ratio,
        economy_law_target=eco_law,
        tot_mob_min_manpower_k=tot_mp,
        conscription_law_cap=con_cap,
        conscription_trigger_k=con_trig,
        advisor_focus=adv_foc,
        silos=silos_n,
        training_cap_factor=tr_cap,
        armor_training_weight=arm_tr,
        land_doctrine=l_doc,
        air_doctrine=a_doc,
        naval_doctrine=n_doc,
        naval_mix=n_mix,
        tactical_doctrine=t_doc,
        adaptive_production_gain=adapt_g,
    )


def sample_lhd_strategies(n=96, tag="GER", seed=202612):
    sampler = qmc.LatinHypercube(d=42, seed=seed)
    pts = sampler.random(n=n)
    return [(f"lhd_{i+1:03d}", unit_point_to_strategy(pts[i], tag=tag)) for i in range(n)]


def strategy_to_vector(strat):
    """Fixed-length numeric encoding v(theta) in R^27 for MLP+GBDT parameter surrogate."""
    pw = strat.get("production_weights") or {}
    tot = sum(max(0.0, float(v)) for v in pw.values()) or 1.0
    pw_shares = [max(0.0, float(pw.get(k, 0.0))) / tot for k in EQUIP_KEYS]
    eco_num = 1.0 if strat.get("economy") == "growth" else 0.0
    civ_str = strat.get("civ_until") or "1937-07-01"
    civ_d = dt.date.fromisoformat(civ_str)
    civ_months = (civ_d.year - 1936) * 12.0 + (civ_d.month - 1.0)
    ref = float(strat.get("refineries") or 0) / 20.0
    dock = float(strat.get("dockyards_build") or 0) / 24.0
    nav_cap = float(strat.get("nav_bomber_cap") if strat.get("nav_bomber_cap") is not None else 800) / 800.0
    up_med = 1.0 if strat.get("upgrade_panzer_to_medium") else 0.0
    up_hvy = 1.0 if strat.get("upgrade_panzer_to_heavy") else 0.0
    up_mech = 1.0 if strat.get("upgrade_mot_to_mech") else 0.0
    ag = 1.0 if strat.get("create_agency") else 0.0
    occ_idx = OCC_LAWS.index(strat.get("occupation_law")) / max(1, len(OCC_LAWS) - 1) if strat.get("occupation_law") in OCC_LAWS else 0.0
    coast = float(strat.get("coastal_garrison_share") or 0.0)
    neut = float(strat.get("neutral_threat_floor") or 0.0)
    exch = float(strat.get("attack_exchange_ratio") or 1.0) / 3.5
    spear = 1.0 if strat.get("armor_spearhead") else 0.0
    min_r = float(strat.get("min_attack_ready") or 0.5)
    ussr_s = strat.get("ussr_date")
    if ussr_s:
        ud = dt.date.fromisoformat(ussr_s)
        ussr_m = ((ud.year - 1936) * 12.0 + ud.month) / 100.0
    else:
        ussr_m = 0.0
    t_p_idx = TRADE_PEACE_CHOICES.index(strat.get("trade_law_peace")) / max(1, len(TRADE_PEACE_CHOICES) - 1) if strat.get("trade_law_peace") in TRADE_PEACE_CHOICES else 0.0
    t_w_idx = TRADE_WAR_CHOICES.index(strat.get("trade_law_war")) / max(1, len(TRADE_WAR_CHOICES) - 1) if strat.get("trade_law_war") in TRADE_WAR_CHOICES else 0.0
    t_rat = float(strat.get("trade_import_civ_ratio") or 0.0)
    e_idx = ECO_LAW_CHOICES.index(strat.get("economy_law_target")) / max(1, len(ECO_LAW_CHOICES) - 1) if strat.get("economy_law_target") in ECO_LAW_CHOICES else 0.0
    c_idx = CONSCRIPTION_CAP_CHOICES.index(strat.get("conscription_law_cap")) / max(1, len(CONSCRIPTION_CAP_CHOICES) - 1) if strat.get("conscription_law_cap") in CONSCRIPTION_CAP_CHOICES else 0.0
    c_trig = float(strat.get("conscription_trigger_k") or 400.0) / 1000.0
    a_idx = ADVISOR_FOCUS_CHOICES.index(strat.get("advisor_focus")) / max(1, len(ADVISOR_FOCUS_CHOICES) - 1) if strat.get("advisor_focus") in ADVISOR_FOCUS_CHOICES else 0.0
    ld_idx = LAND_DOCTRINE_CHOICES.index(strat.get("land_doctrine")) / max(1, len(LAND_DOCTRINE_CHOICES) - 1) if strat.get("land_doctrine") in LAND_DOCTRINE_CHOICES else 0.0
    ad_idx = AIR_DOCTRINE_CHOICES.index(strat.get("air_doctrine")) / max(1, len(AIR_DOCTRINE_CHOICES) - 1) if strat.get("air_doctrine") in AIR_DOCTRINE_CHOICES else 0.0
    nd_idx = NAVAL_DOCTRINE_CHOICES.index(strat.get("naval_doctrine")) / max(1, len(NAVAL_DOCTRINE_CHOICES) - 1) if strat.get("naval_doctrine") in NAVAL_DOCTRINE_CHOICES else 0.0
    nm_idx = NAVAL_MIX_CHOICES.index(strat.get("naval_mix")) / max(1, len(NAVAL_MIX_CHOICES) - 1) if strat.get("naval_mix") in NAVAL_MIX_CHOICES else 0.0
    td_idx = TACTICAL_DOCTRINE_CHOICES.index(strat.get("tactical_doctrine")) / max(1, len(TACTICAL_DOCTRINE_CHOICES) - 1) if strat.get("tactical_doctrine") in TACTICAL_DOCTRINE_CHOICES else 0.0
    ad_g = float(strat.get("adaptive_production_gain") or 0.0) / 2.5
    silo_v = float(strat.get("silos") or 0) / 8.0
    tr_v = float(strat.get("training_cap_factor") or 1.0) / 2.0
    atr_v = float(strat.get("armor_training_weight") or 1.0) / 3.0
    return np.asarray(
        pw_shares + [eco_num, civ_months / 36.0, ref, dock, nav_cap, up_med, up_hvy, up_mech, ag, occ_idx, coast, neut, exch, spear, min_r, ussr_m,
                     t_p_idx, t_w_idx, t_rat, e_idx, c_idx, c_trig, a_idx,
                     ld_idx, ad_idx, nd_idx, nm_idx, td_idx, ad_g, silo_v, tr_v, atr_v],
        dtype=float,
    )


class HybridSurrogate:
    """Bootstrap ensemble of regularized MLP + GBDT predicting (J_hat, sigma_hat, tau_peace_hat)."""

    def __init__(self, n_boot=6, seed=42):
        self.n_boot = n_boot
        self.seed = seed
        self.score_models = []
        self.date_models = []

    def fit(self, episodes):
        X = np.vstack([strategy_to_vector(ep["strategy"]) for ep in episodes])
        y = np.asarray([float(ep["z"]) for ep in episodes], dtype=float)
        # Target war-end month (actual peace month if reached, else censored at end_month + 12)
        y_date = np.asarray([
            float(ep["peace_month"]) if ep.get("peace_month") is not None else float(ep.get("end_month", 132.0)) + 12.0
            for ep in episodes
        ], dtype=float)
        rng = np.random.default_rng(self.seed)
        n = len(episodes)
        self.score_models = []
        self.date_models = []
        for b in range(self.n_boot):
            idx = rng.integers(0, n, size=n) if n >= 8 else np.arange(n)
            Xb, yb, ydb = X[idx], y[idx], y_date[idx]
            gbdt = GradientBoostingRegressor(max_depth=3, learning_rate=0.07, n_estimators=50, min_samples_leaf=max(2, min(4, n // 5)), random_state=self.seed + b)
            gbdt.fit(Xb, yb)
            mlp = make_pipeline(
                StandardScaler(),
                MLPRegressor(hidden_layer_sizes=(24, 12), alpha=1.5, max_iter=300, random_state=self.seed + 100 + b),
            )
            try:
                mlp.fit(Xb, yb)
                self.score_models.append((gbdt, mlp))
            except Exception:
                self.score_models.append((gbdt, None))
            d_mod = GradientBoostingRegressor(max_depth=2, learning_rate=0.08, n_estimators=40, min_samples_leaf=max(2, min(4, n // 5)), random_state=self.seed + 200 + b)
            d_mod.fit(Xb, ydb)
            self.date_models.append(d_mod)
        return self

    def predict(self, strategies):
        X = np.vstack([strategy_to_vector(s) for s in strategies])
        preds = []
        for gbdt, mlp in self.score_models:
            p = gbdt.predict(X)
            if mlp is not None:
                p = 0.60 * p + 0.40 * np.clip(mlp.predict(X), 0.0, 1.0)
            preds.append(p)
        P = np.vstack(preds)
        mean_j = P.mean(axis=0)
        std_j = P.std(axis=0)
        D = np.vstack([m.predict(X) for m in self.date_models])
        mean_date = np.clip(D.mean(axis=0), 48.0, 144.0)
        return mean_j, std_j, mean_date


def _crossover_and_mutate(s1, s2, rng, tag="GER", mut_rate=0.28):
    prof = COUNTRY_PROFILES.get(tag, DEFAULT_PROFILE)
    child = {}
    for k in s1:
        if k == "production_weights":
            pw = {}
            for ek in EQUIP_KEYS:
                v = s1[k].get(ek, 0.0) if rng.random() < 0.5 else s2[k].get(ek, 0.0)
                if rng.random() < mut_rate:
                    v = max(0.0, v * math.exp(rng.gauss(0.0, 0.45)) + (rng.uniform(0.0, 0.8) if v == 0.0 and rng.random() < 0.25 else 0.0))
                pw[ek] = round(v, 2)
            child[k] = pw
        elif k == "intel_priorities":
            continue
        else:
            child[k] = s1[k] if rng.random() < 0.5 else s2[k]
    if rng.random() < mut_rate:
        child["civ_until"] = rng.choice(CIV_SWITCH_DATES)
    if rng.random() < mut_rate:
        child["refineries"] = rng.choice((0, 0, 4, 8, 12, 16))
    if rng.random() < mut_rate:
        child["dockyards_build"] = rng.choice((0, 6, 12, 18, 24))
    if rng.random() < mut_rate:
        child["attack_exchange_ratio"] = round(max(1.0, min(3.2, float(child.get("attack_exchange_ratio") or 1.6) + rng.gauss(0.0, 0.45))), 2)
    if rng.random() < mut_rate:
        child["armor_spearhead"] = not bool(child.get("armor_spearhead"))
    if rng.random() < mut_rate:
        child["min_attack_ready"] = round(max(0.50, min(0.85, float(child.get("min_attack_ready") or 0.65) + rng.gauss(0.0, 0.10))), 2)
    if rng.random() < mut_rate:
        child["upgrade_mot_to_mech"] = not bool(child.get("upgrade_mot_to_mech"))
    if rng.random() < mut_rate:
        child["occupation_law"] = rng.choice(OCC_LAWS)
    if rng.random() < mut_rate:
        child["trade_law_peace"] = rng.choice(TRADE_PEACE_CHOICES)
    if rng.random() < mut_rate:
        child["trade_law_war"] = rng.choice(TRADE_WAR_CHOICES)
    if rng.random() < mut_rate:
        child["trade_import_civ_ratio"] = rng.choice((None, 0.15, 0.25, 0.35, 0.50))
    if rng.random() < mut_rate:
        child["economy_law_target"] = rng.choice(ECO_LAW_CHOICES)
    if rng.random() < mut_rate:
        child["tot_mob_min_manpower_k"] = rng.choice((None, 300.0, 600.0, 1000.0))
    if rng.random() < mut_rate:
        child["conscription_law_cap"] = rng.choice(CONSCRIPTION_CAP_CHOICES)
    if rng.random() < mut_rate:
        child["conscription_trigger_k"] = rng.choice((None, 200.0, 400.0, 700.0, 1000.0))
    if rng.random() < mut_rate:
        child["advisor_focus"] = rng.choice(ADVISOR_FOCUS_CHOICES)
    if rng.random() < mut_rate:
        child["land_doctrine"] = rng.choice(LAND_DOCTRINE_CHOICES)
    if rng.random() < mut_rate:
        child["air_doctrine"] = rng.choice(AIR_DOCTRINE_CHOICES)
    if rng.random() < mut_rate:
        child["naval_doctrine"] = rng.choice(NAVAL_DOCTRINE_CHOICES)
    if rng.random() < mut_rate:
        child["naval_mix"] = rng.choice(NAVAL_MIX_CHOICES)
    if rng.random() < mut_rate:
        child["tactical_doctrine"] = rng.choice(TACTICAL_DOCTRINE_CHOICES)
    if rng.random() < mut_rate:
        child["adaptive_production_gain"] = round(max(0.0, min(2.5, float(child.get("adaptive_production_gain") or 0.5) + rng.gauss(0.0, 0.4))), 2)
    if rng.random() < mut_rate:
        child["silos"] = rng.choice((None, 0, 2, 4, 8))
    if rng.random() < mut_rate:
        child["training_cap_factor"] = round(max(0.5, min(2.0, float(child.get("training_cap_factor") or 1.0) + rng.gauss(0.0, 0.25))), 2)
    if rng.random() < mut_rate:
        child["armor_training_weight"] = round(max(0.5, min(3.0, float(child.get("armor_training_weight") or 1.0) + rng.gauss(0.0, 0.4))), 2)
    if rng.random() < mut_rate:
        child["coastal_garrison_share"] = rng.choice((0.0, 0.08, 0.14, 0.20))
    if rng.random() < mut_rate:
        child["ussr_date"] = rng.choice(prof["ussr_dates"])
    child["intel_priorities"] = _intel_dict(bool(child.get("create_agency")), rng.random() < 0.5)
    return child


def build_map_elites_archive(episodes):
    """Build MAP-Elites archive indexed by horizon niches + diversity niches."""
    archive = {}
    def _put(niche, ep):
        if niche not in archive or ep["z"] > archive[niche]["z"]:
            archive[niche] = ep

    for ep in episodes:
        pm = ep.get("peace_month")
        if pm is not None:
            _put("peace_best", ep)
            if pm <= HORIZON_NICHES["short"]:
                _put("horizon_short", ep)
            elif pm <= HORIZON_NICHES["medium"]:
                _put("horizon_medium", ep)
            else:
                _put("horizon_long", ep)
        else:
            # Assign ongoing-war trajectories to horizon proxy by civ_until / tempo
            cu = (ep["strategy"].get("civ_until") or "1937-07-01")
            if cu <= "1936-06-01":
                _put("horizon_short", ep)
            elif cu <= "1938-01-01":
                _put("horizon_medium", ep)
            else:
                _put("horizon_long", ep)
        eco = ep["strategy"].get("economy", "ai")
        _put(f"eco_{eco}", ep)
        caps = ep.get("capitulations") or {}
        if "ENG" in caps:
            _put("eng_killer", ep)
        if "SOV" in caps:
            _put("sov_killer", ep)
        if "USA" in caps:
            _put("usa_killer", ep)
        if ep.get("survived") and ep["final_x"].get("casualties_k", 9999.0) < 900.0:
            _put("low_casualties", ep)
    return archive


def generate_surrogate_batch(episodes, surrogate, n_select=12, tag="GER", seed=42, beta=0.5, pool_size=3000):
    """Generate `pool_size` candidates via CEM + MAP-Elites crossover and pick top `n_select` by UCB."""
    rng = random.Random(seed)
    sorted_eps = sorted(episodes, key=lambda e: -e["z"])
    top_k = sorted_eps[:max(4, len(sorted_eps) // 5)]
    archive = build_map_elites_archive(episodes)
    elites = list({ep["name"]: ep for ep in (list(archive.values()) + top_k)}.values())

    candidates = []
    # 45% MAP-Elites crossover + mutation
    for _ in range(int(pool_size * 0.45)):
        p1, p2 = rng.choice(elites), rng.choice(elites)
        candidates.append(_crossover_and_mutate(p1["strategy"], p2["strategy"], rng, tag=tag, mut_rate=0.28))
    # 35% CEM resampling from top_k
    for _ in range(int(pool_size * 0.35)):
        p1, p2 = rng.choice(top_k), rng.choice(top_k)
        candidates.append(_crossover_and_mutate(p1["strategy"], p2["strategy"], rng, tag=tag, mut_rate=0.16))
    # 20% global exploration
    n_glob = pool_size - len(candidates)
    for _, s in sample_lhd_strategies(n=n_glob, tag=tag, seed=seed + 777):
        candidates.append(s)

    mean_j, std_j, pred_date = surrogate.predict(candidates)
    ucb = mean_j + beta * std_j
    order = np.argsort(-ucb)

    # Greedy diversity selection in strategy-vector space
    chosen = []
    chosen_vecs = []
    for idx in order:
        s = candidates[int(idx)]
        v = strategy_to_vector(s)
        if chosen_vecs and min(float(np.linalg.norm(v - cv)) for cv in chosen_vecs) < 0.18:
            continue
        chosen.append((s, float(mean_j[idx]), float(std_j[idx]), float(pred_date[idx])))
        chosen_vecs.append(v)
        if len(chosen) >= n_select:
            break
    return chosen


def _months_since_1936(d):
    return (d.year - 1936) * 12.0 + (d.month - 1.0) + (d.day - 1.0) / 30.0


def _run_episode_v2(args):
    """Run (or resume from checkpoint) one episode up to `end_iso`, saving optional checkpoint."""
    psi = args[9] if len(args) > 9 else None
    name, tag, strat, seed, end_iso, historical, load_ckpt, save_ckpt, prev_meta = args[:9]
    t0 = time.perf_counter()
    end = dt.date.fromisoformat(end_iso)
    end_month = _months_since_1936(end)

    if load_ckpt and os.path.exists(load_ckpt):
        engine = load_checkpoint(load_ckpt, policies_override={tag: strat})
        states = list((prev_meta or {}).get("states", []))
        cap_dates = dict((prev_meta or {}).get("capitulations", {}))
        had_major_war = bool((prev_meta or {}).get("had_major_war", False))
        peace_month = (prev_meta or {}).get("peace_month", None)
        war_start_month = (prev_meta or {}).get("war_start_month", None)
    elif load_ckpt is None and save_ckpt and os.path.exists(save_ckpt):
        # Reuse already-completed Pass-1 checkpoint from disk (instant resume!)
        engine = load_checkpoint(save_ckpt)
        w = engine.w
        me = w.countries[tag]
        survived = not me.capitulated and bool(w.owned.get(tag))
        cap_dates = {
            loser: str(c_date)
            for c_date, loser, _ in getattr(engine, "capitulations", ())
            if loser in ("POL", "FRA", "ENG", "SOV", "USA") or w.is_major(loser)
        }
        final_x = extract_state_features(w, engine.theatre, tag)
        z = victorious_peace_outcome(final_x, survived=survived, peace_month=None, end_month=end_month, states=None, tag=tag)
        return {
            "name": name, "tag": tag, "strategy": strat, "seed": seed, "historical": historical,
            "end": str(end), "end_month": round(end_month, 1), "final_date": str(w.date),
            "elapsed_s": round(time.perf_counter() - t0, 1), "survived": survived,
            "had_major_war": bool(w.enemies(tag) or cap_dates), "war_start_month": 44.0,
            "peace_month": None, "capitulations": cap_dates, "z": round(z, 5),
            "final_x": final_x, "states": [(str(w.date), final_x)], "ckpt_path": save_ckpt,
        }
    else:
        from .ai import AI
        from .engine import Engine
        from .player import Player
        from .setup import new_world
        from .world import Settings

        w = new_world(Settings(seed=seed, historical=historical, player=tag), journal=False)
        ai = AI(w)
        engine = Engine(w, ai, {tag: Player(ai, strat, tag)})
        engine.start()
        states = []
        cap_dates = {}
        had_major_war = False
        peace_month = None
        war_start_month = None

    w = engine.w
    if psi is not None:
        calibration.apply(w, psi)
    me = w.countries[tag]
    survived = not me.capitulated and bool(w.owned.get(tag))

    while w.date < end:
        before = len(engine.capitulations)
        engine.day()
        for c_date, loser, victor in engine.capitulations[before:]:
            if loser == tag:
                survived = False
            if (loser in ("POL", "FRA", "ENG", "SOV", "USA") or w.is_major(loser)) and loser not in cap_dates:
                cap_dates[loser] = str(c_date)
        if me.capitulated or not w.owned.get(tag):
            survived = False
            break

        enemies = w.enemies(tag)
        if enemies:
            if war_start_month is None:
                war_start_month = _months_since_1936(w.date)
            if any(w.is_major(e) for e in enemies):
                had_major_war = True

        if w.date.day == 1:
            x_now = extract_state_features(w, engine.theatre, tag)
            states.append((str(w.date), x_now))

        # Detect TRUE victorious complete peace:
        # For GER: POL, FRA, ENG, AND SOV must all be defeated/annexed AND 0 active enemies (incl. USA if engaged).
        # For other tags: at least 2 major enemy faction leaders defeated AND 0 active enemies.
        if survived and had_major_war and not enemies and peace_month is None:
            if tag == "GER":
                req = ("POL", "FRA", "ENG", "SOV")
                all_req_down = all(
                    (t in cap_dates) or (not w.exists(t)) or w.countries[t].capitulated
                    for t in req
                )
            else:
                all_req_down = sum(1 for t in cap_dates if w.is_major(t)) >= 2
            if all_req_down:
                peace_month = _months_since_1936(w.date)
                break

    final_x = extract_state_features(w, engine.theatre, tag)
    if not states or states[-1][0] != str(w.date):
        states.append((str(w.date), final_x))

    if save_ckpt and survived and peace_month is None:
        save_checkpoint(engine, save_ckpt)

    z = victorious_peace_outcome(
        final_x,
        survived=survived,
        peace_month=peace_month,
        end_month=end_month,
        states=states,
        target_month=None,
        war_start_month=war_start_month if war_start_month is not None else 44.0,
        lam=0.30,
        tag=tag,
    )
    return {
        "name": name,
        "tag": tag,
        "strategy": strat,
        "seed": seed,
        "historical": historical,
        "end": str(end),
        "end_month": round(end_month, 1),
        "final_date": str(w.date),
        "elapsed_s": round(time.perf_counter() - t0, 1),
        "survived": survived,
        "had_major_war": had_major_war,
        "war_start_month": war_start_month,
        "peace_month": round(peace_month, 1) if peace_month is not None else None,
        "capitulations": cap_dates,
        "z": round(z, 5),
        "final_x": final_x,
        "states": states,
        "ckpt_path": save_ckpt if (save_ckpt and survived and peace_month is None) else None,
    }


def _strip_states(ep):
    return {k: v for k, v in ep.items() if k != "states"}


def _save_progress(path, stage, payload, t0):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    snap = dict(stage=stage, elapsed_s=round(time.perf_counter() - t0, 1), **payload)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(snap, f, ensure_ascii=False, indent=2)


def run_funnel_v2(
    tag="GER",
    workers=6,
    n_pass1=120,
    n_keep2=24,
    n_gen2=12,
    n_keep3=10,
    n_gen3=6,
    n_val_portfolio=5,
    pass1_end="1941-01-01",
    pass2_end="1943-06-01",
    pass3_end="1947-01-01",
    historical=True,
    seed=104729,
    search_seed=202612,
    val_seeds=DEFAULT_VAL_SEEDS,
    clean_cache=True,
    psi_path=None,
    domain_randomize=False,
):
    """Run the complete 4-pass multi-fidelity V2 optimization funnel for country `tag`."""
    t0 = time.perf_counter()
    psi_hat, sigma_hat = calibration.load_calibrated(psi_path) if psi_path else (None, None)
    os.makedirs(OUTPUT, exist_ok=True)
    tag_cache = os.path.join(CACHE_DIR, f"{tag.lower()}_s{seed}")
    tree = CheckpointTree(tag_cache)
    progress_path = os.path.join(OUTPUT, f"athena_v2_{tag.lower()}_progress.json")
    results_path = os.path.join(OUTPUT, f"athena_v2_{tag.lower()}_results.json")

    # ---- PASS 1: 24 archetypes + LHD space-filling -> pass1_end ----
    archs = build_archetypes(tag=tag)
    if n_pass1 <= len(archs):
        p1_strats = archs[:n_pass1]
    else:
        p1_strats = archs + sample_lhd_strategies(n=n_pass1 - len(archs), tag=tag, seed=search_seed)

    p1_jobs = [
        (name, tag, strat, seed, pass1_end, historical, None, tree.path_for(name, pass1_end), None, psi_hat)
        for name, strat in p1_strats
    ]
    print(f"[Pass 1 · {tag}] Screening {len(p1_jobs)} strategies (1936-01 -> {pass1_end}) on {workers} workers...", flush=True)
    with multiprocessing.Pool(processes=min(workers, len(p1_jobs))) as pool:
        p1_eps = pool.map(_run_episode_v2, p1_jobs)

    p1_eps.sort(key=lambda e: -e["z"])
    n_surv1 = sum(1 for e in p1_eps if e["survived"])
    print(f"  Pass 1 done in {time.perf_counter()-t0:.0f}s: {n_surv1}/{len(p1_eps)} survived, top Z={p1_eps[0]['z']:.3f} ({p1_eps[0]['name']})", flush=True)

    # Fit initial HybridSurrogate on Pass 1
    surrogate = HybridSurrogate(n_boot=6, seed=search_seed).fit(p1_eps)
    _save_progress(progress_path, "pass1_done", {"pass1": [_strip_states(e) for e in p1_eps]}, t0)

    # ---- PASS 2: Top n_keep2 (resumed from pass1_end ckpt) + n_gen2 surrogate/MAP-Elites -> pass2_end ----
    archive1 = build_map_elites_archive(p1_eps)
    keep2_map = {}
    for ep in archive1.values():
        if ep["survived"]:
            keep2_map[ep["name"]] = ep
    for ep in p1_eps:
        if len(keep2_map) >= n_keep2:
            break
        if ep["survived"]:
            keep2_map[ep["name"]] = ep
    keep2_eps = list(keep2_map.values())[:n_keep2]

    gen2_batch = generate_surrogate_batch(p1_eps, surrogate, n_select=n_gen2, tag=tag, seed=search_seed + 2)
    p2_jobs = [
        (ep["name"], tag, ep["strategy"], seed, pass2_end, historical, ep["ckpt_path"], tree.path_for(ep["name"], pass2_end), ep, psi_hat)
        for ep in keep2_eps
    ] + [
        (f"gen2_{i+1:02d}", tag, s, seed, pass2_end, historical, None, tree.path_for(f"gen2_{i+1:02d}", pass2_end), None, psi_hat)
        for i, (s, _, _, _) in enumerate(gen2_batch)
    ]
    print(f"[Pass 2 · {tag}] Extending {len(keep2_eps)} survivors + {len(gen2_batch)} MLP+GBDT/MAP-Elites -> {pass2_end}...", flush=True)
    with multiprocessing.Pool(processes=min(workers, len(p2_jobs))) as pool:
        p2_eps = pool.map(_run_episode_v2, p2_jobs)

    p2_eps.sort(key=lambda e: -e["z"])
    for e in p2_eps[:8]:
        print(f"  P2 {e['name']:28s} Z={e['z']:.3f} peace={e['peace_month']} mp={e['final_x']['casualties_k']:.0f}k caps={e['capitulations']}", flush=True)

    surrogate = HybridSurrogate(n_boot=6, seed=search_seed + 20).fit(p2_eps)
    _save_progress(progress_path, "pass2_done", {"pass1_n": len(p1_eps), "pass2": [_strip_states(e) for e in p2_eps]}, t0)

    # ---- PASS 3: Top n_keep3 (resumed from pass2_end ckpt) + n_gen3 surrogate/MAP-Elites -> pass3_end ----
    archive2 = build_map_elites_archive(p2_eps)
    keep3_map = {}
    for ep in archive2.values():
        if ep["survived"]:
            keep3_map[ep["name"]] = ep
    for ep in p2_eps:
        if len(keep3_map) >= n_keep3:
            break
        if ep["survived"]:
            keep3_map[ep["name"]] = ep
    keep3_eps = list(keep3_map.values())[:n_keep3]

    gen3_batch = generate_surrogate_batch(p2_eps, surrogate, n_select=n_gen3, tag=tag, seed=search_seed + 3)
    p3_jobs = []
    already_peace = []
    for ep in keep3_eps:
        if ep.get("peace_month") is not None:
            already_peace.append(ep)
        else:
            p3_jobs.append((ep["name"], tag, ep["strategy"], seed, pass3_end, historical, ep["ckpt_path"], None, ep, psi_hat))
    for i, (s, _, _, _) in enumerate(gen3_batch):
        p3_jobs.append((f"gen3_{i+1:02d}", tag, s, seed, pass3_end, historical, None, None, None, psi_hat))

    print(f"[Pass 3 · {tag}] Long-horizon {len(p3_jobs)} runs -> {pass3_end} (+{len(already_peace)} already at peace)...", flush=True)
    if p3_jobs:
        with multiprocessing.Pool(processes=min(workers, len(p3_jobs))) as pool:
            p3_run = pool.map(_run_episode_v2, p3_jobs)
    else:
        p3_run = []
    p3_eps = sorted(already_peace + p3_run, key=lambda e: -e["z"])
    for e in p3_eps[:8]:
        print(f"  P3 {e['name']:28s} Z={e['z']:.3f} peace={e['peace_month']} dead={e['final_x']['casualties_k']:.0f}k fac={e['final_x']['total_factories']:.0f} caps={e['capitulations']}", flush=True)

    # Fit final ValueModel + HybridSurrogate (including date predictor) on all Pass 2+3 trajectories
    all_deep = {e["name"]: e for e in p2_eps}
    for e in p3_eps:
        all_deep[e["name"]] = e
    deep_list = sorted(all_deep.values(), key=lambda e: -e["z"])
    vm = ValueModel(n_boot=12, seed=42).fit(deep_list)
    surrogate = HybridSurrogate(n_boot=8, seed=search_seed + 30).fit(deep_list)
    archive3 = build_map_elites_archive(p3_eps)
    _save_progress(progress_path, "pass3_done", {"pass3": [_strip_states(e) for e in p3_eps]}, t0)

    # ---- PASS 4: Multi-seed CVaR & Date-Prediction Calibration on Portfolio Top n_val_portfolio + Baseline AI ----
    portfolio_map = {}
    for niche in ("peace_best", "horizon_short", "horizon_medium", "horizon_long", "low_casualties", "eco_growth", "eco_ai"):
        ep = archive3.get(niche)
        if ep and ep["name"] not in portfolio_map and len(portfolio_map) < n_val_portfolio:
            portfolio_map[ep["name"]] = (niche, ep)
    for ep in p3_eps:
        if len(portfolio_map) >= n_val_portfolio:
            break
        if ep["name"] not in portfolio_map:
            portfolio_map[ep["name"]] = ("top_overall", ep)

    cvar_portfolio = []
    baseline_cvar = None
    date_errors = []
    if val_seeds:
        baseline_strat = dict(economy="ai", civ_until="1937-07-01")
        val_jobs = []
        for pname, (_, ep) in portfolio_map.items():
            for vs in val_seeds:
                psi_vs = calibration.sample_psi(psi_hat, sigma_hat, seed=int(vs)) if (domain_randomize and psi_hat) else psi_hat
                val_jobs.append((f"{pname}__s{vs}", tag, ep["strategy"], int(vs), pass3_end, historical, None, None, None, psi_vs))
        for vs in val_seeds:
            psi_vs = calibration.sample_psi(psi_hat, sigma_hat, seed=int(vs)) if (domain_randomize and psi_hat) else psi_hat
            val_jobs.append((f"01_baseline_ai__s{vs}", tag, baseline_strat, int(vs), pass3_end, historical, None, None, None, psi_vs))

        print(f"[Pass 4 · {tag}] Multi-seed CVaR + Calibration ({len(portfolio_map)} portfolio + baseline x {len(val_seeds)} seeds = {len(val_jobs)} runs)...", flush=True)
        with multiprocessing.Pool(processes=min(workers, len(val_jobs))) as pool:
            val_res = pool.map(_run_episode_v2, val_jobs)

        grouped = {}
        for r in val_res:
            base = r["name"].rsplit("__s", 1)[0]
            grouped.setdefault(base, []).append(r)

        def _summarize(name, niche, strat, runs):
            zs = [r["z"] for r in runs]
            pms = [r["peace_month"] for r in runs if r["peace_month"] is not None]
            deads = [r["final_x"]["casualties_k"] for r in runs]
            facs = [r["final_x"]["total_factories"] for r in runs]
            pred_j, pred_s, pred_m = surrogate.predict([strat])
            pred_month = float(pred_m[0])
            real_months = [r["peace_month"] if r["peace_month"] is not None else r["end_month"] + 12.0 for r in runs]
            mae_m = float(np.mean([abs(pred_month - rm) for rm in real_months]))
            return {
                "name": name,
                "niche": niche,
                "seeds": list(val_seeds),
                "z_values": [round(v, 4) for v in zs],
                "mean_z": round(float(np.mean(zs)), 4),
                "cvar_objective": round(cvar_score(zs, alpha=0.25, eta=0.30), 4),
                "peace_rate": round(len(pms) / max(1, len(runs)), 2),
                "mean_peace_month": round(float(np.mean(pms)), 1) if pms else None,
                "predicted_peace_month": round(pred_month, 1),
                "date_mae_months": round(mae_m, 1),
                "mean_casualties_k": round(float(np.mean(deads)), 1),
                "mean_factories": round(float(np.mean(facs)), 1),
                "capitulations": [r["capitulations"] for r in runs],
                "strategy": strat,
            }

        if "01_baseline_ai" in grouped:
            baseline_cvar = _summarize("01_baseline_ai", "baseline", baseline_strat, grouped["01_baseline_ai"])
            print(f"  CVaR {'01_baseline_ai':26s} mean={baseline_cvar['mean_z']:.3f} CVaR={baseline_cvar['cvar_objective']:.3f} peace={baseline_cvar['peace_rate']:.0%} dead={baseline_cvar['mean_casualties_k']:.0f}k", flush=True)

        for pname, (niche, ep) in portfolio_map.items():
            row = _summarize(pname, niche, ep["strategy"], grouped[pname])
            cvar_portfolio.append(row)
            date_errors.append(row["date_mae_months"])
            print(f"  CVaR {pname:26s} [{niche:14s}] mean={row['mean_z']:.3f} CVaR={row['cvar_objective']:.3f} peace={row['peace_rate']:.0%} pred_m={row['predicted_peace_month']} MAE={row['date_mae_months']}m dead={row['mean_casualties_k']:.0f}k", flush=True)

        cvar_portfolio.sort(key=lambda r: -r["cvar_objective"])

    if clean_cache and os.path.exists(tag_cache):
        shutil.rmtree(tag_cache, ignore_errors=True)

    best = cvar_portfolio[0] if cvar_portfolio else p3_eps[0]
    p_front = pareto_front(p3_eps, tag=tag)
    artifact = {
        "version": "v2b",
        "tag": tag,
        "mode": "historical" if historical else "non_historical",
        "horizons": {"pass1": pass1_end, "pass2": pass2_end, "pass3": pass3_end},
        "seed": seed,
        "val_seeds": list(val_seeds) if val_seeds else [],
        "counts": {"pass1": len(p1_eps), "pass2": len(p2_eps), "pass3": len(p3_eps), "val_portfolio": len(cvar_portfolio)},
        "total_elapsed_s": round(time.perf_counter() - t0, 1),
        "cv_metrics": vm.cv_metrics,
        "top_features": vm.importances[:15],
        "portfolio_date_mae_months": round(float(np.mean(date_errors)), 2) if date_errors else None,
        "pareto_front": [{"name": ep["name"], "z": ep["z"], "pillars": list(vec)} for ep, vec in p_front],
        "baseline_cvar": baseline_cvar,
        "cvar_portfolio": cvar_portfolio,
        "pass1_summary": [_strip_states(e) for e in p1_eps],
        "pass2_summary": [_strip_states(e) for e in p2_eps],
        "pass3_summary": [_strip_states(e) for e in p3_eps],
        "best_name": best["name"],
        "best_z": best.get("cvar_objective", best.get("z")),
        "best_strategy": best["strategy"],
    }
    with open(results_path, "w", encoding="utf-8") as f:
        json.dump(artifact, f, ensure_ascii=False, indent=2)
    print(f"[Athena V2 · {tag}] Saved {results_path} in {artifact['total_elapsed_s']}s. Winner: {best['name']} (CVaR={artifact['best_z']:.3f})", flush=True)
    return artifact


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", default="GER")
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--n-pass1", type=int, default=120)
    ap.add_argument("--n-keep2", type=int, default=24)
    ap.add_argument("--n-gen2", type=int, default=12)
    ap.add_argument("--n-keep3", type=int, default=10)
    ap.add_argument("--n-gen3", type=int, default=6)
    ap.add_argument("--n-val", type=int, default=5)
    ap.add_argument("--pass1-end", default="1941-01-01")
    ap.add_argument("--pass2-end", default="1943-06-01")
    ap.add_argument("--pass3-end", default="1947-01-01")
    ap.add_argument("--seed", type=int, default=104729)
    ap.add_argument("--search-seed", type=int, default=202612)
    ns = ap.parse_args()
    run_funnel_v2(
        tag=ns.tag,
        workers=ns.workers,
        n_pass1=ns.n_pass1,
        n_keep2=ns.n_keep2,
        n_gen2=ns.n_gen2,
        n_keep3=ns.n_keep3,
        n_gen3=ns.n_gen3,
        n_val_portfolio=ns.n_val,
        pass1_end=ns.pass1_end,
        pass2_end=ns.pass2_end,
        pass3_end=ns.pass3_end,
        seed=ns.seed,
        search_seed=ns.search_seed,
    )
