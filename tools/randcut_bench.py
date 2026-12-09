"""Lot c : dates de coupe aléatoires de l'arbre à rollouts (Déf. randcut) sur le petit jeu en temps quasi continu (hoi/mini_cont.py).
Arbre (Déf. rtree) : profondeur = nombre de phases ; K enfants par étape, faisceau B, R rollouts bruités (sd 0,05) pour scorer
la valeur de continuation (politique de la phase tenue jusqu'à T). Dates nominales fixes ; fenêtre w : la date de coupe de chaque enfant
est tirée uniformément dans [t_k - w, t_k + w] (après la date du parent). Sortie : valeur exacte du chemin retenu, gap to the optimum contre l'optimum.
    python tools/randcut_bench.py  -> output/randcut/randcut.json"""
import json, os, sys
import numpy as np
from multiprocessing import Pool
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from hoi.mini_cont import advance, score, value, T, DT

SD, R, TR = 0.05, 8, 0.5
K, B = int(os.environ.get("K", 24)), int(os.environ.get("BEAM", 6))
SETTINGS = {"2 phases, nominal cut 2.5": [2.5], "3 phases, nominal cuts 1.67, 3.33": [5 / 3, 10 / 3]}
CONT = os.environ.get("CONT", "hold"); TRM = os.environ.get("TRM", "trust")
OPT = 0.7265  # optimum à dates libres (grille fine, calcul direct)


def snap(x):
    return round(x / DT) * DT


def tree(cuts, w, rng):
    nodes = [dict(ms=[], taus=[], st=(0.0, 1.0), t=0.0)]; cost = 0.0
    for k in range(len(cuts) + 1):
        kids = []
        for _ in range(K):
            par = nodes[rng.integers(len(nodes))]
            m = float(rng.uniform()) if (TRM == "uniform" or not par["ms"]) else float(np.clip(par["ms"][-1] + TR * rng.normal(), 0, 1))
            if k < len(cuts):
                lo = max(par["t"] + DT, cuts[k] - w); tau = snap(rng.uniform(lo, max(lo, cuts[k] + w)))
                st = advance(par["st"], m, par["t"], tau); cost += tau - par["t"]
            else:
                tau = par["t"]; st = par["st"]          # dernière phase : de la dernière coupe jusqu'à T
            m_cont = m if (CONT == "hold" or k == len(cuts)) else 1.0   # hold : Déf. rtree ; default : produire tout après la coupe
            v_true = score(advance(st, m_cont, tau, T)); cost += R * (T - tau)
            v_hat = float(np.mean(np.clip(v_true + SD * rng.normal(size=R), 0, 1)))
            kids.append(dict(ms=par["ms"] + [m], taus=par["taus"] + ([tau] if k < len(cuts) else []), st=st, t=tau, v=v_hat))
        kids.sort(key=lambda d: -d["v"]); nodes = kids[:B] if k < len(cuts) else kids[:1]
    best = nodes[0]
    return dict(regret=OPT - value(best["ms"], best["taus"]), taus=best["taus"], ms=best["ms"], cost=cost)


def one(args):
    name, w, rep = args
    r = tree(SETTINGS[name], w, np.random.default_rng(1000 * rep + int(100 * w)))
    return dict(setting=name, w=w, rep=rep, **r)


if __name__ == "__main__":
    W = [0.0, 0.25, 0.5, 1.0, 1.5]
    with Pool(4) as P: Rs = P.map(one, [(n, w, r) for n in SETTINGS for w in W for r in range(40)])
    json.dump(Rs, open(f"output/randcut/randcut_{CONT}_{TRM}_K{K}.json", "w"))
    for n in SETTINGS:
        for w in W:
            A = [x for x in Rs if x["setting"] == n and x["w"] == w]
            print(f"{n} w={w}: gap to the optimum mean {np.mean([x['regret'] for x in A]):.4f} median {np.median([x['regret'] for x in A]):.4f} "
                  f"cost {np.mean([x['cost'] for x in A]):.0f}  last cut median {np.median([x['taus'][-1] for x in A]):.2f}")
