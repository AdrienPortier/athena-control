"""Jeu synthétique générique (boîte noire) pour tester la méthode complète en secondes, sans HOI4.

  f_H : le « jeu » ; partie = clip(J_H(u) + N(0, sd²), 0, 1) (score composite, comme l'objectif d'Athena), J_H connu analytiquement → perte exacte.
  f_A(·;ψ) : le simulateur, J_A(u;ψ), 3 paramètres de calibration ψ = (ψ1, ψ2, ψ3) :
      J(u;ψ) = 0.9 · exp( − Σ_i a_i(ψ) (u_i − c_i − (ψ3 − 1) d_i)² ),   a_i = α_i ψ1 (moitié A des coordonnées) ou α_i ψ2 (moitié B).
  J_H(u) = J(u;ψ*) + ν · bump(u)     (ν = 0 : réalisable ; ν > 0 : erreur de modèle hors famille, |bump| ≤ 1).
Les politiques sont des dictionnaires {x0..x_{D-1}} ∈ [0,1]^D, avec des créneaux synthétiques pour la métrique du schéma.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
from scipy.optimize import minimize

from . import schema as S

KEYS = ("p1", "p2", "p3")


@dataclass
class Synthetic:
    D: int = 6
    star: tuple = (1.5, 0.6, 1.8)
    sd: float = 0.15
    nu: float = 0.0
    seed: int = 0
    alpha: np.ndarray = field(init=False)
    c: np.ndarray = field(init=False)
    d: np.ndarray = field(init=False)
    w: np.ndarray = field(init=False)
    slots: list = field(init=False)

    def __post_init__(self):
        r = np.random.default_rng(10_000 + self.seed)
        self.alpha = r.uniform(1.0, 4.0, self.D)
        self.c = r.uniform(0.25, 0.75, self.D)
        self.d = r.choice([-1, 1], self.D) * r.uniform(0.25, 0.4, self.D)
        self.w = r.normal(size=self.D)
        self.slots = [S.Slot(f"x{i}", "real", (0.0, 1.0), 0.5, "synthetic") for i in range(self.D)]

    # -- valeurs exactes -------------------------------------------------------------------------------------------------
    def vec(self, p):
        return np.array([p[f"x{i}"] for i in range(self.D)], float)

    def pol(self, u):
        return {f"x{i}": float(x) for i, x in enumerate(np.clip(u, 0, 1))}

    def j_family(self, u, psi):
        u = np.asarray(u, float)
        a = self.alpha * np.where(np.arange(self.D) < self.D // 2, psi[0], psi[1])
        z = u - self.c - (psi[2] - 1.0) * self.d
        return 0.9 * np.exp(-np.sum(a * z * z, axis=-1) / self.D)

    def jh_u(self, u):
        u = np.asarray(u, float)
        bump = np.sin(2 * np.pi * (u @ self.w) / max(1.0, np.abs(self.w).sum()) * 2.0) if self.nu else 0.0
        return np.clip(self.j_family(u, self.star) + self.nu * bump, 0.0, 1.0)

    def jh(self, p):
        return float(self.jh_u(self.vec(p)))

    def ja(self, p, psi):
        ps = [psi[k] for k in KEYS] if isinstance(psi, dict) else psi
        return float(self.j_family(self.vec(p), ps))

    # -- parties et optimisation ---------------------------------------------------------------------------------------------
    def play(self, p, seeds):
        q = self.jh(p)
        return [float(np.clip(q + self.sd * np.random.default_rng(int(s)).normal(), 0.0, 1.0)) for s in seeds]

    def optimum(self, f, starts=24, rng_seed=0):
        """maximum de f sur [0,1]^D (multi-départs, L-BFGS-B) : renvoie (valeur, u)."""
        r = np.random.default_rng(rng_seed)
        best = (-np.inf, None)
        for u0 in r.uniform(size=(starts, self.D)):
            o = minimize(lambda u: -float(f(u)), u0, bounds=[(0, 1)] * self.D, method="L-BFGS-B")
            if -o.fun > best[0]:
                best = (-o.fun, o.x)
        return best

    def true_optimum(self):
        return self.optimum(self.jh_u)[0]


@dataclass
class SyntheticHard(Synthetic):
    """Banc difficile : le jeu a un second mode et une interaction que le simulateur n'a pas, une erreur de modèle non lisse,
    un bruit qui dépend de la politique ; le simulateur dépend de ψ de façon non linéaire (ψ1², ψ2^1.5, tanh pour le décalage)."""
    c2: np.ndarray = field(init=False)

    def __post_init__(self):
        super().__post_init__()
        r = np.random.default_rng(20_000 + self.seed)
        self.c2 = r.uniform(0.1, 0.9, self.D)

    def j_family(self, u, psi):
        u = np.asarray(u, float)
        a = self.alpha * np.where(np.arange(self.D) < self.D // 2, psi[0] ** 2, psi[1] ** 1.5)
        z = u - self.c - 1.2 * np.tanh(psi[2] - 1.0) * self.d
        return 0.9 * np.exp(-np.sum(a * z * z, axis=-1) / self.D)

    def jh_u(self, u):
        u = np.asarray(u, float)
        base = self.j_family(u, self.star)
        mode2 = 0.5 * np.exp(-8.0 * np.sum((u - self.c2) ** 2, axis=-1) / self.D)
        inter = 0.06 * np.sin(3.0 * u[..., 0] * u[..., 1])
        saw = ((u @ self.w) * 3.0) % 1.0 - 0.5                      # dent de scie : non lisse
        return np.clip(base + mode2 * (base < 0.6) + inter + self.nu * 2 * saw, 0.0, 1.0)

    def play(self, p, seeds):
        q = self.jh(p)
        sd = self.sd * (0.5 + (1.0 - q))
        return [float(np.clip(q + sd * np.random.default_rng(int(s)).normal(), 0.0, 1.0)) for s in seeds]
