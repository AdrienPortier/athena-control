"""Lot E : dates de coupe. Audits tronqués à l'horizon T (coût proportionnel à T), budget fixe de 5*12 = 60 'périodes-parties' x 20 parties.
Intuition : T court = plus d'audits mais le déclin delta et la force ennemie E se voient mal ; T = 5 = peu d'audits, tout visible. Mesure : erreur sur le jeu COMPLET."""
import os, sys
import numpy as np
import matplotlib; matplotlib.use("Agg"); import matplotlib.ticker
import matplotlib.pyplot as plt
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from hoi.mini_war import _run
from hoi.psi_update import affine_minimax
STAR = (1.8, 2.0, 1.8); K = ["p1", "p2", "p3"]; SD = 0.05; REPS = 40
game = lambda u: float(_run(np.asarray(u), 0.6 * STAR[0], 0.2 * STAR[1], 2.0 * STAR[2]))
sim = lambda u, q: float(_run(np.asarray(u), 0.6 * q["p1"], 0.2 * q["p2"], 2.0 * q["p3"]))
def run(mode, budget, rep):
    r = np.random.default_rng(rep); aud = []; cost = 0
    while True:
        T = 5 if mode == 5 else (mode if mode in (2, 3, 4) else int(r.integers(2, 6)))
        if cost + T > budget: break
        aud.append(r.uniform(size=T)); cost += T
    jh = np.array([game(u) for u in aud]) + SD / np.sqrt(20) * r.normal(size=len(aud))
    psi = dict(p1=1.0, p2=1.0, p3=1.0)
    for _ in range(6):
        new, _ = affine_minimax(aud, jh, psi, lambda ps, q: [sim(u, q) for u in ps], K, bounds=(0.4, 2.2)); psi = {**psi, **new}
    test = np.random.default_rng(10_000 + rep).uniform(size=(1500, 5))
    return float(np.mean([abs(game(u) - sim(u, psi)) for u in test])), len(aud)
BUD = (15, 30, 60, 120); modes = {2: "horizon 2", 3: "horizon 3", 4: "horizon 4", 5: "full horizon 5", 0: "random horizon 2 to 5"}
res = {m: [] for m in modes}
for B in BUD:
    for m in modes:
        v = [run(m, B, rep) for rep in range(REPS)]; res[m].append((np.median([x[0] for x in v]), np.percentile([x[0] for x in v], 25), np.percentile([x[0] for x in v], 75), np.median([x[1] for x in v])))
    print(B, {modes[m]: (round(res[m][-1][0], 4), int(res[m][-1][3])) for m in modes}, flush=True)
fig, ax = plt.subplots(figsize=(8, 5.2)); cols = ["#e67e22", "#8e44ad", "#16a085", "#2471a3", "#c0392b"]
for (m, nm), c in zip(modes.items(), cols):
    v = np.array(res[m]); ax.plot(BUD, v[:, 0], "o-", color=c, label=nm); ax.fill_between(BUD, v[:, 1], v[:, 2], color=c, alpha=0.08)
ax.axhline(0.011, color="gray", ls=":", lw=1.2); ax.text(BUD[-1], 0.0125, "noise of one audit 0.011", ha="right", fontsize=7)
ax.set_xscale("log"); ax.set_yscale("log"); ax.set_xticks(BUD); ax.set_xticklabels([str(b) for b in BUD]); ax.xaxis.set_minor_formatter(matplotlib.ticker.NullFormatter()); ax.grid(alpha=.25, which="both")
ax.set_xlabel("audit budget: sum of audit horizons (periods played, 20 games each)"); ax.set_ylabel("mean error on the FULL game, 1500 policies\n(0 = perfect)")
ax.set_title("Truncating audits at a shorter date: same budget, more but shorter audits", fontsize=10); ax.legend(fontsize=8)
fig.text(0.5, 0.005, "Small game, nu = 0, neutral start, worst-case criterion, 40 runs, bands = quartiles." + chr(10) + "A horizon-T audit costs T periods. Prediction is always tested on the full 5-period game.", ha="center", fontsize=7)
import json; json.dump({str(m): res[m] for m in res}, open('output/mini/cut.json', 'w'), default=float); plt.tight_layout(rect=(0, 0.05, 1, 1)); plt.savefig("docs/figures/mini_cut.png", dpi=120)
