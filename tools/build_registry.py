"""Lot B1 (PLAN_V8) : registre ψ des constantes calibrables du moteur Athena. Aucune partie, aucun lancement du jeu.

Sortie : output/registry.json. Le papier (section « Parameters of the engine ») définit ψ_j = v_j / v_j⁰ (ψ_j = 1 : valeur
d'origine) pour chaque entrée j du registre R ; un sous-ensemble J ⊂ R est « actif » (calibré), les autres sont des candidats que
la procédure d'expansion peut ajouter quand la calibration stagne.

Règle de non-invention : chaque entrée doit avoir une valeur nominale **retrouvée** à sa source :
  - kind « define »  : une constante de common/defines/00_defines.lua (valeur lue dans le fichier du jeu) ;
  - kind « constant » : une constante nommée d'un module d'Athena (marquée ASSUMED dans son commentaire) ;
  - kind « literal »  : un nombre écrit en dur à une ligne précise d'un module d'Athena (ASSUMED) ; le lot B2 le remplace par une
                        constante nommée avant de brancher ψ ;
  - kind « legacy »   : un des quatre multiplicateurs encore branchés (hoi/calibration.py), valeur nominale 1.
Une entrée dont la source ne se retrouve pas fait échouer la construction.

Liste initiale (décision utilisateur du 2026-12-08 : « on commence petit et on étend ») : actifs = les 6 multiplicateurs existants ;
candidats = quelques constantes du combat, du ravitaillement et de l'industrie.

Commande : python tools/build_registry.py
"""
from __future__ import annotations

import importlib
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

# (id, module, kind, source, description, facteur min, facteur max, écart-type relatif de l'a priori)
LEGACY = [
    ("legacy.land_casualty_scale", "combat", "pertes terrestres"),
    ("legacy.pocket_loss_scale", "war", "pertes des poches"),
    ("legacy.air_loss_scale", "air", "pertes aériennes"),
    ("legacy.sub_raid_scale", "navy", "raids de sous-marins"),
]

# Ensemble actif J_0 : six constantes (pertes terrestres, poches, pertes aériennes, raids, attrition, vitesse de construction).
# Les deux dernières étaient des multiplicateurs « legacy » jamais lus par le moteur (trouvé par H4, 12/12/2026) ; elles sont
# remplacées par les constantes du jeu qui portent le même mécanisme et que le moteur lit déjà.
ACTIVE_DEFINES = {"supply.out_of_supply_attrition", "industry.speed_civ"}

CANDIDATES = [
    # combat (NMilitary) : lues par combat.constants(w)
    ("combat.org_damage", "combat", "define", "NMilitary.LAND_COMBAT_ORG_DAMAGE_MODIFIER", "dégâts d'organisation par touche", 0.5, 2.0, 0.20),
    ("combat.str_damage", "combat", "define", "NMilitary.LAND_COMBAT_STR_DAMAGE_MODIFIER", "dégâts de force par touche", 0.5, 2.0, 0.20),
    ("combat.reinforce_chance", "combat", "define", "NMilitary.REINFORCE_CHANCE", "chance horaire d'entrée des réserves", 0.5, 3.0, 0.30),
    ("combat.retreat_org", "combat", "constant", "hoi.combat:RETREAT_ORG", "seuil d'organisation de retrait (ASSUMED)", 0.5, 2.0, 0.25),
    # ravitaillement (NSupply) : lues par supply.py
    ("supply.base_mult", "supply", "define", "NSupply.SUPPLY_BASE_MULT", "ravitaillement local de base", 0.5, 2.0, 0.20),
    ("supply.infra_to_supply", "supply", "define", "NSupply.INFRA_TO_SUPPLY", "ravitaillement par niveau d'infrastructure", 0.5, 2.0, 0.20),
    ("supply.rail_flow_per_level", "supply", "define", "NSupply.RAILWAY_FLOW_PER_LEVEL", "flux par niveau de rail", 0.5, 2.0, 0.20),
    ("supply.rail_base_flow", "supply", "define", "NSupply.RAILWAY_BASE_FLOW", "flux de base des rails", 0.5, 2.0, 0.20),
    ("supply.river_penalty", "supply", "define", "NSupply.SUPPLY_FLOW_PENALTY_CROSSING_RIVERS", "pénalité de flux aux rivières", 0.5, 2.0, 0.25),
    ("supply.out_of_supply_attrition", "supply", "define", "NMilitary.OUT_OF_SUPPLY_ATTRITION", "attrition quotidienne hors ravitaillement", 0.5, 2.0, 0.12),
    # industrie (NProduction) et deux nombres écrits en dur dans industry.py
    ("industry.speed_civ", "industry", "define", "NProduction.BASE_FACTORY_SPEED", "vitesse de construction d'une usine civile", 0.7, 1.4, 0.10),
    ("industry.speed_mil", "industry", "define", "NProduction.BASE_FACTORY_SPEED_MIL", "vitesse de production d'une usine militaire", 0.7, 1.4, 0.10),
    ("industry.resource_lack_penalty", "industry", "define", "NProduction.PRODUCTION_RESOURCE_LACK_PENALTY", "pénalité par unité de ressource manquante", 0.5, 2.0, 0.25),
    ("industry.efficiency_gain", "industry", "literal", "hoi/industry.py:industry.efficiency_gain:0.001", "gain quotidien d'efficacité de ligne (ASSUMED)", 0.5, 2.0, 0.25),
    ("industry.model_change_keep", "industry", "literal", "hoi/industry.py:industry.model_change_keep:0.7", "part d'efficacité gardée en changeant de modèle (ASSUMED)", 0.5, 1.3, 0.15),
    # mécaniques ajoutées le 16/12/2026 : la règle du jeu n'est pas écrite dans les fichiers, le nombre est donc un paramètre
    ("land.experience_factor", "land", "define", "NMilitary.EXPERIENCE_COMBAT_FACTOR", "effet de l'expérience d'une division au combat", 0.5, 2.0, 0.20),
    ("land.first_target", "land", "define", "NMilitary.DAMAGE_SPLIT_ON_FIRST_TARGET", "part des tirs sur la première cible", 0.5, 2.0, 0.20),
    ("land.national_bonus", "land", "literal", "hoi/national.py:land.national_bonus:1.0", "effet des bonus nationaux et de doctrine au combat", 0.5, 1.5, 0.15),
    ("land.training_share", "land", "literal", "hoi/war.py:land.training_share:0.5", "part des recrues formées qui gardent l'expérience (ASSUMED)", 0.5, 2.0, 0.25),
    ("land.initiative_skill", "land", "literal", "hoi/war.py:land.initiative_skill:1.0", "effet de l'initiative sur le choix des tactiques (ASSUMED)", 0.5, 2.0, 0.25),
    ("land.attrition_scale", "land", "literal", "hoi/war.py:land.attrition_scale:1.0", "usure du matériel (ASSUMED)", 0.5, 2.0, 0.25),
    ("occupation.men_per_suppression", "occupation", "literal", "hoi/occupation.py:occupation.men_per_suppression:500.0", "hommes de garnison par point de répression (ASSUMED)", 0.5, 2.0, 0.25),
    ("occupation.sabotage", "occupation", "literal", "hoi/occupation.py:occupation.sabotage:0.5", "production arrêtée à résistance pleine (ASSUMED)", 0.5, 2.0, 0.25),
    ("ai.mil_per_civ", "ai", "literal", "hoi/ai.py:ai.mil_per_civ:0.35", "usines militaires voulues par usine civile (IA, en paix)", 0.2, 1.0, 0.05),
    ("ai.dock_per_mil", "ai", "literal", "hoi/ai.py:ai.dock_per_mil:0.5", "chantiers navals voulus par usine militaire (IA des marines)", 0.1, 1.0, 0.1),
    ("ai.field_strength", "ai", "literal", "hoi/forces.py:ai.field_strength:0.7", "équipement de l'armée en campagne sous lequel l'IA n'entraîne plus", 0.3, 1.0, 0.1),
    ("ai.law_manpower", "ai", "literal", "hoi/engine.py:ai.law_manpower:0.55", "réserve d'hommes (part de l'armée) sous laquelle l'IA monte la conscription", 0.5, 2.0, 0.1),
    ("ai.exchange", "ai", "literal", "hoi/war.py:ai.exchange:1.0", "échelle du rapport de pertes d'organisation qui décide une attaque", 0.4, 2.0, 0.2),
    ("ai.wanted_units", "ai", "literal", "hoi/ai.py:ai.wanted_units:1.0", "échelle du nombre de divisions voulu par l'IA", 0.5, 2.0, 0.1),
    ("supply.hub_call", "supply", "literal", "hoi/logistics.py:supply.hub_call:2.0", "manque de ravitaillement (divisions) qui déclenche un chantier de dépôt (IA)", 0.5, 2.5, 0.25),
    ("supply.population", "supply", "literal", "hoi/war.py:supply.population:1.0", "ravitaillement tiré de la population d'un état (unité ASSUMED)", 0.5, 2.0, 0.25),
    ("navy.national_bonus", "navy", "literal", "hoi/navy.py:navy.national_bonus:1.0", "effet des bonus navals nationaux sur la force d'une flotte (poids ASSUMED)", 0.5, 2.0, 0.25),
    ("politics.casualties_morale", "politics", "literal", "hoi/morale.py:politics.casualties_morale:1.0", "soutien à la guerre perdu par les pertes (ASSUMED)", 0.5, 2.0, 0.25),
    ("politics.mobilization_speed", "politics", "literal", "hoi/forces.py:politics.mobilization_speed:0.01", "part de la population appelée par jour, en %", 0.5, 2.0, 0.25),
]


def defines() -> dict:
    from hoi.content import Content
    return Content._defines(None)           # lit seulement 00_defines.lua ; n'a pas besoin de l'objet Content complet


def _nominal(kind: str, source: str, dfn: dict) -> float:
    """Valeur d'origine retrouvée à la source ; ValueError si elle n'existe pas."""
    if kind == "define":
        block, name = source.split(".", 1)
        try:
            return float(dfn[block][name])
        except KeyError as e:
            raise ValueError(f"constante absente de 00_defines.lua : {source}") from e
    if kind == "constant":
        mod, attr = source.split(":")
        try:
            return float(getattr(importlib.import_module(mod), attr))
        except AttributeError as e:
            raise ValueError(f"constante absente du module : {source}") from e
    if kind == "literal":
        path, line, number = source.split(":")
        lines = open(os.path.join(ROOT, path), encoding="utf-8").read().split("\n")
        if not line.isdigit():                           # lot B2 : le nombre est lu par psi.literal(w, "<clé>", nombre) ; on cherche la ligne par la clé
            hits = [i for i, t in enumerate(lines) if f'"{line}"' in t]
            if len(hits) != 1:
                raise ValueError(f"clé {line} introuvable (ou en double) dans {path}")
            line = str(hits[0] + 1)
        text = lines[int(line) - 1]
        if not re.search(r"(?<![\d.])" + re.escape(number) + r"(?![\d])", text):
            raise ValueError(f"le nombre {number} n'est pas à {path}:{line} : {text.strip()[:80]}")
        return float(number)
    if kind == "legacy":
        return 1.0
    raise ValueError(f"nature inconnue : {kind}")


def build(candidates=CANDIDATES, legacy=LEGACY, dfn: dict | None = None) -> dict:
    dfn = dfn if dfn is not None else defines()
    from hoi import calibration as cal
    entries, seen = [], set()

    def add(e):
        if e["id"] in seen:
            raise ValueError(f"id en double : {e['id']}")
        seen.add(e["id"])
        entries.append(e)

    for eid, module, what in legacy:
        key = eid.split(".", 1)[1]
        lo, hi = cal.PSI_BOUNDS[key]
        add(dict(id=eid, module=module, kind="legacy", source=f"hoi.calibration:{key}", description=what, nominal=1.0,
                 factor_bounds=[lo, hi], prior_sigma=cal.DEFAULT_SIGMA[key], active=True))
    for eid, module, kind, source, what, lo, hi, sig in candidates:
        v0 = _nominal(kind, source, dfn)
        if v0 == 0.0:
            raise ValueError(f"valeur nominale nulle (ψ = v/v⁰ indéfini) : {eid}")
        add(dict(id=eid, module=module, kind=kind, source=source, description=what, nominal=v0,
                 factor_bounds=[lo, hi], prior_sigma=sig, active=eid in ACTIVE_DEFINES))
    return dict(version=1, entries=entries, active=[e["id"] for e in entries if e["active"]],
                note="ψ_j = valeur / nominal ; ψ = 1 : moteur d'origine ; actifs = J_0, candidats = R \\ J_0")


def main():
    reg = build()
    out = os.path.join(ROOT, "output", "registry.json")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    json.dump(reg, open(out, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    print(f"{len(reg['entries'])} entrées ({len(reg['active'])} actives) -> {out}")
    for e in reg["entries"]:
        print(f"  {e['id']:34s} {e['kind']:8s} nominal {e['nominal']:<10g} bornes x[{e['factor_bounds'][0]}, {e['factor_bounds'][1]}]  {'ACTIF' if e['active'] else ''}")


if __name__ == "__main__":
    main()
