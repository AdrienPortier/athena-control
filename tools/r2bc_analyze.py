"""R2b : vitesse de (δ_k − ν) contre B^{-1/(D+2)} ; R2c : fréquence du certificat."""
import json, numpy as np
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
b = json.load(open("output/generic_r2b/ridge.json")); c = json.load(open("output/generic_r2c/ridge.json"))
out = {"r2b": {}, "r2c": {}}
fig, ax = plt.subplots(1, 2, figsize=(10, 3.8))
for D, col in ((3, "#1f77b4"), (6, "#2ca02c"), (12, "#d62728")):
    rr = [r for r in b if r["D"] == D]
    g = np.array([x["games"] for x in rr[0]["rows"]], float)
    M = np.array([[x["sup_disc"] for x in r["rows"]] for r in rr])
    med = np.median(M, 0); ex = np.maximum(med - 0.05, 1e-4)          # sup_disc − ν (ν = 0.05)
    ax[0].loglog(g, ex, color=col, label=f"D={D}")
    sel = g >= g[len(g) // 3]
    slope = np.polyfit(np.log(g[sel]), np.log(ex[sel]), 1)[0]
    out["r2b"][D] = dict(slope=float(slope), predicted=-1.0 / (D + 2), games_max=int(g[-1]), final_excess=float(ex[-1]), final_sup_disc=float(med[-1]))
    R = np.array([[x["regret"] for x in r["rows"]] for r in rr])
    ax[1].semilogx(g, np.median(R, 0), color=col, label=f"D={D}")
ax[0].set_title("median of sup gap minus nu, against games B"); ax[0].set_xlabel("games B"); ax[0].legend(); ax[0].grid(alpha=.3, which="both")
ax[1].set_title("median regret"); ax[1].set_xlabel("games B"); ax[1].grid(alpha=.3)
plt.tight_layout(); plt.savefig("output/generic_r2b/r2b.png", dpi=130)
# R2c : certificat 2*delta_k contre gap to the optimum réel, au dernier itéré
for D in (3, 6):
    for nu in (0.0, 0.05):
        rr = [r for r in c if r["D"] == D and abs(r["nu"] - nu) < 1e-9]
        last = [r["rows"][-1] for r in rr]
        cert = np.array([2 * x["delta_k"] for x in last]); reg = np.array([x["regret"] for x in last])
        out["r2c"][f"D{D}_nu{nu}"] = dict(n=len(rr), t_k=float(np.median([x["t_k"] for x in last])), cert_median=float(np.median(cert)),
                                          regret_median=float(np.median(reg)), covered=float(np.mean(reg <= cert)), nontrivial=float(np.mean(cert < 1.0)))
json.dump(out, open("output/generic_r2b/summary.json", "w"), indent=1); print(json.dumps(out, indent=1))
