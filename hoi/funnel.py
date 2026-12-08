"""Entonnoir de recherche (lot S1 de PLAN_V8) : méthode de recherche à interface commune, indépendante du moteur.

    search(evaluate, candidates, schedule, book, objective) -> Result

`evaluate(u, seed, level)` renvoie le score Z ∈ [0,1] d'une partie jouée avec la politique u, la graine `seed`, au niveau de
fidélité `level` (par exemple un horizon plus court aux premières passes). Le moteur n'est donc pas importé ici : les tests
utilisent une fonction jouet, la campagne réelle branche `athena_v2` (porte GD, accord de l'utilisateur requis).

Passes (`Pass`) : à chaque passe on évalue chaque survivant sur `n_seeds` graines FRAÎCHES (rôle « select » du carnet, jamais
réutilisées d'une passe à l'autre), on calcule la valeur J = (1−η)·moyenne + η·CVaR_α (objectif), on garde les `keep` meilleurs.
Graines communes entre candidats d'une même passe (différences appariées, variance réduite). La dernière passe peut être jouée au
rôle « select » ; l'estimation rapportée du vainqueur est faite à part, sur des graines « test » (jamais vues), avec intervalle de
Hoeffding. Arrêt : budget épuisé, un seul survivant, ou stagnation (la meilleure valeur ne gagne pas plus de `stall_eps`).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, Sequence

import numpy as np

from . import stats_tools as st
from .objective_ger import Objective
from .seed_roles import SeedBook


@dataclass(frozen=True)
class Pass:
    level: int          # niveau de fidélité transmis à `evaluate`
    n_seeds: int        # graines fraîches par candidat
    keep: int           # survivants


@dataclass
class Result:
    winner: int                         # indice dans la liste de candidats d'origine
    winner_value: float                 # J mesurée sur les graines « test »
    ci: tuple[float, float]             # intervalle de Hoeffding de la moyenne « test » (niveau 1−δ)
    history: list[dict] = field(default_factory=list)
    games: int = 0
    stopped: str = "schedule"           # schedule | single | stall | budget


def search(evaluate: Callable[[Sequence[float], int, int], float], candidates: Sequence[Sequence[float]], schedule: Sequence[Pass],
           book: SeedBook, objective: Objective, n_test: int = 16, final_level: int | None = None, delta: float = 0.05,
           stall_eps: float = 0.0, budget_games: int | None = None, evaluate_many: Callable | None = None) -> Result:
    alive = list(range(len(candidates)))
    games, hist, stopped = 0, [], "schedule"
    best_prev = -np.inf
    for k, p in enumerate(schedule):
        if len(alive) == 1:
            stopped = "single"
            break
        cost = len(alive) * p.n_seeds
        if budget_games is not None and games + cost + n_test > budget_games:
            stopped = "budget"
            break
        seeds = book.draw("select", p.n_seeds, f"passe {k} niveau {p.level}")
        book.require("select", seeds, "entonnoir")
        if evaluate_many is not None:                                                         # évaluation par lot (parallèle) : liste de (u, graine, niveau)
            jobs = [(candidates[i], s, p.level) for i in alive for s in seeds]
            flat = evaluate_many(jobs)
            scores = {i: list(flat[n * len(seeds):(n + 1) * len(seeds)]) for n, i in enumerate(alive)}
        else:
            scores = {i: [evaluate(candidates[i], s, p.level) for s in seeds] for i in alive}      # mêmes graines pour tous
        games += cost
        vals = {i: objective.value(scores[i]) for i in alive}
        order = sorted(alive, key=lambda i: (-vals[i], i))
        kept = order[:max(1, p.keep)]
        hist.append(dict(pass_=k, level=p.level, n_seeds=p.n_seeds, seeds=list(seeds), alive=list(alive), values={i: vals[i] for i in alive}, kept=kept))
        alive = kept
        top = vals[order[0]]
        if stall_eps > 0 and k > 0 and top - best_prev <= stall_eps and p.level == schedule[k - 1].level:
            stopped = "stall"
            break
        best_prev = top
    winner = alive[0]
    lvl = final_level if final_level is not None else (schedule[-1].level if schedule else 0)
    tseeds = book.draw("test", n_test, "estimation finale du vainqueur de l'entonnoir")
    book.require("test", tseeds, "estimation finale")
    tscores = evaluate_many([(candidates[winner], s, lvl) for s in tseeds]) if evaluate_many is not None else [evaluate(candidates[winner], s, lvl) for s in tseeds]
    games += n_test
    half = st.hoeffding_accuracy(n_test, delta)
    mean = float(np.mean(tscores))
    return Result(winner=winner, winner_value=objective.value(tscores), ci=(max(0.0, mean - half), min(1.0, mean + half)), history=hist, games=games, stopped=stopped)
