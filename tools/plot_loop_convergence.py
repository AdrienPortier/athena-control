"""Convergence de la boucle sur le banc d'optima plantés : courbes à tout instant et recoupement des relances."""
import os, sys
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from hoi import evaluation as E, loop as L, racing as R

CYC, RESTARTS = 25, 4
fig, ax = plt.subplots(1, 2, figsize=(11.5, 4.3))
hits, overlaps, cmap = [], [], plt.get_cmap("tab10")
for bs in range(6):
    b = R.PlantedBench(dim=4, n_decoys=4, seed=bs); b.widths[0] = 0.25
    finals = []
    for r in range(RESTARTS):
        lp = L.Loop(L.PlantedProblem(b), L.LoopConfig(seed=100 * bs + r)); 
        js = []
        for k in range(CYC):
            lp.cycle(k); js.append(b.J(lp.incumbent))
        finals.append(lp.incumbent)
        ax[0].plot(range(1, CYC + 1), js, color=cmap(bs), alpha=0.55, lw=1.1)
    hit = [b.J(x) > 0.75 for x in finals]
    hits.append(np.mean(hit))
    # recoupement : les relances qui ont atteint le pic sont-elles proches les unes des autres ?
    good = [x for x, h in zip(finals, hit) if h]
    overlaps.append(np.mean([np.linalg.norm(u - v) < 0.25 for i, u in enumerate(good) for v in good[i + 1:]]) if len(good) > 1 else np.nan)
ax[0].axhline(0.75, color="k", ls="--", lw=0.8)
ax[0].set_xlabel("cycle"); ax[0].set_ylabel("vraie valeur J de l'incumbent")
ax[0].set_title("(a) 6 paysages × 4 relances indépendantes (couleur = paysage)")
ax[1].bar(range(6), hits, color=[cmap(i) for i in range(6)])
for i, o in enumerate(overlaps):
    ax[1].text(i, hits[i] + 0.03, "recoupement\n" + ("n/a" if np.isnan(o) else f"{o:.2f}"), ha="center", fontsize=7)
ax[1].set_ylim(0, 1.25); ax[1].set_xticks(range(6)); ax[1].set_xticklabels([f"paysage {i}" for i in range(6)], fontsize=8)
ax[1].set_ylabel("part des relances au pic planté")
ax[1].set_title(f"(b) Réussite par paysage (moyenne {np.mean(hits):.2f})")
for a in ax: a.spines[["top", "right"]].set_visible(False)
fig.tight_layout(); fig.savefig(os.path.join(ROOT, "docs", "figures", "loop_convergence.png"), dpi=150)
print("ok", [round(h, 2) for h in hits], [None if np.isnan(o) else round(o, 2) for o in overlaps])
