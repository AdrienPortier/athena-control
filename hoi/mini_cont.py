"""Petit jeu en temps quasi continu (pas dt = 0,05 sur T = 5) pour tester les dates de coupe aléatoires (Déf. randcut).
Même formule que hoi/mini_war.py, divisée en pas : S <- (1 - delta dt) S + dt (m F)^a ; F <- F (1 + R (1 - m) dt).
Une politique est une suite de phases (m_k, fin de phase tau_k)."""
import numpy as np
from .mini_war import R_GROWTH
T, DT = 5.0, 0.05
NSTEP = int(round(T / DT))
A, DELTA, E = 0.6 * 1.8, 0.2 * 2.0, 2.0 * 1.8


def advance(state, m, t0, t1):
    """état (S, F) de t0 à t1 sous la part militaire m ; dates arrondies à la grille dt"""
    S, F = state
    for _ in range(int(round(t1 / DT)) - int(round(t0 / DT))):
        S = (1 - DELTA * DT) * S + DT * (m * F) ** A
        F = F * (1 + R_GROWTH * (1 - m) * DT)
    return (S, F)


def score(state):
    S, F = state
    return 0.9 * S ** 2 / (S ** 2 + E ** 2)


def value(ms, taus):
    """valeur exacte d'une politique à phases : ms[k] tenu de taus[k-1] à taus[k] (taus[-1] = T)"""
    st, t = (0.0, 1.0), 0.0
    for m, tau in zip(ms, list(taus) + [T]):
        st = advance(st, m, t, tau); t = tau
    return score(st)
