"""Échantillonneur de créneaux, distance de nouveauté (lot C3) et espaces emboîtés (lot C4) de PLAN_V8. Aucune partie simulée.

Politique = dictionnaire {nom de créneau: valeur} (`schema.slot_values`). Référence historique : la stratégie de base
`athena_v2._make_strat("GER")` (le comportement actuel d'Athena), dont chaque créneau sert de défaut.

C3  `sample(rng, slots)` tire une politique valide par construction (chaque créneau dans son domaine) ; `sample_pi0(rng)` tire dans
    l'image du décodeur ; `novelty(values, ref)` ∈ [0,1] est la moyenne des distances par créneau (0/1 pour un choix ou un booléen,
    écart relatif à l'étendue pour un réel) ; `novelty_by_group` la donne par famille de décisions.
C4  `Space(free)` : politiques dont seuls les créneaux de `free` s'écartent du défaut. L'emboîtement Π_a ⊆ Π_b équivaut à
    free_a ⊆ free_b, et l'injection est l'identité sur les valeurs (donc la même partie : porte GC de schema.py). `chain` construit
    une suite croissante par familles ; `admissible` filtre les créneaux dont les modules existent et dont le défaut est dans le domaine.
"""
from __future__ import annotations

import os
from dataclasses import dataclass

import numpy as np

from . import schema as S


# ------------------------------------------------------------------ C3
def reference_values() -> dict:
    from . import athena_v2 as a
    return S.slot_values(a._make_strat("GER"))


def sample(rng, slots: list[S.Slot] | None = None, free: set | None = None, base: dict | None = None) -> dict:
    """Politique tirée uniformément dans les domaines des créneaux libres ; les autres gardent la valeur de `base` (défaut sinon)."""
    slots = slots or S.build_slots(with_coords=False)
    out = dict(base) if base is not None else {s.name: s.default for s in slots}
    for s in slots:
        if free is not None and s.name not in free:
            continue
        if s.kind in ("real", "weight"):
            out[s.name] = float(round(rng.uniform(*s.domain), 2))
        else:
            dom = s.domain[:-1] if s.default_outside_menu else s.domain
            out[s.name] = dom[int(rng.integers(len(dom)))]
    return out


def sample_pi0(rng) -> dict:
    return S._decode(rng.uniform(size=S.N_COORDS))


def _dist(s: S.Slot, a, b) -> float:
    if a == b:
        return 0.0
    if s.kind in ("real", "weight") and a is not None and b is not None:
        span = s.domain[1] - s.domain[0]
        return min(1.0, abs(float(a) - float(b)) / span) if span > 0 else 1.0
    return 1.0


def novelty_by_group(values: dict, ref: dict | None = None, slots: list[S.Slot] | None = None) -> dict[str, float]:
    slots = slots or S.build_slots(with_coords=False)
    ref = ref or reference_values()
    acc: dict[str, list[float]] = {}
    for s in slots:
        acc.setdefault(s.group, []).append(_dist(s, values[s.name], ref[s.name]))
    return {g: float(np.mean(v)) for g, v in acc.items()}


def novelty(values: dict, ref: dict | None = None, slots: list[S.Slot] | None = None) -> float:
    slots = slots or S.build_slots(with_coords=False)
    ref = ref or reference_values()
    return float(np.mean([_dist(s, values[s.name], ref[s.name]) for s in slots]))


# ------------------------------------------------------------------ C4
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def admissible(slots: list[S.Slot] | None = None) -> list[S.Slot]:
    """Créneaux utilisables : défaut dans le domaine et tous les modules touchés présents dans hoi/."""
    slots = slots or S.build_slots(with_coords=False)
    return [s for s in slots if s.contains(s.default) and all(os.path.exists(os.path.join(ROOT, "hoi", m + ".py")) for m in s.modules)]


@dataclass(frozen=True)
class Space:
    name: str
    free: frozenset

    def contains(self, values: dict, defaults: dict) -> bool:
        return all(values[k] == v for k, v in defaults.items() if k not in self.free)

    def subset_of(self, other: "Space") -> bool:
        return self.free <= other.free

    def project(self, values: dict, defaults: dict) -> dict:
        """Politique de Π restreinte à `self` : les créneaux non libres reprennent leur défaut."""
        return {k: (values[k] if k in self.free else defaults[k]) for k in defaults}


def chain(groups_in_order: list[str], slots: list[S.Slot] | None = None) -> list[Space]:
    """Suite croissante Π_1 ⊂ Π_2 ⊂ … : Π_i libère les créneaux des i premières familles."""
    slots = admissible(slots)
    out, free = [], set()
    for i, g in enumerate(groups_in_order, 1):
        free |= {s.name for s in slots if s.group == g}
        out.append(Space(f"Pi_{i}", frozenset(free)))
    return out
