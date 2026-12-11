"""Les trois méthodes de recherche inspirées de l'apprentissage automatique (lot H2b, section « Three methods borrowed from machine
learning » du papier), sur le jeu de référence, avec la même interface et le même compteur de coût que tools/control_search.py.

  cmaes : CMA-ES (Hansen 2016) sur les 19 choix continus, une instance par combinaison discrète ; les combinaisons reçoivent le même
          nombre de générations à chaque tour et la moitié la moins bonne est éliminée (demi-réductions successives).
  vtree : l'arbre de la définition « Tree with a learned value » : les nœuds sont notés par une régression (boosting d'arbres) qui
          prédit, depuis l'état à la date de coupe, le meilleur score final des continuations ; une partie des enfants reçoit encore
          R déroulés, qui servent à la fois de données d'apprentissage et de mesure de l'erreur de la régression.
  bo    : optimisation bayésienne, processus gaussien (Matérn 5/2 + bruit) sur [u, combinaison en un-parmi-n] et amélioration
          espérée ; au-delà de 500 points, les jeux supplémentaires vont en répétitions des mêmes points (le processus gaussien coûte
          n^3), ce qui en fait une méthode de petit budget.

Le coût est compté en périodes simulées, comme pour les méthodes du papier.
"""
import os, sys
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, 'tools'))
from hoi import control_game as G
from control_search import Counter, final_pick, default_end, valid_mask, PHASES, PHASE_U, PHASE_C


# ---------------------------------------------------------------------------------------------------------------- CMA-ES
class CMA:
    """CMA-ES standard (pondération logarithmique, adaptation du chemin et de la covariance de rang 1 et rang mu), dans [0,1]^D
    par réflexion aux bornes."""

    def __init__(self, D, rng, sigma=0.25):
        self.D, self.rng = D, rng
        self.m = rng.uniform(0.2, 0.8, D); self.sigma = sigma
        self.lam = 4 + int(3 * np.log(D)); self.mu = self.lam // 2
        w = np.log(self.mu + 0.5) - np.log(np.arange(1, self.mu + 1)); self.w = w / w.sum()
        self.mueff = 1 / (self.w ** 2).sum()
        self.cc = (4 + self.mueff / D) / (D + 4 + 2 * self.mueff / D); self.cs = (self.mueff + 2) / (D + self.mueff + 5)
        self.c1 = 2 / ((D + 1.3) ** 2 + self.mueff)
        self.cmu = min(1 - self.c1, 2 * (self.mueff - 2 + 1 / self.mueff) / ((D + 2) ** 2 + self.mueff))
        self.damps = 1 + 2 * max(0, np.sqrt((self.mueff - 1) / (D + 1)) - 1) + self.cs
        self.pc = np.zeros(D); self.ps = np.zeros(D); self.C = np.eye(D); self.chiN = np.sqrt(D) * (1 - 1 / (4 * D) + 1 / (21 * D * D))
        self.best = (-np.inf, self.m.copy()); self.gen = 0

    def ask(self):
        vals, vecs = np.linalg.eigh(self.C); vals = np.maximum(vals, 1e-12)
        self.B, self.Dg = vecs, np.sqrt(vals)
        Z = self.rng.normal(size=(self.lam, self.D))
        Y = Z * self.Dg @ self.B.T
        X = self.m + self.sigma * Y
        X = np.abs(X); X = 1 - np.abs(1 - X); X = np.clip(X, 0, 1)            # réflexion aux bords de [0,1]
        self.Y = (X - self.m) / self.sigma
        return X

    def tell(self, X, f):
        order = np.argsort(-f)                                                 # on maximise
        if f[order[0]] > self.best[0]:
            self.best = (float(f[order[0]]), X[order[0]].copy())
        Ys = self.Y[order[:self.mu]]
        yw = self.w @ Ys
        self.m = np.clip(self.m + self.sigma * yw, 0, 1)
        Cinvsqrt = self.B @ np.diag(1 / self.Dg) @ self.B.T
        self.ps = (1 - self.cs) * self.ps + np.sqrt(self.cs * (2 - self.cs) * self.mueff) * Cinvsqrt @ yw
        self.gen += 1
        hs = np.linalg.norm(self.ps) / np.sqrt(1 - (1 - self.cs) ** (2 * self.gen)) < (1.4 + 2 / (self.D + 1)) * self.chiN
        self.pc = (1 - self.cc) * self.pc + hs * np.sqrt(self.cc * (2 - self.cc) * self.mueff) * yw
        self.C = ((1 - self.c1 - self.cmu) * self.C + self.c1 * (np.outer(self.pc, self.pc) + (1 - hs) * self.cc * (2 - self.cc) * self.C)
                  + self.cmu * (Ys.T * self.w) @ Ys)
        self.sigma *= np.exp((self.cs / self.damps) * (np.linalg.norm(self.ps) / self.chiN - 1))
        self.sigma = float(np.clip(self.sigma, 1e-3, 0.6))


def cmaes(budget, psi, rng, n=4, rounds=5):
    cnt = Counter()
    gen_cost = None
    final_res = 0.2 * budget
    combos = list(range(len(G.VALID)))
    es = {}
    lam = 4 + int(3 * np.log(G.D)); gen_cost = lam * n * G.T
    total_gens = max(1, int((budget - final_res) / gen_cost))
    # à petit budget, on ne garde au départ que les combinaisons qu'on peut faire tourner au moins 2 générations par tour
    k0 = int(min(len(combos), max(2, total_gens // (2 * rounds))))
    alive = list(rng.choice(combos, size=k0, replace=False))
    for r in range(rounds):
        g_each = max(1, int(total_gens / rounds / len(alive)))
        for ci in alive:
            if ci not in es:
                es[ci] = CMA(G.D, np.random.default_rng(rng.integers(1 << 30)))
            e = es[ci]; C = np.repeat(G.VALID[ci][None], e.lam, 0)
            for _ in range(g_each):
                if cnt.periods + gen_cost > budget - final_res:
                    break
                X = e.ask()
                f = cnt.play(X, C, n, rng, psi).mean(1)
                e.tell(X, f)
        if len(alive) > 1 and r < rounds - 1:
            sc = np.array([es[c].best[0] for c in alive])
            alive = [alive[i] for i in np.argsort(-sc)[:max(1, len(alive) // 2)]]
    # finalistes : la moyenne et le meilleur point vu de chaque combinaison survivante
    U = np.array([v for c in alive for v in (es[c].m, es[c].best[1])])
    Cc = np.array([G.VALID[c] for c in alive for _ in range(2)])
    i = final_pick(cnt, U, Cc, np.random.default_rng(rng.integers(1 << 30)), psi, budget - cnt.periods)
    return U[i], Cc[i], cnt.periods


# ---------------------------------------------------------------------------------------------------------- learned value
def _state_features(U, C, psi, t1):
    """Variables d'état d'Athena à la date de coupe t1 (indicateur intermédiaire déterministe, espérance sur les types d'adversaire,
    et les choix discrets faits) : ce que le moteur expose à la coupe."""
    m, _ = G._sim(U, C, np.arange(3)[None, :], 0.0, game=False, psi=np.asarray(psi, float), horizon=max(1, t1))
    return np.column_stack([m, U[:, :2 * t1] if t1 > 0 else np.zeros((len(U), 0)), C])


def vtree(budget, psi, rng, beam=3, R=6, frac_roll=0.25):
    from sklearn.ensemble import HistGradientBoostingRegressor
    cnt = Counter()
    d = default_end()
    nodes = [(d.copy(), [])]
    final_res = 0.2 * budget
    err = []
    for ph, (t0, t1) in enumerate(PHASES):
        # coût d'un enfant noté par la valeur : t1 - t0 périodes (la coupe) ; un enfant déroulé : R (T - t0) en plus
        per_phase = (budget - final_res) / len(PHASES)
        cost_v = (t1 - t0); cost_r = R * (G.T - t0)
        n_child = max(4, int(per_phase / (cost_v + frac_roll * cost_r) / len(nodes)))
        cand = []
        for u, cs in nodes:
            opts = valid_mask(cs, ph) if ph in PHASE_C else [None]
            for m in range(n_child):
                v = u.copy()
                v[PHASE_U[ph]] = rng.uniform(size=len(PHASE_U[ph]))
                cc = cs + ([opts[m % len(opts)]] if ph in PHASE_C else [])
                cand.append((v, cc))
        Uc = np.array([v for v, _ in cand]); Cc = np.array([cc + [0] * (3 - len(cc)) for _, cc in cand])
        X = _state_features(Uc, Cc, psi, t1); cnt.periods += len(cand) * cost_v
        # déroulés sur une partie des enfants : meilleur de R continuations tirées au hasard (borne inférieure de la meilleure suite)
        nr = max(8, int(frac_roll * len(cand)))
        idx = rng.choice(len(cand), size=min(nr, len(cand)), replace=False)
        y = np.empty(len(idx))
        for k, j in enumerate(idx):
            V = np.repeat(Uc[j][None], R, 0)
            later = [q for p in PHASE_U[ph + 1:] for q in p]
            if later:
                V[:, later] = rng.uniform(size=(R, len(later)))
            Cj = np.repeat(Cc[j][None], R, 0)
            if ph + 1 <= 2:                                                   # choix discrets pas encore faits : tirés valides
                for r_ in range(R):
                    ok = G.VALID[(G.VALID[:, :ph + 1] == Cc[j][:ph + 1]).all(1)] if ph < 3 else G.VALID
                    Cj[r_] = ok[rng.integers(len(ok))] if len(ok) else Cc[j]
            y[k] = G.ja_play(V, Cj, 1, rng, psi)[:, 0].max()
        cnt.periods += len(idx) * cost_r
        # régression apprise sur la moitié des déroulés, erreur mesurée sur l'autre moitié
        h = len(idx) // 2
        reg = HistGradientBoostingRegressor(max_iter=150, learning_rate=0.08, max_leaf_nodes=15).fit(X[idx[:h]], y[:h])
        if len(idx) - h > 3:
            err.append(float(np.sqrt(np.mean((reg.predict(X[idx[h:]]) - y[h:]) ** 2))))
        reg = HistGradientBoostingRegressor(max_iter=150, learning_rate=0.08, max_leaf_nodes=15).fit(X[idx], y)
        sc = reg.predict(X)
        sc[idx] = np.maximum(sc[idx], y)                                       # un enfant déroulé garde sa mesure
        order = np.argsort(-sc)[:beam]
        nodes = [cand[i] for i in order]
    U = np.array([u for u, _ in nodes]); C = np.array([cs + [0] * (3 - len(cs)) for _, cs in nodes])
    i = final_pick(cnt, U, C, np.random.default_rng(rng.integers(1 << 30)), psi, budget - cnt.periods)
    vtree.last_err = err
    return U[i], C[i], cnt.periods


# ------------------------------------------------------------------------------------------------------ Bayesian optimization
def _encode(U, C):
    oh = np.zeros((len(C), 12))
    for k in range(3):
        oh[np.arange(len(C)), 4 * k + C[:, k]] = 1.0
    return np.column_stack([U, 0.5 * oh])


def bo(budget, psi, rng, n0=24, q=8, max_points=500):
    from scipy.stats import norm
    from sklearn.gaussian_process import GaussianProcessRegressor
    from sklearn.gaussian_process.kernels import Matern, WhiteKernel, ConstantKernel
    cnt = Counter()
    final_res = 0.2 * budget
    n = max(4, int((budget - final_res) / (max_points * G.T)))               # répétitions par point
    pts = max(n0 + q, int((budget - final_res) / (n * G.T)))
    U, C = G.random_policies(n0, rng)
    y = cnt.play(U, C, n, rng, psi).mean(1)
    kern = ConstantKernel(0.05) * Matern(length_scale=np.full(G.D + 12, 0.5), nu=2.5) + WhiteKernel(1e-3)
    gp = None
    while len(y) + q <= pts and cnt.periods + q * n * G.T <= budget - final_res:
        X = _encode(U, C)
        gp = GaussianProcessRegressor(kern if gp is None else gp.kernel_, normalize_y=True,
                                      optimizer='fmin_l_bfgs_b' if len(y) % 40 < q else None, n_restarts_optimizer=0).fit(X, y)
        ystar = y.max()
        Uc, Cc = G.random_policies(1500, rng)
        top = np.argsort(-y)[:5]
        j = rng.choice(top, size=600)
        Ul = np.clip(U[j] + 0.06 * rng.normal(size=(600, G.D)), 0, 1)
        Uc = np.vstack([Uc, Ul]); Cc = np.vstack([Cc, C[j]])
        Xc = _encode(Uc, Cc)
        new = []
        mu, sd = gp.predict(Xc, return_std=True)
        for _ in range(q):                                                     # lot de q points : le menteur constant
            z = (mu - ystar) / np.maximum(sd, 1e-9)
            ei = (mu - ystar) * norm.cdf(z) + sd * norm.pdf(z)
            k = int(np.argmax(ei)); new.append(k)
            near = np.linalg.norm(Xc - Xc[k], axis=1) < 0.15
            sd = np.where(near, sd * 0.3, sd)
            ei[k] = -np.inf
        Un, Cn = Uc[new], Cc[new]
        yn = cnt.play(Un, Cn, n, rng, psi).mean(1)
        U, C, y = np.vstack([U, Un]), np.vstack([C, Cn]), np.concatenate([y, yn])
    # finalistes : les 8 meilleurs selon la moyenne du processus gaussien
    X = _encode(U, C)
    mu = gp.predict(X) if gp is not None else y
    top = np.argsort(-mu)[:8]
    i = final_pick(cnt, U[top], C[top], np.random.default_rng(rng.integers(1 << 30)), psi, budget - cnt.periods)
    return U[top][i], C[top][i], cnt.periods


METHODS = {'cmaes': cmaes, 'vtree': vtree, 'bo': bo}


if __name__ == '__main__':
    import time
    psi = G.PSI0
    for name, f in METHODS.items():
        for b in (1e4, 1e5):
            t = time.time(); r = np.random.default_rng(1)
            u, c, cost = f(b, psi, r)
            print(name, b, 'cost', int(cost), 'ja', round(float(G.ja(u[None], c[None], psi)[0]), 3),
                  'jh', round(float(G.jh(u[None], c[None])[0]), 3), f'{time.time()-t:.1f}s', flush=True)
