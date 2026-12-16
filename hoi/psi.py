"""Branchement du registre ψ dans le moteur (lot B2 de PLAN_V8).

ψ_j = v_j / v_j⁰ : facteur multiplicatif de la constante j (1 = valeur d'origine). `apply(engine, factors)` attache les facteurs au
monde ; chaque lecture de constante passe par `defines(w, bloc)`, `literal(w, id, nominal)` ou `calibration.get` (les quatre
multiplicateurs historiques encore lus). Sans facteur, `defines` renvoie l'objet d'origine : comportement strictement inchangé (porte GB :
ψ = 1 donne la même empreinte).

Entrées branchées (voir tools/build_registry.py ; `tests/test_psi.py` vérifie la correspondance avec le registre) :
  define    : une constante de common/defines, lue dans un bloc (NMilitary, NSupply, NProduction) ;
  constant  : RETREAT_ORG (combat numba : transmise dans le tableau de constantes c[12]) ;
  literal   : deux nombres de industry.py, devenus des lectures nommées ;
  legacy    : les quatre multiplicateurs de hoi.calibration (les deux autres, jamais lus, sont devenus des defines le 12/12).
"""
from __future__ import annotations

from . import calibration

# id -> (bloc, nom(s) du define, nominal). Note (2026-12-09) : la vitesse d'usine est un mélange eco["powered"]·POWERED + (1−eco["powered"])·BASE
# (industry.speed) ; avec presque toutes les usines alimentées, scaler BASE seul n'a aucun effet (mesuré : sondage H2). Le facteur ψ porte donc
# sur les deux taux ; le nominal du registre reste celui de BASE.
DEFINES = {
    "combat.org_damage": ("NMilitary", "LAND_COMBAT_ORG_DAMAGE_MODIFIER", 0.053),
    "combat.str_damage": ("NMilitary", "LAND_COMBAT_STR_DAMAGE_MODIFIER", 0.06),
    "combat.reinforce_chance": ("NMilitary", "REINFORCE_CHANCE", 0.02),
    "supply.base_mult": ("NSupply", "SUPPLY_BASE_MULT", 0.2),
    "supply.infra_to_supply": ("NSupply", "INFRA_TO_SUPPLY", 0.3),
    "supply.rail_flow_per_level": ("NSupply", "RAILWAY_FLOW_PER_LEVEL", 5.0),
    "supply.rail_base_flow": ("NSupply", "RAILWAY_BASE_FLOW", 10.0),
    "supply.river_penalty": ("NSupply", "SUPPLY_FLOW_PENALTY_CROSSING_RIVERS", 0.2),
    "supply.out_of_supply_attrition": ("NMilitary", "OUT_OF_SUPPLY_ATTRITION", 0.2),   # perte quotidienne hors ravitaillement (war.py)
    "land.experience_factor": ("NMilitary", "EXPERIENCE_COMBAT_FACTOR", 0.25),
    "land.first_target": ("NMilitary", "DAMAGE_SPLIT_ON_FIRST_TARGET", 0.35),
    "industry.speed_civ": ("NProduction", ("BASE_FACTORY_SPEED", "POWERED_FACTORY_SPEED"), 4.0),   # le facteur porte sur les deux taux (voir note)
    "industry.speed_mil": ("NProduction", ("BASE_FACTORY_SPEED_MIL", "POWERED_FACTORY_SPEED_MIL"), 3.5),
    "industry.resource_lack_penalty": ("NProduction", "PRODUCTION_RESOURCE_LACK_PENALTY", -0.05),
}
CONSTANTS = {"combat.retreat_org": 0.05}
LITERALS = {"industry.efficiency_gain": 0.001, "industry.model_change_keep": 0.7,
            "land.national_bonus": 1.0, "land.training_share": 0.5, "land.initiative_skill": 1.0, "land.attrition_scale": 1.0,
            "occupation.men_per_suppression": 500.0, "occupation.sabotage": 0.5, "politics.casualties_morale": 1.0,
            "politics.mobilization_speed": 0.01, "navy.national_bonus": 1.0, "supply.population": 1.0, "supply.hub_call": 2.0,
            "ai.mil_per_civ": 0.35, "ai.dock_per_mil": 0.5, "ai.wanted_units": 1.0, "ai.field_strength": 0.7, "ai.exchange": 1.0, "ai.law_manpower": 0.55}
LEGACY = tuple("legacy." + k for k in calibration.DEFAULT_PSI)
WIRED = tuple(DEFINES) + tuple(CONSTANTS) + tuple(LITERALS) + LEGACY


def check_ids(factors: dict) -> None:
    unknown = set(factors) - set(WIRED)
    if unknown:
        raise KeyError(f"constantes inconnues du registre branché : {sorted(unknown)}")


def apply(engine, factors: dict | None) -> None:
    """Attache ψ (dictionnaire id -> facteur) au monde de `engine` et rafraîchit les lectures déjà faites par le théâtre."""
    w = engine.w
    factors = dict(factors or {})
    check_ids(factors)
    for k, v in factors.items():
        if not v > 0:
            raise ValueError(f"facteur ψ non positif : {k}={v}")
    w.psi = {k: float(v) for k, v in factors.items() if float(v) != 1.0} or None
    w.psi_defs = None
    if w.psi:
        over: dict[str, dict] = {}
        for k, f in w.psi.items():
            if k in DEFINES:
                block, names, nominal = DEFINES[k]
                src = w.c.defines.get(block, {})
                cur = over.setdefault(block, dict(src))
                for name in ((names,) if isinstance(names, str) else names):
                    cur[name] = cur.get(name, nominal) * f
        w.psi_defs = over or None
    legacy = {k[len("legacy."):]: v for k, v in factors.items() if k.startswith("legacy.")}
    calibration.apply(w, legacy or None)
    th = getattr(engine, "theatre", None)
    if th is not None:                           # le théâtre a mémorisé ses constantes à la création : on les relit
        th.d = defines(w, "NSupply")
        th.military = defines(w, "NMilitary")
        from . import combat
        th.constants = combat.constants(w)


def defines(w, block: str) -> dict:
    over = getattr(w, "psi_defs", None)
    if over and block in over:
        return over[block]
    return w.c.defines.get(block, {})


def factor(w, key: str) -> float:
    p = getattr(w, "psi", None)
    return p.get(key, 1.0) if p else 1.0


def literal(w, key: str, nominal: float) -> float:
    p = getattr(w, "psi", None)
    return nominal * p[key] if p and key in p else nominal
