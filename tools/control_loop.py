"""La boucle en quatre étapes sur le banc de référence (hoi/control_game.py).

Chaque itération :
  1. recherche dans Athena avec psi courant : meilleure politique de chaque combinaison discrète (ensemble C_k) ;
  2. audit : la politique préférée et 3 explorateurs choisis par la règle d'audit dans un réservoir (candidats d'Athena
     et 200 stratégies au hasard), 40 parties chacun ;
  3. calibration : moindres carrés pénalisés (rappel vers les valeurs neutres, poids LAMBDA) sur tous les audits ;
  4. extension (variante "auto") : test sur les résidus, nommage par erreur hors échantillon, acceptation à 2 erreurs-types.
Variantes : "auto" (extension automatique ; un candidat rejeté est retesté au déclenchement suivant), "none" (les 6
constantes seulement) et "seven" (psi7 libre dès le départ : le modèle a le bon mécanisme). 20 runs chacune.

    python tools/control_loop.py      # écrit output/control/loop.json (environ 10 min sur 12 cœurs)
"""
import json, os, sys, time
from multiprocessing import Pool

import numpy as np
from scipy.optimize import least_squares

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from hoi import control_game as G

OUT = os.path.join(ROOT, 'output', 'control')
K_ITER, N_GAMES, N_EXPL, N_EXPL0, RUNS, ZETA, LAMBDA, POOL = 15, 40, 3, 7, 20, 1.0, 0.03, 200
GAMMA = 0.05
N_UNIFORM = 0          # audits de plus par itération, tirés au hasard uniforme dans le réservoir (expérience « exploit »)
CANDIDATES = [6, 7]
OPT = json.load(open(os.path.join(OUT, 'optimum.json')))
VOPT = OPT['value']

# jeu de test fixe : 200 politiques au hasard, 200 autour de l'optimum
_r = np.random.default_rng(99)
_U1, _C1 = G.random_policies(200, _r)
_U2 = np.clip(np.array(OPT['u']) + 0.15 * _r.normal(size=(200, G.D)), 0, 1)
_C2 = np.repeat(np.array(OPT['c'])[None], 200, 0)
UT, CT = np.vstack([_U1, _U2]), np.vstack([_C1, _C2])
JT = G.jh(UT, CT)


def bounds(free):
    return [0.05 if j < 6 else 0.0 for j in free], [10.0 if j < 6 else 3.0 for j in free]


def fit(U, C, y, free, start, seed=0):
    lo, hi = bounds(free)
    rs = np.random.default_rng(seed)

    ref = np.array([np.log(G.PSI0[j]) if j < 6 else 0.0 for j in free])

    def resid(x):
        p = start.copy(); p[free] = x
        pen = np.where(np.array(free) < 6, np.log(np.maximum(x, 1e-9)), x) - ref
        return np.concatenate([G.ja(U, C, p) - y, LAMBDA * pen])
    x0s = [np.clip(start[free], np.array(lo) + 1e-6, np.array(hi) - 1e-6), np.clip(G.PSI0[free], np.array(lo) + 1e-6, np.array(hi) - 1e-6)]
    x0s += [np.where(np.array(free) < 6, rs.uniform(0.5, 2.0, len(free)), rs.uniform(0.0, 1.5, len(free))) for _ in range(2)]
    o = min((least_squares(resid, x0, bounds=(lo, hi)) for x0 in x0s), key=lambda o: o.cost)
    p = start.copy(); p[free] = o.x
    return p


def dist(u1, c1, u2, c2):
    return (np.abs(u1 - u2).sum() + 3 * np.mean(c1 != c2) * 3) / (G.D + 3)


def delta_rank(jh, ja):
    i = np.argsort(ja)
    best = 0.0; run_max = -np.inf
    for k in i:                                     # J_A croissant : inversion = J_H(a) - J_H(b) avec a avant b
        best = max(best, run_max - jh[k]); run_max = max(run_max, jh[k])
    return 0.5 * max(best, 0.0)


def run(args):
    variant, seed = args
    rng = np.random.default_rng(1000 + seed)
    psi = G.PSI0.copy(); free = list(G.ACTIVE) + ([6] if variant == 'seven' else []); cands = list(CANDIDATES) if variant == 'auto' else []
    AU, AC, AY, AV = [], [], [], []                 # audits : u, c, moyenne, variance d'une partie
    hist = []; over = 0; games = 0
    for k in range(K_ITER):
        # 1. recherche dans Athena : la meilleure politique de chaque combinaison
        _, _, _, _ = None, None, None, None
        Cu, Cc, Cv = [], [], []
        for c in G.VALID:
            v, u, cc, _ = G.optimum(lambda X, Cx: G.ja(X, Cx, psi), starts=2, seed=seed * 100 + k, combos=c[None])
            Cu.append(u); Cc.append(cc); Cv.append(v)
        Cu, Cc, Cv = np.array(Cu), np.array(Cc), np.array(Cv)
        ib = int(np.argmax(Cv)); th_u, th_c = Cu[ib], Cc[ib]
        jhC = G.jh(Cu, Cc)
        rec = dict(k=k, games=games, gap=float(VOPT - jhC[ib]), gapC=float(jhC.max() - jhC[ib]),
                   delta=float(np.max(np.abs(jhC - Cv))), delta_rank=float(delta_rank(jhC, Cv)),
                   pred=float(np.mean(np.abs(JT - G.ja(UT, CT, psi))[200:])), pred_far=float(np.mean(np.abs(JT - G.ja(UT, CT, psi))[:200])), psi=psi.tolist(), free=list(free), c=th_c.tolist())
        # 2. audits : la politique préférée, puis des explorateurs (valeur d'Athena + écart aux audits déjà faits)
        # réservoir : les candidats d'Athena et des stratégies au hasard (sinon les audits restent là où Athena se trompe)
        Ru, Rc = G.random_policies(POOL, rng)
        Pu, Pc = np.vstack([Cu, Ru]), np.vstack([Cc, Rc])
        Pv = np.concatenate([Cv, G.ja(Ru, Rc, psi)])
        sel = [ib]
        sc = (Pv - Pv.min()) / max(Pv.max() - Pv.min(), 1e-9)
        for _ in range(N_EXPL0 if k == 0 else N_EXPL):
            prev = [(AU[i], AC[i]) for i in range(len(AU))] + [(Pu[j], Pc[j]) for j in sel]
            md = np.array([min(dist(Pu[j], Pc[j], a, b) for a, b in prev) for j in range(len(Pv))])
            md[sel] = -1
            sel.append(int(np.argmax(sc + ZETA * md / max(md.max(), 1e-9))))
        for _ in range(N_UNIFORM):                  # tirage indépendant du passé : la condition de la Prop. reach
            sel.append(len(Cv) + int(rng.integers(POOL)))
        if G.EXPLOIT:
            inE = G.in_exploit(Pu[sel], Pc[sel])
            rec.update(audits_inE=int(inE.sum()), chosen_inE=bool(G.in_exploit(th_u[None], th_c[None])[0]),
                       jh_chosen=float(jhC[ib]), resid_inE=[float(G.jh(Pu[j][None], Pc[j][None])[0] - Pv[j]) for j, e in zip(sel, inE) if e])
        for j in sel:
            z = G.play(Pu[j][None], Pc[j][None], N_GAMES, rng)[0]
            AU.append(Pu[j]); AC.append(Pc[j]); AY.append(z.mean()); AV.append(z.var(ddof=1))
            games += N_GAMES
        U, C, Y = np.array(AU), np.array(AC), np.array(AY)
        # certificat sur les stratégies auditées (avant recalibration : constantes psi_k) : la préférée d'Athena parmi
        # elles perd au plus 2 (delta_rank estimé + t) contre la meilleure d'entre elles, avec probabilité 1 - GAMMA
        jaA = G.ja(U, C, psi); i_f = int(np.argmax(jaA)); jhA = G.jh(U, C); NA = len(Y)
        lg = np.log(2 * NA / GAMMA); drh = delta_rank(Y, jaA)
        tH = float(np.sqrt(lg / (2 * N_GAMES))); tS = float(np.sqrt(max(AV)) * np.sqrt(2 * lg / N_GAMES))
        rec.update(cert_h=2 * (drh + tH), cert_s=2 * (drh + tS), drank_hat=float(drh), t_h=tH, t_s=tS,
                   gapA=float(jhA.max() - jhA[i_f]), gap_fav=float(VOPT - jhA[i_f]), fav_is_theta=bool(i_f == NA - len(sel)))
        # 3. calibration
        psi = fit(U, C, Y, free, psi, seed=k)
        # 4. extension
        s2 = float(np.mean(AV)) / N_GAMES
        ls = fit(U, C, Y, free, psi, seed=k + 50)
        R = float(np.mean((G.ja(U, C, ls) - Y) ** 2) / s2); N = len(Y)     # (ls : même critère, départ différent)
        over = over + 1 if R > 1 + 2 * np.sqrt(2 / N) else 0
        rec.update(R=R, thr=float(1 + 2 * np.sqrt(2 / N)), event=None)
        if variant == 'auto' and over >= 2 and cands:
            folds = np.arange(N) % 3
            rng.shuffle(folds)

            def cv_err(fr):
                e = np.zeros(N)
                for f in range(3):
                    tr = folds != f
                    p = fit(U[tr], C[tr], Y[tr], fr, psi, seed=f)
                    e[~tr] = (G.ja(U[~tr], C[~tr], p) - Y[~tr]) ** 2
                return e
            e0 = cv_err(free)
            errs = {j: cv_err(free + [j]) for j in cands}
            jbest = min(errs, key=lambda j: errs[j].mean())
            d = e0 - errs[jbest]
            gain, se = float(d.mean()), float(d.std(ddof=1) / np.sqrt(N))
            if gain > 2 * se:
                free = free + [jbest]; psi = fit(U, C, Y, free, psi, seed=k + 7)
                rec['event'] = dict(freed=jbest, gain=gain, se=se)
                cands.remove(jbest)
            else:
                rec['event'] = dict(rejected=jbest, gain=gain, se=se)      # pas définitif : retesté au prochain déclenchement
            over = 0
        hist.append(rec)
    return dict(variant=variant, seed=seed, hist=hist)


def floors():
    out = {}
    for name, fr in (('six', list(G.ACTIVE)), ('seven', list(G.ACTIVE) + [6])):
        p = fit(UT[200:], CT[200:], JT[200:], fr, G.PSI0.copy())
        out[name] = dict(pred=float(np.mean(np.abs(JT - G.ja(UT, CT, p))[200:])), psi=p.tolist())
    return out


if __name__ == '__main__':
    t0 = time.time()
    jobs = [(v, s) for v in ('auto', 'none', 'seven') for s in range(RUNS)]
    with Pool(12) as pool:
        runs = pool.map(run, jobs)
    res = dict(runs=runs, floors=floors(), vopt=VOPT, n_games=N_GAMES, k_iter=K_ITER, seconds=time.time() - t0)
    json.dump(res, open(os.path.join(OUT, 'loop.json'), 'w'), indent=0)
    print('done in %.0f s' % (time.time() - t0), res['floors'])
