"""Objectif défensif : tenir jusqu'à une date et garder son territoire (premier pays : la France).

    Z = 0,40·H + 1{pas de capitulation}·(0,40·K + 0,20·Q)  ∈ [0, 1]

H : part de la période [début de guerre, échéance] pendant laquelle le pays n'a pas capitulé ;
K : part des provinces nationales de départ encore contrôlées ; Q : `value_learner.campaign_quality`.
Une partie perdue vaut moins de 0,40 et croît avec la date de chute : sans cela, toutes les stratégies qui
perdent auraient le même score et la recherche n'aurait aucun signal. Toute partie tenue vaut au moins 0,40.
"""
from __future__ import annotations

import datetime as dt
from dataclasses import dataclass

from .objective_ger import OBJECTIVES, Objective, _unit
from .value_learner import campaign_quality

W_HOLD, W_LAND, W_STATE = 0.40, 0.40, 0.20


def core_provinces(w, tag: str) -> frozenset:
    """Provinces nationales possédées au départ ; à appeler avant le premier jour."""
    return frozenset(p for s in w.owned.get(tag, ()) if tag in w.states[s].cores for p in w.states[s].provinces)


@dataclass(frozen=True)
class ObjectiveHold(Objective):
    name: str = "FRA"
    country: str = "FRA"
    deadline: str = "1942-01-01"     # exclusive
    war_start: str = "1939-09-01"

    def hold_share(self, fall: dt.date | None) -> float:
        a, b = dt.date.fromisoformat(self.war_start), dt.date.fromisoformat(self.deadline)
        return 1.0 if fall is None else _unit((fall - a).days / (b - a).days)

    def score_hold(self, fall: dt.date | None, kept: float, final_x: dict) -> float:
        z = W_HOLD * self.hold_share(fall)
        if fall is None:
            z += W_LAND * _unit(kept) + W_STATE * _unit(campaign_quality(final_x))
        return float(z)

    def score_features(self, final_x, survived, peace_month, end_month):
        raise TypeError("l'objectif défensif dépend de la date de chute : utiliser score_hold ou hold_run.play")


OBJECTIVES["FRA"] = ObjectiveHold()
