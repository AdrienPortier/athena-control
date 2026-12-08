"""Règle d'audit (lot H3 de PLAN_V8) : choisir les politiques à jouer dans le jeu pour réduire la distance de remplissage h_k.

Maximin (farthest-first) : on ajoute à chaque pas le candidat du réservoir le plus éloigné des audits déjà choisis. Terme
d'exploration ζ̂ : score(c) = min_a d(c, a) + ζ · (J_A(c) − min J_A) / (max J_A − min J_A), qui oriente une part des audits vers
les politiques que le simulateur juge bonnes (celles que l'optimum choisirait), là où l'écart compte le plus. ζ = 0 : maximin pur.
Le réservoir est une liste de politiques (par exemple échantillon de `slot_space.sample` ou candidats d'un module S).
"""
from __future__ import annotations

from typing import Callable, Sequence

import numpy as np


def select_audits(pool: Sequence[dict], audited: Sequence[dict], k: int, dist: Callable[[dict, dict], float],
                  ja: Sequence[float] | None = None, zeta: float = 0.0) -> list[int]:
    """Indices (dans `pool`) de k nouveaux audits, choisis un à un ; `audited` = audits existants (peut être vide)."""
    n = len(pool)
    if not 0 <= k <= n:
        raise ValueError("0 <= k <= len(pool)")
    if zeta and ja is None:
        raise ValueError("zeta > 0 exige ja (J_A des candidats)")
    bonus = np.zeros(n)
    if zeta:
        v = np.asarray(ja, float)
        span = v.max() - v.min()
        bonus = zeta * ((v - v.min()) / span if span > 0 else np.zeros(n))
    mind = np.full(n, np.inf)
    for a in audited:
        mind = np.minimum(mind, [dist(p, a) for p in pool])
    chosen: list[int] = []
    for _ in range(k):
        score = np.where(np.isfinite(mind), mind, 1.0) + bonus        # sans audit existant, tous les candidats se valent (le bonus tranche)
        score[chosen] = -np.inf
        i = int(np.argmax(score))                                     # égalités : plus petit indice (déterministe)
        chosen.append(i)
        mind = np.minimum(mind, [dist(p, pool[i]) for p in pool])
    return chosen
