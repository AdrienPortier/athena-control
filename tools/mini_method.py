"""Lot A refait : figures de méthode sur le mini-jeu. La boucle à deux phases écrite en clair (une version didactique, voir le papier).
Itération : (1) Athena cherche avec ses constantes actuelles, (2) 6 audits de 20 parties dans le jeu, (3) recalibrage de psi sur tous les audits, (4) on recommence.
Extension : au tour EXT, on libère une constante supplémentaire (le coût de ravitaillement, gelé à 0) pour que le simulateur ait le mécanisme du jeu."""
import os, sys
import numpy as np
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from tools.mini_opt import true_best, pick
from hoi.mini_war import _run
from hoi.psi_update import affine_minimax
STAR = np.array([1.8, 2.0, 1.8, 1.0]); SD = 0.05; NG = 20; IT = 12; EXT = 6
game = lambda u, kt: float(_run(u, 0.6 * STAR[0], 0.2 * STAR[1], 2.0 * STAR[2], kappa=kt))
def sim(u, p): return float(_run(np.asarray(u), 0.6 * p["p1"], 0.2 * p["p2"], 2.0 * p["p3"], kappa=0.2 * p.get("p4", 0.0)))
def run(seed, kt, ext):
    r = np.random.default_rng(seed); psi = dict(p1=1.0, p2=1.0, p3=1.0); keys = ["p1", "p2", "p3"]
    test = r.uniform(size=(400, 5)); gt = np.array([game(u, kt) for u in test]); pool = r.uniform(size=(3000, 5)); gpool = np.array([game(u, kt) for u in pool]); VB = true_best(lambda u: game(u, kt))
    aud, jh, out = [], [], []; best = None
    for k in range(IT):
        if ext is not None and k == ext: keys = keys + ["p4"]; psi["p4"] = 0.0
        S = np.array([sim(u, psi) for u in pool]); cand = [pick(lambda u: sim(u, psi), pool)] + list(pool[np.argsort(-S)[:2]]) + [r.uniform(size=5) for _ in range(3)]
        best = pool[int(np.argmax(S))]
        for u in cand: aud.append(u); jh.append(game(u, kt) + SD / np.sqrt(NG) * r.normal())
        pre = np.array([sim(u, psi) for u in test])
        new, _ = affine_minimax(aud, np.array(jh), psi, lambda ps, q: [sim(u, q) for u in ps], keys, bounds=(0.0, 2.2)); psi = {**psi, **new}
        post = np.array([sim(u, psi) for u in test]); bestn = pick(lambda u: sim(u, psi), pool)
        out.append(dict(psi=dict(psi), err=float(np.mean(np.abs(gt - post))), pred=post.copy(), best=bestn, regret=float(VB - game(bestn, kt))))
    return out, gt
# ---- figure 1 : un run, ν = 0 (rien ne manque) ----
o, gt = run(0, 0.0, None); ks = np.arange(1, IT + 1)
fig, ax = plt.subplots(2, 2, figsize=(12, 8.5))
a = ax[0][0]
for i, (c, nm) in enumerate(zip(["#c0392b", "#2471a3", "#27ae60"], ["(true 1.8)", "(true 2.0)", "(true 1.8)"])):
    a.plot(ks, [x["psi"]["p%d" % (i + 1)] for x in o], "o-", color=c, label="parameter %d %s" % (i + 1, nm)); a.axhline(STAR[i], color=c, ls="--", lw=1)
a.axhline(1.0, color="gray", ls=":", lw=1); a.text(IT, 1.03, "neutral start = 1", ha="right", fontsize=7)
a.set_title("(a) The parameters move from the neutral start toward the true values\n(dashed = true value, hidden from the method)", fontsize=9); a.set_xlabel("iteration (6 audits of 20 games each)"); a.set_ylabel("value of the parameter"); a.legend(fontsize=7); a.grid(alpha=.25)
a = ax[0][1]
for it, c in ((0, "#c0392b"), (2, "#e67e22"), (IT - 1, "#27ae60")):
    a.scatter(gt, o[it]["pred"], s=5, color=c, alpha=0.5, label="after iteration %d" % (it + 1))
a.plot([0, 1], [0, 1], "k-", lw=1); a.text(0.5, 0.45, "perfect prediction", rotation=40, fontsize=7); a.set_xlim(0, 0.9); a.set_ylim(0, 0.9)
a.set_title("(b) Athena's prediction against the game, on 400 policies never played\n(points on the black line = Athena predicts the game)", fontsize=9); a.set_xlabel("score in the game"); a.set_ylabel("score predicted by Athena"); a.legend(fontsize=7); a.grid(alpha=.25)
a = ax[1][0]; M = np.array([x["best"] for x in o] + [pool_best for pool_best in [None]][:0])
from tools.mini_opt import maximize; opt = maximize(lambda u: game(u, 0.0), np.random.default_rng(0).uniform(size=(64, 5)), top=8)[1]
H = np.vstack([M, opt]); im = a.imshow(H, aspect="auto", cmap="viridis", vmin=0, vmax=1)
a.set_yticks(range(IT + 1)); a.set_yticklabels(["iter %d" % k for k in ks] + ["best in the game"], fontsize=7); a.set_xticks(range(5)); a.set_xticklabels(["period %d" % (i + 1) for i in range(5)], fontsize=8)
a.set_title("(c) Policy Athena prefers at each iteration\n(colour = value of the coordinate in [0, 1]; last row = best policy of the game)", fontsize=9); plt.colorbar(im, ax=a, fraction=0.04)
a = ax[1][1]
res = [run(s, 0.0, None)[0] for s in range(20)]; E = np.array([[x["err"] for x in o_] for o_ in res]); Rg = np.array([[x["regret"] for x in o_] for o_ in res])
a.plot(ks, np.median(E, 0), "o-", color="#2471a3", label="prediction error (mean over 400 policies)"); a.fill_between(ks, np.percentile(E, 25, 0), np.percentile(E, 75, 0), color="#2471a3", alpha=.12)
a.plot(ks, np.median(Rg, 0), "s-", color="#c0392b", label="gap to the optimum of the policy preferred"); a.fill_between(ks, np.percentile(Rg, 25, 0), np.percentile(Rg, 75, 0), color="#c0392b", alpha=.12)
a.axhline(0.011, color="gray", ls=":", lw=1.2); a.text(IT, 0.0125, "noise of one audit 0.011", ha="right", fontsize=7); a.axhline(0, color="k", lw=0.8); a.set_yscale("symlog", linthresh=1e-3); a.set_ylim(0, 0.3)
a.set_title("(d) Both errors against the iterations (reference 0 = perfect)\n20 runs, medians, bands = quartiles", fontsize=9); a.set_xlabel("iteration"); a.legend(fontsize=7); a.grid(alpha=.25)
fig.text(0.5, 0.005, "Small war game, 5 periods, nu = 0 (Athena can reproduce the game). Panels (a)-(c): one run. The method never sees the true parameters: it sees only the scores of the audited policies.", ha="center", fontsize=7)
plt.tight_layout(rect=(0, 0.02, 1, 1)); plt.savefig("docs/figures/mini_method.png", dpi=120)
# ---- figure 2 : extension du domaine, jeu avec coût de ravitaillement ----
res_n = [run(s, 0.2, None)[0] for s in range(20)]; res_e = [run(s, 0.2, EXT)[0] for s in range(20)]
fig, ax = plt.subplots(1, 3, figsize=(15, 4.8))
for rs, c, nm in ((res_n, "#7f8c8d", "3 constants only"), (res_e, "#c0392b", "parameter 4 freed at iteration %d" % (EXT + 1))):
    E = np.array([[x["err"] for x in o_] for o_ in rs]); ax[0].plot(ks, np.median(E, 0), "o-", color=c, label=nm); ax[0].fill_between(ks, np.percentile(E, 25, 0), np.percentile(E, 75, 0), color=c, alpha=.1)
    Rg = np.array([[x["regret"] for x in o_] for o_ in rs]); ax[1].plot(ks, np.median(Rg, 0), "o-", color=c, label=nm); ax[1].fill_between(ks, np.percentile(Rg, 25, 0), np.percentile(Rg, 75, 0), color=c, alpha=.1)
ax[0].axhline(0.011, color="gray", ls=":", lw=1.2); ax[0].text(IT, 0.0125, "noise of one audit 0.011", ha="right", fontsize=7); ax[0].axvline(EXT + 0.5, color="k", ls="--", lw=0.8)
ax[0].set_title("(a) Prediction error: without parameter 4 it stalls,\nwith it the error falls (reference 0 = perfect)", fontsize=9); ax[0].set_ylabel("mean |game - Athena| on 400 policies"); ax[0].set_yscale("log")
ax[1].axvline(EXT + 0.5, color="k", ls="--", lw=0.8); ax[1].set_title("(b) Gap to the optimum G* of the policy preferred\n(0 = best policy of the game)", fontsize=9); ax[1].set_ylabel("gap to the optimum G*")
P = np.array([[x["psi"].get("p4", np.nan) for x in o_] for o_ in res_e]); ax[2].plot(ks, np.nanmedian(P, 0), "o-", color="#c0392b"); ax[2].fill_between(ks, np.nanpercentile(P, 25, 0), np.nanpercentile(P, 75, 0), color="#c0392b", alpha=.12)
ax[2].axhline(1.0, color="#c0392b", ls="--", lw=1); ax[2].text(IT, 1.03, "true value 1", ha="right", fontsize=7); ax[2].axhline(0, color="k", lw=0.8)
ax[2].set_title("(c) Parameter 4, started at 0 when freed\n(dashed = true value)", fontsize=9); ax[2].set_ylabel("value of parameter 4")
for a in ax: a.set_xlabel("iteration"); a.grid(alpha=.25)
ax[0].legend(fontsize=7); ax[1].legend(fontsize=7)
fig.text(0.5, 0.005, "Game with a mechanism that Athena lacks, carried by parameter 4 (nu = 0.05); 20 runs, medians, bands = quartiles. Here the mechanism to free is named in advance; Experiments 12 and 13 test whether the loop finds it by itself.", ha="center", fontsize=7)
plt.tight_layout(rect=(0, 0.03, 1, 1)); plt.savefig("docs/figures/mini_extension_domain.png", dpi=120)
print("psi final run0", {k: round(v, 2) for k, v in o[-1]["psi"].items()}, "err", [round(x["err"], 4) for x in o][::3])
print("ext median err last", np.median([x[-1]["err"] for x in res_e]), "noext", np.median([x[-1]["err"] for x in res_n]), "p4", np.nanmedian(P, 0)[-1])
