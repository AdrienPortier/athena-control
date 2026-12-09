"""Lot E : très long run du mini-jeu ; erreur maximale mesurée contre la borne théorique delta_k (Thm convergence (i)), perte contre 2 delta_k (ii)."""
import json
import numpy as np
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
R = json.load(open("output/mini/long_minimax.json")); nus = sorted({r["nu"] for r in R})
fig, ax = plt.subplots(2, 2, figsize=(12, 8), sharex=True)
for j, nu in enumerate(nus):
    rs = [r for r in R if r["nu"] == nu]; ks = np.arange(1, len(rs[0]["rows"]) + 1)
    for i, (meas, bnd, ml, bl, tt) in enumerate((("sup_disc", "delta_k", "largest error measured on 1500 unplayed policies", "theoretical bound delta_k = nu_hat + 2t + (L_H+L_A) h", "Largest gap between the game and Athena"),
                                                  ("regret", None, "gap to the optimum measured", "theoretical bound 2 delta_k", "Loss of the policy returned"))):
        a = ax[i][j]; M = np.array([[x[meas] for x in r["rows"]] for r in rs]); B = np.array([[x["delta_k"] * (1 if bnd else 2) for x in r["rows"]] for r in rs])
        a.plot(ks, np.median(M, 0), color="#2471a3", lw=2, label=ml); a.fill_between(ks, M.min(0), M.max(0), color="#2471a3", alpha=0.18)
        a.plot(ks, np.median(B, 0), color="#c0392b", lw=2, label=bl); a.fill_between(ks, B.min(0), B.max(0), color="#c0392b", alpha=0.12)
        a.axhline(1.0, color="k", ls="--", lw=1); a.text(ks[-1], 1.05, "1 = whole range of scores", ha="right", fontsize=7)
        if i == 0 and nu > 0: a.axhline(nu, color="gray", ls=":", lw=1.3); a.text(ks[-1], nu * 1.1, "floor nu (unavoidable)", ha="right", fontsize=7)
        a.set_yscale("log"); a.set_ylim(5e-4, 8); a.grid(alpha=0.25, which="both"); a.legend(fontsize=7, loc="lower left")
        a.set_title(f"nu = {nu}: {tt}", fontsize=9)
        if i == 1: a.set_xlabel("iteration (each = 120 games in the game)")
fig.text(0.5, 0.005, "Medians over 8 runs, bands = min to max. Both bounds are computed from the audits as in Theorem (convergence); the dashed line at 1 is the whole range of scores, a bound above it says nothing." + chr(10) +
         "Reference for a useful bound: close to the blue curve. A bound below the blue curve would be violated.", ha="center", fontsize=7)
plt.tight_layout(rect=(0, 0.05, 1, 1)); plt.savefig("docs/figures/mini_bound.png", dpi=120)
for nu in nus:
    rs = [r for r in R if r["nu"] == nu]
    for k in (0, 9, 19, 39):
        print(nu, "iter", k + 1, "sup", np.median([r["rows"][k]["sup_disc"] for r in rs]).round(3), "delta_k", np.median([r["rows"][k]["delta_k"] for r in rs]).round(3), "t_k", np.median([r["rows"][k]["t_k"] for r in rs]).round(3), "regret", np.median([r["rows"][k]["regret"] for r in rs]).round(3))
