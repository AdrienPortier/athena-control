import json, numpy as np, matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
R = json.load(open("output/mini/duel_cert.json")); NS = [20, 80, 320]; K = 6; G = [n * (K - 1) for n in NS]
fig, ax = plt.subplots(figsize=(7.5, 4.3))
for key, c, lab in (("cert_duel", "#d95f02", "certificate from duels only (Prop. 2.15)"), ("cert_score", "#2471a3", "certificate from scores, same games (Prop. 2.12)")):
    v = [np.median([x[key] for x in R if x["n"] == n]) for n in NS]; ax.plot(G, v, "o-", color=c, lw=2, ms=6, label=lab)
mx = max(x["loss"] for x in R); mn = np.mean([x["loss"] for x in R])
ax.axhline(mx, color="k", ls="--", lw=1.5, label=f"largest loss actually incurred over all runs ({mx:.4f})")
ax.axhline(mn, color="k", ls=":", lw=1.5, label=f"mean loss actually incurred ({mn:.4f})")
ax.set_xscale("log"); ax.set_yscale("log"); ax.set_xticks(G); ax.set_xticklabels(G); ax.minorticks_off()
ax.set_xlabel("games per candidate policy (log scale)"); ax.set_ylabel("bound on the loss of Athena's choice\n(median over 200 runs, log scale)")
ax.set_title("Certificate from duels only against certificate from scores, 6 candidates, small game", fontsize=10); ax.legend(fontsize=7.5); ax.grid(alpha=0.3)
fig.tight_layout(); fig.savefig("docs/figures/mini_duel_cert.png", dpi=150)
