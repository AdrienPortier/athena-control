"""Lot E (fin) : arbre à rollouts (Déf. 4.3, fin par défaut, fenêtre w) contre recherche à plat, à budget égal de temps simulé,
sur le petit jeu en temps quasi continu. Recherche à plat : chemins tirés au hasard (politiques des phases et dates de coupe libres),
chacun joué R fois en entier (coût R T), on garde la meilleure moyenne."""
import os, sys, json
import numpy as np
from multiprocessing import Pool
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("CONT", "default"); os.environ.setdefault("TRM", "uniform")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import randcut_bench as rb
from hoi.mini_cont import value, T, DT

SETTINGS = {"2 phases": ([2.5], 1.0), "3 phases": ([5 / 3, 10 / 3], 0.25)}


def flat(nph, budget, rng, R=8):
    n = max(1, int(budget // (R * T))); best = (-1, None)
    for _ in range(n):
        ms = list(rng.uniform(size=nph)); taus = sorted(round(x / DT) * DT for x in rng.uniform(DT, T - DT, nph - 1))
        v = value(ms, taus); est = float(np.mean(np.clip(v + rb.SD * rng.normal(size=R), 0, 1)))
        if est > best[0]: best = (est, (ms, taus))
    return rb.OPT - value(*best[1]), n


def one(args):
    name, K, rep = args
    cuts, w = SETTINGS[name]
    rb.K, rb.B = K, max(2, K // 8)
    tr = rb.tree(cuts, w, np.random.default_rng(5000 + rep))
    fr, n = flat(len(cuts) + 1, tr["cost"], np.random.default_rng(7000 + rep))
    return dict(setting=name, K=K, rep=rep, tree=tr["regret"], flat=fr, cost=tr["cost"], n_flat=n)


if __name__ == "__main__":
    with Pool(4) as P: R = P.map(one, [(n, K, r) for n in SETTINGS for K in (24, 96, 384) for r in range(40)])
    json.dump(R, open("output/randcut/mini_tree_flat.json", "w"))
    for n in SETTINGS:
        for K in (24, 96, 384):
            A = [x for x in R if x["setting"] == n and x["K"] == K]
            print(f"{n} K={K}: budget {np.mean([x['cost'] for x in A]):.0f} (flat {np.mean([x['n_flat'] for x in A]):.0f} paths); gap to the optimum tree {np.mean([x['tree'] for x in A]):.4f} flat {np.mean([x['flat'] for x in A]):.4f}; tree better in {np.mean([x['tree'] < x['flat'] for x in A]):.2f}")
