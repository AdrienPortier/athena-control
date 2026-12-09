"""Lot C : appariement dans la boucle. Jeu à chocs partagés (exp. 8) ; Athena simule la moyenne sur ses propres 200 tirages des mêmes chocs (réalisable).
Bras : {pire cas, rang} x {tirages indépendants, tirages communs aux audits d'une itération}. 20 runs, 10 itérations, 6 audits x 20 parties."""
import os, sys, json
import numpy as np
from multiprocessing import Pool
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from tools.mini_opt import true_best, pick
from hoi.mini_war import _run
from hoi.psi_update import affine_minimax, affine_rank
STAR = np.array([1.8, 2.0, 1.8]); K = ["p1", "p2", "p3"]; NG = 20; IT = 10; NA = 6; REPS = 20
def per_game(u, psi, z):
    z = np.asarray(z, float); z2 = np.cos(7.0 * z + 1.0)
    return _run(np.broadcast_to(np.asarray(u, float), (len(z), 5)), 0.6 * psi[0] * np.exp(0.5 * z2), 0.2 * psi[1], 2.0 * psi[2] * np.exp(0.2 * z))
ZA = np.random.default_rng(99).normal(size=200)           # tirages propres d'Athena
ZT = np.random.default_rng(98).normal(size=4000)          # vérité : espérance
def sim(u, q): return float(per_game(u, [q["p1"], q["p2"], q["p3"]], ZA).mean())
def truth(u): return float(per_game(u, STAR, ZT).mean())
def run(args):
    crit, paired, seed = args
    r = np.random.default_rng(seed); pool = r.uniform(size=(1500, 5)); gp = np.array([truth(u) for u in pool]); VB = true_best(truth)
    test = pool[:300]; gt = gp[:300]
    psi = dict(p1=1.0, p2=1.0, p3=1.0); aud, jh, out = [], [], []
    many = lambda ps, q: [sim(u, q) for u in ps]
    for k in range(IT):
        S = np.array([sim(u, psi) for u in pool]); cand = [pick(lambda u: sim(u, psi), pool)] + list(pool[np.argsort(-S)[:2]]) + [r.uniform(size=5) for _ in range(NA - 3)]
        zc = r.normal(size=NG)
        for u in cand:
            z = zc if paired else r.normal(size=NG); aud.append(u); jh.append(float(per_game(u, STAR, z).mean()))
        f = affine_rank if crit == "rank" else affine_minimax
        new, _ = f(aud, np.array(jh), psi, many, K, bounds=(0.4, 2.2)); psi = {**psi, **new}
        S = np.array([sim(u, psi) for u in pool]); ub = pick(lambda u: sim(u, psi), pool); pt = S[:300]
        d = (gt[:, None] - gt[None, :]); sa = (pt[:, None] - pt[None, :]); inv = np.where((d > 0) & (sa < 0), d, 0.0)
        out.append(dict(regret=float(VB - truth(ub)), err=float(np.mean(np.abs(gt - pt))), drank=float(inv.max() / 2)))
    return dict(crit=crit, paired=paired, seed=seed, rows=out, nocal=float(VB - truth(pick(lambda u: sim(u, dict(p1=1, p2=1, p3=1)), pool))))
if __name__ == "__main__":
    jobs = [(c, p, s) for c in ("minimax", "rank") for p in (False, True) for s in range(REPS)]
    with Pool(4) as P: R = P.map(run, jobs)
    json.dump(R, open("output/mini/paired_loop.json", "w"))
    ks = np.arange(1, IT + 1); fig, ax = plt.subplots(1, 3, figsize=(15, 4.8))
    sty = {("minimax", False): ("#c0392b", "-", "worst-case, independent draws"), ("minimax", True): ("#c0392b", "--", "worst-case, paired draws"),
           ("rank", False): ("#27ae60", "-", "rank, independent draws"), ("rank", True): ("#27ae60", "--", "rank, paired draws")}
    for (c, p), (col, ls, nm) in sty.items():
        rs = [x for x in R if x["crit"] == c and x["paired"] == p]
        for a, key in zip(ax, ("regret", "drank", "err")):
            M = np.array([[y[key] for y in x["rows"]] for x in rs]); a.plot(ks, np.median(M, 0), ls, color=col, marker="o", ms=3.5, label=nm); a.fill_between(ks, np.percentile(M, 25, 0), np.percentile(M, 75, 0), color=col, alpha=0.07)
        print(c, p, {key: round(float(np.median([x["rows"][-1][key] for x in rs])), 4) for key in ("regret", "drank", "err")}, "mean gap to the optimum last", round(float(np.mean([x["rows"][-1]["regret"] for x in rs])), 4))
    nc = np.median([x["nocal"] for x in R]); ax[0].axhline(nc, color="gray", ls=":", lw=1.2); ax[0].text(IT, nc * 1.03, "no calibration", ha="right", fontsize=7)
    tit = ("Gap to the optimum G* of the policy preferred\n(0 = best policy of the game)", "Rank discrepancy on 300 unplayed policies\n(reference 0 = perfectly ordered)", "Prediction error of the levels\n(mean |game - Athena|, reference 0)")
    for a, tt in zip(ax, tit): a.set_title(tt, fontsize=9); a.axhline(0, color="k", lw=0.8); a.grid(alpha=.25); a.set_xlabel("iteration (6 audits of 20 games)")
    ax[2].set_yscale("log"); ax[0].legend(fontsize=7)
    fig.text(0.5, 0.005, "Game with two shared shocks (Experiment 8), nu = 0; Athena simulates the mean over its own 200 draws. Paired = the 6 audits of an iteration use the same 20 draws. 20 runs, medians, bands = quartiles.", ha="center", fontsize=7)
    plt.tight_layout(rect=(0, 0.03, 1, 1)); plt.savefig("docs/figures/mini_paired_loop.png", dpi=120)
