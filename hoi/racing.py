"""Noyau de convergence (PLAN_V3 §4 bis, §13 énoncés 4, 9, 10) : sélection par élimination successive,
ensemble ε-bon estimé, recherche CEM avec redémarrages indépendants, banc d'optima plantés.

Le noyau ne connaît pas Athena : un « bras » est n'importe quel objet hachable ou vecteur, et
`evaluate(arm, seed) -> float ∈ [0,1]` est fournie par l'appelant (graines communes entre bras).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Callable, Sequence

import numpy as np

from .evaluation import z_two_sided

# -- élimination successive -------------------------------------------------------------


@dataclass
class RaceResult:
    scores: dict[int, list[float]]           # indice de bras -> scores sur les graines utilisées
    alive: list[int]                          # bras survivants du dernier tour
    n_evals: int
    rounds: list[dict] = field(default_factory=list)

    def mean(self, i: int) -> float:
        return float(np.mean(self.scores[i]))


def successive_halving(arms: Sequence, evaluate: Callable, seeds: Sequence[int],
                       schedule: Sequence[tuple[float, int]] = ((0.25, 2), (0.25, 6), (1.0, 16))) -> RaceResult:
    """Chaque tour : évaluer les survivants sur les `n` premières graines (appariées entre bras),
    conserver la fraction `keep` la mieux classée. Les scores de graines déjà jouées sont réutilisés."""
    alive = list(range(len(arms)))
    scores: dict[int, list[float]] = {i: [] for i in alive}
    n_evals, rounds = 0, []
    for keep, n_seeds in schedule:
        n_seeds = min(n_seeds, len(seeds))
        for i in alive:
            for s in seeds[len(scores[i]):n_seeds]:
                scores[i].append(float(evaluate(arms[i], s)))
                n_evals += 1
        order = sorted(alive, key=lambda i: -np.mean(scores[i]))
        k = max(1, int(math.ceil(keep * len(alive))))
        rounds.append({"n_seeds": n_seeds, "n_in": len(alive), "n_kept": k})
        alive = order[:k]
    return RaceResult(scores, alive, n_evals, rounds)


def near_optimal_set(scores: dict[int, list[float]], eps: float = 0.0, alpha: float = 0.05) -> dict:
    """Ensemble Ŝ des bras compatibles avec le meilleur à ε près (identification de bras ε-bons).
    Intervalle normal bilatéral à α/K (Bonferroni sur K bras). Ŝ = {i : UCB_i ≥ max_j LCB_j − ε}.
    Si le vrai optimum est dans les bras évalués, il est dans Ŝ avec probabilité ≥ 1−α (asymptotique)."""
    ids = list(scores)
    K = len(ids)
    z = z_two_sided(alpha / max(K, 1))
    mu = {i: float(np.mean(scores[i])) for i in ids}
    se = {i: (float(np.std(scores[i], ddof=1)) / math.sqrt(len(scores[i])) if len(scores[i]) > 1 else 0.5) for i in ids}
    lcb = {i: mu[i] - z * max(se[i], 1e-9) for i in ids}
    ucb = {i: mu[i] + z * max(se[i], 1e-9) for i in ids}
    best_lcb = max(lcb.values())
    s_hat = [i for i in ids if ucb[i] >= best_lcb - eps]
    return {"set": sorted(s_hat, key=lambda i: -mu[i]), "mean": mu, "lcb": lcb, "ucb": ucb,
            "best": max(ids, key=lambda i: mu[i])}


# -- banc d'optima plantés --------------------------------------------------------------


@dataclass
class PlantedBench:
    """Paysage J(x) ∈ [0,1] sur [0,1]^d : un optimum global planté + des optima locaux leurres.
    L'évaluation est un tirage binaire 1[u_s < J(x)] avec u_s commun à tous les bras (graines communes)."""
    dim: int = 6
    n_decoys: int = 4
    seed: int = 0
    centers: np.ndarray = field(init=False)
    heights: np.ndarray = field(init=False)
    widths: np.ndarray = field(init=False)

    def __post_init__(self):
        rng = np.random.default_rng(self.seed)
        k = 1 + self.n_decoys
        self.centers = rng.random((k, self.dim))
        self.heights = np.concatenate([[0.85], rng.uniform(0.45, 0.65, self.n_decoys)])
        # optimum global étroit, leurres larges : un hill-climb naïf tombe dans un leurre
        self.widths = np.concatenate([[0.12], rng.uniform(0.25, 0.4, self.n_decoys)])

    @property
    def optimum(self) -> np.ndarray:
        return self.centers[0]

    def J(self, x) -> float:
        x = np.asarray(x, float)
        d2 = ((self.centers - x) ** 2).sum(axis=1)
        return float((self.heights * np.exp(-d2 / (2 * self.widths ** 2))).max())

    def evaluate(self, x, seed: int) -> float:
        u = np.random.default_rng(seed).random()
        return 1.0 if u < self.J(x) else 0.0


# -- CEM avec redémarrages ----------------------------------------------------------------


@dataclass
class CEMRun:
    best_x: np.ndarray
    best_J_est: float
    curve: list[float]        # meilleur score estimé après chaque génération (anytime)
    n_evals: int
    mu_path: list = field(default_factory=list)  # centre de la loi q_t à chaque génération


def cem(bench_eval: Callable, dim: int, seeds: Sequence[int], generations: int = 15, pop: int = 40,
        elite_frac: float = 0.2, n_seeds: int = 8, rng_seed: int = 0, noise_floor: float = 0.04,
        init_sd: float = 0.35, progress=None) -> CEMRun:
    """Cross-entropy method : N(μ, diag σ²) sur [0,1]^d, ré-ajusté sur l'élite. `noise_floor` (L4)
    maintient une variance minimale pour sortir des plateaux. Renouvellement des graines (O2) :
    chaque génération utilise une fenêtre glissante différente du jeu de graines."""
    rng = np.random.default_rng(rng_seed)
    mu, sd = np.full(dim, 0.5), np.full(dim, init_sd)
    curve, best_x, best, n_ev, mu_path = [], mu.copy(), -1.0, 0, []
    for g in range(generations):
        pts = np.clip(rng.normal(mu, sd, size=(pop, dim)), 0, 1)
        off = (g * n_seeds) % max(len(seeds) - n_seeds, 1)
        win = seeds[off:off + n_seeds]
        sc = np.array([np.mean([bench_eval(x, s) for s in win]) for x in pts])
        n_ev += pop * len(win)
        order = np.argsort(-sc)
        k = max(2, int(elite_frac * pop))
        el = pts[order[:k]]
        mu, sd = el.mean(axis=0), np.maximum(el.std(axis=0), noise_floor)
        if sc[order[0]] > best:
            best, best_x = float(sc[order[0]]), pts[order[0]].copy()
        curve.append(best)
        mu_path.append(mu.copy())
        if progress is not None:
            progress.step(note=f"génération {g + 1}")
    return CEMRun(best_x, best, curve, n_ev, mu_path)


def independent_restarts(bench_eval: Callable, dim: int, seeds: Sequence[int], r: int = 4,
                         **kw) -> list[CEMRun]:
    """L1 : r exécutions indépendantes (graines de recherche différentes)."""
    return [cem(bench_eval, dim, seeds, rng_seed=1000 + j, **kw) for j in range(r)]


def restarts_overlap(runs: Sequence[CEMRun], tol: float) -> float:
    """Part des paires de redémarrages dont les meilleurs points sont à distance ≤ tol (preuve de convergence)."""
    pairs = [(a, b) for i, a in enumerate(runs) for b in runs[i + 1:]]
    if not pairs:
        return 1.0
    return float(np.mean([np.linalg.norm(a.best_x - b.best_x) <= tol for a, b in pairs]))


def hit_probability(p_basin: float, r: int) -> float:
    """§13 énoncé 10 : probabilité qu'au moins un des r redémarrages entre dans le bassin : 1 − (1−p)^r."""
    return 1.0 - (1.0 - p_basin) ** r
