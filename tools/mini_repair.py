"""Expérience 10 : étape 4 déclenchée par la boucle (test du chi-deux sur les résidus, puis choix du paramètre gelé par corrélation résidu/dérivée)."""
import os, sys, json
import numpy as np
from multiprocessing import Pool
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from tools.mini_opt import true_best, pick
from hoi.mini_war import _run
from hoi.psi_update import affine_minimax, affine_ridge
STAR = np.array([1.8, 2.0, 1.8]); SD = 0.05; NG = 20; IT = 12; SH = SD / np.sqrt(NG); REPS = 20
def game(u, kt): return float(_run(u, 0.6 * STAR[0], 0.2 * STAR[1], 2.0 * STAR[2], kappa=kt))
def sim(u, p): return float(_run(np.asarray(u), 0.6 * p["p1"], 0.2 * p["p2"], 2.0 * p["p3"], kappa=0.2 * p.get("p4", 0.0), R=0.5 * p.get("p5", 1.0)))
THR = None
NAME = os.environ.get("NAME", "corr"); TRIG = os.environ.get("TRIG", "fit"); TSTART = int(os.environ.get("TSTART", 3))
def run(args):
    kt, mode, seed = args[:3]; thr = args[3] if len(args) > 3 else None
    r = np.random.default_rng(seed); psi = dict(p1=1.0, p2=1.0, p3=1.0, p4=0.0, p5=1.0); keys = ["p1", "p2", "p3"]
    pool = r.uniform(size=(1500, 5)); gp = np.array([game(u, kt) for u in pool]); VB = true_best(lambda u: game(u, kt)); test, gt = pool[:400], gp[:400]
    aud, jh, out, hits, freed = [], [], [], 0, None; s2 = []; psi_ls = dict(p1=1.0, p2=1.0, p3=1.0, p4=0.0, p5=1.0)
    many = lambda ps, q: [sim(u, q) for u in ps]
    for k in range(IT):
        S = np.array([sim(u, psi) for u in pool]); cand = [pick(lambda u: sim(u, psi), pool)] + list(pool[np.argsort(-S)[:2]]) + [r.uniform(size=5) for _ in range(3)]
        for u in cand:
            aud.append(u)
            if TRIG == "cv":   # 20 parties tirées : la moyenne et la variance d'échantillon sont observées, sans version complète du jeu
                g_ = game(u, kt) + SD * r.normal(size=NG); jh.append(float(g_.mean())); s2.append(float(g_.var(ddof=1)))
            else:
                jh.append(game(u, kt) + SH * r.normal())
        new, _ = affine_minimax(aud, np.array(jh), psi, many, keys, bounds=(0.0, 2.2)); psi = {**psi, **new}
        res = np.array(jh) - np.array([sim(u, psi) for u in aud]); N = len(aud); ratio = float(np.mean(res ** 2) / SH ** 2)
        if TRIG == "ls":   # test sur un ajustement des moindres carrés mené à côté (psi_ls), la calibration de la boucle reste au pire cas
            nw, _ = affine_ridge(aud, np.array(jh), psi_ls, many, keys, bounds=(0.0, 2.2)); psi_ls = {**psi_ls, **nw}
            res_ls = np.array(jh) - np.array([sim(u, psi_ls) for u in aud]); ratio = float(np.mean(res_ls ** 2) / SH ** 2)
        if TRIG == "cv" and k >= TSTART:   # résidus hors échantillon (3 plis) rapportés à la variance observée d'une moyenne d'audit
            A_ = np.array(aud); J_ = np.array(jh); fold = np.arange(N) % 3; e = np.zeros(N)
            for f in range(3):
                tr = fold != f
                nw, _ = affine_minimax(list(A_[tr]), J_[tr], psi, many, keys, bounds=(0.0, 2.2)); q = {**psi, **nw}
                e[~tr] = J_[~tr] - np.array([sim(u, q) for u in A_[~tr]])
            ratio = float(np.mean(e ** 2) / (np.mean(s2) / NG))
        if mode == "auto" and freed is None and k >= TSTART:
            hits = hits + 1 if ratio > (thr[k] if thr is not None else 1 + 2 * np.sqrt(2 / N)) else 0
            if hits >= 2:
                sc = {}
                for key, h in (("p4", 0.1), ("p5", 0.1)):
                    q = dict(psi); q[key] += h; d = (np.array([sim(u, q) for u in aud]) - np.array([sim(u, psi) for u in aud])) / h
                    sc[key] = float(abs(d @ res) / (np.linalg.norm(d) * np.linalg.norm(res) + 1e-12))
                if NAME == "holdout":       # lot d : erreur hors échantillon (validation croisée à 3 plis sur les audits) pour chaque candidat
                    A_ = np.array(aud); J_ = np.array(jh); fold = np.arange(N) % 3; sc = {}
                    for key in ("p4", "p5"):
                        e = []
                        for f in range(3):
                            tr = fold != f
                            nw, _ = affine_minimax(list(A_[tr]), J_[tr], psi, many, keys + [key], bounds=(0.0, 2.2)); q = {**psi, **nw}
                            e += list((J_[~tr] - np.array([sim(u, q) for u in A_[~tr]])) ** 2)
                        sc[key] = -float(np.mean(e))
                freed = (max(sc, key=sc.get), k + 1); keys = keys + [freed[0]]
                new, _ = affine_minimax(aud, np.array(jh), psi, many, keys, bounds=(0.0, 2.2)); psi = {**psi, **new}
        P = np.array([sim(u, psi) for u in test]); ub = pick(lambda u: sim(u, psi), pool)
        out.append(dict(err=float(np.mean(np.abs(gt - P))), regret=float(VB - game(ub, kt)), ratio=ratio))
    return dict(kt=kt, mode=mode, seed=seed, rows=out, freed=freed)
if __name__ == "__main__" and os.environ.get("CAL") == "1":
    with Pool(4) as P: C = P.map(run, [(0.0, "none", 1000 + s) for s in range(40)])
    thr = [float(np.quantile([x["rows"][k]["ratio"] for x in C], 0.95)) for k in range(IT)]
    print("thresholds", [round(v, 2) for v in thr], "nominal", [round(1 + 2 * np.sqrt(2 / (6 * (k + 1))), 2) for k in range(IT)], flush=True)
    with Pool(4) as P: R = P.map(run, [(kt, "auto", s, thr) for kt in (0.2, 0.0) for s in range(REPS)])
    json.dump(dict(thr=thr, R=R), open("output/mini/repair_cal.json", "w"))
    for kt in (0.2, 0.0):
        A = [x for x in R if x["kt"] == kt]; fr = [x["freed"] for x in A]
        print(f"kt={kt}: freed {sum(f is not None for f in fr)}/{len(fr)}; psi4 {sum(f is not None and f[0]=='p4' for f in fr)}; when {[f[1] for f in fr if f]}; err last {np.median([x['rows'][-1]['err'] for x in A]):.4f}; gap to the optimum {np.median([x['rows'][-1]['regret'] for x in A]):.4f}")
elif __name__ == "__main__" and NAME == "holdout":
    with Pool(4) as P: R = P.map(run, [(kt, "auto", s) for kt in (0.2, 0.0) for s in range(40)])
    json.dump(R, open(f"output/mini/repair_holdout_{TRIG}_{TSTART}.json", "w"))
    for kt in (0.2, 0.0):
        A = [x for x in R if x["kt"] == kt]; fr = [x["freed"] for x in A]
        print(f"kt={kt}: freed {sum(f is not None for f in fr)}/{len(fr)}; psi4 {sum(f is not None and f[0]=='p4' for f in fr)}; err last {np.median([x['rows'][-1]['err'] for x in A]):.4f}; gap to the optimum {np.median([x['rows'][-1]['regret'] for x in A]):.4f}")
elif __name__ == "__main__":
    jobs = [(kt, m, s) for kt in (0.2, 0.0) for m in ("none", "auto") for s in range(REPS)]
    with Pool(4) as P: R = P.map(run, jobs)
    json.dump(R, open("output/mini/repair.json", "w"))
    for kt in (0.2, 0.0):
        A = [x for x in R if x["kt"] == kt and x["mode"] == "auto"]; Nn = [x for x in R if x["kt"] == kt and x["mode"] == "none"]
        fr = [x["freed"] for x in A]
        print(f"kt={kt}: freed {sum(f is not None for f in fr)}/{len(fr)}; psi4 {sum(f is not None and f[0]=='p4' for f in fr)}; when {[f[1] for f in fr if f]}; "
              f"err last auto {np.median([x['rows'][-1]['err'] for x in A]):.4f} none {np.median([x['rows'][-1]['err'] for x in Nn]):.4f}; gap to the optimum auto {np.median([x['rows'][-1]['regret'] for x in A]):.4f} none {np.median([x['rows'][-1]['regret'] for x in Nn]):.4f}")
    ks = np.arange(1, IT + 1); fig, ax = plt.subplots(1, 3, figsize=(15, 4.8))
    for kt, ls in ((0.2, "-"), (0.0, "--")):
        for m, col in (("none", "#7f8c8d"), ("auto", "#c0392b")):
            rs = [x for x in R if x["kt"] == kt and x["mode"] == m]; nm = ("psi_4 matters" if kt else "nothing missing") + (", step 4 automatic" if m == "auto" else ", no step 4")
            for a, key in zip(ax[:2], ("err", "regret")):
                M = np.array([[y[key] for y in x["rows"]] for x in rs]); a.plot(ks, np.median(M, 0), ls, color=col, marker="o", ms=3.5, label=nm); a.fill_between(ks, np.percentile(M, 25, 0), np.percentile(M, 75, 0), color=col, alpha=0.07)
    ax[0].axhline(SH, color="gray", ls=":", lw=1.2); ax[0].text(IT, SH * 1.07, "noise of one audit 0.011", ha="right", fontsize=7); ax[0].set_yscale("log")
    ax[0].set_title("Prediction error on 400 unplayed policies\n(mean |game - Athena|, reference 0)", fontsize=9); ax[1].set_title("Gap to the optimum G* of the policy preferred\n(0 = best policy of the game)", fontsize=9); ax[1].axhline(0, color="k", lw=0.8)
    for i, (kt, lab) in enumerate(((0.2, "psi_4 matters"), (0.0, "nothing missing"))):
        A = [x for x in R if x["kt"] == kt and x["mode"] == "auto"]; c4 = sum(1 for x in A if x["freed"] and x["freed"][0] == "p4"); c5 = sum(1 for x in A if x["freed"] and x["freed"][0] == "p5")
        ax[2].bar([i - 0.2, i + 0.2], [c4 / len(A), c5 / len(A)], 0.38, color=["#c0392b", "#2471a3"], label=["psi_4 freed", "psi_5 (decoy) freed"] if i == 0 else None)
    ax[2].set_xticks([0, 1]); ax[2].set_xticklabels(["psi_4 matters\n(should free psi_4: reference 1)", "nothing missing\n(should free nothing: reference 0)"], fontsize=8); ax[2].set_ylim(0, 1.05); ax[2].legend(fontsize=7)
    ax[2].set_title("Share of runs in which step 4 frees a parameter", fontsize=9)
    for a in ax[:2]: a.set_xlabel("iteration (6 audits of 20 games)"); a.grid(alpha=.25)
    ax[0].legend(fontsize=7); ax[2].grid(alpha=.25, axis="y")
    fig.text(0.5, 0.005, "Small game, neutral start, worst-case criterion; 20 runs per case, medians, bands = quartiles. Step 4: chi-square test on the residuals at two consecutive iterations, then the frozen parameter most correlated with the residuals is freed.", ha="center", fontsize=7)
    plt.tight_layout(rect=(0, 0.03, 1, 1)); plt.savefig("docs/figures/mini_repair.png", dpi=120)
