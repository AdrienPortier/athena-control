"""H4 : découverte d'une dimension sur le vrai moteur (Procédure « Discovering a dimension » du papier), sans lancer HOI4.

Le « jeu » est Athena avec des constantes cachées ψ* (jeu planté de H2) ; le simulateur est Athena avec l'ensemble actif
{industry.speed_civ, industry.speed_mil}. Deux cas :
  nupos : ψ* a aussi industry.efficiency_gain = 1,6, absent de l'ensemble actif (une dimension manque) ;
  nu0   : ψ* n'a que les deux vitesses (rien ne manque ; contrôle : aucune dimension ne doit passer).
Les 18 autres entrées branchées du registre (hoi.psi.WIRED) sont les candidates. Pour chaque audit a (stratégie tirée dans Π0) :
  J_H(a) = moyenne de 3 parties du jeu caché (graines 2, 3, 4) ; J_A(a; ψ=1) et la sensibilité s_j(a) = [J_A(ψ_j = 1+h) − J_A(1)]/h
  sur la graine 1 (rôle de graine distinct, comme dans H2). Linéarisé : ajustement des deux constantes actives, résidus r,
  score T_j = (r·s_j⊥)² / (σ̂² ‖s_j⊥‖²), puis test hors échantillon à 3 plis (gain > 2 erreurs types).

Prédiction (écrite avant le run, 12/12/2026 vers 03 h) : dans nupos, industry.efficiency_gain est classé premier par le score
et passe le test ; dans nu0, aucune candidate ne passe et les scores sont de l'ordre d'un χ²₁ (quelques unités au plus).
Réserve connue avant le run : à l'horizon 1937-07, l'effet du gain d'efficacité peut être faible devant le bruit de 3 graines.

Usage : PYTHONHASHSEED=0 python tools/h4_discover_engine.py [--n 16] [--end 1937-07-01]
Sortie : output/h4/result.json (+ cache des parties output/h4/cache.json, réutilisable).
"""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("PYTHONHASHSEED", "0")
import numpy as np
from multiprocessing import Pool

from hoi import psi as P, schema as S, slot_space as SS
from hoi.progress import Progress
from h2_run import Games  # noqa: E402  (cache disque, parties en parallèle)

ACTIVE = ["industry.speed_civ", "industry.speed_mil"]
STAR = {"nupos": {"industry.speed_civ": 1.25, "industry.speed_mil": 1.15, "industry.efficiency_gain": 1.6},
        "nu0": {"industry.speed_civ": 1.25, "industry.speed_mil": 1.15},
        # H4b (ajouté après H4) : le même secret, assez fort pour dépasser le bruit une fois retiré ce que font les deux vitesses
        "nupos3": {"industry.speed_civ": 1.25, "industry.speed_mil": 1.15, "industry.efficiency_gain": 3.0}}
H = float(sys.argv[sys.argv.index("--h") + 1]) if "--h" in sys.argv else 0.2
GAME_SEEDS = (2, 3, 4)
AT = {kv.split("=")[0]: float(kv.split("=")[1]) for kv in sys.argv[sys.argv.index("--at") + 1].split(",")} if "--at" in sys.argv else {}   # point de linéarisation (H4d)
SIM_SEEDS = tuple(int(x) for x in sys.argv[sys.argv.index("--sim-seeds") + 1].split(",")) if "--sim-seeds" in sys.argv else (1,)


def analyse(Y, V, J0, Sens, names):
    """Y, V : moyenne et variance (entre graines) du jeu par audit ; J0 : J_A(ψ=1) ; Sens : (audits, entrées) sensibilités."""
    N = len(Y)
    ia = [names.index(k) for k in ACTIVE]
    cand = [i for i in range(len(names)) if i not in ia]
    sig2 = float(np.mean(V)) / len(GAME_SEEDS) + float(np.mean(V)) / len(SIM_SEEDS)   # bruit de l'audit + celui du simulateur (moyenne de ses graines)
    A = Sens[:, ia]
    Q, _ = np.linalg.qr(A)
    r0 = Y - J0
    r = r0 - Q @ (Q.T @ r0)                                                   # résidus après ajustement linéarisé des actives
    R = float(np.mean(r ** 2) / sig2)
    T = {}
    for i in cand:
        s = Sens[:, i] - Q @ (Q.T @ Sens[:, i])
        den = float(s @ s)
        T[names[i]] = 0.0 if den < 1e-14 else float((r @ s) ** 2 / (sig2 * den))
    folds = np.arange(N) % 3
    rng = np.random.default_rng(7)
    rng.shuffle(folds)

    def cv(cols):
        e = np.zeros(N)
        for f in range(3):
            tr = folds != f
            X = Sens[:, cols]
            coef = np.linalg.lstsq(X[tr], r0[tr], rcond=None)[0]
            e[~tr] = (r0[~tr] - X[~tr] @ coef) ** 2
        return e
    e0 = cv(ia)
    tests = {}
    for n in sorted(T, key=T.get, reverse=True)[:5]:
        d = e0 - cv(ia + [names.index(n)])
        tests[n] = dict(gain=float(d.mean()), se=float(d.std(ddof=1) / np.sqrt(N)), passes=bool(d.mean() > 2 * d.std(ddof=1) / np.sqrt(N)))
    return dict(R=R, thr=float(1 + 2 * np.sqrt(2 / N)), sigma2=sig2, scores=dict(sorted(T.items(), key=lambda kv: -kv[1])), tests=tests,
                rank_eff=1 + sorted(T, key=T.get, reverse=True).index("industry.efficiency_gain"))


RESULT = sys.argv[sys.argv.index("--result") + 1] if "--result" in sys.argv else "result.json"


def main():
    n = int(sys.argv[sys.argv.index("--n") + 1]) if "--n" in sys.argv else 16
    end = sys.argv[sys.argv.index("--end") + 1] if "--end" in sys.argv else "1937-07-01"
    out = os.path.join("output", "h4")
    os.makedirs(out, exist_ok=True)
    names = list(P.WIRED)
    if "--live" in sys.argv:          # H4c : seulement les entrées qui ont un effet avant l'horizon (mesuré par H4, 32 audits)
        R32 = json.load(open(os.path.join(out, "result_n32.json"), encoding="utf-8"))
        S32 = np.array(R32["sens"])
        names = [k for i, k in enumerate(R32["names"]) if np.abs(S32[:, i]).max() > 1e-12]
    rng = np.random.default_rng(4040)
    pols = [SS.sample_pi0(rng) for _ in range(n)]
    strat = [S.strategy_from_slots(p) for p in pols]
    t0 = time.time()
    with Progress("h4_discover", "H4 découverte d'une dimension sur le moteur") as prog, Pool(12) as pool:
        G = Games(pool, end, os.path.join(out, "cache.json"), prog)
        prog.stage_name = "simulateur"
        base = dict(AT) or None
        bump = lambda k: {**AT, k: AT.get(k, 1.0) + H}
        jobs = [(s, g, base) for s in strat for g in SIM_SEEDS] + [(s, g, bump(k)) for k in names for s in strat for g in SIM_SEEDS]
        flat = np.array(G.run(jobs))
        m_ = len(SIM_SEEDS)
        J0 = flat[:n * m_].reshape(n, m_).mean(1)
        Sens = ((flat[n * m_:].reshape(len(names), n, m_).mean(2) - J0) / H).T
        res = dict(n=n, end=end, at=AT, h=H, sim_seeds=list(SIM_SEEDS), names=names, J0=J0.tolist(), sens=Sens.tolist(), cases={})
        cases = sys.argv[sys.argv.index("--cases") + 1].split(",") if "--cases" in sys.argv else ["nupos", "nu0"]
        for case, star in ((c, STAR[c]) for c in cases):
            prog.stage_name = "jeu " + case
            z = np.array(G.run([(s, g, star) for s in strat for g in GAME_SEEDS])).reshape(n, len(GAME_SEEDS))
            Y, V = z.mean(1), z.var(1, ddof=1)
            res["cases"][case] = dict(star=star, Y=Y.tolist(), V=V.tolist(), **analyse(Y, V, J0, Sens, names))
            json.dump(res, open(os.path.join(out, RESULT), "w", encoding="utf-8"), indent=1)
        res["games"] = G.n_games
        res["elapsed_s"] = time.time() - t0
        json.dump(res, open(os.path.join(out, RESULT), "w", encoding="utf-8"), indent=1)
    for case, c in res["cases"].items():
        print(case, "R=%.2f (seuil %.2f)" % (c["R"], c["thr"]), "rang du gain d'efficacité :", c["rank_eff"])
        print("  scores:", {k: round(v, 2) for k, v in list(c["scores"].items())[:6]})
        print("  tests:", c["tests"])


if __name__ == "__main__":
    main()
