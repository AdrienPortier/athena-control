import json, numpy as np, matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
R = json.load(open("output/randcut/mini_tree_flat.json"))
fig, ax = plt.subplots(1, 2, figsize=(11, 4.2), sharey=True)
for a, s in zip(ax, ("2 phases", "3 phases")):
    for key, c, lab in (("tree", "#08519c", "rollout-scored tree (default end, random cut dates)"), ("flat", "#7f7f7f", "flat search (random paths, free cut dates, 8 games each)")):
        Ks = (24, 96, 384); Bx = [np.mean([x["cost"] for x in R if x["setting"] == s and x["K"] == K]) for K in Ks]
        m = [np.mean([x[key] for x in R if x["setting"] == s and x["K"] == K]) for K in Ks]; se = [np.std([x[key] for x in R if x["setting"] == s and x["K"] == K]) / np.sqrt(40) for K in Ks]
        a.errorbar(Bx, m, yerr=se, color=c, lw=2, marker="o", ms=6, capsize=3, label=lab)
    a.axhline(0, color="k", lw=1); a.set_xscale("log"); a.set_title(s + " (window 1.0 and 0.25)", fontsize=10); a.grid(alpha=0.3)
    a.set_xlabel("budget: simulated time units (log scale; one full game = 5)")
ax[0].set_ylabel("exact gap to the optimum of the returned path\n(0 = optimum with free dates)"); ax[0].legend(fontsize=8)
fig.suptitle("Rollout-scored tree against flat search at equal budget, small game in quasi-continuous time", fontsize=11)
fig.text(0.5, 0.005, "40 runs per point, error bars: standard error. Tree: 24, 96 or 384 children per step, beam K/8, 8 noisy rollouts (sd 0.05) per child.", ha="center", fontsize=7)
fig.tight_layout(rect=(0, 0.03, 1, 1)); fig.savefig("docs/figures/mini_tree_flat.png", dpi=150)
