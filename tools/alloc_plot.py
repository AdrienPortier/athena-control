import json, numpy as np, matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
R = json.load(open("output/alloc/alloc.json")); BU = [160, 320, 640, 1280, 2560]
col = dict(uniform="#7f7f7f", ocba="#1f77b4", halving="#d95f02")
lab = dict(uniform="uniform (B/16 games each)", ocba="OCBA (Chen et al.)", halving="successive halving")
fig, ax = plt.subplots(1, 2, figsize=(11, 4.2), sharey=True)
for a, nu, tt in zip(ax, (0.0, 0.05), ("nu = 0: Athena can match the game", "nu = 0.05: a bump Athena lacks")):
    A = [x for x in R if x["nu"] == nu]
    for n in ("uniform", "ocba", "halving"):
        m = [np.mean([x[f"{n}_{B}"] for x in A]) for B in BU]; se = [np.std([x[f"{n}_{B}"] for x in A]) / np.sqrt(len(A)) for B in BU]
        a.errorbar(BU, m, yerr=se, color=col[n], lw=2, marker="o", ms=6, capsize=3, label=lab[n])
    ath = np.mean([x["athena"] for x in A]); a.axhline(ath, color="k", ls="--", lw=1.5, label="Athena's own choice (0 games)")
    a.axhline(0, color="k", lw=1); a.set_xscale("log"); a.set_xticks(BU); a.set_xticklabels(BU); a.set_title(tt, fontsize=10)
    a.set_xlabel("games B in the game (log scale)"); a.grid(alpha=0.3)
ax[0].set_ylabel("mean gap to the optimum against the best candidate\n(0 = best candidate chosen)"); ax[1].legend(fontsize=8, loc="upper right")
fig.suptitle("Allocating the games of the final choice (generic black box, D = 6, noise 0.15 per game)", fontsize=11)
fig.text(0.5, 0.005, "200 repetitions; error bars: standard error of the mean. Candidates: the 16 best of 200 perturbations of Athena's optimum, according to Athena.", ha="center", fontsize=7)
fig.tight_layout(rect=(0, 0.03, 1, 1)); fig.savefig("docs/figures/alloc.png", dpi=150)
