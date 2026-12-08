"""Jeu planté (lot H2 de PLAN_V8) : Athena avec un ψ* caché joue le rôle du jeu f_H ; Athena avec ψ joue le rôle du simulateur f_A.

`episode((u, seed, end_iso, factors))` joue une partie de l'Allemagne avec la politique décodée de u ∈ [0,1]^42 jusqu'à `end_iso` et
renvoie le score Z_GER (objectif A1 avec échéance `end_iso`) : factors = dictionnaire ψ du registre (psi.apply), ou None.
Aucun lancement du jeu HOI4.
"""
from __future__ import annotations

import datetime as dt

import numpy as np


def episode(args):
    u, seed, end_iso, factors = args
    from . import athena_v2 as a, psi as psi_mod
    from .ai import AI
    from .engine import Engine
    from .objective_ger import ObjectiveGer
    from .player import Player
    from .setup import new_world
    from .world import Settings
    strat = u if isinstance(u, dict) else a.unit_point_to_strategy(np.asarray(u, float), tag="GER")
    w = new_world(Settings(seed=int(seed), historical=True, player="GER"), journal=False)
    ai = AI(w)
    eng = Engine(w, ai, {"GER": Player(ai, strat)})
    eng.start()
    if factors:
        psi_mod.apply(eng, factors)
    end = dt.date.fromisoformat(end_iso)
    while w.date < end:
        eng.day()
        if w.countries["GER"].capitulated:
            break
    obj = ObjectiveGer(deadline=end_iso)
    o = obj.outcome(eng, end)
    x = o["final_x"]
    return dict(z_pl=industrial_score(x), z=float(obj.score_features(o["final_x"], o["survived"], o["peace_month"], o["end_month"])),
                survived=o["survived"], date=str(w.date), x=o["final_x"])


def industrial_score(x: dict) -> float:
    """Objectif du jeu planté ω_pl ∈ [0,1] : production industrielle et militaire à la date de fin (usines, avions, divisions).
    Z_GER est insensible aux constantes d'industrie avant 1939 (mesuré : 0,0897 à 1937 et 1938 quel que soit ψ), d'où cet objectif."""
    f = min(1.0, float(x.get("total_factories", 0.0)) / 160.0)
    p = min(1.0, float(x.get("total_planes", 0.0)) / 3000.0)
    d = min(1.0, float(x.get("divisions", 0.0)) / 100.0)
    return 0.5 * f + 0.25 * p + 0.25 * d
