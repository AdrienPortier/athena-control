import json, numpy as np, matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
F = {"rollout to the deadline with a default end (produce everything), 24 children per step": ("output/randcut/randcut_default_uniform.json", "#9ecae1", "-"),
     "same, 96 children per step": ("output/randcut/randcut_default_uniform_K96.json", "#08519c", "-"),
     "continuation = phase policy held to the deadline (Def. 4.3), 96 children": ("output/randcut/randcut_hold_uniform_K96.json", "#7f7f7f", "--")}
S = ["2 phases, nominal cut 2.5", "3 phases, nominal cuts 1.67, 3.33"]; FIX = [0.7265 - 0.6636, 0.7265 - 0.7225]
fig, ax = plt.subplots(1, 2, figsize=(11.5, 4.4), sharey=True)
for a, s, fx in zip(ax, S, FIX):
    for lab, (f, c, ls) in F.items():
        R = [x for x in json.load(open(f)) if x["setting"] == s]; W = sorted({x["w"] for x in R})
        m = [np.mean([x["regret"] for x in R if x["w"] == w]) for w in W]; se = [np.std([x["regret"] for x in R if x["w"] == w]) / np.sqrt(40) for w in W]
        a.errorbar(W, m, yerr=se, color=c, ls=ls, lw=2, marker="o", ms=6, capsize=3, label=lab)
    a.axhline(fx, color="k", ls=":", lw=1.5, label="best policy with the nominal cut dates (no search error)")
    a.axhline(0, color="k", lw=1); a.set_title(s + "  (best free cut: 3.6)", fontsize=10); a.set_xlabel("window w of the random cut dates (w = 0: fixed dates)"); a.grid(alpha=0.3)
ax[0].set_ylabel("gap to the optimum of the returned path\n(exact; 0 = optimum with free dates)"); ax[1].legend(fontsize=7.5, loc="center right")
fig.suptitle("Randomized cut dates of the rollout-scored tree, small game in quasi-continuous time", fontsize=11)
fig.text(0.5, 0.005, "40 runs per point, error bars: standard error. Beam 6 (24 children) or 12 (96 children), 8 noisy rollouts (sd 0.05) per child.", ha="center", fontsize=7)
fig.tight_layout(rect=(0, 0.03, 1, 1)); fig.savefig("docs/figures/randcut.png", dpi=150)
