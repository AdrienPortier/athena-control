"""Lot E : paramètres manquants et extension (Procédure « Model expansion »). Secondes.
Jeu : constantes (a, delta, E) comme avant + coût de ravitaillement kappa_true (0 = rien ne manque, 0.2 = manque).
Simulateur : ψ1..ψ3 actifs ; candidats gelés au réglage neutre : ψ4 = kappa/0.2 (neutre 0) et ψ5 = vitesse de croissance R/0.5 (neutre 1, valeur vraie 1 : leurre)."""
import os, sys, json
import numpy as np
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from hoi.mini_war import _run
from hoi.psi_update import affine_minimax

NAUD = int(os.environ.get('NAUD', '12')); STAR = (1.8, 2.0, 1.8); SD = 0.05; N_GAMES = 20; SH = SD / np.sqrt(N_GAMES)
KEYS3 = ["p1", "p2", "p3"]; KEYS5 = KEYS3 + ["p4", "p5"]


def game(u, kt):  return float(np.clip(_run(u, 0.6 * STAR[0], 0.2 * STAR[1], 2.0 * STAR[2], kappa=kt), 0, 1))
def sim(u, psi):  return float(_run(u, 0.6 * psi["p1"], 0.2 * psi["p2"], 2.0 * psi["p3"], kappa=0.2 * psi.get("p4", 0.0), R=0.5 * psi.get("p5", 1.0)))


def calibrate(aud, jh, keys, start, iters=5):
    psi = dict(start)
    many = lambda ps, q: [sim(np.asarray(u), q) for u in ps]
    for _ in range(iters):
        new, _ = affine_minimax(aud, jh, psi, many, keys, bounds=(0.0, 2.2)); psi = {**psi, **new}
    return psi


def one(rep, kt):
    r = np.random.default_rng(1000 + rep)
    aud = [r.uniform(size=5) for _ in range(NAUD)]; held = [r.uniform(size=5) for _ in range(NAUD)]
    est = lambda ps: np.array([game(u, kt) + SH * r.normal() for u in ps])
    jh, jhh = est(aud), est(held)
    start = dict(p1=1.0, p2=1.0, p3=1.0, p4=0.0, p5=1.0)
    psi3 = calibrate(aud, jh, KEYS3, start)
    err = lambda q, ps, y: float(np.mean(np.abs(y - np.array([sim(u, q) for u in ps]))))
    fit3, held3 = err(psi3, aud, jh), err(psi3, held, jhh)
    # Morris sur les candidats gelés (perte = erreur quadratique moyenne sur les audits d'ajustement), 8 points de base, pas 0.3
    L = lambda q: float(np.mean((jh - np.array([sim(u, q) for u in aud])) ** 2))
    mu = {}
    for key in ("p4", "p5"):
        eff = []
        for _ in range(8):
            q = {k: psi3[k] + r.uniform(-0.2, 0.2) for k in KEYS3}; q["p4"] = r.uniform(0, 1.5); q["p5"] = r.uniform(0.5, 1.5)
            q2 = dict(q); q2[key] += 0.3; eff.append(abs(L(q2) - L(q)) / 0.3)
        mu[key] = float(np.mean(eff))
    res_ = jh - np.array([sim(u, psi3) for u in aud]); sc = {}
    for key, h in (("p4", 0.1), ("p5", -0.1)):
        q = dict(psi3); q[key] = q.get(key, 0.0) + h if key == "p4" else 1.0 + h
        d = (np.array([sim(u, q) for u in aud]) - np.array([sim(u, psi3) for u in aud])) / h
        sc[key] = float(abs(d @ res_) / (np.linalg.norm(d) * np.linalg.norm(res_) + 1e-12))
    top = max(sc, key=sc.get) if MODE == "resid" else max(mu, key=mu.get)
    keys_ext = KEYS3 + [top]
    psi_e = calibrate(aud, jh, keys_ext, psi3)
    held_e = err(psi_e, held, jhh)
    return dict(mu=mu, sc=sc, top=top, held3=held3, held_e=held_e, gain=held3 - held_e, accepted=bool(held3 - held_e > SH), kappa_ok=(top == "p4"))


import sys as _s; MODE = _s.argv[1] if len(_s.argv) > 1 else 'morris'; SUF = '' if NAUD == 12 else f'_{NAUD}'
res = {kt: [one(rep, kt) for rep in range(30)] for kt in (0.2, 0.0)}
for kt, rs in res.items():
    print(f"kappa_true={kt}: Morris top = kappa in {np.mean([r['kappa_ok'] for r in rs]):.2f}; held-out error before {np.median([r['held3'] for r in rs]):.4f} after {np.median([r['held_e'] for r in rs]):.4f}; "
          f"extension accepted {np.mean([r['accepted'] for r in rs]):.2f}; accepted-with-kappa {np.mean([r['accepted'] and r['kappa_ok'] for r in rs]):.2f}")
json.dump({str(k): v for k, v in res.items()}, open(f"output/mini/extension_{MODE}{SUF}.json", "w"))
fig, ax = plt.subplots(1, 3, figsize=(14, 4.6))
rs = res[0.2]; ax[0].boxplot([[r["mu"]["p4"] for r in rs], [r["mu"]["p5"] for r in rs]], tick_labels=["psi_4\n(really missing)", "psi_5\n(decoy, already right)"])
ax[0].set_yscale("log"); ax[0].set_title("Morris screening statistic of the two frozen parameters\n(game where psi_4 matters; the missing one should rank first)", fontsize=9); ax[0].set_ylabel("mean absolute effect on the audit loss"); ax[0].grid(alpha=.25)
w = 0.35
for i, (kt, lab, col) in enumerate(((0.2, "psi_4 matters in the game", "#c0392b"), (0.0, "nothing missing", "#7f8c8d"))):
    rs = res[kt]; ax[1].bar(np.arange(2) + (i - 0.5) * w, [np.median([r["held3"] for r in rs]), np.median([r["held_e"] for r in rs])], w, color=col, label=lab)
ax[1].axhline(SH, color="k", ls=":", lw=1.2); ax[1].text(1.45, SH * 1.1, "noise of one estimate 0.011", ha="right", fontsize=7)
ax[1].set_xticks([0, 1]); ax[1].set_xticklabels(["before extension\n(3 parameters)", "after extension\n(+ top-ranked parameter)"]); ax[1].set_title("Error on 12 held-out policies\n(mean |game - Athena|; median of 30 runs)", fontsize=9); ax[1].legend(fontsize=7); ax[1].grid(alpha=.25, axis="y"); ax[1].set_ylabel("held-out error")
ax[2].bar([0, 1], [np.mean([r["accepted"] for r in res[0.2]]), np.mean([r["accepted"] for r in res[0.0]])], color=["#c0392b", "#7f8c8d"])
ax[2].axhline(0.05, color="k", ls=":", lw=1.2); ax[2].text(1.4, 0.07, "target for false extensions 0.05", ha="right", fontsize=7); ax[2].set_ylim(0, 1.05)
ax[2].set_xticks([0, 1]); ax[2].set_xticklabels(["psi_4 matters" + chr(10) + "(should be 1)", "nothing missing" + chr(10) + "(should be 0)"], fontsize=8)
ax[2].set_title("Share of runs where the extension is accepted\n(held-out error drops by more than the noise)", fontsize=9); ax[2].grid(alpha=.25, axis="y")
fig.text(0.5, 0.005, "Neutral start (psi = 1, psi_4 frozen at 0). Extension = free the top-ranked frozen parameter, recalibrate, accept if the held-out error falls by more than the noise 0.011. 30 runs per case, 12 audits and 12 held-out policies, 20 games each.", ha="center", fontsize=7)
plt.tight_layout(rect=(0, 0.04, 1, 1)); plt.savefig(f"docs/figures/mini_extension_{MODE}{SUF}.png", dpi=120)
