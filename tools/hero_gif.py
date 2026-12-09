"""GIF d'en-tête : la calibration sur le banc générique (D=3, nu=0), avec les vraies valeurs.
Chaque point est une politique de test jamais auditée : x = valeur prédite par Athena, y = valeur dans le jeu.
Le simulateur est corrigé itération après itération par les audits ; l'écart de rang et la perte de la politique préférée sont calculés exactement.
    PYTHONHASHSEED=0 python tools/hero_gif.py [--rep 0] [--iters 6]      -> docs/figures/hero_calibration.gif
"""
import argparse, os, sys
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.animation import FuncAnimation, PillowWriter
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from hoi.synthetic_game import Synthetic, KEYS
from hoi.psi_update import affine_ridge, rank_discrepancy
from hoi.loop_driver import Config, Loop
from hoi.objective_ger import ObjectiveGer
from hoi.seed_roles import SeedBook

ap = argparse.ArgumentParser(); ap.add_argument("--rep", type=int, default=0); ap.add_argument("--iters", type=int, default=6)
ap.add_argument("--games", type=int, default=50); ap.add_argument("--out", default="docs/figures/hero_calibration.gif")
a = ap.parse_args()
D, games, portfolio, rep = 3, a.games, 6, a.rep
g = Synthetic(D=D, nu=0.0, seed=rep)
book = SeedBook(master=rep + 1)
ja = lambda p, psi: g.ja(p, psi)
ja_many = lambda ps, psi: [g.ja(p, psi) for p in ps]


def search(psi, k):
    v, u = g.optimum(lambda z: g.j_family(z, [psi[x] for x in KEYS]), starts=6, rng_seed=100 * rep + k)
    top = g.pol(u)
    return [top], top


def calibrate(audits, jh, psi):
    lam = (0.15 ** 2 / games) / 0.5 ** 2
    new, _ = affine_ridge(audits, jh, psi, ja_many, KEYS, bounds=(0.4, 2.2), lam=lam)
    return new


def explorers(k, rng):
    return [g.pol(rng.uniform(size=D)) for _ in range(25)]


cfg = Config(n_audit_games=games, portfolio=portfolio, max_iter=a.iters, t_target=0.0, n_stop_games=10)
lp = Loop(search, ja, g.play, calibrate, explorers, ObjectiveGer(), book, {k: 1.0 for k in KEYS}, cfg, slots=g.slots, planted_ok=lambda: False)
lp.run(rep)
psis = [np.ones(3)] + [np.array([e["psi"][k] for k in KEYS]) for e in lp.journal]
test = np.random.default_rng(777 + rep).uniform(size=(30, D))
jh = np.array(g.jh_u(test))


def state(psi):
    jaa = np.array([g.j_family(u, psi) for u in test])
    best = int(np.argmax(jaa))
    return jaa, float(np.abs(jh - jaa).max()), rank_discrepancy(jh, jaa), float(jh.max() - jh[best]), best


frames = []
for i in range(len(psis)):
    for s in range(7 if i else 1):
        frames.append((i, psis[i - 1] + (psis[i] - psis[i - 1]) * (s + 1) / 7 if i else psis[0]))
    if i in (0, len(psis) - 1):
        frames += [(i, psis[i])] * 8
lo = min(jh.min(), min(state(p)[0].min() for p in psis)) - 0.03
hi = max(jh.max(), max(state(p)[0].max() for p in psis)) + 0.03
fig, (ax, tx) = plt.subplots(1, 2, figsize=(9, 4.8), dpi=100, gridspec_kw={"width_ratios": [1.25, 1]})
INK, BLUE, RED, GREEN, GREY = "#1f2937", "#1d4ed8", "#b91c1c", "#15803d", "#6b7280"


def draw(n):
    it, psi = frames[n]
    jaa, dlt, drk, reg, best = state(psi)
    ax.clear(); tx.clear(); tx.axis("off")
    ax.plot([lo, hi], [lo, hi], color=GREY, lw=1, ls="--")
    ax.scatter(jaa, jh, s=34, color=BLUE, zorder=3)
    ax.scatter([jaa[best]], [jh[best]], s=130, facecolors="none", edgecolors=GREEN, lw=2.2, zorder=4)
    ax.set_xlim(lo, hi); ax.set_ylim(lo, hi)
    ax.set_xlabel("value predicted by Athena", fontsize=10); ax.set_ylabel("value in the game", fontsize=10)
    ax.set_title("30 policies never played in the game", fontsize=11, color=INK)
    ax.text(0.03, 0.95, "dashed line: perfect prediction\ncircle: the policy Athena prefers", transform=ax.transAxes, fontsize=8.5, color=GREY, va="top")
    title = "Athena before any audit" if it == 0 else f"After {it} round{'s' if it > 1 else ''} of audits ({it * portfolio} policies played in the game)"
    tx.text(0, 0.93, title, fontsize=11.5, fontweight="bold", color=INK, va="top", wrap=True)
    tx.text(0, 0.68, "value discrepancy", fontsize=10, color=GREY); tx.text(0, 0.58, f"{dlt:.3f}", fontsize=19, color=RED, fontweight="bold")
    tx.text(0, 0.40, "rank discrepancy", fontsize=10, color=GREY); tx.text(0, 0.30, f"{drk:.3f}", fontsize=19, color=BLUE, fontweight="bold")
    tx.text(0, 0.12, "loss of the preferred policy", fontsize=10, color=GREY); tx.text(0, 0.02, f"{reg:.3f}", fontsize=19, color=GREEN, fontweight="bold")
    tx.text(0.58, 0.02, "loss  ≤  2 × rank discrepancy", fontsize=9, color=INK, ha="left", va="bottom")
    fig.tight_layout()


anim = FuncAnimation(fig, draw, frames=len(frames), interval=100)
os.makedirs(os.path.dirname(a.out), exist_ok=True)
anim.save(a.out, writer=PillowWriter(fps=10))
print("ecrit", a.out, len(frames), "images", os.path.getsize(a.out) // 1024, "Ko")
for i, p in enumerate(psis):
    s = state(p); print(i, np.round(p, 3), "star", np.round(g.star, 3), "delta %.3f rank %.4f regret %.3f" % (s[1], s[2], s[3]))
