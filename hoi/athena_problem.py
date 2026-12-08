"""Adaptateur : la boucle (`hoi.loop`) sur le vrai moteur Athena.

Un bras est un vecteur de [0,1]^d (une coordonnée par dimension du profil de recherche du registre `hoi.choices`) ;
`evaluate(arm, seed)` décode la stratégie, joue le moteur jusqu'à `end` et renvoie un score dans [0,1].
Le score est un paramètre : par défaut une mesure de plomberie (usines totales à `end`, normalisées), PAS l'objectif
du joueur ω, qui exige l'horizon complet (voir `optimise.score`). À remplacer pour les vraies expériences.
"""
from __future__ import annotations

import datetime as dt
import random
from typing import Callable

from . import choices as C
from . import optimizer as opt


def factories_score(result: dict, scale: float = 200.0) -> float:
    s = result["series"][-1]
    return max(0.0, min(1.0, (s.get("civ", 0) + s.get("mil", 0) + s.get("dock", 0)) / scale))


class AthenaProblem:
    def __init__(self, profile: str = "compact_german", end: str = "1936-03-01",
                 score_fn: Callable[[dict], float] = factories_score, runner=None, historical: bool = True):
        self.space = C.search_space(profile)
        self.params = self.space.params
        self.dim = len(self.params)
        self.end, self.score_fn, self.historical = end, score_fn, historical
        if runner is None:
            from .optimise import run as runner
        self.runner = runner

    def raw(self, arm) -> dict:
        """[0,1]^d -> vecteur brut du SearchSpace."""
        out = {}
        for x, p in zip(arm, self.params):
            x = min(1.0, max(0.0, float(x)))
            if isinstance(p, opt.CategoricalParam):
                out[p.name] = p.choices[min(len(p.choices) - 1, int(x * len(p.choices)))]
            else:
                out[p.name] = p.low + x * (p.high - p.low)
        return out

    def strategy(self, arm) -> dict:
        return self.space.decode(self.raw(arm))

    def evaluate(self, arm, seed: int) -> float:
        res = self.runner((self.strategy(arm), seed, self.end, self.historical))
        return float(self.score_fn(res))

    def descriptor(self, arm) -> tuple:
        # cases de comportement : 1re dimension (économie) × dernière (date de guerre contre l'URSS)
        return (int(min(1, arm[0] * 2)), int(min(2, arm[-1] * 3)))
