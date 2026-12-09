import json, itertools, sys, os, numpy as np, matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
sys.path.insert(0, "tools"); from mini_adv import J, U, STAR
B = ["passive", "raid", "build-up", "human"]
H = np.array([[J(u, b, STAR) for b in B] for u in U])
pols = {"best for the mean over the 3 behaviours": int(np.argmax(H[:, :3].mean(1))), "best for the worst of the 3 behaviours": int(np.argmax(H[:, :3].min(1))), "best against the earlier raid (not in the set)": int(np.argmax(H[:, 3]))}
col = ["#7f7f7f", "#c0392b", "#2471a3"]; x = np.arange(4); w = 0.26
fig, ax = plt.subplots(figsize=(10, 4.2))
for i, (lab, j) in enumerate(pols.items()):
    m = U[j]; ax.bar(x + (i - 1) * w, H[j], w, color=col[i], label=f"{lab}: m = {tuple(float(v) for v in m)}")
    for k in range(4): ax.text(x[k] + (i - 1) * w, H[j, k] + 0.01, f"{H[j, k]:.2f}", ha="center", fontsize=7)
ax.set_xticks(x); ax.set_xticklabels(["passive", "raid at period 3", "build-up", "raid at period 2\n(unmodelled behaviour)"]); ax.axhline(0, color="k", lw=1)
ax.set_ylabel("value in the game (0 = lost)"); ax.set_ylim(0, 0.75); ax.legend(fontsize=7.5, loc="upper right"); ax.grid(alpha=0.3, axis="y")
ax.set_title("Experiment 13: mean against robust criterion, small game, 3125 policies valued exactly", fontsize=10)
fig.tight_layout(); fig.savefig("docs/figures/mini_adv.png", dpi=150)
