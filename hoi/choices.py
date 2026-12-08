"""Registre des choix (PLAN_V3 §4.A, lot V3-2).

Chaque variable de décision du joueur est une fiche : groupe de mécanique (= interrupteur d'ablation), domaine,
valeur de référence (le comportement de base, donc le « no-op » à l'ajout), pays concernés, état dans le moteur.
Ajouter un choix = ajouter une fiche ; rien d'autre n'est codé « pour l'Allemagne » ici : `for_country` filtre.

Le registre est vérifié contre `player.DEFAULT` (tests) pour qu'aucune variable n'échappe à la liste, et les
profils de recherche reconstruisent exactement `compact_german_space` / `default_german_space` (tests d'équivalence).
"""
from __future__ import annotations

import datetime as dt
from dataclasses import dataclass, field
from typing import Any

from . import optimizer as opt
from .player import DEFAULT, REACTIVE_KEYS

ALL = "*"


@dataclass(frozen=True)
class Choice:
    key: str                    # clé de stratégie (Player.strategy)
    group: str                  # groupe de mécanique : unité d'interrupteur / d'ablation
    kind: str                   # enum | bool | int | float | date | map | list | any
    domain: tuple = ()          # enum : valeurs ; int/float : (bas, haut) ; date : (début, fin) ISO ; map/list : ()
    countries: tuple = ("GER",)
    engine: str = "modelled"    # modelled | pilot_only | unmodelled (effet absent du moteur)
    doc: str = ""
    nullable: bool = True       # None = « laisser faire l'IA / règle de base »

    @property
    def baseline(self):
        return DEFAULT[self.key]


def _c(key, group, kind, domain=(), countries=("GER",), engine="modelled", doc="", nullable=True):
    return Choice(key, group, kind, tuple(domain), tuple(countries), engine, doc, nullable)


G = ("GER",)
REGISTRY: dict[str, Choice] = {c.key: c for c in [
    # économie et construction
    _c("economy", "economie", "enum", ("ai", "growth"), G, nullable=False, doc="plan historique ou branche de croissance"),
    _c("growth_after", "economie", "any", (), G, doc="focus à terminer avant la branche de croissance"),
    _c("civ_until", "economie", "date", ("1936-01-01", "1939-09-01"), ALL, nullable=False, doc="usines civiles jusqu'à cette date"),
    _c("refineries", "economie", "int", (0, 40), ALL),
    _c("refineries_from", "economie", "date", ("1936-01-01", "1944-12-31"), ALL),
    _c("silos", "economie", "int", (0, 20), ALL),
    _c("dockyards_build", "economie", "int", (0, 20), ALL),
    # production
    _c("production", "production", "enum", ("ai", "retain"), ALL, nullable=False),
    _c("production_weights", "production", "map", (), ALL, doc="poids par archétype d'équipement"),
    _c("production_schedule", "production", "map", (), ALL, doc="poids par date"),
    _c("nav_bomber_cap", "production", "int", (0, 10_000_000), ALL),
    _c("upgrade_panzer_to_medium", "production", "bool", (), G),
    _c("upgrade_panzer_to_heavy", "production", "bool", (), G),
    _c("upgrade_mot_to_mech", "production", "bool", (), G),
    _c("air_share", "production", "float", (0.0, 0.8), ALL),
    _c("armor_share", "production", "float", (0.0, 0.6), ALL),
    _c("adaptive_production_gain", "production", "float", (0.0, 2.5), ALL),
    _c("inf_support", "production", "list", (), ALL),
    _c("inf_line_extra", "production", "any", (), ALL),
    # recherche, lois, conseillers
    _c("research_priorities", "recherche", "map", (), ALL),
    _c("focus_priorities", "focus", "list", (), ALL, doc="focus nationaux à prendre dans l'ordre"),
    _c("law_priorities", "lois", "map", (), ALL),
    _c("trade_law_peace", "lois", "enum", ("free_trade", "export_focus", "limited_exports", "closed_economy"), ALL),
    _c("trade_law_war", "lois", "enum", ("free_trade", "export_focus", "limited_exports", "closed_economy"), ALL),
    _c("trade_import_civ_ratio", "lois", "float", (0.05, 0.80), ALL),
    _c("economy_law_target", "lois", "enum", ("partial_economic_mobilisation", "war_economy", "tot_economic_mobilisation", "totaler_krieg_economy"), ALL),
    _c("tot_mob_min_manpower_k", "lois", "float", (50.0, 3000.0), ALL),
    _c("conscription_law_cap", "lois", "any", (), ALL),
    _c("conscription_trigger_k", "lois", "float", (50.0, 2000.0), ALL),
    _c("advisor_focus", "conseillers", "enum", ("industry", "pp", "army", "air", "balanced"), ALL),
    _c("advisors", "conseillers", "list", (), ALL),
    # entraînement
    _c("training_cap_factor", "armee", "float", (0.25, 3.0), ALL),
    _c("armor_training_weight", "armee", "float", (0.0, 5.0), ALL),
    # diplomatie et réactif
    _c("ussr_date", "diplomatie", "date", ("1939-09-01", "1948-01-01"), G),
    _c("reactive_rules", "reactif", "map", (), ALL, doc="règles lues sur view.snapshot"),
    _c("early_justify_target", "diplomatie", "any", (), G, engine="modelled", doc="mode non historique"),
    _c("early_justify_date", "diplomatie", "date", ("1936-01-01", "1944-12-31"), G),
    _c("manual_justifications", "diplomatie", "list", (), G),
    # renseignement
    _c("intel_priorities", "renseignement", "map", (), ALL),
    _c("create_agency", "renseignement", "bool", (), ALL),
    _c("agency_start_year", "renseignement", "float", (1936.0, 1945.0), ALL),
    # occupation et opérations
    _c("occupation_law", "operations", "any", (), ALL),
    _c("coastal_garrison_share", "operations", "float", (0.0, 0.35), ALL),
    _c("neutral_threat_floor", "operations", "float", (0.0, 1.0), ALL),
    _c("attack_exchange_ratio", "operations", "float", (0.8, 5.0), ALL),
    _c("armor_spearhead", "operations", "bool", (), ALL),
    _c("min_attack_ready", "operations", "float", (0.3, 0.95), ALL),
    _c("spearhead_concentration", "operations", "float", (0.0, 1.0), ALL),
    _c("use_paradrops", "operations", "bool", (), ALL),
    _c("paradrop_share", "operations", "float", (0.0, 0.30), ALL),
    _c("paradrop_air_threshold", "operations", "float", (0.55, 0.90), ALL),
    # doctrines et marine
    _c("tactical_doctrine", "doctrines", "enum", ("broad_front", "armored_pincers", "elastic_trap", "deep_infiltration"), ALL),
    _c("land_doctrine", "doctrines", "any", (), ALL),
    _c("air_doctrine", "doctrines", "any", (), ALL),
    _c("naval_doctrine", "doctrines", "any", (), ALL),
    _c("naval_mix", "marine", "enum", ("subs", "surface", "carriers", "balanced"), ALL),
    _c("naval_mix_weights", "marine", "list", (), ALL),
    _c("special_forces_focus", "armee", "enum", ("paratrooper", "mountaineers", "marine"), ALL),
]}

GROUPS = tuple(sorted({c.group for c in REGISTRY.values()}))


def for_country(tag: str) -> dict[str, Choice]:
    """Choix applicables à un pays. Les choix marqués GER n'existent pas pour les autres (porte ouverte, pas de contenu)."""
    return {k: c for k, c in REGISTRY.items() if ALL in c.countries or tag in c.countries}


def keys_of_group(*groups: str) -> list[str]:
    return [k for k, c in REGISTRY.items() if c.group in groups]


# -- interrupteurs ----------------------------------------------------------------------


def disable_groups(strategy: dict, groups) -> dict:
    """Ablation : remet à la valeur de référence tous les choix des groupes donnés."""
    groups = set(groups)
    unknown = groups - set(GROUPS)
    if unknown:
        raise ValueError(f"groupes inconnus : {sorted(unknown)}")
    out = dict(strategy)
    for k in keys_of_group(*groups):
        if k in out:
            out[k] = DEFAULT[k]
    return out


# -- légalité ---------------------------------------------------------------------------


@dataclass
class LegalityContext:
    """Ensembles de valeurs légales tirés des fichiers du jeu (None : non vérifié)."""
    focuses: set | None = None
    laws: set | None = None
    advisors: set | None = None
    doctrines: set | None = None
    equipment: set | None = None


def _date_ok(v):
    try:
        dt.date.fromisoformat(v)
        return True
    except (TypeError, ValueError):
        return False


def validate(strategy: dict, tag: str = "GER", ctx: LegalityContext | None = None) -> list[str]:
    """Liste des violations (vide = légal). Vérifie clés, domaines, dépendances et, si fourni, le contexte du jeu."""
    errs: list[str] = []
    allowed = for_country(tag)
    for k, v in strategy.items():
        ch = REGISTRY.get(k)
        if ch is None:
            errs.append(f"{k}: choix inconnu")
            continue
        if k not in allowed:
            errs.append(f"{k}: non disponible pour {tag}")
            continue
        if v is None:
            if not ch.nullable:
                errs.append(f"{k}: ne peut pas être nul")
            continue
        if ch.kind == "enum" and v not in ch.domain:
            errs.append(f"{k}: {v!r} hors de {ch.domain}")
        elif ch.kind == "bool" and not isinstance(v, bool):
            errs.append(f"{k}: booléen attendu")
        elif ch.kind in ("int", "float"):
            if isinstance(v, bool) or not isinstance(v, (int, float)):
                errs.append(f"{k}: nombre attendu")
            elif ch.domain and not (ch.domain[0] <= v <= ch.domain[1]):
                errs.append(f"{k}: {v} hors de {ch.domain}")
        elif ch.kind == "date":
            if not _date_ok(v):
                errs.append(f"{k}: date ISO attendue")
            elif ch.domain and not (ch.domain[0] <= v <= ch.domain[1]):
                errs.append(f"{k}: {v} hors de {ch.domain}")
        elif ch.kind == "map" and not isinstance(v, dict):
            errs.append(f"{k}: dictionnaire attendu")
        elif ch.kind == "list" and not isinstance(v, (list, tuple)):
            errs.append(f"{k}: liste attendue")
    # dépendances
    if strategy.get("early_justify_date") and not strategy.get("early_justify_target"):
        errs.append("early_justify_date: exige early_justify_target")
    if strategy.get("growth_after") and strategy.get("economy", DEFAULT["economy"]) != "growth":
        errs.append("growth_after: n'a de sens qu'avec economy='growth'")
    rr = strategy.get("reactive_rules")
    if isinstance(rr, dict) and set(rr) - REACTIVE_KEYS:
        errs.append(f"reactive_rules: clés inconnues {sorted(set(rr) - REACTIVE_KEYS)}")
    # contexte du jeu (fichiers)
    if ctx is not None:
        if ctx.focuses is not None:
            for f in list(strategy.get("focus_priorities") or []) + ([strategy["growth_after"]] if strategy.get("growth_after") else []):
                if f not in ctx.focuses:
                    errs.append(f"focus inconnu dans les fichiers du jeu : {f}")
        if ctx.laws is not None:
            for f in (strategy.get("law_priorities") or {}):
                if f not in ctx.laws:
                    errs.append(f"loi inconnue : {f}")
        if ctx.advisors is not None:
            for f in strategy.get("advisors") or []:
                if f not in ctx.advisors:
                    errs.append(f"conseiller inconnu : {f}")
        if ctx.equipment is not None:
            for f in (strategy.get("production_weights") or {}):
                if f not in ctx.equipment:
                    errs.append(f"équipement inconnu : {f}")
    return errs


# -- espaces de recherche reconstruits depuis le registre -------------------------------


@dataclass(frozen=True)
class Dim:
    name: str
    key: str
    kind: str
    low: Any = None
    high: Any = None
    choices: tuple = ()
    allow_none: bool = False
    path: tuple | None = None

    def param(self):
        if self.kind == "cat":
            return opt.CategoricalParam(self.name, self.choices, path=self.path)
        if self.kind == "float":
            return opt.FloatParam(self.name, self.low, self.high, path=self.path)
        if self.kind == "int":
            return opt.IntParam(self.name, self.low, self.high, path=self.path)
        if self.kind == "date":
            return opt.DateParam(self.name, self.low, self.high, allow_none=self.allow_none, path=self.path)
        raise ValueError(self.kind)


def _d(name, key, kind, low=None, high=None, choices=(), allow_none=False, path=None):
    return Dim(name, key, kind, low, high, tuple(choices), allow_none, path)


PROFILES: dict[str, list[Dim]] = {
    "compact_german": [
        _d("economy", "economy", "cat", choices=("ai", "growth")),
        _d("growth_after", "growth_after", "cat", choices=(None, "GER_remilitarize_the_rhineland")),
        _d("civ_until", "civ_until", "date", "1936-06-01", "1939-09-01"),
        _d("refineries", "refineries", "int", 0, 16),
        _d("air_share", "air_share", "float", 0.05, 0.55),
        _d("armor_share", "armor_share", "float", 0.0, 0.45),
        _d("ussr_date", "ussr_date", "date", "1940-04-01", "1942-09-01", allow_none=True),
    ],
    "default_german": [
        _d("economy", "economy", "cat", choices=("ai", "growth")),
        _d("growth_after", "growth_after", "cat", choices=(None, "GER_remilitarize_the_rhineland")),
        _d("civ_until", "civ_until", "date", "1936-06-01", "1939-09-01"),
        _d("refineries", "refineries", "int", 0, 20),
        _d("silos", "silos", "int", 0, 8),
        _d("dockyards_build", "dockyards_build", "int", 0, 8),
        _d("upgrade_panzer_to_medium", "upgrade_panzer_to_medium", "cat", choices=(False, True)),
        _d("prod_fighter", "production_weights", "float", 0.05, 0.45, path=("production_weights", "small_plane_airframe")),
        _d("prod_cas", "production_weights", "float", 0.0, 0.30, path=("production_weights", "small_plane_cas_airframe")),
        _d("prod_tac", "production_weights", "float", 0.0, 0.20, path=("production_weights", "medium_plane_airframe")),
        _d("prod_infantry", "production_weights", "float", 0.05, 0.40, path=("production_weights", "infantry_equipment")),
        _d("prod_artillery", "production_weights", "float", 0.0, 0.20, path=("production_weights", "artillery_equipment")),
        _d("prod_support", "production_weights", "float", 0.0, 0.15, path=("production_weights", "support_equipment")),
        _d("prod_motorized", "production_weights", "float", 0.0, 0.15, path=("production_weights", "motorized_equipment")),
        _d("prod_light_tank", "production_weights", "float", 0.0, 0.20, path=("production_weights", "light_tank_chassis")),
        _d("prod_medium_tank", "production_weights", "float", 0.0, 0.40, path=("production_weights", "medium_tank_chassis")),
        _d("production", "production", "cat", choices=("ai", "retain")),
        _d("training_cap_factor", "training_cap_factor", "float", 0.5, 2.5),
        _d("armor_training_weight", "armor_training_weight", "float", 0.2, 4.0),
        _d("law_war_eco", "law_priorities", "float", 0.5, 4.0, path=("law_priorities", "war_economy")),
        _d("research_industry", "research_priorities", "float", 0.5, 4.0, path=("research_priorities", "industry")),
        _d("research_armor", "research_priorities", "float", 0.5, 4.0, path=("research_priorities", "armor")),
        _d("research_air", "research_priorities", "float", 0.5, 4.0, path=("research_priorities", "air")),
        _d("research_infantry", "research_priorities", "float", 0.5, 4.0, path=("research_priorities", "infantry")),
        _d("ussr_date", "ussr_date", "date", "1940-04-01", "1942-09-01", allow_none=True),
        _d("civ_switch_tension", "reactive_rules", "float", 0.15, 0.90, path=("reactive_rules", "civ_switch_tension")),
        _d("ussr_after_france_days", "reactive_rules", "int", 30, 540, path=("reactive_rules", "ussr_after_france_days")),
        _d("ussr_min_army_ratio", "reactive_rules", "float", 0.4, 1.8, path=("reactive_rules", "ussr_min_army_ratio")),
    ],
}


def search_space(profile: str = "default_german", disabled_groups=(), extra: list[Dim] | None = None, base=None):
    """SearchSpace construit depuis le registre. `disabled_groups` retire les dimensions de ces groupes (ablation)."""
    dims = list(PROFILES[profile]) + list(extra or [])
    off = set(disabled_groups)
    kept = [d for d in dims if REGISTRY[d.key].group not in off]
    return opt.SearchSpace([d.param() for d in kept], base=base)


def add_choice(choice: Choice, dims: list[Dim] | None = None) -> None:
    """Ajout d'un choix à chaud (test d'ajout §12.3). Refuse un doublon ; le défaut doit exister dans player.DEFAULT."""
    if choice.key in REGISTRY:
        raise ValueError(f"choix déjà présent : {choice.key}")
    if choice.key not in DEFAULT:
        raise ValueError(f"{choice.key}: absent de player.DEFAULT (le moteur ne le lira pas)")
    REGISTRY[choice.key] = choice
