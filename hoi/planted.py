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
    strat = a.unit_point_to_strategy(np.asarray(u, float), tag="GER")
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
    return dict(z=float(obj.score_features(o["final_x"], o["survived"], o["peace_month"], o["end_month"])),
                survived=o["survived"], date=str(w.date), x=o["final_x"])
