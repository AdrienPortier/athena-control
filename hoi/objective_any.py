"""Objectif à score quelconque : Z est une fonction libre de la partie, à valeurs dans [0, 1] (papier, « Objective and value »).

    obj = ObjectiveAny("FRA", "FRA", "1942-01-01", score=lambda y: float(y["fall"] is None))      # J = probabilité de tenir

La fonction reçoit les faits observables d'une partie : `fall` (date de capitulation ou None), `kept` (part des provinces nationales
gardée), `survived`, `capitulations` et `final_x` (attributs de l'état final). `from_preferences` construit Z à partir
des réponses du joueur : pour chaque issue repère, la probabilité p qui le rend indifférent entre cette issue certaine et une loterie donnant
la meilleure issue avec probabilité p et la pire sinon."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

from .objective_ger import Objective


@dataclass(frozen=True)
class ObjectiveAny(Objective):
    eta: float = 0.0
    score: Callable[[dict], float] = None          # type: ignore[assignment]

    def of(self, facts: dict) -> float:
        z = float(self.score(facts))
        if not 0.0 <= z <= 1.0:
            raise ValueError(f"score {z} hors de [0, 1] : ramener le score à [0, 1] par une application affine croissante")
        return z


def from_preferences(fact: Callable[[dict], float], answers: dict[float, float]) -> Callable[[dict], float]:
    """Z interpolé linéairement entre les réponses {valeur du fait: probabilité d'indifférence}, constant au-delà."""
    points = sorted(answers.items())
    if len(points) < 2 or any(not 0.0 <= p <= 1.0 for _, p in points):
        raise ValueError("il faut au moins deux réponses, toutes dans [0, 1]")

    def score(y: dict) -> float:
        x = float(fact(y))
        if x <= points[0][0]:
            return points[0][1]
        for (a, p), (b, q) in zip(points, points[1:]):
            if x <= b:
                return p + (q - p) * (x - a) / (b - a)
        return points[-1][1]
    return score
