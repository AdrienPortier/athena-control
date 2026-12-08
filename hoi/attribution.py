"""Bilan d'attribution (PLAN_V3 §7) : qu'est-ce qui a apporté le plus ?

Deux mesures sur une stratégie `s` et une fonction `score(strategy, seed) -> float` :
  - ablation : J(s) − J(s sans le groupe g), différence appariée (mêmes graines) avec intervalle ;
  - Shapley approché : contribution moyenne de chaque groupe sur des ordres d'ajout tirés au hasard, en partant de la
    stratégie de base (`player.DEFAULT`). Les interactions entre groupes sont ainsi réparties, pas ignorées.
Le coût est (K + 1) évaluations par graine pour l'ablation, (permutations × K) pour Shapley ; les valeurs sont mises en cache.
"""
from __future__ import annotations

import random
from typing import Callable

import numpy as np

from . import choices as C
from . import evaluation as E
from .player import DEFAULT


def _groups_present(strategy: dict) -> list[str]:
    """Groupes dont au moins un choix s'écarte de la valeur de référence."""
    out = set()
    for k, v in strategy.items():
        ch = C.REGISTRY.get(k)
        if ch is not None and v != DEFAULT[k]:
            out.add(ch.group)
    return sorted(out)


def _only_groups(strategy: dict, keep: set[str]) -> dict:
    """Stratégie ne gardant que les groupes de `keep` (les autres remis à la référence)."""
    return C.disable_groups(strategy, set(C.GROUPS) - keep)


def ablation(score: Callable[[dict, int], float], strategy: dict, seeds, alpha: float = 0.05) -> dict:
    groups = _groups_present(strategy)
    full = np.array([score(strategy, s) for s in seeds], float)
    out = {}
    for g in groups:
        without = np.array([score(C.disable_groups(strategy, [g]), s) for s in seeds], float)
        r = E.paired_diff(full, without, alpha=alpha / max(len(groups), 1))     # Bonferroni sur les groupes
        out[g] = {"gain": r.mean_diff, "low": r.low, "high": r.high, "significant": r.low > 0 or r.high < 0}
    return {"groups": out, "J_full": float(full.mean())}


def shapley(score: Callable[[dict, int], float], strategy: dict, seeds, permutations: int = 24, seed: int = 0) -> dict:
    groups = _groups_present(strategy)
    rng = random.Random(seed)
    cache: dict[frozenset, float] = {}

    def value(keep: frozenset) -> float:
        if keep not in cache:
            st = _only_groups(strategy, set(keep))
            cache[keep] = float(np.mean([score(st, s) for s in seeds]))
        return cache[keep]

    contrib = {g: [] for g in groups}
    for _ in range(permutations):
        order = groups[:]
        rng.shuffle(order)
        cur: frozenset = frozenset()
        for g in order:
            nxt = cur | {g}
            contrib[g].append(value(nxt) - value(cur))
            cur = nxt
    res = {g: {"shapley": float(np.mean(v)), "sd": float(np.std(v, ddof=1)) if len(v) > 1 else 0.0} for g, v in contrib.items()}
    total = value(frozenset(groups)) - value(frozenset())
    return {"groups": res, "total_gain": total, "efficiency_gap": float(sum(r["shapley"] for r in res.values()) - total),
            "n_evaluations": len(cache) * len(list(seeds))}
