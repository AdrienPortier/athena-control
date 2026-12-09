"""Lot E : trois critères de calibration (pire cas, pénalisé, rang) sur le mini-jeu, départ neutre, mêmes graines."""
import json, os
import numpy as np
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
crit = [("minimax", "worst-case criterion", "#c0392b"), ("ridge", "penalized criterion", "#2471a3"), ("rank", "rank criterion", "#27ae60")]
R = {c: json.load(open(f"output/mini/neutral_{c}.json")) for c, _, _ in crit}
nus = [0.0, 0.05]
heads = (("psi_err", "Error on the 3 hidden parameters\n(largest |estimate - true value|)", None),
         ("mean_disc", "Prediction error of Athena (levels)\n(mean |game value - Athena value|)", 0.022),
         ("drank_test", "Rank discrepancy on 400 unplayed policies\n(ranking error, blind to levels)", None),
         ("regret", "Gap to the optimum G* of the policy returned\n(best game value - game value of the pick)", None))
fig, ax = plt.subplots(2, 4, figsize=(15, 7), sharex=True)
for i, nu in enumerate(nus):
    for j, (key, title, ref) in enumerate(heads):
        a = ax[i][j]
        for c, nm, col in crit:
            rs = [r for r in R[c] if r["nu"] == nu]; M = np.array([[x[key] for x in r["rows"]] for r in rs]); ks = np.arange(1, M.shape[1] + 1)
            a.plot(ks, np.median(M, 0), "o-", color=col, ms=3.5, label=nm); a.fill_between(ks, np.percentile(M, 25, 0), np.percentile(M, 75, 0), color=col, alpha=0.10)
        if key != "mean_disc": a.axhline(0, color="k", lw=0.8)
        if ref: a.axhline(ref, color="gray", ls=":", lw=1.2); a.text(8, ref * 1.2, "success threshold 0.022", ha="right", fontsize=7)
        if key == "regret": a.axhline(np.median([r["regret_nocal"] for r in R["minimax"] if r["nu"] == nu]), color="gray", ls="--", lw=1.1); a.text(8, np.median([r["regret_nocal"] for r in R["minimax"] if r["nu"] == nu]) * 1.03, "no calibration", ha="right", fontsize=7)
        if key == "mean_disc": a.set_yscale("log"); a.set_ylim(1e-3, 1.0)
        if i == 0: a.set_title(title, fontsize=9)
        a.grid(alpha=0.25)
        if i == 1: a.set_xlabel("iteration (each = 120 games in the game)")
    ax[i][0].set_ylabel(("nu = 0 (realizable)" if nu == 0 else "nu = 0.05 (psi_4" + chr(10) + "missing in Athena)"), fontsize=9)
ax[0][0].legend(fontsize=8)
fig.text(0.5, 0.005, "Same 20 games per audit, same neutral start, same seeds for the three criteria. Black line = 0 = perfect. Medians, bands = quartiles. The rank criterion ignores the level of the scores, so its parameters drift to the bounds and its level error is large (log scale in the second column)," + chr(10) +
         "but it orders the policies about as well (slightly worse at nu = 0, better at nu = 0.05) and picks the best policy at nu = 0.05. Prediction error is therefore the wrong yardstick for it; rank discrepancy and gap to the optimum are the right ones.", ha="center", fontsize=7)
plt.tight_layout(rect=(0, 0.05, 1, 1)); plt.savefig("docs/figures/mini_criteria.png", dpi=120)
