import json, numpy as np, matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
R = json.load(open("output/mini/split.json")); NA = [3, 6, 12, 24]
col = {"worst-case": "#c0392b", "least squares": "#2471a3"}
fig, ax = plt.subplots(1, 2, figsize=(11, 4.2), sharey=True)
for a, kt, tt in zip(ax, (0.0, 0.2), ("nu = 0: Athena can match the game", "nu = 0.05: psi_4 missing from Athena")):
    for c in col:
        V = [[x["rows"][-1]["err"] for x in R if x["kt"] == kt and x["crit"] == c and x["nA"] == n] for n in NA]
        med = [np.median(v) for v in V]; lo = [med[i] - np.percentile(v, 25) for i, v in enumerate(V)]; hi = [np.percentile(v, 75) - med[i] for i, v in enumerate(V)]
        a.errorbar(NA, med, yerr=[lo, hi], color=col[c], lw=2, marker="o", ms=6, capsize=3, label=c + " criterion")
    a.axhline(0, color="k", lw=1); a.set_xscale("log"); a.set_xticks(NA); a.set_xticklabels([f"{n} x {120 // n}" for n in NA]); a.minorticks_off()
    a.set_xlabel("audits per iteration x games per audit (120 games per iteration)"); a.set_title(tt, fontsize=10); a.grid(alpha=0.3)
ax[0].set_ylabel("prediction error on 400 unplayed policies\nafter 10 iterations (mean |game - Athena|, 0 = exact)"); ax[0].legend(fontsize=8)
fig.suptitle("Experiment 12: few long audits or many short ones, at the same number of games", fontsize=11)
fig.text(0.5, 0.005, "Small game, neutral start, 20 runs per point: medians and quartiles. Half of the audits are Athena's best policies, half are random.", ha="center", fontsize=7)
fig.tight_layout(rect=(0, 0.03, 1, 1)); fig.savefig("docs/figures/mini_split.png", dpi=150)
