"""Critères de convergence chiffrés (PLAN_BOUCLE_AUTONOME §4 bis, critères 2 et 3).

Critère 2 (plateau) : aucune promotion démontrée sur les K derniers cycles (une promotion est déjà un gain significatif).
Critère 3 (accord entre relances) : des relances indépendantes aboutissent à des politiques de J non distinguables
(différence appariée sur des graines fraîches, correction de Bonferroni sur les paires), et les ensembles quasi-optimaux
trouvés partagent leurs niches de comportement. Le critère ÉCHOUE quand les relances divergent : c'est son rôle.
"""
from __future__ import annotations

import itertools
from typing import Callable, Sequence

import numpy as np

from . import evaluation as E


def plateau(logs, k: int = 5) -> bool:
    """Vrai si les k derniers cycles n'ont produit aucune promotion (et qu'il y a au moins k cycles)."""
    return len(logs) >= k and not any(l.promoted for l in logs[-k:])


def restart_agreement(evaluate: Callable, incumbents: Sequence, seeds: Sequence[int], alpha: float = 0.05,
                      min_effect: float = 0.0) -> dict:
    """Compare les politiques finales de plusieurs relances sur des graines communes jamais utilisées pour chercher.
    `indistinguishable` = aucune paire de relances n'a une différence appariée significative (IC à α / nb de paires).
    `min_effect` : écart toléré, sous lequel une différence significative est jugée sans importance pratique."""
    scores = [np.array([evaluate(a, s) for s in seeds], float) for a in incumbents]
    pairs = list(itertools.combinations(range(len(incumbents)), 2))
    m = max(len(pairs), 1)
    diffs = []
    for i, j in pairs:
        r = E.paired_diff(scores[i], scores[j], alpha=alpha / m)
        diffs.append({"pair": (i, j), "diff": r.mean_diff, "low": r.low, "high": r.high,
                      "distinguishable": (r.low > min_effect) or (r.high < -min_effect)})
    for d in diffs:
        # équivalence (TOST) : tout l'intervalle de confiance doit tenir dans [-marge, +marge] ; sinon on n'a RIEN prouvé
        d["equivalent"] = bool(min_effect > 0 and d["low"] > -min_effect and d["high"] < min_effect)
    return {"J": [float(s.mean()) for s in scores], "pairs": diffs, "n_restarts": len(incumbents), "n_seeds": len(seeds),
            "indistinguishable": not any(d["distinguishable"] for d in diffs),
            "equivalent": bool(diffs) and all(d["equivalent"] for d in diffs),
            "underpowered": [d["pair"] for d in diffs if not d["distinguishable"] and not d["equivalent"]]}


def niche_overlap(descriptors_per_run: Sequence[set]) -> float:
    """Indice de Jaccard moyen entre les ensembles de niches (cases de comportement) des ensembles quasi-optimaux."""
    pairs = list(itertools.combinations(range(len(descriptors_per_run)), 2))
    if not pairs:
        return 1.0
    vals = []
    for i, j in pairs:
        a, b = descriptors_per_run[i], descriptors_per_run[j]
        vals.append(len(a & b) / len(a | b) if (a | b) else 1.0)
    return float(np.mean(vals))


def converged(logs, agreement: dict, overlap: float, k: int = 5, min_overlap: float = 0.5, min_restarts: int = 3) -> dict:
    """Convergence démontrée, pas seulement non réfutée : « indistinguable » avec peu de graines ne prouve rien
    (intervalle large). On exige donc l'ÉQUIVALENCE (intervalles dans la marge `min_effect` de restart_agreement,
    qui doit être > 0), au moins `min_restarts` relances, un plateau et un recouvrement de niches."""
    ok2 = plateau(logs, k)
    enough = agreement.get("n_restarts", 0) >= min_restarts
    ok3 = bool(agreement.get("equivalent", False)) and overlap >= min_overlap and enough
    return {"plateau": ok2, "agreement": agreement["indistinguishable"], "equivalent": bool(agreement.get("equivalent", False)),
            "underpowered_pairs": agreement.get("underpowered", []), "enough_restarts": enough,
            "niche_overlap": overlap, "converged": bool(ok2 and ok3)}


def seeds_needed(sd_diff: float, margin: float, n_pairs: int, alpha: float = 0.05, power_slack: float = 0.5) -> int:
    """Graines fraîches nécessaires pour PROUVER l'équivalence à ±margin (demi-largeur de l'IC ≤ margin·(1−slack)),
    avec correction de Bonferroni sur `n_pairs` paires. À budgéter avant de promettre une convergence."""
    from statistics import NormalDist
    z = NormalDist().inv_cdf(1 - alpha / (2 * max(n_pairs, 1)))
    half = margin * (1 - power_slack)
    return int(np.ceil((z * sd_diff / half) ** 2))
