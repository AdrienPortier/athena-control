"""R2a : critère du pire cas contre moindres carrés pénalisés, sur le banc générique (D=6)."""
import json, numpy as np
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
R = {c: json.load(open(f"output/generic_r2a/{c}.json")) for c in ("minimax", "ridge")}
fig, ax = plt.subplots(1, 3, figsize=(13, 3.8))
col = {"minimax": "#c0392b", "ridge": "#2471a3"}
summ = {}
for c, res in R.items():
    for nu, ls in ((0.0, "-"), (0.05, "--")):
        rr = [r for r in res if abs(r["nu"] - nu) < 1e-9]
        if not rr: continue
        g = np.array([x["games"] for x in rr[0]["rows"]])
        for j, key in enumerate(("psi_err", "sup_disc", "regret")):
            M = np.array([[x[key] for x in r["rows"]] for r in rr])
            ax[j].plot(g, np.median(M, 0), ls, color=col[c], label=f"{c}, ν={nu}")
            ax[j].fill_between(g, np.percentile(M, 25, 0), np.percentile(M, 75, 0), color=col[c], alpha=0.10)
        summ[f"{c}_nu{nu}"] = {k: float(np.median([r["rows"][-1][k] for r in rr])) for k in ("psi_err", "sup_disc", "regret")} | {"n": len(rr), "games": int(g[-1])}
for a, t in zip(ax, ("error on $psi$ (sup)", "sup gap $J_H-J_A(hatpsi)$ (1500 probes)", "gap to the optimum of the returned policy")):
    a.set_xlabel("games played in the game"); a.set_title(t); a.grid(alpha=.3)
ax[0].legend(fontsize=7)
plt.tight_layout(); plt.savefig("output/generic_r2a/r2a.png", dpi=130)
json.dump(summ, open("output/generic_r2a/summary.json", "w"), indent=1); print(json.dumps(summ, indent=1))
