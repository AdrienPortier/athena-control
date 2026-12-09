"""Lot E : la borne delta_k se resserre-t-elle quand les parties par audit augmentent ? Mini-jeu, nu = 0 et 0.05, quelques minutes au plus."""
import os, sys, json
import numpy as np
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from hoi.mini_war import MiniWar
from hoi.psi_update import affine_minimax
from hoi import conv_quantities as Q
from hoi.synthetic_game import KEYS

NS, NGS, REPS = (12, 36, 120), (20, 200, 2000, 20000), 6


def one(N, n, nu, rep):
    g = MiniWar(nu=nu, seed=rep); r = np.random.default_rng(500 + rep)
    U = r.uniform(size=(N, g.D)); aud = [g.pol(u) for u in U]
    jh = np.array([g.jh(a) for a in aud]) + g.sd / np.sqrt(n) * r.normal(size=N)
    ja_many = lambda ps, psi: [g.ja(p, psi) for p in ps]
    psi = {k: 1.0 for k in KEYS}
    for _ in range(6):
        psi, _ = affine_minimax(aud, jh, psi, ja_many, KEYS, bounds=(0.4, 2.2))
    test = r.uniform(size=(1500, g.D)); sup = float(np.max(np.abs(g.jh_u(test) - np.array([g.j_family(u, [psi[k] for k in KEYS]) for u in test]))))
    probes = [g.pol(u) for u in r.uniform(size=(300, g.D))]
    rep_ = Q.report(aud, list(jh), ja_many(aud, psi), n, probes, 0.0, 0.05, g.slots)
    return sup, rep_["delta_k"], rep_["t_k"]


res = {}
for nu in (0.0, 0.05):
    for N in NS:
        for n in NGS:
            v = [one(N, n, nu, rep) for rep in range(REPS)]
            res[f"{nu}_{N}_{n}"] = dict(sup=float(np.median([x[0] for x in v])), bound=float(np.median([x[1] for x in v])), t=float(np.median([x[2] for x in v])))
            print(nu, N, n, {k: round(x, 3) for k, x in res[f"{nu}_{N}_{n}"].items()}, flush=True)
json.dump(res, open("output/mini/tight.json", "w"))
fig, ax = plt.subplots(1, 2, figsize=(13, 4.8), sharey=True); cols = {12: "#e67e22", 36: "#8e44ad", 120: "#16a085"}
for a, nu in zip(ax, (0.0, 0.05)):
    for N in NS:
        a.plot(NGS, [res[f"{nu}_{N}_{n}"]["sup"] for n in NGS], "o-", color=cols[N], label=f"measured error, {N} audits")
        a.plot(NGS, [res[f"{nu}_{N}_{n}"]["bound"] for n in NGS], "s--", color=cols[N], label=f"theoretical bound, {N} audits")
    a.axhline(1.0, color="k", ls="--", lw=1); a.text(NGS[-1], 1.06, "1 = whole range of scores", ha="right", fontsize=7)
    if nu > 0: a.axhline(nu, color="gray", ls=":", lw=1.3); a.text(NGS[-1], nu * 1.1, "floor nu", ha="right", fontsize=7)
    a.set_xscale("log"); a.set_yscale("log"); a.grid(alpha=.25, which="both"); a.set_xlabel("games per audit (log scale)"); a.set_title(f"nu = {nu}", fontsize=10)
    a.legend(fontsize=7, ncol=2, loc="lower left")
ax[0].set_ylabel("largest gap between game and Athena (solid)\nand theoretical bound delta_k (dashed)")
fig.text(0.5, 0.005, "Small war game, neutral start, 6 calibration steps; medians over 6 runs; audits spread at random. The bound of Theorem (convergence)(i) = nu_hat + 2 t + (L_H + L_A) h; the dashed line at 1 is the whole range of scores." + chr(10) + "Reference for a useful bound: dashed curves close to solid ones. Measured error is the largest gap on 1500 unplayed policies.", ha="center", fontsize=7)
plt.tight_layout(rect=(0, 0.06, 1, 1)); plt.savefig("docs/figures/mini_tight.png", dpi=120)
