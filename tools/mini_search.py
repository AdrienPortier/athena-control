"""Lot E : recherche à plat / entonnoir / arbre / guidée par Athena, même budget de parties, mini-jeu. Secondes.
Intuition à la main : budget B parties. Plat = B/20 politiques x 20 parties (bruit 0.011, peu de politiques).
Entonnoir = beaucoup de politiques à 1 partie (bruit 0.05) puis on re-teste les meilleurs : plus de couverture, bruit filtré en 2 temps.
Arbre = on fixe les périodes une à une (grille de 5 valeurs, partie finie avec le reste au hasard). Guidée = Athena calibré (120 parties) classe 20000 politiques gratuitement, on teste les 10 premières."""
import os, sys
import numpy as np
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from tools.mini_opt import true_best, pick
from hoi.mini_war import MiniWar
from hoi.psi_update import affine_minimax
from hoi.synthetic_game import KEYS

import json
NU = float(os.environ.get('NU', '0.0')); BUD = (200, 800, 3200, 12800, 51200, 204800, 819200) if NU == 0 else (200, 800, 3200, 12800); REPS = 20


def best_value(g):
    return true_best(lambda u: float(g.jh_u(np.asarray(u)[None])[0]))


def noisy(g, U, n, r): return g.jh_u(U) + g.sd / np.sqrt(n) * r.normal(size=len(U))


def flat(g, B, r):
    N = max(B // 20, 1); U = r.uniform(size=(N, g.D)); return U[np.argmax(noisy(g, U, 20, r))]


def funnel(g, B, r):
    N1 = B // 2; U = r.uniform(size=(N1, g.D)); y = noisy(g, U, 1, r); keep = U[np.argsort(-y)[:max(B // 40, 2)]]
    return keep[np.argmax(noisy(g, keep, 20, r))]


def tree(g, B, r):
    grid = np.linspace(0.0, 1.0, 5); u = np.full(g.D, 0.5); per = max(B // (g.D * 5), 1)
    for d in range(g.D):
        cand = np.tile(u, (5, 1)); cand[:, d] = grid; ys = []
        for c in cand:
            tail = np.tile(c, (per, 1)); tail[:, d + 1:] = r.uniform(size=(per, g.D - d - 1)); ys.append(noisy(g, tail, 1, r).mean())
        u[d] = grid[int(np.argmax(ys))]
    return u


def vertices(g, B, r):   # recherche directe sur les 32 sommets du cube, B/32 parties chacun (sait que l'optimum est un sommet)
    from tools.mini_opt import CORNERS
    return CORNERS[np.argmax(noisy(g, CORNERS, max(B // 32, 1), r))]


def guided(g, B, r):
    na = int(min(6 + B // 20000, 60)); aud = [g.pol(u) for u in r.uniform(size=(na, g.D))]; n = max(B // 2 // na, 1)
    jh = np.array([g.jh(a) for a in aud]) + g.sd / np.sqrt(n) * r.normal(size=na)
    psi = {k: 1.0 for k in KEYS}; many = lambda ps, q: [g.ja(p, q) for p in ps]
    for _ in range(6): psi, _ = affine_minimax(aud, jh, psi, many, KEYS, bounds=(0.4, 2.2))
    U = r.uniform(size=(20000, g.D)); ps = [psi[k] for k in KEYS]; top = U[np.argsort([-g.j_family(u, ps) for u in U[:3000]])[:10]] if False else None
    nc = int(min(4000 + B // 4, 40000)); U = r.uniform(size=(nc, g.D)); S = np.array([g.j_family(u, ps) for u in U]); top = np.vstack([pick(lambda u: float(g.j_family(u, ps)), U[np.argsort(-S)[:50]])[None], U[np.argsort(-S)[:9]]])
    return top[np.argmax(noisy(g, top, max(B // 2 // 10, 1), r))]


M = {"the 32 vertices only": vertices, "flat search": flat, "funnel": funnel, "tree (coordinate by coordinate)": tree, "guided by calibrated Athena": guided}
REPLOT = os.environ.get('REPLOT') == '1'
if REPLOT: _d = json.load(open(f'output/mini/search_{NU}.json')); BUD = tuple(_d['bud']); res = {k: [tuple(x) for x in v] for k, v in _d['res'].items()}
else:
  g0 = MiniWar(nu=NU, seed=0); VB = best_value(g0); res = {k: [] for k in M}
for B in (() if REPLOT else BUD):
    for k, f in M.items():
        v = []
        for rep in range(REPS):
            g = MiniWar(nu=NU, seed=rep); r = np.random.default_rng(100 * rep + B); u = f(g, B, r); v.append(VB - float(g.jh_u(u[None])[0]))
        res[k].append((np.median(v), np.percentile(v, 25), np.percentile(v, 75)))
    print(B, {k: round(res[k][-1][0], 4) for k in M}, flush=True)
fig, ax = plt.subplots(figsize=(8, 5.2)); cols = ["#8e44ad", "#7f8c8d", "#2471a3", "#27ae60", "#c0392b"]
for (k, v), c in zip(res.items(), cols):
    v = np.array(v); ax.plot(BUD, v[:, 0], "o-", color=c, label=k); ax.fill_between(BUD, v[:, 1], v[:, 2], color=c, alpha=0.10)
LP = [r for r in json.load(open("output/mini/loop16.json")) if r["nu"] == NU]; Mx = np.array([[x["regret"] for x in r["rows"]] for r in LP]); ks = np.arange(1, Mx.shape[1] + 1)
ax.plot(120 * ks, np.maximum(np.median(Mx, 0), 1e-4), "-", color="k", lw=2.4, label="two-loop method (full loop: calibrate, search in Athena, audit, repeat)"); ax.fill_between(120 * ks, np.maximum(np.percentile(Mx, 25, 0), 1e-4), np.maximum(np.percentile(Mx, 75, 0), 1e-4), color="k", alpha=0.10)
ax.set_xscale("log"); ax.set_yscale("log"); ax.set_ylim(1e-4, 0.4); ax.grid(alpha=.25, which="both")
ax.set_xlabel("budget: games played in the real game (log scale)"); ax.set_ylabel("gap to the optimum = best value - game value of the policy returned\n(0 = optimal, off the bottom of the scale)")
ax.set_title("Five ways to spend the same games (small game, 5 periods)", fontsize=10); ax.legend(fontsize=8)
fig.text(0.5, 0.005, "Medians over 20 runs, bands = quartiles; the right end approximates an unlimited budget. Best value = best of 200 000 random policies." + chr(10) + "Black: the two-loop method (16 runs; drawn at 1e-4 where its gap to the optimum is 0)." + chr(10) + "Red: one-shot use of Athena (a few audits calibrate it once, it ranks thousands of policies for free, the top 10 are tested).", ha="center", fontsize=6.5)
plt.tight_layout(rect=(0, 0.08, 1, 1)); plt.savefig("docs/figures/mini_search.png" if NU == 0 else "output/mini/search_nu.png", dpi=120); json.dump({"bud": BUD, "res": {k: [list(map(float, x)) for x in v] for k, v in res.items()}}, open(f"output/mini/search_{NU}.json", "w"))
