"""Schéma de décision de la stratégie (lot C1 de PLAN_V8) : les créneaux (slots) de la politique de l'Allemagne.

Papier : « Parameters of the strategy » : une politique est un point du produit des domaines des créneaux ; l'espace Π₀ est celui des
42 paramètres actuels (décision du 2026-12-08 : « on garde les 42 d'abord »), étendu ensuite par de nouveaux créneaux.

Fait établi en lisant `athena_v2.unit_point_to_strategy` : les « 42 paramètres » sont les 42 coordonnées d'un point u ∈ [0,1]^42, décodé en
un dictionnaire de stratégie de ~45 champs, avec des COUPLAGES (par exemple u[7] pilote à la fois l'anti-aérien et l'anti-char ; u[5]
l'artillerie et les roquettes ; u[14] les bombardiers navals, les avions de transport et le choix des forces spéciales). Les créneaux
ci-dessous sont les champs du dictionnaire ; Π₀ est l'IMAGE du décodeur, un sous-ensemble strict de l'espace des créneaux. Deux manières
d'étendre Π₀ en gardant l'emboîtement : ajouter des créneaux (défaut = comportement actuel), ou découpler une coordonnée (la nouvelle
coordonnée vaut par défaut celle de l'ancien couplage).

Ce module ne simule rien. Il décrit : type, domaine, défaut (valeur du dictionnaire de base `_make_strat`), modules d'Athena touchés,
coordonnées du décodeur qui l'écrivent (calculées en perturbant le décodeur, non écrites à la main).
"""
from __future__ import annotations

import json
import os
from dataclasses import dataclass, field

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
N_COORDS = 42


@dataclass(frozen=True)
class Slot:
    name: str                       # champ du dictionnaire de stratégie, ou « pw.<équipement> » pour production_weights
    kind: str                       # bool | choice | real | weight
    domain: tuple                   # choice/bool : valeurs possibles ; real/weight : (min, max)
    default: object                 # valeur du dictionnaire de base `_make_strat()`
    group: str                      # famille de décisions (sert aux espaces emboîtés)
    modules: tuple = ()             # modules d'Athena touchés (pour l'admissibilité, Déf. « Admissible slot »)
    coords: tuple = ()              # coordonnées u[i] du décodeur qui font varier ce créneau
    availability: str = "runtime"   # la légalité est vérifiée par le moteur au moment d'appliquer le choix (pas codée à la main)
    nullable: bool = False          # un créneau réel peut valoir None = fonction désactivée (c'est alors son défaut)
    default_outside_menu: bool = False   # le défaut de `_make_strat` n'est pas dans le menu du décodeur (ajouté au domaine)

    def contains(self, value) -> bool:
        if self.kind in ("real", "weight"):
            if value is None:
                return self.nullable
            return self.domain[0] - 1e-9 <= float(value) <= self.domain[1] + 1e-9
        return any(value == v for v in self.domain)


def _choices():
    from . import athena_v2 as a
    prof = a.COUNTRY_PROFILES["GER"]
    return dict(
        economy=prof["economies"], civ_until=a.CIV_SWITCH_DATES, refineries=tuple(sorted({0, 4, 8, 12, 16, 20})),
        refineries_from=a.REF_FROM_DATES, dockyards_build=(0, 6, 12, 18, 24), nav_bomber_cap=(None, 0, 250, 500),
        occupation_law=a.OCC_LAWS, coastal_garrison_share=(0.0, 0.06, 0.12, 0.18, 0.24), neutral_threat_floor=(0.0, 0.20, 0.35, 0.45),
        inf_support=a.SUPPORT_PRESETS, inf_line_extra=a.LINE_EXTRA_CHOICES, special_forces_focus=a.SF_CHOICES,
        ussr_date=prof["ussr_dates"], research_priorities=a.RESEARCH_PRESETS, law_priorities=a.LAW_PRESETS,
        trade_law_peace=a.TRADE_PEACE_CHOICES, trade_law_war=a.TRADE_WAR_CHOICES, trade_import_civ_ratio=(None, 0.15, 0.25, 0.35, 0.50),
        economy_law_target=a.ECO_LAW_CHOICES, tot_mob_min_manpower_k=(None, 300.0, 600.0, 1000.0), conscription_law_cap=a.CONSCRIPTION_CAP_CHOICES,
        conscription_trigger_k=(None, 200.0, 400.0, 700.0, 1000.0), advisor_focus=a.ADVISOR_FOCUS_CHOICES, silos=(None, 0, 2, 4, 8),
        land_doctrine=a.LAND_DOCTRINE_CHOICES, air_doctrine=a.AIR_DOCTRINE_CHOICES, naval_doctrine=a.NAVAL_DOCTRINE_CHOICES,
        naval_mix=a.NAVAL_MIX_CHOICES, tactical_doctrine=a.TACTICAL_DOCTRINE_CHOICES)


# (nom, genre, groupe, modules) ; les domaines viennent de _choices() ou de RANGES
SPEC = [
    ("economy", "choice", "economy", ("industry",)), ("civ_until", "choice", "economy", ("industry",)),
    ("refineries", "choice", "economy", ("industry",)), ("refineries_from", "choice", "economy", ("industry",)),
    ("dockyards_build", "choice", "economy", ("industry", "navy")), ("silos", "choice", "economy", ("industry", "fuel")),
    ("trade_law_peace", "choice", "economy", ("industry",)), ("trade_law_war", "choice", "economy", ("industry",)),
    ("trade_import_civ_ratio", "choice", "economy", ("industry",)), ("economy_law_target", "choice", "economy", ("industry", "effects_economy")),
    ("adaptive_production_gain", "real", "production", ("industry",)),
    ("nav_bomber_cap", "choice", "production", ("air", "arsenal")),
    ("upgrade_panzer_to_medium", "bool", "production", ("arsenal",)), ("upgrade_panzer_to_heavy", "bool", "production", ("arsenal",)),
    ("upgrade_mot_to_mech", "bool", "production", ("arsenal",)),
    ("inf_support", "choice", "army", ("forces",)), ("inf_line_extra", "choice", "army", ("forces",)),
    ("special_forces_focus", "choice", "army", ("forces",)), ("use_paradrops", "bool", "army", ("war", "air")),
    ("training_cap_factor", "real", "army", ("forces",)), ("armor_training_weight", "real", "army", ("forces",)),
    ("conscription_law_cap", "choice", "army", ("effects_economy",)), ("conscription_trigger_k", "choice", "army", ("effects_economy",)),
    ("tot_mob_min_manpower_k", "choice", "army", ("effects_economy",)),
    ("coastal_garrison_share", "choice", "operations", ("war",)), ("neutral_threat_floor", "choice", "operations", ("war",)),
    ("attack_exchange_ratio", "real", "operations", ("war",)), ("armor_spearhead", "bool", "operations", ("war",)),
    ("min_attack_ready", "real", "operations", ("war",)), ("ussr_date", "choice", "operations", ("war", "peace")),
    ("tactical_doctrine", "choice", "operations", ("war",)),
    ("land_doctrine", "choice", "doctrine", ("doctrine",)), ("air_doctrine", "choice", "doctrine", ("air_doctrine",)),
    ("naval_doctrine", "choice", "doctrine", ("doctrine", "navy")), ("naval_mix", "choice", "doctrine", ("navy",)),
    ("research_priorities", "choice", "research", ("effects_economy",)), ("law_priorities", "choice", "research", ("effects_economy",)),
    ("advisor_focus", "choice", "research", ("effects_economy",)),
    ("create_agency", "bool", "intel", ("intel",)), ("collab_heavy", "bool", "intel", ("intel",)),
    ("occupation_law", "choice", "intel", ("effects_economy",)),
]
RANGES = {"adaptive_production_gain": (0.0, 2.0), "training_cap_factor": (0.5, 2.0), "armor_training_weight": (0.5, 3.0),
          "attack_exchange_ratio": (1.0, 3.2), "min_attack_ready": (0.5, 0.85)}
WEIGHT_RANGES = {"infantry_equipment": (0.5, 6.0), "artillery_equipment": (0.2, 3.2), "support_equipment": (0.1, 1.3),
                 "anti_air_equipment": (0.0, 1.0), "anti_tank_equipment": (0.0, 0.63), "rocket_artillery_equipment": (0.0, 0.66),
                 "motorized_equipment": (0.1, 2.6), "mechanized_equipment": (0.0, 1.35), "light_tank_chassis": (0.0, 1.4),
                 "medium_tank_chassis": (0.2, 5.7), "heavy_tank_chassis": (0.0, 1.26), "small_plane_airframe": (0.2, 7.7),
                 "small_plane_cas_airframe": (0.1, 5.6), "small_plane_naval_bomber_airframe": (0.0, 1.65),
                 "medium_plane_airframe": (0.0, 0.8), "large_plane_airframe": (0.0, 0.4), "transport_plane_equipment": (0.0, 0.6)}
WEIGHT_MODULES = {"small_plane": ("air", "arsenal"), "medium_plane": ("air", "arsenal"), "large_plane": ("air", "arsenal"),
                  "transport": ("air", "arsenal")}


def slot_values(strat: dict) -> dict:
    """Valeur de chaque créneau lue dans un dictionnaire de stratégie (les poids de production sont aplatis en « pw.<nom> »)."""
    out = {k: v for k, v in strat.items() if k not in ("production_weights", "intel_priorities")}
    for k, v in (strat.get("production_weights") or {}).items():
        out["pw." + k] = v
    intel = strat.get("intel_priorities")
    out["collab_heavy"] = bool(intel and intel.get("operations") == 5.0)      # collab_heavy n'est pas stocké : il fixe intel_priorities
    return out


def _decode(u):
    from . import athena_v2 as a
    return slot_values(a.unit_point_to_strategy(np.asarray(u, float), tag="GER"))


def coordinate_map(grid: int = 41, n_bases: int = 12, seed: int = 0) -> dict[str, tuple]:
    """Pour chaque créneau, les coordonnées u[i] qui le font varier, en perturbant chaque coordonnée autour de plusieurs points de
    base (0,5 et des points aléatoires : certaines dépendances sont conditionnelles, par exemple « chars lourds » exige u[11] et u[17]).
    Couplage calculé, pas écrit à la main."""
    rng = np.random.default_rng(seed)
    bases = [np.full(N_COORDS, 0.5)] + [rng.uniform(size=N_COORDS) for _ in range(n_bases)]
    out: dict[str, set] = {}
    for base in bases:
        ref = _decode(base)
        for k in ref:
            out.setdefault(k, set())
        for i in range(N_COORDS):
            for x in np.linspace(0.0, 1.0, grid):
                u = base.copy()
                u[i] = x
                for k, v in _decode(u).items():
                    if v != ref[k]:
                        out[k].add(i)
    return {k: tuple(sorted(v)) for k, v in out.items()}


def build_slots(with_coords: bool = True) -> list[Slot]:
    from . import athena_v2 as a
    ch = _choices()
    default = slot_values(a._make_strat("GER"))
    coords = coordinate_map() if with_coords else {}
    slots: list[Slot] = []
    for name, kind, group, mods in SPEC:
        if kind == "bool":
            dom = (False, True)
        elif kind == "real":
            dom = RANGES[name]
        else:
            dom = tuple(ch[name])
        outside = kind == "choice" and not any(default[name] == v for v in dom)
        if outside:
            dom = dom + (default[name],)
        slots.append(Slot(name, kind, dom, default[name], group, mods, coords.get(name, ()), nullable=default[name] is None and kind == "real",
                          default_outside_menu=outside))
    for k in a.EQUIP_KEYS:
        mods = ("arsenal",)
        for pre, m in WEIGHT_MODULES.items():
            if k.startswith(pre):
                mods = m
        slots.append(Slot("pw." + k, "weight", WEIGHT_RANGES[k], default["pw." + k], "production", mods, coords.get("pw." + k, ())))
    return slots


def to_json(slots: list[Slot]) -> dict:
    return dict(version=1, n_coordinates=N_COORDS, slots=[dict(name=s.name, kind=s.kind, domain=[repr(v) if isinstance(v, (list, dict)) else v for v in s.domain],
                                                             default=s.default if not isinstance(s.default, (list, dict)) else repr(s.default), group=s.group,
                                                             modules=list(s.modules), coords=list(s.coords), availability=s.availability, nullable=s.nullable, default_outside_menu=s.default_outside_menu) for s in slots])


def main():
    slots = build_slots()
    out = os.path.join(ROOT, "output", "schema.json")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    json.dump(to_json(slots), open(out, "w", encoding="utf-8"), indent=1, ensure_ascii=False, default=str)
    print(f"{len(slots)} créneaux -> {out}")
    multi = [s for s in slots if len(s.coords) > 1]
    shared: dict[int, list] = {}
    for s in slots:
        for i in s.coords:
            shared.setdefault(i, []).append(s.name)
    print(f"créneaux pilotés par plusieurs coordonnées : {len(multi)} ; coordonnées qui pilotent plusieurs créneaux : {sum(1 for v in shared.values() if len(v) > 1)}")


if __name__ == "__main__":
    main()


# ----------------------------------------------------------------------------------------------------------------------
# Lot C2 : traduction dictionnaire de stratégie <-> créneaux, et appartenance à Π₀ (image du décodeur des 42 coordonnées)
# ----------------------------------------------------------------------------------------------------------------------
def strategy_from_slots(values: dict, tag: str = "GER") -> dict:
    """Dictionnaire de stratégie construit à partir des valeurs de créneaux (inverse exact de `slot_values`). Les créneaux SONT les
    champs du dictionnaire : la porte GC (« la politique en créneaux reproduit la stratégie actuelle ») est l'égalité de ce
    dictionnaire avec l'original ; deux dictionnaires égaux donnent la même partie."""
    from . import athena_v2 as a
    kw = {k: v for k, v in values.items() if not k.startswith("pw.")}
    pw = {k[3:]: v for k, v in values.items() if k.startswith("pw.")}
    if pw:
        kw["production_weights"] = pw
    return a._make_strat(tag, **kw)


def outside_menus(values: dict, slots: list[Slot] | None = None) -> list[str]:
    """Créneaux dont la valeur n'est pas atteignable par le décodeur (valeur hors menu) : preuve que la politique n'est pas dans Π₀."""
    slots = slots or build_slots(with_coords=False)
    out = []
    for s in slots:
        v = values[s.name]
        if s.kind == "choice":
            menu = s.domain[:-1] if s.default_outside_menu else s.domain
            if not any(v == m for m in menu):
                out.append(s.name)
        elif not s.contains(v):
            out.append(s.name)
    return out


def _mismatch(target: dict, got: dict, ranges: dict) -> float:
    d = 0.0
    for k, t in target.items():
        g = got[k]
        if g == t:
            continue
        if k in ranges and g is not None and t is not None:
            d += min(1.0, abs(float(g) - float(t)) / ranges[k]) + 1e-3
        else:
            d += 1.0
    return d


def _components(slots: list[Slot]) -> list[list[int]]:
    """Groupes de coordonnées reliés par un créneau piloté par plusieurs coordonnées (union-find) ; les autres sont seules."""
    par = list(range(N_COORDS))

    def f(x):
        while par[x] != x:
            par[x] = par[par[x]]
            x = par[x]
        return x
    for s in slots:
        for i in s.coords[1:]:
            par[f(i)] = f(s.coords[0])
    groups: dict[int, list[int]] = {}
    for i in range(N_COORDS):
        groups.setdefault(f(i), []).append(i)
    return list(groups.values())


def _fine_candidates(i: int, fine: list[Slot], values: dict, ranges: dict, n_cand: int) -> list[float]:
    """Valeurs de u[i] qui reproduisent exactement les créneaux réels/poids que i est seul à piloter (arrondis à 2 décimales compris)."""
    base = np.full(N_COORDS, 0.5)

    def sc(x):
        u = base.copy()
        u[i] = x
        got = _decode(u)
        return _mismatch({s.name: values[s.name] for s in fine}, got, ranges)

    grid = np.linspace(0.0, 1.0, 401)
    scores = np.array([sc(x) for x in grid])
    zeros = np.flatnonzero(scores == 0.0)
    found: list[float] = []
    if len(zeros):                                            # plages de zéros (le créneau est plat) : on garde tout, sauf les bords
        runs = np.split(zeros, np.flatnonzero(np.diff(zeros) > 1) + 1)
        for r in runs:
            inner = r[1:-1] if len(r) > 2 else r
            found += [float(grid[j]) for j in inner]
    else:                                                     # solution plus étroite que la grille (arrondi à 2 décimales) : zoom
        step = grid[1] - grid[0]
        taken: list[int] = []
        for j in np.argsort(scores):
            if any(abs(int(j) - t) <= 2 for t in taken):
                continue
            taken.append(int(j))
            lo, hi = max(0.0, grid[j] - step), min(1.0, grid[j] + step)
            for _ in range(3):
                xs = np.linspace(lo, hi, 41)
                ss = [sc(x) for x in xs]
                k = int(np.argmin(ss))
                lo, hi = max(0.0, xs[k] - (hi - lo) / 20), min(1.0, xs[k] + (hi - lo) / 20)
            z = [float(x) for x, v in zip(xs, ss) if v == 0.0]
            if z:
                found += [z[len(z) // 2]]                     # milieu de la plage de zéros, loin des frontières d'arrondi
                break
            if len(taken) >= 3:
                break
    found = sorted(set(found))
    if len(found) > n_cand:                                   # au plus n_cand candidats, répartis sur l'étendue trouvée
        found = [found[int(k)] for k in np.linspace(0, len(found) - 1, n_cand)]
    return found


def find_coordinates(values: dict, n_cand: int = 40, n_cells: int = 24, slots: list[Slot] | None = None):
    """Cherche u ∈ [0,1]^42 avec décodage(u) == values. Renvoie u si trouvé (preuve d'appartenance à Π₀, vérifiée par égalité exacte
    de tous les créneaux), sinon None (échec de la recherche : ce n'est pas une preuve d'exclusion).

    Méthode : chaque groupe de coordonnées reliées par un créneau multi-coordonnées est résolu à part. Les coordonnées qui pilotent seules
    un créneau réel (ou un poids) sont inversées sur ce créneau ; les autres parcourent les centres de cellules ; on garde la combinaison
    du groupe qui reproduit exactement ses créneaux."""
    import itertools
    slots = slots or build_slots(with_coords=True)
    ranges = {s.name: (s.domain[1] - s.domain[0]) for s in slots if s.kind in ("real", "weight")}
    u = np.full(N_COORDS, 0.5)
    for comp in _components(slots):
        cset = set(comp)
        mine = [s for s in slots if s.coords and set(s.coords) <= cset]
        cands = {}
        for i in comp:
            fine = [s for s in mine if s.kind in ("real", "weight") and s.coords == (i,)]
            if fine:
                cands[i] = _fine_candidates(i, fine, values, ranges, n_cand)
                if not cands[i]:
                    return None
            else:
                cands[i] = list((np.arange(n_cells) + 0.5) / n_cells)
        target = {s.name: values[s.name] for s in mine}
        found = None
        free = [i for i in comp if not any(s.kind in ("real", "weight") and s.coords == (i,) for s in mine)]
        for pass_cells in ((n_cells, 120) if len(free) <= 2 else (n_cells,)):
            if pass_cells != n_cells:                         # deuxième passe : cellules plus fines pour les coordonnées sans créneau réel propre
                for i in free:
                    cands[i] = list((np.arange(pass_cells) + 0.5) / pass_cells)
            for combo in itertools.product(*(cands[i] for i in comp)):
                v = u.copy()
                for i, x in zip(comp, combo):
                    v[i] = x
                got = _decode(v)
                if all(got[k] == t for k, t in target.items()):
                    found = combo
                    break
            if found is not None:
                break
        if found is None:
            return None
        for i, x in zip(comp, found):
            u[i] = x
    got = _decode(u)
    return u if all(got[k] == t for k, t in values.items()) else None


def in_pi0(values: dict, **kw):
    """(True, u) si trouvée dans l'image du décodeur ; (False, None) si prouvée hors Π₀ (valeur hors menu) ; (None, None) si la recherche
    n'a pas abouti (inconnu)."""
    if outside_menus(values):
        return False, None
    u = find_coordinates(values, **kw)
    return (True, u) if u is not None else (None, None)
