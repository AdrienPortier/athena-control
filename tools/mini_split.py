"""Expérience 12 : répartir les 120 parties d'une itération entre peu d'audits longs ou beaucoup d'audits courts (petit jeu)."""
import os, sys, json
import numpy as np
from multiprocessing import Pool
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from tools.mini_opt import true_best, pick
from hoi.mini_war import _run
from hoi.psi_update import affine_minimax, affine_ridge
STAR = np.array([1.8, 2.0, 1.8]); SD = 0.05; IT = 10; REPS = 20; PER = 120
SPLITS = [(3, 40), (6, 20), (12, 10), (24, 5)]
def game(u, kt): return float(_run(u, 0.6 * STAR[0], 0.2 * STAR[1], 2.0 * STAR[2], kappa=kt))
def sim(u, p): return float(_run(np.asarray(u), 0.6 * p["p1"], 0.2 * p["p2"], 2.0 * p["p3"]))
def run(args):
    kt, crit, nA, seed = args; ng = PER // nA
    r = np.random.default_rng(seed); psi = dict(p1=1.0, p2=1.0, p3=1.0); keys = ["p1", "p2", "p3"]
    pool = r.uniform(size=(1500, 5)); gp = np.array([game(u, kt) for u in pool]); VB = true_best(lambda u: game(u, kt)); test, gt = pool[:400], gp[:400]
    aud, jh, out = [], [], []
    many = lambda ps, q: [sim(u, q) for u in ps]
    for k in range(IT):
        S = np.array([sim(u, psi) for u in pool]); h = (nA + 1) // 2
        cand = [pick(lambda u: sim(u, psi), pool)] + list(pool[np.argsort(-S)[:h - 1]]) + [r.uniform(size=5) for _ in range(nA - h)]
        for u in cand: aud.append(u); jh.append(float(np.mean(np.clip(game(u, kt) + SD * r.normal(size=ng), 0, 1))))
        f = affine_minimax if crit == "worst-case" else affine_ridge
        new, _ = f(aud, np.array(jh), psi, many, keys, bounds=(0.0, 2.2)); psi = {**psi, **new}
        P = np.array([sim(u, psi) for u in test]); ub = pick(lambda u: sim(u, psi), pool)
        out.append(dict(err=float(np.mean(np.abs(gt - P))), regret=float(VB - game(ub, kt))))
    return dict(kt=kt, crit=crit, nA=nA, seed=seed, rows=out)
if __name__ == "__main__":
    jobs = [(kt, c, nA, s) for kt in (0.0, 0.2) for c in ("worst-case", "least squares") for nA, _ in SPLITS for s in range(REPS)]
    with Pool(4) as P: R = P.map(run, jobs)
    json.dump(R, open("output/mini/split.json", "w"))
    for kt in (0.0, 0.2):
        for c in ("worst-case", "least squares"):
            print(kt, c, "  ".join(f"{nA}x{PER//nA}: err {np.median([x['rows'][-1]['err'] for x in R if x['kt']==kt and x['crit']==c and x['nA']==nA]):.4f} reg {np.mean([x['rows'][-1]['regret'] for x in R if x['kt']==kt and x['crit']==c and x['nA']==nA]):.4f}" for nA, _ in SPLITS))
