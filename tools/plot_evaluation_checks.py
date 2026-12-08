"""Figures de vérification numérique du protocole d'évaluation (PLAN_V3 §13, énoncés 3 et 5)."""
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from hoi import evaluation as E  # noqa: E402

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "docs", "figures")
os.makedirs(OUT, exist_ok=True)
COL = ["#1f77b4", "#d95f02", "#1b9e77", "#7570b3"]

fig, ax = plt.subplots(1, 2, figsize=(11, 4.2))
ps = np.linspace(0.02, 0.98, 49)
for c, n in zip(COL, (8, 16, 24, 64)):
    ax[0].plot(ps, [E.wilson_coverage(p, n, trials=8000) for p in ps], color=c, lw=1.6, label=f"n = {n}")
ax[0].axhline(0.95, color="k", ls="--", lw=1)
ax[0].set_ylim(0.85, 1.0)
ax[0].set_xlabel("vraie probabilité p")
ax[0].set_ylabel("couverture empirique de l'IC de Wilson à 95 %")
ax[0].set_title("(a) Couverture de l'intervalle de Wilson")
ax[0].legend(frameon=False)

for c, K in zip(COL, (2, 5, 20, 100)):
    ns = np.array([4, 8, 16, 24, 48, 96])
    b = [E.winners_curse(np.full(K, 0.5), int(n), trials=3000)["bias"] for n in ns]
    ax[1].plot(ns, b, marker="o", color=c, lw=1.6, label=f"{K} candidats de même valeur")
ax[1].set_xscale("log")
ax[1].set_xlabel("nombre de graines n par candidat")
ax[1].set_ylabel("biais : score annoncé du « meilleur » − valeur réelle")
ax[1].set_title("(b) Malédiction du gagnant (tous les bras valent 0,5)")
ax[1].legend(frameon=False)
for a in ax:
    a.spines[["top", "right"]].set_visible(False)
fig.tight_layout()
fig.savefig(os.path.join(OUT, "eval_protocol_checks.png"), dpi=150)
print("ok")
