"""Expérience 16 : audit actif. Les 3 audits d'exploration de chaque itération sont tirés au hasard, au point le plus éloigné des audits passés
(réduit la distance de remplissage h_k du théorème), ou là où la prédiction d'Athena est la plus sensible à psi (informatif pour la calibration)."""
import os, sys, json
import numpy as np
from multiprocessing import Pool
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from tools.mini_opt import true_best, pick
from hoi.mini_war import _run
from hoi.psi_update import affine_ridge, rank_discrepancy
STAR = np.array([1.8, 2.0, 1.8]); SD = 0.05; IT = 10; REPS = 20; NG = 20
RULES = ["random", "farthest point", "most sensitive to psi"]


def game(u, kt): return float(_run(u, 0.6 * STAR[0], 0.2 * STAR[1], 2.0 * STAR[2], kappa=kt))
def simv(U, p): return _run(np.asarray(U), 0.6 * p[0], 0.2 * p[1], 2.0 * p[2])


def run(args):
    kt, rule, seed = args
    r = np.random.default_rng(seed); x = np.ones(3); keys = ["p1", "p2", "p3"]
    pool = r.uniform(size=(1500, 5)); gp = np.array([game(u, kt) for u in pool]); VB = true_best(lambda u: game(u, kt)); test, gt = pool[:300], gp[:300]
    aud, jh, out = [], [], []
    many = lambda ps, q: list(simv(ps, [q["p1"], q["p2"], q["p3"]]))
    for k in range(IT):
        S = simv(pool, x); cand = [pick(lambda u: float(simv(u[None], x)[0]), pool)] + list(pool[np.argsort(-S)[:2]])
        C = r.uniform(size=(500, 5))                       # candidats d'exploration
        for _ in range(3):
            if rule == "random":
                u = C[r.integers(len(C))]
            elif rule == "farthest point":
                P = np.array(aud + cand); d = np.min(np.linalg.norm(C[:, None, :] - P[None, :, :], axis=2), axis=1); u = C[int(np.argmax(d))]
            else:
                g = np.stack([(simv(C, x + 0.05 * e) - simv(C, x - 0.05 * e)) / 0.1 for e in np.eye(3)], 1)
                if aud or cand:   # éviter de répéter : pénaliser la proximité des audits déjà choisis
                    P = np.array(aud + cand); d = np.min(np.linalg.norm(C[:, None, :] - P[None, :, :], axis=2), axis=1)
                else:
                    d = np.ones(len(C))
                u = C[int(np.argmax(np.linalg.norm(g, axis=1) * np.minimum(d / 0.3, 1.0)))]
            cand.append(u)
        for u in cand: aud.append(u); jh.append(float(np.mean(np.clip(game(u, kt) + SD * r.normal(size=NG), 0, 1))))
        new, _ = affine_ridge(aud, np.array(jh), dict(zip(keys, x)), many, keys, bounds=(0.0, 2.2)); x = np.array([new[q] for q in keys])
        Pt = simv(test, x); ub = pick(lambda u: float(simv(u[None], x)[0]), pool)
        A = np.array(aud); h = float(np.max(np.min(np.linalg.norm(test[:, None, :] - A[None, :, :], axis=2), axis=1)))
        out.append(dict(err=float(np.mean(np.abs(gt - Pt))), drank=float(rank_discrepancy(gt, Pt)), regret=float(VB - game(ub, kt)), h=h, perr=float(np.max(np.abs(x - STAR)))))
    return dict(kt=kt, rule=rule, seed=seed, rows=out)


if __name__ == "__main__":
    if os.environ.get("REPLOT") != "1":
        with Pool(4) as P: R = P.map(run, [(kt, ru, s) for kt in (0.0, 0.2) for ru in RULES for s in range(REPS)])
        json.dump(R, open("output/mini/active.json", "w"))
    R = json.load(open("output/mini/active.json"))
    for kt in (0.0, 0.2):
        for ru in RULES:
            A = [x for x in R if x["kt"] == kt and x["rule"] == ru]
            print(kt, ru, " ".join(f"{q} {np.median([x['rows'][-1][q] for x in A]):.4f}" for q in ("err", "drank", "regret", "h", "perr")), "err@4", round(float(np.median([x["rows"][3]["err"] for x in A])), 4))
    import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
    ks = np.arange(1, IT + 1); col = dict(zip(RULES, ["#7f7f7f", "#1b9e77", "#d95f02"]))
    fig, ax = plt.subplots(1, 3, figsize=(14, 4.3))
    for kt, ls in ((0.0, "-"), (0.2, "--")):
        for ru in RULES:
            A = [x for x in R if x["kt"] == kt and x["rule"] == ru]
            for a, q in zip(ax, ("err", "h", "perr")):
                M = np.array([[y[q] for y in x["rows"]] for x in A]); a.plot(ks, np.median(M, 0), ls, color=col[ru], lw=2, marker="o", ms=3.5, label=f"{ru}, " + ("nu = 0" if kt == 0 else "nu = 0.05"))
    ax[0].set_yscale("log"); ax[0].set_title("Prediction error on 300 unplayed policies\n(mean |game - Athena|, log scale, reference 0)", fontsize=9)
    ax[1].set_title("Fill distance h_k of the audits\n(largest distance from a test policy to the nearest audit; reference 0)", fontsize=9)
    ax[2].set_title("Error on the parameters\n(max |psi - psi*|, reference 0)", fontsize=9)
    for a in ax: a.axhline(0, color="k", lw=0.8); a.set_xlabel("iteration (6 audits of 20 games)"); a.grid(alpha=0.3)
    ax[2].legend(fontsize=7)
    fig.text(0.5, 0.005, "Small game, neutral start, least squares, 20 runs, medians. Each iteration: Athena's 3 best policies plus 3 exploration audits chosen by the rule.", ha="center", fontsize=7)
    fig.tight_layout(rect=(0, 0.03, 1, 1)); fig.savefig("docs/figures/mini_active.png", dpi=150)
