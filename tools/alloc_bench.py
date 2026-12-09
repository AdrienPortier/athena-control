"""Direction 1 : allouer les parties du choix final (uniforme, OCBA, successive halving, choix d'Athena) sur la boîte noire générique.
    python tools/alloc_bench.py   -> output/alloc/alloc.json, docs/figures/alloc.png"""
import json, os, sys
import numpy as np
from multiprocessing import Pool
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from hoi.synthetic_game import Synthetic

K, BUDGETS, REPS, SD = 16, [160, 320, 640, 1280, 2560], 200, 0.15

def draws(rng, mu, n):
    return np.clip(mu + SD * rng.normal(size=n), 0, 1)

def uniform(mu, B, rng):
    n = B // K; m = np.array([draws(rng, x, n).mean() for x in mu]); return int(np.argmax(m))

def ocba(mu, B, rng, n0=5, step=32):
    obs = [list(draws(rng, x, n0)) for x in mu]; used = n0 * K
    while used < B:
        add = min(step, B - used)
        m = np.array([np.mean(o) for o in obs]); s = np.array([max(np.std(o, ddof=1), 1e-3) for o in obs]); n = np.array([len(o) for o in obs], float)
        b = int(np.argmax(m)); d = np.maximum(m[b] - m, 1e-3)
        r = (s / d) ** 2; r[b] = 0; r[b] = s[b] * np.sqrt(np.sum(r ** 2 / s ** 2))
        target = r / r.sum() * (n.sum() + add)
        need = np.maximum(target - n, 0)
        if need.sum() <= 0: need = np.ones(K)
        alloc = np.floor(need / need.sum() * add).astype(int)
        for i in np.argsort(-(need / need.sum() * add - alloc))[: add - alloc.sum()]: alloc[i] += 1
        for i in range(K):
            if alloc[i]: obs[i] += list(draws(rng, mu[i], alloc[i]))
        used += add
    return int(np.argmax([np.mean(o) for o in obs]))

def halving(mu, B, rng):
    alive = list(range(K)); R = int(np.ceil(np.log2(K))); sums = np.zeros(K); cnt = np.zeros(K)
    for r in range(R):
        n = max(1, int(B / (R * len(alive))))
        for i in alive: sums[i] += draws(rng, mu[i], n).sum(); cnt[i] += n
        m = sums[alive] / cnt[alive]; alive = [alive[j] for j in np.argsort(-m)[: max(1, len(alive) // 2)]]
    return alive[0]

def one(args):
    nu, rep = args
    g = Synthetic(D=6, nu=nu, seed=rep); rng = np.random.default_rng(9000 + rep)
    psi = np.array(g.star) + rng.uniform(-0.2, 0.2, 3)
    _, u0 = g.optimum(lambda z: g.j_family(z, psi), starts=6, rng_seed=rep)
    P = np.clip(u0 + 0.1 * rng.normal(size=(200, 6)), 0, 1)
    ja = g.j_family(P, psi); top = np.argsort(-ja)[:K]; C = P[top]; mu = g.jh_u(C)
    best = mu.max(); out = dict(nu=nu, rep=rep, spread=float(best - np.sort(mu)[-4]), athena=float(best - mu[0]))
    for B in BUDGETS:
        for name, f in (("uniform", uniform), ("ocba", ocba), ("halving", halving)):
            i = f(mu, B, np.random.default_rng(rep * 7919 + B + hash(name) % 1000))
            out[f"{name}_{B}"] = float(best - mu[i])
    return out

if __name__ == "__main__":
    if os.environ.get("REPLOT") != "1":
        with Pool(4) as P: R = P.map(one, [(nu, r) for nu in (0.0, 0.05) for r in range(REPS)])
        json.dump(R, open("output/alloc/alloc.json", "w"))
    R = json.load(open("output/alloc/alloc.json"))
    for nu in (0.0, 0.05):
        A = [x for x in R if x["nu"] == nu]
        print(f"nu={nu}: gap best-4th {np.median([x['spread'] for x in A]):.4f}; athena mean {np.mean([x['athena'] for x in A]):.4f} P0 {np.mean([x['athena']==0 for x in A]):.2f}")
        for B in BUDGETS:
            print(f"  B={B}: " + "  ".join(f"{n} {np.mean([x[f'{n}_{B}'] for x in A]):.4f} (P {np.mean([x[f'{n}_{B}']==0 for x in A]):.2f})" for n in ("uniform", "ocba", "halving")))
