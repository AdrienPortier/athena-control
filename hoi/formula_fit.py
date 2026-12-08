"""Découverte de formules inconnues (PLAN_BOUCLE_AUTONOME §E, lot V3-6, volet « ajustement parcimonieux »).

Ordre de préférence : lire la formule dans les fichiers du jeu > ajuster un modèle parcimonieux > régression
symbolique > réseau résiduel. Ce module couvre le deuxième échelon : régression parcimonieuse sur une bibliothèque de
termes (STLSQ, comme SINDy ; Brunton et al. 2016, référence à vérifier). Il renvoie une formule lisible, son erreur
hors échantillon, et refuse de conclure si l'erreur de validation est trop grande (aucune formule inventée).
"""
from __future__ import annotations

import itertools
from dataclasses import dataclass

import numpy as np


def library(X: np.ndarray, names: list[str], degree: int = 2, extras=("log", "sqrt", "inv")):
    """Colonnes candidates : 1, x_i, produits jusqu'au degré donné, et log/sqrt/inverse de chaque variable positive."""
    n, d = X.shape
    cols, labels = [np.ones(n)], ["1"]
    for k in range(1, degree + 1):
        for idx in itertools.combinations_with_replacement(range(d), k):
            cols.append(np.prod(X[:, idx], axis=1))
            labels.append("*".join(names[i] for i in idx))
    for i in range(d):
        x = X[:, i]
        if "log" in extras and np.all(x > 0):
            cols.append(np.log(x)); labels.append(f"log({names[i]})")
        if "sqrt" in extras and np.all(x >= 0):
            cols.append(np.sqrt(x)); labels.append(f"sqrt({names[i]})")
        if "inv" in extras and np.all(x > 0):
            cols.append(1.0 / x); labels.append(f"1/{names[i]}")
    return np.column_stack(cols), labels


def stlsq(A: np.ndarray, y: np.ndarray, threshold: float = 0.05, iters: int = 10, ridge: float = 1e-8):
    """Moindres carrés séquentiels à seuil : met à zéro les coefficients faibles puis réajuste les autres.
    Les colonnes sont normalisées pour que le seuil soit comparable entre termes."""
    scale = np.linalg.norm(A, axis=0)
    scale[scale == 0] = 1.0
    An = A / scale
    coef = np.linalg.lstsq(An.T @ An + ridge * np.eye(An.shape[1]), An.T @ y, rcond=None)[0]
    for _ in range(iters):
        small = np.abs(coef) < threshold * max(np.abs(coef).max(), 1e-12)
        coef[small] = 0.0
        big = ~small
        if not big.any():
            break
        coef[big] = np.linalg.lstsq(An[:, big], y, rcond=None)[0]
    return coef / scale


@dataclass
class FitResult:
    terms: dict[str, float]
    rmse_train: float
    rmse_val: float
    rel_val: float            # erreur de validation relative à l'écart-type de y
    accepted: bool
    note: str

    def formula(self) -> str:
        return " + ".join(f"{c:.4g}*{t}" if t != "1" else f"{c:.4g}" for t, c in self.terms.items()) or "0"


def fit(X: np.ndarray, y: np.ndarray, names: list[str], degree: int = 2, thresholds=(0.02, 0.05, 0.1, 0.2),
        val_fraction: float = 0.3, accept_rel_err: float = 0.15, seed: int = 0) -> FitResult:
    """Ajuste la formule la plus parcimonieuse dont l'erreur de validation est proche du meilleur seuil testé.
    Refuse (accepted=False) si l'erreur relative de validation dépasse `accept_rel_err`."""
    X, y = np.asarray(X, float), np.asarray(y, float)
    rng = np.random.default_rng(seed)
    idx = rng.permutation(len(y))
    nv = max(2, int(val_fraction * len(y)))
    va, tr = idx[:nv], idx[nv:]
    A, labels = library(X, names, degree)
    best = None
    cands = []
    for th in thresholds:
        coef = stlsq(A[tr], y[tr], th)
        rm_tr = float(np.sqrt(np.mean((A[tr] @ coef - y[tr]) ** 2)))
        rm_va = float(np.sqrt(np.mean((A[va] @ coef - y[va]) ** 2)))
        cands.append((th, coef, rm_tr, rm_va, int((coef != 0).sum())))
    min_val = min(c[3] for c in cands)
    ok = [c for c in cands if c[3] <= min_val * 1.10 + 1e-12]       # parcimonie : le moins de termes à ±10 % de l'erreur
    th, coef, rm_tr, rm_va, k = min(ok, key=lambda c: (c[4], c[3]))
    # réajustement final sur toutes les données avec le même support
    support = coef != 0
    final = np.zeros_like(coef)
    if support.any():
        final[support] = np.linalg.lstsq(A[:, support], y, rcond=None)[0]
    terms = {labels[i]: float(final[i]) for i in np.flatnonzero(support)}
    rel = rm_va / max(float(np.std(y)), 1e-12)
    return FitResult(terms, rm_tr, rm_va, rel, rel <= accept_rel_err,
                     "formule acceptée" if rel <= accept_rel_err else "refus : erreur de validation trop grande, formule non retenue")
