"""Générateurs de candidats de l'entonnoir (lot S4 de PLAN_V8) : hypercube latin, entropie croisée, MAP-Elites.

Interface commune (sur le cube unité [0,1]^dim, soit les 42 coordonnées décodées par `athena_v2.unit_point_to_strategy`) :
    gen.ask(n) -> tableau (n, dim) de candidats ; gen.tell(points, valeurs) met la loi interne à jour.
Les valeurs sont des J estimées ailleurs (entonnoir) ; ces classes ne jouent aucune partie et ne tirent que dans leur propre
flot aléatoire (graine du constructeur), jamais dans le carnet de graines des parties.
"""
from __future__ import annotations

from typing import Callable

import numpy as np


def lhs(n: int, dim: int, rng: np.random.Generator) -> np.ndarray:
    """Hypercube latin : dans chaque coordonnée, exactement un point par strate de largeur 1/n."""
    out = np.empty((n, dim))
    for j in range(dim):
        out[:, j] = (rng.permutation(n) + rng.uniform(size=n)) / n
    return out


class LatinHypercube:
    def __init__(self, dim: int, seed: int = 0):
        self.dim, self.rng = dim, np.random.default_rng(seed)

    def ask(self, n: int) -> np.ndarray:
        return lhs(n, self.dim, self.rng)

    def tell(self, points, values) -> None:
        pass


class CrossEntropy:
    """Entropie croisée : loi normale diagonale tronquée au cube, réajustée sur la fraction élite des points évalués."""

    def __init__(self, dim: int, elite_frac: float = 0.25, smooth: float = 0.7, sigma0: float = 0.3, sigma_min: float = 0.02, seed: int = 0):
        self.dim, self.elite_frac, self.smooth, self.sigma_min = dim, elite_frac, smooth, sigma_min
        self.mu, self.sigma = np.full(dim, 0.5), np.full(dim, sigma0)
        self.rng = np.random.default_rng(seed)

    def ask(self, n: int) -> np.ndarray:
        return np.clip(self.rng.normal(self.mu, self.sigma, size=(n, self.dim)), 0.0, 1.0)

    def tell(self, points, values) -> None:
        pts, v = np.asarray(points, float), np.asarray(values, float)
        k = max(2, int(np.ceil(self.elite_frac * len(v))))
        elite = pts[np.argsort(-v, kind="stable")[:k]]
        self.mu = self.smooth * elite.mean(axis=0) + (1 - self.smooth) * self.mu
        self.sigma = np.maximum(self.smooth * elite.std(axis=0) + (1 - self.smooth) * self.sigma, self.sigma_min)


class MapElites:
    """Archive de qualité-diversité : une cellule par descripteur discrétisé (`bins` par axe), on garde le meilleur de chaque cellule.
    `ask` mute des élites de l'archive (bruit gaussien) ; tant que l'archive est vide, il tire un hypercube latin."""

    def __init__(self, dim: int, descriptor: Callable[[np.ndarray], tuple], bins: int = 6, mutation: float = 0.12, seed: int = 0):
        self.dim, self.descriptor, self.bins, self.mutation = dim, descriptor, bins, mutation
        self.rng = np.random.default_rng(seed)
        self.archive: dict[tuple, tuple[float, np.ndarray]] = {}

    def cell(self, u) -> tuple:
        return tuple(int(min(self.bins - 1, max(0.0, float(x)) * self.bins)) for x in self.descriptor(np.asarray(u)))

    def ask(self, n: int) -> np.ndarray:
        if not self.archive:
            return lhs(n, self.dim, self.rng)
        elites = [p for _, p in self.archive.values()]
        out = np.empty((n, self.dim))
        for i in range(n):
            parent = elites[int(self.rng.integers(len(elites)))]
            out[i] = np.clip(parent + self.rng.normal(0.0, self.mutation, self.dim), 0.0, 1.0)
        return out

    def tell(self, points, values) -> None:
        for u, v in zip(np.asarray(points, float), values):
            c = self.cell(u)
            if c not in self.archive or v > self.archive[c][0]:
                self.archive[c] = (float(v), u.copy())

    def coverage(self) -> float:
        return len(self.archive) / float(self.bins ** len(self.cell(np.full(self.dim, 0.5))))
