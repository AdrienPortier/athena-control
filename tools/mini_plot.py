"""Lot E : convergence du simulateur depuis le réglage neutre sur le mini-jeu (sortie de tools/generic_bench.py --game mini)."""
import json, os, sys
import numpy as np
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt

src = sys.argv[1] if len(sys.argv) > 1 else "output/mini/neutral_minimax.json"
out = sys.argv[2] if len(sys.argv) > 2 else "docs/figures/mini_neutral.png"
R = json.load(open(src))
nus = sorted({r["nu"] for r in R})
THR = 0.022                                              # 2 x bruit d'une moyenne de 20 parties (0.05 / sqrt(20) = 0.011)
heads = (("psi_err", "Error on the 3 hidden parameters\n(largest |estimate - true value|)"),
         ("mean_disc", "Prediction error of Athena\n(mean |game value - Athena value| on 1500 unplayed policies)"),
         ("drank_test", "Rank discrepancy on 400 unplayed policies\n(half the largest ranking inversion)"),
         ("regret", "Gap to the optimum G* of the policy returned\n(best game value - game value of the pick)"))
fig, ax = plt.subplots(len(nus), 4, figsize=(15, 3.6 * len(nus)), sharex=True)
for i, nu in enumerate(nus):
    rs = [r for r in R if r["nu"] == nu]; ks = np.arange(1, len(rs[0]["rows"]) + 1)
    for j, (key, title) in enumerate(heads):
        a = ax[i][j]; M = np.array([[x[key] for x in r["rows"]] for r in rs])
        a.plot(ks, np.median(M, 0), "o-", color="#2471a3", label="median of %d runs" % len(rs)); a.fill_between(ks, np.percentile(M, 25, 0), np.percentile(M, 75, 0), color="#2471a3", alpha=0.18)
        a.axhline(0, color="k", lw=0.8)
        if key == "psi_err": a.axvline(4, color="gray", ls="--", lw=1); a.text(4.1, a.get_ylim()[1] * 0.9, "at least 4 iterations to reach\nthe farthest parameter (distance 1.0,\nstep <= 0.3)", fontsize=7, va="top")
        if key == "mean_disc": a.axhline(THR, color="gray", ls=":", lw=1.3); a.text(ks[-1], THR * 1.15, "success threshold 0.022\n(2 x noise of a mean of 20 games)", ha="right", fontsize=7)
        if key == "regret":
            a.axhline(np.median([r["regret_nocal"] for r in rs]), color="gray", ls="--", lw=1.2); a.text(ks[-1], np.median([r["regret_nocal"] for r in rs]) * 1.03, "no calibration", ha="right", fontsize=7)
            a.axhline(np.median([r["regret_direct"] for r in rs]), color="gray", ls=":", lw=1.3); a.text(ks[-1], np.median([r["regret_direct"] for r in rs]) * 1.03, "direct search in the game, same games", ha="right", fontsize=7)
        if i == 0: a.set_title(title, fontsize=9)
        a.grid(alpha=0.25)
        if i == len(nus) - 1: a.set_xlabel("iteration (each = 120 games in the game)")
    ax[i][0].set_ylabel(("nu = 0 (realizable)" if nu == 0 else "nu = %.2f (psi_4 missing\nin Athena)" % nu), fontsize=9)
fig.text(0.5, 0.005, "Start: all parameters at the neutral value 1 (the true values are 1.8, 2.0, 1.8). Black line = 0 = perfect. Medians over 20 runs, bands = quartiles. Parameter error: not exact even when prediction is, because the parameters partly compensate each other." + chr(10) +
         "Success = mean prediction error below the threshold; reached after 3 to 4 iterations at nu = 0 and 4 to 5 at nu = 0.05 (see the text). Gap to the optimum G* = best value in the game minus value in the game of the policy Athena prefers.", ha="center", fontsize=7)
plt.tight_layout(rect=(0, 0.06, 1, 1)); os.makedirs(os.path.dirname(out), exist_ok=True); plt.savefig(out, dpi=120)
