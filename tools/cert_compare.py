"""Lot B : trois certificats sur le banc générique (sortie de tools/generic_bench.py --out output/cert/results.json)."""
import json, os
import numpy as np
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
R = json.load(open("output/cert/results.json"))
cfgs = [(D, nu) for D in (3, 6) for nu in (0.0, 0.05)]
names = ["global certificate\n(with coverage term, Hoeffding)", "audited policies, rank,\nHoeffding margin", "audited policies, rank,\nsub-Gaussian margin"]
cols = ["#c0392b", "#e67e22", "#8e44ad"]
fig, ax = plt.subplots(figsize=(10.5, 5.2))
w = 0.2
for i, (D, nu) in enumerate(cfgs):
    ex = [r["extra"] for r in R if r["D"] == D and r["nu"] == nu]
    vals = [np.median([e[k] for e in ex]) for k in ("cert_global", "cert_rank_h", "cert_rank_sg")]
    loss = np.median([e["loss_C"] for e in ex])
    for j, (v, c) in enumerate(zip(vals, cols)):
        ax.bar(i + (j - 1.5) * w, v, w, color=c, label=names[j] if i == 0 else None); ax.text(i + (j - 1.5) * w, v + 0.03, f"{v:.2f}", ha="center", fontsize=8)
    ax.bar(i + 1.5 * w, loss, w, color="#27ae60", label="loss actually measured\n(best audited value - value of Athena's pick)" if i == 0 else None); ax.text(i + 1.5 * w, loss + 0.03, f"{loss:.3f}", ha="center", fontsize=8)
ax.axhline(1, color="k", ls="--"); ax.text(3.55, 1.03, "1 = whole range of scores: a bound above it says nothing", ha="right", fontsize=8)
ax.axhline(0, color="k", lw=0.8)
ax.set_xticks(range(4)); ax.set_xticklabels([f"{D} policy parameters\nnu = {nu}" for D, nu in cfgs], fontsize=8)
ax.set_ylabel("guaranteed bound on the loss, and loss observed"); ax.set_ylim(0, 2.9)
ax.set_title("Making the certificate informative: bound on the loss for 36 audited policies, 50 games each\n(median of 10 runs; lower bound = tighter; the bound must stay above the green bar)", fontsize=10)
ax.legend(fontsize=8, loc="upper right", ncol=2); ax.grid(alpha=.25, axis="y")
ok = np.mean([r["extra"]["cert_rank_sg"] >= r["extra"]["loss_C"] for r in R]); okh = np.mean([r["extra"]["ok_sg"] for r in R])
fig.text(0.5, 0.005, f"Certificate = 2 x (rank discrepancy of the audits + statistical margin). The sub-Gaussian margin assumes scores with spread sigma (here estimated at about 0.14 from 3 audits); it is an assumption, not a theorem." + chr(10) +
         f"Bound kept in {ok * 100:.0f}% of the {len(R)} runs; all audited estimates fell within the margin in {okh * 100:.0f}% of runs." + chr(10) + "The bound covers the best AUDITED policy, not the global optimum (global gap to the optimum about 0.03).", ha="center", fontsize=7)
plt.tight_layout(rect=(0, 0.1, 1, 1)); os.makedirs("docs/figures", exist_ok=True); plt.savefig("docs/figures/cert_compare.png", dpi=125)
print("ok", ok, okh)
