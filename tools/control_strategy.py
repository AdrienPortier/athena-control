"""Croissance du domaine des stratégies sur le jeu de référence (expérience « strategy domain » du papier).

Chaîne d'espaces emboîtés Π0 ⊂ Π1 ⊂ Π2 ⊂ Π3 :
  Π0 : une même répartition à toutes les périodes, pas de règle de réaction, pas d'option (c = (0,0,0))
  Π1 : une répartition par période
  Π2 : + la règle de réaction (seuil τ et répartition de repli)
  Π3 : + les trois choix discrets
et un groupe leurre : la répartition de repli seule, sans seuil (elle n'agit jamais), essayé depuis Π1.

Pour chaque espace : la vraie valeur sup_Π J_H (quadrature) et la valeur dans le jeu de la stratégie qu'Athena
(constantes calibrées, ψ7 libéré) préfère dans Π. Pour chaque extension : test apparié sur n parties à graines
communes, acceptée si la borne inférieure unilatérale de niveau 1-α/m du gain dépasse EPS ; répété sur RUNS graines.

    python tools/control_strategy.py      # écrit output/control/strategy.json
"""
from __future__ import annotations

import json, sys, time
from pathlib import Path

import numpy as np
from scipy.stats import norm

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from hoi import control_game as G  # noqa: E402

N_TEST, RUNS, ALPHA, EPS = 200, 20, 0.05, 0.01      # EPS : gain minimal qui justifie un espace plus grand
LO = 1e-4
C0 = np.array([[0, 0, 0]])


def proj(name):
    def p(U):
        U = np.array(U, float, copy=True)
        if name == "P0":
            U[:, 2:16:2] = U[:, 0:1]; U[:, 3:16:2] = U[:, 1:2]
        if name in ("P0", "P1", "P1d"):
            U[:, 16] = LO                      # τ' = -4 : la règle ne se déclenche jamais
        if name in ("P0", "P1"):
            U[:, 17] = 0.5; U[:, 18] = 0.5
        return U
    return p


SPACES = {"P0": C0, "P1": C0, "P1d": C0, "P2": C0, "P3": G.VALID}
EXPANSIONS = [("P0", "P1", "per-period splits"), ("P1", "P1d", "fallback split alone (decoy)"),
              ("P1", "P2", "reaction rule"), ("P2", "P3", "discrete choices")]


def best(f, name, seed, starts=4):
    p = proj(name)
    v, u, c, _ = G.optimum(lambda U, C: f(p(U), C), starts=starts, seed=seed, combos=SPACES[name])
    return v, p(u[None, :])[0], c


def main():
    t0 = time.time()
    L = json.load(open("output/control/loop.json"))
    psis = np.array([r["hist"][-1]["psi"] for r in L["runs"] if r["variant"] == "auto"])
    psi = np.median(psis, 0)
    ja = lambda U, C: G.ja(U, C, psi)
    out = {"psi": psi.tolist(), "spaces": {}, "expansions": [], "n_test": N_TEST, "runs": RUNS, "alpha": ALPHA, "eps": EPS}
    for name in SPACES:
        vh, _, _ = best(G.jh, name, 0, starts=6)
        out["spaces"][name] = {"sup_JH": float(vh)}
        print(name, "sup J_H", round(vh, 4), flush=True)
    m = sum(1 for e in EXPANSIONS)
    z = norm.ppf(1 - ALPHA / m)
    picks = {}
    for s in range(RUNS):
        for name in SPACES:
            _, u, c = best(ja, name, 100 + s)
            picks[(name, s)] = (u, c, float(G.jh(u[None, :], c[None, :])[0]))
    for name in SPACES:
        vals = [picks[(name, s)][2] for s in range(RUNS)]
        out["spaces"][name]["JH_pick"] = vals
        out["spaces"][name]["u_pick"] = [picks[(name, s)][0].tolist() for s in range(RUNS)]
        out["spaces"][name]["c_pick"] = [np.asarray(picks[(name, s)][1]).tolist() for s in range(RUNS)]
        print(name, "J_H of Athena's pick", round(float(np.median(vals)), 4), flush=True)
    for a, b, label in EXPANSIONS:
        rec = {"from": a, "to": b, "label": label, "true_gain": [], "lcb": [], "accepted": []}
        for s in range(RUNS):
            ua, ca, va = picks[(a, s)]; ub, cb, vb = picks[(b, s)]
            ya = G.play(ua[None, :], ca[None, :], N_TEST, np.random.default_rng(1000 + s))[0]
            yb = G.play(ub[None, :], cb[None, :], N_TEST, np.random.default_rng(1000 + s))[0]
            d = yb - ya
            lcb = d.mean() - z * d.std(ddof=1) / np.sqrt(N_TEST)
            rec["true_gain"].append(vb - va); rec["lcb"].append(float(lcb)); rec["accepted"].append(bool(lcb > EPS))
        print(label, "accepted", sum(rec["accepted"]), "/", RUNS, "median true gain", round(float(np.median(rec["true_gain"])), 4), flush=True)
        out["expansions"].append(rec)
    out["seconds"] = time.time() - t0
    json.dump(out, open("output/control/strategy.json", "w"), indent=1)
    print("done", round(out["seconds"]), "s")


if __name__ == "__main__":
    main()
