"""Quantités du théorème de convergence (lot H1 de PLAN_V8) : δ_k = ν + 2 t_k + (L_H + L_A) h_k et borne de perte 2 δ_k + ε_k.

Tout se calcule sur des données déjà jouées : `audits` = politiques auditées (dictionnaires de créneaux), `jh` = leurs estimations
Ĵ_H dans le jeu, `ja` = J_A(a; ψ̂_k) dans Athena, `n_games` = parties par audit. Aucune simulation ici.

Honnêteté sur ce qui est estimé : h_k (sup sur tout l'espace) n'est estimé que sur des points de sonde, donc c'est un minorant ;
L_H et L_A sont des minorants empiriques (maximum de pentes entre paires auditées, corrigées du bruit pour L_H) ; ν̂ est un minorant
de ν (condition nécessaire). Le rapport l'écrit : `certified = False` tant que ces minorants ne sont pas remplacés par des bornes.
"""
from __future__ import annotations

import math
from typing import Callable, Sequence

import numpy as np

from . import schema as S
from . import stats_tools as st


def policy_distance(a: dict, b: dict, slots: list[S.Slot] | None = None) -> float:
    """Distance du schéma (métrique sur les politiques) : moyenne des écarts par créneau, 0/1 pour un choix, relatif pour un réel."""
    from .slot_space import _dist
    slots = slots or S.build_slots(with_coords=False)
    return float(np.mean([_dist(s, a[s.name], b[s.name]) for s in slots]))


def audit_accuracy(n_games: int, n_audits: int, delta: float = 0.05) -> float:
    """t_k : précision simultanée des N_k estimations Ĵ_H (Hoeffding + union)."""
    return st.hoeffding_accuracy(int(n_games), delta, int(n_audits))


def audited_discrepancy(jh: Sequence[float], ja: Sequence[float]) -> float:
    return float(np.max(np.abs(np.asarray(jh, float) - np.asarray(ja, float))))


def nu_lower_bound(disc: float, t: float) -> float:
    """Sur les audits, |Ĵ_H − J_A(ψ̂)| ≤ ν + t (preuve du théorème) : donc ν ≥ discrepancy − t."""
    return max(0.0, disc - t)


def fill_distance(audits: Sequence[dict], probes: Sequence[dict], dist: Callable[[dict, dict], float]) -> float:
    """h_k estimé : plus grande distance d'une sonde à l'audit le plus proche (minorant du sup sur tout l'espace)."""
    return float(max(min(dist(p, a) for a in audits) for p in probes))


def lipschitz_lower(values: Sequence[float], audits: Sequence[dict], dist: Callable[[dict, dict], float], noise: float = 0.0,
                    min_dist: float = 1e-9) -> float:
    """Plus grande pente |ΔJ|/d sur les paires d'audits, après retrait du bruit (2·noise) : minorant empirique de la constante de Lipschitz."""
    best = 0.0
    n = len(audits)
    for i in range(n):
        for j in range(i + 1, n):
            d = dist(audits[i], audits[j])
            if d > min_dist:
                best = max(best, max(0.0, abs(values[i] - values[j]) - 2 * noise) / d)
    return float(best)


def delta_k(nu: float, t: float, l_h: float, l_a: float, h: float) -> float:
    return nu + 2 * t + (l_h + l_a) * h


def loss_bound(delta: float, eps: float) -> float:
    return 2 * delta + eps


def report(audits: Sequence[dict], jh: Sequence[float], ja: Sequence[float], n_games: int, probes: Sequence[dict], eps_opt: float,
           delta: float = 0.05, slots: list[S.Slot] | None = None) -> dict:
    slots = slots or S.build_slots(with_coords=False)
    dist = lambda a, b: policy_distance(a, b, slots)
    n = len(audits)
    t = audit_accuracy(n_games, n, delta)
    disc = audited_discrepancy(jh, ja)
    nu = nu_lower_bound(disc, t)
    h = fill_distance(audits, probes, dist)
    l_h = lipschitz_lower(jh, audits, dist, noise=t / 2)
    l_a = lipschitz_lower(ja, audits, dist)
    dk = delta_k(nu, t, l_h, l_a, h)
    return dict(n_audits=n, n_games=int(n_games), t_k=t, discrepancy=disc, nu_hat=nu, h_k=h, L_H=l_h, L_A=l_a, delta_k=dk,
                loss_bound=loss_bound(dk, eps_opt), certified=False,
                note="minorants empiriques (sondes, paires auditées) : la borne n'est pas certifiée sur tout l'espace")
