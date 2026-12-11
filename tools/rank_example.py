"""Lot D : un exemple où le critère de valeur échoue et où le critère de rang réussit (secondes).
Jeu : J_H(x) = 0.5 + 0.30 a* x - 0.20 b* x^2, a* = 1.0, b* = 1.5 (x = paramètre de la politique, dans [0,1]).
Simulateur : J_A(x; psi) = 0.5 + 0.30 psi_a x - 0.20 psi_b x^2 - 0.25 (un décalage de niveau de -0.25 qu'aucune constante ne peut corriger),
Les constantes psi = (psi_a, psi_b) partent de (1, 1) ; 12 audits. Le critère de valeur (pire cas) cherche à annuler les résidus, donc à compenser le décalage."""
import os, sys
import numpy as np
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from hoi.psi_update import affine_minimax, affine_rank, rank_discrepancy

KEYS = ["a", "b"]
STAR = dict(a=1.0, b=1.5)
OFFSET = -0.25
jh_f = lambda x, p: 0.5 + 0.30 * p["a"] * x - 0.20 * p["b"] * x ** 2
ja_f = lambda x, p: jh_f(x, p) + OFFSET
xs = np.linspace(0.04, 0.96, 12)
audits = [float(v) for v in xs]
jh = [jh_f(x, STAR) for x in audits]
ja_many = lambda ps, psi: [ja_f(x, psi) for x in ps]
grid = np.linspace(0, 1, 2001)


def run(criterion, iters=5):
    psi = dict(a=1.0, b=1.0)
    for _ in range(iters):
        if criterion == "value":
            psi, _ = affine_minimax(audits, jh, psi, ja_many, KEYS, bounds=(0.4, 2.2))
        else:
            psi, _ = affine_rank(audits, jh, psi, ja_many, KEYS, bounds=(0.4, 2.2))
    return psi


def evaluate(psi):
    pred = np.array(ja_many(list(grid), psi)); xhat = grid[int(np.argmax(pred))]
    best = jh_f(grid, STAR).max()
    return dict(psi=psi, regret=float(best - jh_f(xhat, STAR)), xhat=float(xhat),
                delta=float(np.max(np.abs(np.array(jh) - np.array(ja_many(audits, psi))))),
                delta_rank=float(rank_discrepancy(jh, ja_many(audits, psi))))


res = {"start ($\\psi = 1$)": evaluate(dict(a=1.0, b=1.0)), "value criterion": evaluate(run("value")), "rank criterion": evaluate(run("rank"))}
print("optimum du jeu : x* =", float(grid[int(np.argmax(jh_f(grid, STAR)))]), " vraies constantes", STAR, " decalage cache", OFFSET)
for k, v in res.items():
    print(f"{k:16s} psi=({v['psi']['a']:.2f},{v['psi']['b']:.2f})  delta={v['delta']:.3f}  delta_rank={v['delta_rank']:.3f}  x choisi={v['xhat']:.2f}  regret={v['regret']:.4f}")

fig, ax = plt.subplots(1, 3, figsize=(14, 4.6))
cols = {"start ($\\psi = 1$)": "#7f8c8d", "value criterion": "#c0392b", "rank criterion": "#2471a3"}
xx = np.linspace(0, 1, 200)
for k, v in res.items():
    ax[0].plot(xx, ja_f(xx, v["psi"]), color=cols[k], label=f"Athena, {k}")
    ax[1].scatter(jh, ja_many(audits, v["psi"]), color=cols[k], s=26, label=k)
ax[0].plot(xx, jh_f(xx, STAR), "k", lw=2, label="the game (reference)")
ax[0].set_xlabel("strategy parameter $x$"); ax[0].set_ylabel("value"); ax[0].set_title("(a) Values as functions of the strategy\n(black: the game, the target)", fontsize=10); ax[0].legend(fontsize=7); ax[0].grid(alpha=.3)
ax[1].set_xlabel("value in the game of an audited strategy"); ax[1].set_ylabel("value predicted by Athena")
ax[1].set_title("(b) Is the ranking preserved?\n(a rising cloud: same ranking as the game)", fontsize=10); ax[1].legend(fontsize=7); ax[1].grid(alpha=.3)
ks = list(res); ax[2].bar(range(3), [res[k]["regret"] for k in ks], color=[cols[k] for k in ks])
for i, k in enumerate(ks): ax[2].text(i, res[k]["regret"] + 0.0005, f"{res[k]['regret']:.4f}", ha="center", fontsize=8)
ax[2].axhline(0, color="k", lw=.8); ax[2].text(2.45, 0.004, "0: optimal strategy found", ha="right", fontsize=7)
ax[2].set_xticks(range(3)); ax[2].set_xticklabels(["no calibration", "value\ncriterion", "rank\ncriterion"]); ax[2].set_ylabel("gap to the optimum $G^\\star$"); ax[2].set_title("(c) Value lost in the game\nby the strategy Athena picks", fontsize=10)
fig.text(0.5, 0.005, "Athena is off by a constant level (-0.25) that no constant can correct. The value criterion tries to cancel the residuals and distorts the constants; the rank criterion ignores the level." + chr(10) + "$\\delta_{\\mathrm{rank}}$: half the largest ranking inversion between Athena and the game on the audits.", ha="center", fontsize=7)
plt.tight_layout(rect=(0, 0.07, 1, 1)); os.makedirs("docs/figures", exist_ok=True); plt.savefig("docs/figures/rank_example.png", dpi=125)
