"""Figure de l'expérience 14 : six façons de dépenser les mêmes parties, nu = 0 et nu = 0,05 (gap to the optimum G*, échelle linéaire)."""
import json
import numpy as np
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
fig, axs = plt.subplots(1, 2, figsize=(13, 5.2), sharey=True)
cols = {"the 32 vertices only": "#8e44ad", "flat search": "#7f8c8d", "funnel": "#2471a3", "tree (coordinate by coordinate)": "#27ae60", "guided by calibrated Athena": "#c0392b"}
for ax, nu in zip(axs, (0.0, 0.05)):
    d = json.load(open(f"output/mini/search_{nu}.json")); B = d["bud"]
    for k, v in d["res"].items():
        v = np.array(v); ax.plot(B, v[:, 0], "o-", color=cols[k], label=k, ms=4); ax.fill_between(B, v[:, 1], v[:, 2], color=cols[k], alpha=0.10)
    L = [r for r in json.load(open("output/mini/loop16.json")) if r["nu"] == nu]; M = np.array([[x["regret"] for x in r["rows"]] for r in L]); ks = 120 * np.arange(1, M.shape[1] + 1)
    ax.plot(ks, np.median(M, 0), "-", color="k", lw=2.4, label="two-loop method (calibrate, search in Athena, audit, repeat)")
    ax.fill_between(ks, np.percentile(M, 25, 0), np.percentile(M, 75, 0), color="k", alpha=0.10)
    ax.axhline(0, color="k", lw=0.8); ax.set_xscale("log"); ax.grid(alpha=.25, which="both")
    ax.set_title(("nu = 0: Athena can reproduce the game" if nu == 0 else "nu = 0.05: a mechanism is missing from Athena (best policy (0,0,0,0,1))"), fontsize=9.5)
    ax.set_xlabel("budget: games played in the game (log scale)")
axs[0].set_ylabel("gap to the optimum G* of the policy returned\n(best value of the game - value of the policy; 0 = best policy)")
axs[0].legend(fontsize=7.5, loc="upper right")
fig.suptitle("Six ways to spend the same games on the small game", fontsize=11)
fig.text(0.5, 0.005, "Medians over 20 runs (loop: 16), bands = quartiles. The best value is the true optimum of the game, a vertex of [0,1]^5. "
         "'The 32 vertices only' plays B/32 games on each vertex and keeps the best:\nit uses the knowledge that the optimum is a vertex, which a real game does not give. Red: one-shot use of Athena (a few audits calibrate it once, its maximizer and 9 others are tested).", ha="center", fontsize=7.5)
plt.tight_layout(rect=(0, 0.06, 1, 1)); plt.savefig("docs/figures/mini_search.png", dpi=120); print("ok")
