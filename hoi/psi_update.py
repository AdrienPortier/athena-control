"""Procédure « Computation of ψ̂_{k+1} » du papier (§ psiupdate), générique : modèle affine local, critère du pire cas, région de confiance,
vérification par re-simulation.

    ja_many(policies, psi) -> liste de J_A(a ; ψ)      (Athena, mêmes graines pour tous les ψ)

1. plan : x0 et x0 ± h e_j (2|J|+1 points) ;  2. simuler chaque audit à chaque point ;  3. modèle affine par audit (moindres carrés) ;
4. résoudre min_d max_a |Ĵ_H(a) − modèle| sous ‖d‖∞ ≤ ρ et les bornes de ψ : c'est un programme linéaire (exact pour un modèle affine) ;
5. vérifier : re-simuler tous les audits en ψ̂ ; si l'écart vrai max_a |Ĵ_H − J_A(a;ψ̂)| ne baisse pas, réduire ρ de moitié et recommencer.
"""
from __future__ import annotations

from typing import Callable, Sequence

import numpy as np
from scipy.optimize import linprog


def audited_residual(jh: Sequence[float], ja: Sequence[float]) -> float:
    return float(np.max(np.abs(np.asarray(jh, float) - np.asarray(ja, float))))


def affine_minimax(audits: Sequence[dict], jh: Sequence[float], psi: dict, ja_many: Callable, keys: Sequence[str],
                   bounds: tuple = (0.5, 2.0), h: float = 0.15, rho: float = 0.3, max_halvings: int = 4) -> tuple[dict, dict]:
    """Renvoie (ψ̂_{k+1}, info). `info` : écart vrai avant/après, rayon utilisé, nombre de simulations d'Athena."""
    x0 = np.array([psi[k] for k in keys], float)
    m = len(keys)
    jh = np.asarray(jh, float)
    design = [x0] + [x0 + s * h * np.eye(m)[j] for j in range(m) for s in (1.0, -1.0)]
    vals = np.array([ja_many(audits, dict(zip(keys, x))) for x in design]).T          # (audits, 2m+1)
    A = np.c_[np.ones(len(design)), np.array(design) - x0]
    coef = np.linalg.lstsq(A, vals.T, rcond=None)[0].T                                # (audits, 1+m) : c0 et pentes
    before = audited_residual(jh, vals[:, 0])
    n_sim = len(design) * len(audits)
    r = rho
    best, best_res = x0, before
    for _ in range(max_halvings + 1):
        lo = np.maximum(x0 - r, bounds[0]) - x0
        hi = np.minimum(x0 + r, bounds[1]) - x0
        # variables (d, t) ; minimiser t ; |jh_a − c0_a − C_a d| ≤ t
        c = np.r_[np.zeros(m), 1.0]
        Aub = np.r_[np.c_[-coef[:, 1:], -np.ones(len(jh))], np.c_[coef[:, 1:], -np.ones(len(jh))]]
        bub = np.r_[-(jh - coef[:, 0]), jh - coef[:, 0]]
        sol = linprog(c, A_ub=Aub, b_ub=bub, bounds=list(zip(lo, hi)) + [(0, None)], method="highs")
        cand = x0 + sol.x[:m] if sol.success else x0
        res = audited_residual(jh, ja_many(audits, dict(zip(keys, cand))))             # vérification : vraie re-simulation
        n_sim += len(audits)
        if res < best_res:
            best, best_res = cand, res
            break
        r /= 2.0
    info = dict(residual_before=before, residual_after=best_res, radius=r, n_sim=n_sim)
    return dict(zip(keys, map(float, best))), info


def affine_ridge(audits: Sequence[dict], jh: Sequence[float], psi: dict, ja_many: Callable, keys: Sequence[str],
                 bounds: tuple = (0.5, 2.0), h: float = 0.15, rho: float = 0.3, lam: float = 0.0, max_halvings: int = 4,
                 weights: Sequence[float] | None = None) -> tuple[dict, dict]:
    """Même procédure, critère des moindres carrés pénalisés (Déf. « Penalized calibration ») :
    min_ψ  Σ_a w_a (Ĵ_H(a) − modèle_a(ψ))² + λ‖ψ − 1‖²  sous ‖ψ − x0‖∞ ≤ ρ et les bornes ; programme quadratique (lsq_linear, exact).
    Vérification : la somme pondérée des carrés de la vraie re-simulation (pénalité comprise) doit baisser, sinon ρ est divisé par 2."""
    from scipy.optimize import lsq_linear
    x0 = np.array([psi[k] for k in keys], float)
    m = len(keys)
    jh = np.asarray(jh, float)
    w = np.ones(len(jh)) if weights is None else np.asarray(weights, float)
    sw = np.sqrt(w)
    design = [x0] + [x0 + s * h * np.eye(m)[j] for j in range(m) for s in (1.0, -1.0)]
    vals = np.array([ja_many(audits, dict(zip(keys, x))) for x in design]).T
    A = np.c_[np.ones(len(design)), np.array(design) - x0]
    coef = np.linalg.lstsq(A, vals.T, rcond=None)[0].T
    n_sim = len(design) * len(audits)

    def obj(x, ja):
        return float(np.sum(w * (jh - ja) ** 2) + lam * np.sum((x - 1.0) ** 2))

    before = obj(x0, vals[:, 0])
    best, best_obj, r = x0, before, rho
    for _ in range(max_halvings + 1):
        lo = np.maximum(x0 - r, bounds[0]) - x0
        hi = np.minimum(x0 + r, bounds[1]) - x0
        # variable d ; résidus (jh − c0 − C d) et pénalité sqrt(λ)(x0 + d − 1)
        M = np.r_[sw[:, None] * coef[:, 1:], np.sqrt(lam) * np.eye(m)]
        y = np.r_[sw * (jh - coef[:, 0]), -np.sqrt(lam) * (x0 - 1.0)]
        sol = lsq_linear(M, y, bounds=(lo, hi))
        cand = x0 + sol.x
        ja_c = np.asarray(ja_many(audits, dict(zip(keys, cand))), float)
        n_sim += len(audits)
        o = obj(cand, ja_c)
        if o < best_obj:
            best, best_obj = cand, o
            break
        r /= 2.0
    info = dict(objective_before=before, objective_after=best_obj, radius=r, n_sim=n_sim,
                residual_after=audited_residual(jh, ja_many(audits, dict(zip(keys, best)))))
    return dict(zip(keys, map(float, best))), info


def rank_discrepancy(j_h, j_a):
    """Écart de rang delta_rank = inf_{g croissante} max_a |J_H(a) - g(J_A(a))|.
    Forme fermée : la moitié de la plus grande inversion, max sur les couples (a, b) avec J_A(a) <= J_A(b) de (J_H(a) - J_H(b))^+ / 2.
    Invariant par tout changement croissant de l'échelle de J_A (décalage constant, facteur, déformation monotone) ; <= osc/2 <= max|J_H - J_A|."""
    import numpy as _np
    h = _np.asarray(j_h, float); a = _np.asarray(j_a, float)
    best = 0.0
    for i in range(len(a)):
        m = a[i] <= a
        if m.any():
            best = max(best, float((h[i] - h[m]).max()))
    return max(best, 0.0) / 2.0
