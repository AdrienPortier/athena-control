"""Objectif paramétré par le joueur ω (PLAN_V3 §3).

Un résultat de partie (dict de `optimise.run`) donne un vecteur de faits `y` ; ω définit ce qui compte comme réussite :
pays joué, buts ordonnés (chacun = un ensemble de pays à faire capituler, crédit au joueur ou à ses alliés), échéance,
survie exigée, et un ordre lexicographique de départage. J(π;ω) = probabilité (sur les graines) d'atteindre tous les buts à temps.
Une même base de parties sert tous les ω : on ne rejoue rien pour changer d'objectif.
"""
from __future__ import annotations

import datetime as dt
from dataclasses import dataclass, field

from . import evaluation as E


@dataclass(frozen=True)
class Goal:
    name: str
    targets: tuple[str, ...]          # tous doivent capituler (avec crédit) ; la date du but = la plus tardive

    @staticmethod
    def of(name, *targets):
        return Goal(name, tuple(targets))


@dataclass(frozen=True)
class Omega:
    country: str = "GER"
    goals: tuple[Goal, ...] = (Goal.of("Europe de l'Ouest", "FRA"), Goal.of("Royaume-Uni", "ENG"), Goal.of("URSS", "SOV"))
    deadline: str = "1948-01-01"      # exclusive
    ordered: bool = False             # True : chaque but doit être atteint après le précédent
    require_survival: bool = True
    tie_breaks: tuple[str, ...] = ("survival", "earlier", "casualties", "factory_days")

    def with_(self, **kw) -> "Omega":
        return Omega(**{**self.__dict__, **kw})


def omega_default() -> Omega:
    return Omega()


def outcome_vector(result: dict, omega: Omega) -> dict:
    """Faits d'une partie relatifs à ω : date d'atteinte de chaque but (ou None), survie, coûts."""
    dl = dt.date.fromisoformat(omega.deadline)
    cap: dict[str, dt.date] = {}
    survived = bool(result.get("survived", result.get("objective", {}).get("survived", True)))
    for ev in result.get("capitulations", []):
        d = dt.date.fromisoformat(ev["date"]) if isinstance(ev["date"], str) else ev["date"]
        if ev["loser"] == omega.country:
            survived = False
        if ev.get("credited", False) and d < dl:
            cap[ev["loser"]] = min(d, cap.get(ev["loser"], d))
    times = []
    prev = None
    for g in omega.goals:
        if all(t in cap for t in g.targets):
            t = max(cap[x] for x in g.targets)
            if omega.ordered and prev is not None and t < prev:
                t = None
        else:
            t = None
        times.append(t)
        prev = t if t is not None else prev
    costs = result.get("costs", {})
    return {"goal_dates": times, "survived": survived,
            "casualties": costs.get("german_casualties"), "factory_days": costs.get("industrial_factory_days")}


def reached(y: dict, omega: Omega) -> bool:
    ok = all(t is not None for t in y["goal_dates"])
    return ok and (y["survived"] or not omega.require_survival)


def completion_date(y: dict) -> dt.date | None:
    return max(y["goal_dates"]) if all(t is not None for t in y["goal_dates"]) else None


def J_hat(results, omega: Omega, alpha: float = 0.05):
    """(p̂, borne basse, borne haute) : part des parties qui atteignent tous les buts à temps (Wilson)."""
    ys = [outcome_vector(r, omega) for r in results]
    k = sum(reached(y, omega) for y in ys)
    return E.wilson(k, len(ys), alpha)


def lexicographic_key(results, omega: Omega) -> tuple:
    """Clé de classement : J d'abord, puis les départages de ω (survie, date moyenne plus tôt, pertes, coût industriel)."""
    ys = [outcome_vector(r, omega) for r in results]
    n = len(ys)
    wins = [y for y in ys if reached(y, omega)]
    key = [len(wins) / n]
    for tb in omega.tie_breaks:
        if tb == "survival":
            key.append(sum(y["survived"] for y in ys) / n)
        elif tb == "earlier":
            dl = dt.date.fromisoformat(omega.deadline).toordinal()
            key.append(-(sum(completion_date(y).toordinal() for y in wins) / len(wins)) if wins else -dl)
        elif tb == "casualties":
            key.append(-sum((y["casualties"] or 0.0) for y in ys) / n)
        elif tb == "factory_days":
            key.append(-sum((y["factory_days"] or 0.0) for y in ys) / n)
    return tuple(key)


def omega_score(omega: Omega):
    """Score d'une partie dans [0,1] pour l'optimiseur : `score_fn` compatible avec `AthenaProblem`.

    Proxy lisse de J (qui est binaire par partie) : fraction des buts atteints à temps (0,8), plus 0,2 si tous le sont,
    modulé par l'avance sur l'échéance ; 0 si la survie exigée est perdue. La moyenne sur les graines estime J en
    récompensant les progrès partiels, ce qui évite un paysage plat ; le CLASSEMENT final se fait sur J (lexicographic_key),
    jamais sur ce proxy.
    """
    t0 = dt.date(1936, 1, 1).toordinal()
    dl = dt.date.fromisoformat(omega.deadline).toordinal()

    def score(result: dict) -> float:
        y = outcome_vector(result, omega)
        if omega.require_survival and not y["survived"]:
            return 0.0
        n = max(1, len(y["goal_dates"]))
        got = sum(t is not None for t in y["goal_dates"])
        s = 0.8 * got / n
        if got == n:
            s += 0.2 * (dl - completion_date(y).toordinal()) / max(1, dl - t0)
        return max(0.0, min(1.0, s))

    return score
