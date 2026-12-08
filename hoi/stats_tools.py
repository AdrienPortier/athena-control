"""Outils statistiques du papier (lot T1 de PLAN_V8). Chaque fonction renvoie la quantité de la définition ou proposition citée.

    wilson                 Def. « Wilson interval »
    hoeffding_n/_accuracy  Lemme « Hoeffding bound », Prop. « Simultaneous accuracy of K estimates »
    estimated_good_set     Prop. « Selection accuracy » : Ŝ = {k : Ĵ_k ≥ max_j Ĵ_j − 2t}
    paired_diff_ci         Prop. « Paired differences »
    bonferroni_level       Prop. « Bonferroni »
    tost_equivalent        Def. « Equivalence » et Prop. « Error control of equivalence »
    cvar                   Def. « Conditional value at risk » (Rockafellar–Uryasev, version empirique exacte)
    spearman               coefficient de Spearman des niveaux de validation

Aucune dépendance au moteur ni au jeu.
"""
from __future__ import annotations

import math
from typing import Sequence

import numpy as np
from scipy import stats


def wilson(successes: int, n: int, alpha: float = 0.05) -> tuple[float, float]:
    """Intervalle de Wilson de niveau 1−α pour une probabilité de succès estimée sur n parties indépendantes."""
    if n <= 0:
        raise ValueError("n doit être positif")
    if not 0 <= successes <= n:
        raise ValueError("0 <= succès <= n")
    z = float(stats.norm.ppf(1 - alpha / 2))
    p = successes / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = (z / denom) * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return max(0.0, centre - half), min(1.0, centre + half)


def hoeffding_n(t: float, delta: float, k: int = 1) -> int:
    """Nombre de parties par candidat pour que K estimations soient toutes à moins de t, avec probabilité ≥ 1−δ."""
    if t <= 0 or not 0 < delta < 1 or k < 1:
        raise ValueError("t > 0, 0 < δ < 1, K >= 1")
    return int(math.ceil(math.log(2 * k / delta) / (2 * t * t)))


def hoeffding_accuracy(n: int, delta: float, k: int = 1) -> float:
    """Précision t atteinte avec n parties par candidat (réciproque de hoeffding_n)."""
    if n < 1 or not 0 < delta < 1 or k < 1:
        raise ValueError("n >= 1, 0 < δ < 1, K >= 1")
    return math.sqrt(math.log(2 * k / delta) / (2 * n))


def estimated_good_set(estimates: Sequence[float], t: float) -> list[int]:
    """Ŝ = indices dont l'estimation est à moins de 2t du maximum estimé (contient le meilleur, inclus dans l'ensemble 4t-bon)."""
    m = max(estimates)
    return [i for i, e in enumerate(estimates) if e >= m - 2 * t]


def good_set(values: Sequence[float], eps: float) -> list[int]:
    """Ensemble ε-bon exact S*_ε d'une liste de valeurs vraies (pour les tests et les problèmes plantés)."""
    m = max(values)
    return [i for i, v in enumerate(values) if v >= m - eps]


def paired_diff_ci(a: Sequence[float], b: Sequence[float], alpha: float = 0.05) -> tuple[float, float, float]:
    """(moyenne, borne basse, borne haute) de A−B, intervalle de Student de niveau 1−α sur les différences par graine."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    if a.shape != b.shape or a.size < 2:
        raise ValueError("deux séries de même longueur >= 2 (mêmes graines)")
    d = a - b
    m = float(d.mean())
    se = float(d.std(ddof=1) / math.sqrt(d.size))
    q = float(stats.t.ppf(1 - alpha / 2, d.size - 1))
    return m, m - q * se, m + q * se


def independent_diff_ci(a: Sequence[float], b: Sequence[float], alpha: float = 0.05) -> tuple[float, float, float]:
    """Même chose avec des graines indépendantes (Welch) : la comparaison de référence pour mesurer le gain de l'appariement."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    va, vb = a.var(ddof=1) / a.size, b.var(ddof=1) / b.size
    m = float(a.mean() - b.mean())
    se = math.sqrt(va + vb)
    dof = (va + vb) ** 2 / (va * va / (a.size - 1) + vb * vb / (b.size - 1))
    q = float(stats.t.ppf(1 - alpha / 2, dof))
    return m, m - q * se, m + q * se


def bonferroni_level(alpha: float, m: int) -> float:
    """Niveau α/m à dépenser pour chacun des m tests afin que l'erreur totale soit ≤ α."""
    if m < 1 or not 0 < alpha < 1:
        raise ValueError("m >= 1, 0 < α < 1")
    return alpha / m


def tost_equivalent(a: Sequence[float], b: Sequence[float], eps_eq: float, alpha: float = 0.05, paired: bool = True) -> dict:
    """Équivalence (Déf. « Equivalence ») : l'intervalle de niveau 1−2α de Δ = J(a)−J(b) est dans ]−ε_eq, ε_eq[.

    Erreur de type I ≤ α si |Δ| >= ε_eq (Prop. « Error control of equivalence »). ε_eq est fixé avant les données."""
    if eps_eq <= 0:
        raise ValueError("ε_eq > 0")
    f = paired_diff_ci if paired else independent_diff_ci
    m, lo, hi = f(a, b, 2 * alpha)
    return dict(equivalent=bool(-eps_eq < lo and hi < eps_eq), delta=m, low=lo, high=hi, eps_eq=eps_eq, alpha=alpha)


def cvar(scores: Sequence[float], alpha: float = 0.25) -> float:
    """CVaR_α d'un score à maximiser : moyenne des α·n plus mauvais (poids fractionnaire au bord), égal à
    max_s { s − E[(s−R)^+]/α } sur l'échantillon (Rockafellar–Uryasev)."""
    if not 0 < alpha <= 1:
        raise ValueError("0 < α <= 1")
    xs = sorted(float(s) for s in scores)
    if not xs:
        raise ValueError("aucun score")
    w = alpha * len(xs)
    k = int(math.floor(w + 1e-12))
    total = sum(xs[:k])
    rest = w - k
    if rest > 1e-12 and k < len(xs):
        total += rest * xs[k]
    return total / w


def spearman(x: Sequence[float], y: Sequence[float]) -> float:
    """Coefficient de Spearman (rangs moyens en cas d'égalité)."""
    return float(stats.spearmanr(x, y).statistic)
