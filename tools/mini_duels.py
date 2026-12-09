"""Expérience 15 : calibration par duels (le jeu ne dit que lequel de deux scores est le plus grand) contre scores observés, petit jeu."""
import os, sys, json, itertools
import numpy as np
from multiprocessing import Pool
from scipy.optimize import minimize
from scipy.stats import norm
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from tools.mini_opt import true_best, pick
from hoi.mini_war import _run
from hoi.psi_update import affine_ridge, rank_discrepancy
STAR = np.array([1.8, 2.0, 1.8]); SD = 0.05; IT = 10; REPS = 20; NA = 6; NG = 20; DPP = 4


def game(u, kt): return float(_run(u, 0.6 * STAR[0], 0.2 * STAR[1], 2.0 * STAR[2], kappa=kt))
def simv(U, p): return _run(np.asarray(U), 0.6 * p[0], 0.2 * p[1], 2.0 * p[2])


def fit_duels(A, D, x0):
    """D : liste (i, j, gagné par i) ; maximise la vraisemblance probit, pas limité à 0,3 autour de x0, bornes [0, 2.2]."""
    I = np.array([d[0] for d in D]); J = np.array([d[1] for d in D]); W = np.array([d[2] for d in D], float)
    lo, hi = np.maximum(x0 - 0.3, 0.0), np.minimum(x0 + 0.3, 2.2)
    def nll(x):
        x = np.clip(x, lo, hi); v = simv(A, x); z = (v[I] - v[J]) / (np.sqrt(2) * SD)
        return -float(np.sum(W * norm.logcdf(z) + (1 - W) * norm.logcdf(-z)))
    o = minimize(nll, x0, method="Nelder-Mead", options=dict(xatol=1e-3, fatol=1e-3, maxiter=400))
    return np.clip(o.x, lo, hi)


def run(args):
    kt, mode, seed = args
    r = np.random.default_rng(seed); x = np.ones(3); keys = ["p1", "p2", "p3"]
    pool = r.uniform(size=(1500, 5)); gp = np.array([game(u, kt) for u in pool]); VB = true_best(lambda u: game(u, kt)); test, gt = pool[:300], gp[:300]
    aud, jh, duels, out = [], [], [], []
    many = lambda ps, q: list(simv(ps, [q["p1"], q["p2"], q["p3"]]))
    for k in range(IT):
        S = simv(pool, x); cand = [pick(lambda u: float(simv(u[None], x)[0]), pool)] + list(pool[np.argsort(-S)[:2]]) + [r.uniform(size=5) for _ in range(3)]
        base = len(aud)
        for u in cand: aud.append(u)
        if mode == "scores":
            for u in cand: jh.append(float(np.mean(np.clip(game(u, kt) + SD * r.normal(size=NG), 0, 1))))
            new, _ = affine_ridge(aud, np.array(jh), dict(zip(keys, x)), many, keys, bounds=(0.0, 2.2)); x = np.array([new[k_] for k_ in keys])
        else:
            for i, j in itertools.combinations(range(NA), 2):
                gi, gj = game(cand[i], kt), game(cand[j], kt)
                for _ in range(DPP):
                    duels.append((base + i, base + j, int(np.clip(gi + SD * r.normal(), 0, 1) > np.clip(gj + SD * r.normal(), 0, 1))))
            x = fit_duels(np.array(aud), duels, x)
        P = simv(test, x); ub = pick(lambda u: float(simv(u[None], x)[0]), pool)
        out.append(dict(err=float(np.mean(np.abs(gt - P))), drank=float(rank_discrepancy(gt, P)), regret=float(VB - game(ub, kt)), psi=x.tolist()))
    return dict(kt=kt, mode=mode, seed=seed, rows=out)


if __name__ == "__main__":
    if os.environ.get("REPLOT") != "1":
        with Pool(4) as P: R = P.map(run, [(kt, m, s) for kt in (0.0, 0.2) for m in ("scores", "duels") for s in range(REPS)])
        json.dump(R, open("output/mini/duels.json", "w"))
    R = json.load(open("output/mini/duels.json"))
    for kt in (0.0, 0.2):
        for m in ("scores", "duels"):
            A = [x for x in R if x["kt"] == kt and x["mode"] == m]
            print(kt, m, " ".join(f"{q} {np.median([x['rows'][-1][q] for x in A]):.4f}" for q in ("err", "drank", "regret")), "psi", np.round(np.median([x["rows"][-1]["psi"] for x in A], 0), 2))
    import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
    ks = np.arange(1, IT + 1); fig, ax = plt.subplots(1, 3, figsize=(14, 4.3))
    for kt, ls in ((0.0, "-"), (0.2, "--")):
        for m, c in (("scores", "#2471a3"), ("duels", "#d95f02")):
            A = [x for x in R if x["kt"] == kt and x["mode"] == m]
            for a, q in zip(ax, ("drank", "err", "regret")):
                M = np.array([[y[q] for y in x["rows"]] for x in A]); a.plot(ks, np.median(M, 0), ls, color=c, lw=2, marker="o", ms=3.5, label=f"{m}, " + ("nu = 0" if kt == 0 else "nu = 0.05 (psi_4 missing)"))
                a.fill_between(ks, np.percentile(M, 25, 0), np.percentile(M, 75, 0), color=c, alpha=0.08)
    ax[0].set_title("Rank discrepancy on 300 unplayed policies\n(reference 0 = perfectly ordered)", fontsize=9)
    ax[1].set_title("Prediction error of the levels\n(mean |game - Athena|, log scale, reference 0)", fontsize=9); ax[1].set_yscale("log")
    ax[2].set_title("Gap to the optimum G* of the policy preferred\n(0 = best policy of the game)", fontsize=9)
    for a in ax: a.axhline(0, color="k", lw=0.8); a.set_xlabel("iteration (120 games each)"); a.grid(alpha=0.3)
    ax[0].legend(fontsize=7)
    fig.text(0.5, 0.005, "Small game, neutral start, 20 runs, medians and quartiles. Scores: 6 audits x 20 games, least squares. Duels: 6 audits, 15 pairs x 4 duels, probit likelihood with the noise 0.05 known.", ha="center", fontsize=7)
    fig.tight_layout(rect=(0, 0.03, 1, 1)); fig.savefig("docs/figures/mini_duels.png", dpi=150)
