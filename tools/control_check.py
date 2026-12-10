"""Les six critères d'acceptation du banc complet (lot J, docs/PLAN_V11.md), fixés avant tout calcul.

  1. optimum intérieur : toutes les coordonnées continues de l'optimum dans [0.01, 0.99]
  2. le meilleur de 1000 politiques au hasard : G* >= 0.05
  3. recherche sur les sommets et recherche coordonnée, 200 parties chacune : G* >= 0.03 (moyenne sur 20 répétitions)
  4. Athena au meilleur psi (moindres carrés sur un jeu de politiques) : erreur RMS >= 0.02 et G* > 0
  5. libérer le candidat utile (psi7) réduit l'erreur d'au moins 30 %, le leurre (psi8) de moins de 10 %
  6. moins de 100 microsecondes par partie, vectorisé

    python tools/control_check.py      # écrit output/control/check.json et output/control/optimum.json
"""
import json, os, sys, time

import numpy as np
from scipy.optimize import least_squares

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from hoi import control_game as G

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'output', 'control')
os.makedirs(OUT, exist_ok=True)
res = {}

# --- vrai optimum ------------------------------------------------------------------------------------------------------
t0 = time.time()
opt, u_opt, c_opt, table = G.optimum(G.jh, starts=16, seed=0)
res["opt"] = dict(value=float(opt), u=u_opt.tolist(), c=c_opt.tolist(), table=[([int(x) for x in c], float(v)) for c, v in table], seconds=time.time() - t0)
json.dump(res['opt'], open(os.path.join(OUT, 'optimum.json'), 'w'), indent=1)
print('optimum %.4f  c=%s  (%.0f s)' % (opt, c_opt, time.time() - t0))

# 1. intérieur
margin = float(np.min(np.minimum(u_opt, 1 - u_opt)))
print('closest coordinates to the boundary:', np.argsort(np.minimum(u_opt, 1 - u_opt))[:3], np.round(np.sort(np.minimum(u_opt, 1 - u_opt))[:3], 4))
res['c1'] = dict(min_margin=margin, ok=margin >= 0.01)

# 2. hasard
rng = np.random.default_rng(1)
U, C = G.random_policies(1000, rng)
vr = G.jh(U, C)
res['random_values'] = vr.tolist()
res['c2'] = dict(best_random=float(vr.max()), gap=float(opt - vr.max()), ok=bool(opt - vr.max() >= 0.05))


# 3. sommets et coordonnée à 200 parties
def mean_games(u, c, n, r):
    return G.play(u[None], c[None], n, r).mean()


gv, gc = [], []
for rep in range(20):
    r = np.random.default_rng(100 + rep)
    best = (-1, None, None)                      # sommets : 20 sommets x 10 parties
    for _ in range(20):
        u = r.integers(0, 2, G.D).astype(float); c = G.VALID[r.integers(len(G.VALID))]
        m = mean_games(u, c, 10, r)
        if m > best[0]:
            best = (m, u, c)
    gv.append(opt - G.jh(best[1][None], best[2][None])[0])
    u = np.full(G.D, 0.5); c = G.VALID[0]; cur = mean_games(u, c, 10, r)  # coordonnée : 20 évaluations de 10 parties
    for k in range(19):
        j = r.integers(G.D + 1)
        if j == G.D:
            c2 = G.VALID[r.integers(len(G.VALID))]; u2 = u
        else:
            u2 = u.copy(); u2[j] = np.clip(u[j] + r.choice([-0.25, 0.25]), 0, 1); c2 = c
        m = mean_games(u2, c2, 10, r)
        if m > cur:
            u, c, cur = u2, c2, m
    gc.append(opt - G.jh(u[None], c[None])[0])
res['c3'] = dict(gap_vertex=float(np.mean(gv)), gap_coord=float(np.mean(gc)), ok=bool(min(np.mean(gv), np.mean(gc)) >= 0.03))

# 4-5. Athena : meilleur psi sur un jeu de politiques (500 au hasard, 500 autour des bonnes combinaisons)
r = np.random.default_rng(2)
U1, C1 = G.random_policies(500, r)
top = [np.array(c) for c, v in sorted(table, key=lambda x: -x[1])[:5]]
U2 = np.clip(u_opt + 0.15 * r.normal(size=(500, G.D)), 0, 1)
C2 = np.array([top[k % 5] for k in range(500)])
UF, CF = np.vstack([U1, U2]), np.vstack([C1, C2])
yH = G.jh(UF, CF)


def fit(free):
    def resid(x):
        psi = G.PSI0.copy(); psi[free] = x
        return G.ja(UF, CF, psi) - yH
    lo = [0.05 if j < 6 else 0.0 for j in free]; hi = [10.0 if j < 6 else 3.0 for j in free]
    rs = np.random.default_rng(7)
    starts = [np.clip(G.PSI0[free], np.array(lo) + 1e-6, np.array(hi) - 1e-6)]
    starts += [np.where(np.array(free) < 6, rs.uniform(0.5, 2.0, len(free)), rs.uniform(0.0, 1.5, len(free))) for _ in range(4)]
    o = min((least_squares(resid, x0, bounds=(lo, hi)) for x0 in starts), key=lambda o: o.cost)
    psi = G.PSI0.copy(); psi[free] = o.x
    return psi, float(np.sqrt(np.mean(o.fun ** 2)))


rms0 = float(np.sqrt(np.mean((G.ja(UF, CF) - yH) ** 2)))
psi6, rms6 = fit(G.ACTIVE)
psi7, rms7 = fit(G.ACTIVE + [6])
psi8, rms8 = fit(G.ACTIVE + [7])
va, ua, ca, _ = G.optimum(lambda X, Cc: G.ja(X, Cc, psi6), starts=8, seed=3)
gA = float(opt - G.jh(ua[None], ca[None])[0])
res['c4'] = dict(rms_neutral=rms0, psi_best=psi6.tolist(), rms_best=rms6, gap_athena=gA, ja_at_opt=float(va), ok=bool(rms6 >= 0.02 and gA > 0))
red7, red8 = 1 - rms7 / rms6, 1 - rms8 / rms6
va7, ua7, ca7, _ = G.optimum(lambda X, Cc: G.ja(X, Cc, psi7), starts=8, seed=3)
res['c4']['gap_athena_useful'] = float(opt - G.jh(ua7[None], ca7[None])[0])
res['c5'] = dict(rms_useful=rms7, psi_useful=psi7.tolist(), reduction_useful=red7, rms_decoy=rms8, reduction_decoy=red8,
                 ok=bool(red7 >= 0.30 and red8 < 0.10))

# 6. vitesse
n = 200_000
uu = np.repeat(u_opt[None], n, 0); cc = np.repeat(c_opt[None], n, 0)
t0 = time.time(); G.play(uu, cc, 1, np.random.default_rng(0)); us = (time.time() - t0) / n * 1e6
res['c6'] = dict(us_per_game=us, ok=bool(us < 100))

json.dump(res, open(os.path.join(OUT, 'check.json'), 'w'), indent=1)
for k in ('c1', 'c2', 'c3', 'c4', 'c5', 'c6'):
    print(k, 'OK ' if res[k]['ok'] else 'FAIL', {a: (round(b, 4) if isinstance(b, float) else b) for a, b in res[k].items() if a not in ('ok',)})
sys.exit(0 if all(res[k]['ok'] for k in ('c1', 'c2', 'c3', 'c4', 'c5', 'c6')) else 1)
