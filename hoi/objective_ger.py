"""Objectif du joueur (lot A1 de PLAN_V8) : interface générique et objectif composite de l'Allemagne.

Papier : « The objective for Germany » (Z_GER) et « Value » J(θ;ω) = (1−η)·E[Z] + η·CVaR_α(Z).

    Z_GER = 0,10·C_tree + 0,45·C_maj + χ_paix·(0,20 + 0,10·ς) + 0,15·Q      (0 si l'Allemagne capitule)

Les poids valent 0,10 + 0,45 + 0,30 + 0,15 = 1 et chaque facteur est dans [0, 1] : Z est dans [0, 1] sans
troncature. Les facteurs sont bornés un par un à l'entrée (les attributs extraits du moteur peuvent déborder de
quelques pourcents) ; il n'y a plus de min(1, …) sur la somme.

Contraintes de PLAN_V8 §7.1 respectées : l'objectif est une instance d'une interface (C-1), le pays est un paramètre
(C-2), aucune autre partie du code n'a besoin de savoir qu'il s'agit de l'Allemagne.
"""
from __future__ import annotations

import datetime as dt
import math
from dataclasses import dataclass

from .value_learner import campaign_quality, major_conquest_score

EPOCH = dt.date(1936, 1, 1)
MONTH = 30.4375                      # jours par mois, comme dans continuous_tree._compute_z


def _unit(v: float) -> float:
    """Borne un facteur à [0, 1] (les données extraites peuvent déborder légèrement)."""
    return 0.0 if v < 0.0 else 1.0 if v > 1.0 else float(v)


def mean_cvar(scores, eta: float = 0.30, alpha: float = 0.25) -> float:
    """J = (1−η)·moyenne + η·CVaR_α, CVaR_α = moyenne des ⌈α·n⌉ plus mauvais scores (Rockafellar–Uryasev)."""
    xs = sorted(float(s) for s in scores)
    if not xs:
        raise ValueError("aucun score")
    k = max(1, int(math.ceil(alpha * len(xs) - 1e-12)))
    return (1 - eta) * sum(xs) / len(xs) + eta * sum(xs[:k]) / k


@dataclass(frozen=True)
class Objective:
    """Interface : un objectif donne un score Z ∈ [0, 1] à une partie et une valeur J à un ensemble de scores."""
    name: str
    country: str
    deadline: str                    # date exclusive, ISO
    eta: float = 0.30
    alpha: float = 0.25

    def score_features(self, final_x: dict, survived: bool, peace_month, end_month: float) -> float:
        raise NotImplementedError

    def required_majors(self) -> tuple[str, ...]:
        return ()

    def outcome(self, eng, end: dt.date) -> dict:
        """Fait observable d'une partie terminée (ou arrêtée à `end`) : survie, faits finaux, mois de paix totale."""
        from . import athena_v2
        w, tag = eng.w, self.country
        survived = not w.countries[tag].capitulated and bool(w.owned.get(tag))
        caps = {loser: d.isoformat() for d, loser, _ in eng.capitulations}
        final_x = athena_v2.extract_state_features(w, eng.theatre, tag)
        end_month = (end - EPOCH).days / MONTH
        peace_month = None
        req = self.required_majors()
        if survived and req and not w.enemies(tag):
            if all((t in caps) or (not w.exists(t)) or w.countries[t].capitulated for t in req):
                peace_month = (w.date - EPOCH).days / MONTH
        return dict(survived=survived, final_x=final_x, peace_month=peace_month, end_month=end_month, capitulations=caps)

    def score(self, eng, end: dt.date | None = None) -> float:
        end = end or dt.date.fromisoformat(self.deadline)
        o = self.outcome(eng, end)
        return self.score_features(o["final_x"], o["survived"], o["peace_month"], o["end_month"])

    def value(self, scores) -> float:
        return mean_cvar(scores, self.eta, self.alpha)


@dataclass(frozen=True)
class ObjectiveGer(Objective):
    """Z_GER du papier : conquêtes de l'arbre de focus, majeures capitulées, paix totale avec bonus de rapidité, qualité."""
    name: str = "GER"
    country: str = "GER"
    deadline: str = "1946-01-01"     # résultat final ; 1944-01-01 pour les essais de méthode (décision du 2026-12-08)
    war_start_month: float = 44.0    # septembre 1939
    peace_base: float = 0.20
    peace_speed_weight: float = 0.10

    def required_majors(self) -> tuple[str, ...]:
        return ("POL", "FRA", "ENG", "SOV")

    def speed(self, peace_month, end_month: float) -> float:
        """ς ∈ [0, 1] : décroît avec la date de la paix totale (1 si paix à l'ouverture de la guerre, 0 à l'échéance)."""
        if peace_month is None:
            return 0.0
        span = max(12.0, float(end_month) - float(self.war_start_month))
        return _unit((float(end_month) - float(peace_month)) / span)

    def score_features(self, final_x: dict, survived: bool, peace_month, end_month: float) -> float:
        if not survived:
            return 0.0
        c_tree = _unit(final_x.get("focus_tree_conquest", 0.0))
        c_maj = _unit(major_conquest_score(final_x, tag=self.country))
        q = _unit(campaign_quality(final_x))
        z = 0.10 * c_tree + 0.45 * c_maj + 0.15 * q
        if peace_month is not None:                              # χ_paix = 1
            z += self.peace_base + self.peace_speed_weight * self.speed(peace_month, end_month)
        return float(z)


# Registre des objectifs (PLAN_V8 lot X1 en ajoutera d'autres)
OBJECTIVES: dict[str, Objective] = {"GER": ObjectiveGer()}


def get(name: str = "GER", **overrides) -> Objective:
    """Objectif enregistré, avec champs remplacés (par exemple deadline='1944-01-01' pour un essai de méthode)."""
    from dataclasses import replace
    return replace(OBJECTIVES[name], **overrides) if overrides else OBJECTIVES[name]
