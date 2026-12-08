"""Banc d'optima plantés : courbes à tout instant des redémarrages et valeur réelle atteinte."""
import os, sys
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from hoi import evaluation as E, racing as R

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "docs", "figures")
seeds = E.make_seed_sets().search
b = R.PlantedBench(dim=4, n_decoys=4, seed=4)
b.widths[0] = 0.25
runs = R.independent_restarts(b.evaluate, 4, seeds, r=8, generations=12, pop=40, n_seeds=8)
fig, ax = plt.subplots(1, 2, figsize=(11, 4.2))
for j, r in enumerate(runs):
    good = b.J(r.best_x) > 0.75
    ax[0].plot(range(1, len(r.mu_path) + 1), [b.J(m) for m in r.mu_path], color="#1b9e77" if good else "#999999",
               lw=1.8 if good else 1.0, alpha=1 if good else 0.8)
ax[0].plot([], [], color="#1b9e77", label="redémarrage au pic planté")
ax[0].plot([], [], color="#999999", label="piégé dans un leurre")
ax[0].set_xlabel("génération"); ax[0].set_ylabel("vraie valeur J au centre de la loi de recherche")
ax[0].set_title("(a) 8 redémarrages indépendants (un paysage)"); ax[0].legend(frameon=False)
single, multi = [], []
for bs in range(6):
    bb = R.PlantedBench(dim=4, n_decoys=4, seed=bs); bb.widths[0] = 0.25
    rr = R.independent_restarts(bb.evaluate, 4, seeds, r=8, generations=12, pop=40, n_seeds=8)
    ok = [bb.J(x.best_x) > 0.75 for x in rr]
    single.append(np.mean(ok)); multi.append(any(ok))
ps = np.mean(single)
rs = np.arange(1, 9)
ax[1].plot(rs, [R.hit_probability(ps, r) for r in rs], color="#1f77b4", label=f"1−(1−p)^r, p = {ps:.2f}")
ax[1].axhline(np.mean(multi), color="#d95f02", ls="--", label=f"mesuré avec 8 redémarrages : {np.mean(multi):.2f}")
ax[1].set_xlabel("nombre de redémarrages r"); ax[1].set_ylabel("probabilité de trouver le pic")
ax[1].set_ylim(0, 1.02); ax[1].set_title("(b) Borne du §13 (énoncé 10)"); ax[1].legend(frameon=False)
for a in ax: a.spines[["top", "right"]].set_visible(False)
fig.tight_layout(); fig.savefig(os.path.join(OUT, "planted_bench_restarts.png"), dpi=150); print("ok", ps, np.mean(multi))
