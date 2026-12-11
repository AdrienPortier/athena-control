"""Découverte de dimensions du moteur sur le jeu de référence (hoi/control_game.py).

Le moteur part de ses n = 6 constantes de base, sans liste de candidats préparée : psi7 et psi8 ne sont pas au
registre. Les dimensions possibles sont engendrées par la grammaire G.GRAMMAR (43 extensions, chacune neutre à 0).
La boucle est celle de tools/control_loop.py (recherche, audits, calibration) ; l'étape 4 devient :
  a. alarme : R_k > 1 + 2 sqrt(2/N) à deux itérations de suite ;
  b. classement sans jouer : test du score de chaque extension au point courant (corrélation des résidus avec la
     sensibilité de J_A au nouveau paramètre, projetée hors de l'espace des paramètres déjà actifs) ;
  c. exploration dirigée : on ajuste les M meilleures, puis on audite les stratégies sur lesquelles ces modèles
     divergent le plus ;
  d. décision : erreur hors échantillon (3 plis) plus faible de 2 erreurs-types que le modèle courant, sinon rejet
     (la candidate reste dans la grammaire et sera retestée).
La boucle s'arrête d'ajouter quand plus aucune extension ne passe : la dimension a convergé.
Variantes : "discover" et "none" (les 6 constantes seulement), 20 runs chacune. Référence "oracle" : les 6
constantes et les vrais mécanismes de la grammaire, ajustés sur le jeu de test.

    python tools/control_discover.py     # écrit output/control/discover.json (environ 30 min sur 12 cœurs)
"""
import json, os, sys, time
from multiprocessing import Pool

import numpy as np
from scipy.optimize import least_squares

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, 'tools'))
from hoi import control_game as G
from control_loop import UT, CT, JT, VOPT, dist, N_GAMES, N_EXPL, N_EXPL0, ZETA, LAMBDA, POOL   # noqa: E402

OUT = os.path.join(ROOT, 'output', 'control')
K_ITER, RUNS, M_TOP, N_DISC, H, MAX_ADD = 20, 20, 3, 3, 0.05, 3
BASE = list(G.ACTIVE)


class Model:
    """psi (8 valeurs, seules les 6 premières libres) et extensions actives {nom: valeur}."""

    def __init__(self, psi, ext):
        self.psi, self.ext = np.array(psi, float), dict(ext)

    def ja(self, U, C, extra=None):
        e = dict(self.ext)
        if extra:
            e.update(extra)
        return G.ja(U, C, self.psi, ext=e or None)


def fit(U, C, y, model, names, seed=0, extra_starts=()):
    """Moindres carrés pénalisés sur psi_1..6 et les extensions `names` (rappel vers psi = 1, extension = 0)."""
    names = list(names)
    lo = [0.05] * 6 + [G.ext_bounds(n)[0] for n in names]
    hi = [10.0] * 6 + [G.ext_bounds(n)[1] for n in names]
    lo, hi = np.array(lo), np.array(hi)

    def unpack(x):
        p = model.psi.copy(); p[BASE] = x[:6]
        return p, dict(zip(names, x[6:]))

    def resid(x):
        p, e = unpack(x)
        pen = np.concatenate([np.log(np.maximum(x[:6], 1e-9)), x[6:]])
        return np.concatenate([G.ja(U, C, p, ext=e or None) - y, LAMBDA * pen])
    cur = np.concatenate([model.psi[BASE], [model.ext.get(n, 0.0) for n in names]])
    neu = np.concatenate([np.ones(6), np.zeros(len(names))])
    rs = np.random.default_rng(seed)
    x0s = [cur, neu, np.concatenate([rs.uniform(0.5, 2.0, 6), rs.uniform(0.0, 0.5, len(names))])] + list(extra_starts)
    x0s = [np.clip(x, lo + 1e-6, hi - 1e-6) for x in x0s]
    o = min((least_squares(resid, x0, bounds=(lo, hi)) for x0 in x0s), key=lambda o: o.cost)
    p, e = unpack(o.x)
    return Model(p, e)


def score_test(U, C, y, model, s2):
    """Statistique du score de chaque extension inactive (loi chi2 à 1 ddl si l'extension n'apporte rien)."""
    base = model.ja(U, C); r = y - base
    cols = []
    for j in BASE:                                       # sensibilités des paramètres déjà actifs
        p = model.psi.copy(); p[j] *= np.exp(H)
        cols.append((G.ja(U, C, p, ext=model.ext or None) - base) / H)
    for n, v in model.ext.items():
        e = dict(model.ext); e[n] = v + H
        cols.append((G.ja(U, C, model.psi, ext=e) - base) / H)
    Jm = np.array(cols).T
    Q, _ = np.linalg.qr(Jm)
    out = {}
    for n in G.GRAMMAR:
        if n in model.ext:
            continue
        s = (model.ja(U, C, extra={n: H}) - base) / H
        sp = s - Q @ (Q.T @ s)
        nn = float(sp @ sp)
        out[n] = 0.0 if nn < 1e-12 else float((r @ sp) ** 2 / (s2 * nn))
    return out


def cv_err(U, C, y, model, names, folds, seed=0):
    e = np.zeros(len(y))
    for f in range(3):
        tr = folds != f
        m = fit(U[tr], C[tr], y[tr], model, names, seed=seed + f)
        e[~tr] = (m.ja(U[~tr], C[~tr]) - y[~tr]) ** 2
    return e


def run(args):
    variant, seed = args
    rng = np.random.default_rng(1000 + seed)
    model = Model(G.PSI0.copy(), {})
    AU, AC, AY, AV = [], [], [], []
    hist = []; over = 0; games = 0
    for k in range(K_ITER):
        # 1. recherche dans Athena
        Cu, Cc, Cv = [], [], []
        for c in G.VALID:
            v, u, cc, _ = G.optimum(lambda X, Cx: model.ja(X, Cx), starts=2, seed=seed * 100 + k, combos=c[None])
            Cu.append(u); Cc.append(cc); Cv.append(v)
        Cu, Cc, Cv = np.array(Cu), np.array(Cc), np.array(Cv)
        ib = int(np.argmax(Cv))
        jhC = G.jh(Cu, Cc)
        rec = dict(k=k, games=games, gap=float(VOPT - jhC[ib]), dims=sorted(model.ext), n_dims=6 + len(model.ext),
                   pred=float(np.mean(np.abs(JT - model.ja(UT, CT))[200:])), pred_far=float(np.mean(np.abs(JT - model.ja(UT, CT))[:200])),
                   ext={n: float(v) for n, v in model.ext.items()}, event=None)
        # 2. audits : la préférée et des explorateurs (même règle que control_loop)
        Ru, Rc = G.random_policies(POOL, rng)
        Pu, Pc = np.vstack([Cu, Ru]), np.vstack([Cc, Rc])
        Pv = np.concatenate([Cv, model.ja(Ru, Rc)])
        sel = [ib]; sc = (Pv - Pv.min()) / max(Pv.max() - Pv.min(), 1e-9)
        for _ in range(N_EXPL0 if k == 0 else N_EXPL):
            prev = [(AU[i], AC[i]) for i in range(len(AU))] + [(Pu[j], Pc[j]) for j in sel]
            md = np.array([min(dist(Pu[j], Pc[j], a, b) for a, b in prev) for j in range(len(Pv))])
            md[sel] = -1
            sel.append(int(np.argmax(sc + ZETA * md / max(md.max(), 1e-9))))

        def audit(js):
            nonlocal games
            for j in js:
                z = G.play(Pu[j][None], Pc[j][None], N_GAMES, rng)[0]
                AU.append(Pu[j]); AC.append(Pc[j]); AY.append(z.mean()); AV.append(z.var(ddof=1)); games += N_GAMES
        audit(sel)
        U, C, Y = np.array(AU), np.array(AC), np.array(AY)
        # 3. calibration
        model = fit(U, C, Y, model, sorted(model.ext), seed=k)
        s2 = float(np.mean(AV)) / N_GAMES
        R = float(np.mean((model.ja(U, C) - Y) ** 2) / s2); N = len(Y)
        over = over + 1 if R > 1 + 2 * np.sqrt(2 / N) else 0
        rec.update(R=R, thr=float(1 + 2 * np.sqrt(2 / N)))
        # 4. découverte d'une dimension
        if variant == 'discover' and over >= 2:
            rec['event'] = []
            for step in range(MAX_ADD):                 # ajouts successifs tant que le test accepte
                U, C, Y = np.array(AU), np.array(AC), np.array(AY)
                sc_ = score_test(U, C, Y, model, s2)
                top = sorted(sc_, key=sc_.get, reverse=True)[:M_TOP]
                names0 = sorted(model.ext)
                alts = {n: fit(U, C, Y, model, names0 + [n], seed=k + 11,
                               extra_starts=[np.concatenate([model.psi[BASE], [model.ext[m] for m in names0], [b]])
                                             for b in (0.3, -0.3) if G.ext_bounds(n)[0] <= b]) for n in top}
                # exploration dirigée : là où les modèles candidats divergent le plus
                preds = np.array([model.ja(Pu, Pc)] + [alts[n].ja(Pu, Pc) for n in top])
                spread = preds.std(0)
                dsel = []
                for _ in range(N_DISC):
                    prev = [(AU[i], AC[i]) for i in range(len(AU))] + [(Pu[j], Pc[j]) for j in dsel]
                    md = np.array([min(dist(Pu[j], Pc[j], a, b) for a, b in prev) for j in range(len(Pv))])
                    val = spread / max(spread.max(), 1e-9) + 0.25 * md / max(md.max(), 1e-9)
                    val[dsel] = -1
                    dsel.append(int(np.argmax(val)))
                audit(dsel)
                U, C, Y = np.array(AU), np.array(AC), np.array(AY); N = len(Y)
                folds = np.arange(N) % 3; rng.shuffle(folds)
                e0 = cv_err(U, C, Y, model, names0, folds, seed=k)
                errs = {n: cv_err(U, C, Y, model, names0 + [n], folds, seed=k) for n in top}
                nb = min(errs, key=lambda n: errs[n].mean())
                d = e0 - errs[nb]; gain, se = float(d.mean()), float(d.std(ddof=1) / np.sqrt(N))
                ev = dict(top=[(n, sc_[n]) for n in top], best=nb, gain=gain, se=se, games=games)
                rec['event'].append(ev)
                if gain <= 2 * se:
                    break
                model = fit(U, C, Y, model, names0 + [nb], seed=k + 7)
                ev['accepted'] = nb
                s2 = float(np.mean(AV)) / N_GAMES
            over = 0
        hist.append(rec)
    # contrôle final : une itération de plus améliorerait-elle le moteur ? (sur tous les audits, top 5 du score)
    U, C, Y = np.array(AU), np.array(AC), np.array(AY); N = len(Y)
    final = None
    if variant == 'discover':
        s2 = float(np.mean(AV)) / N_GAMES
        sc_ = score_test(U, C, Y, model, s2)
        top = sorted(sc_, key=sc_.get, reverse=True)[:5]
        folds = np.arange(N) % 3; np.random.default_rng(7).shuffle(folds)
        names0 = sorted(model.ext)
        e0 = cv_err(U, C, Y, model, names0, folds)
        res = []
        for n in top:
            d = e0 - cv_err(U, C, Y, model, names0 + [n], folds)
            res.append((n, float(d.mean()), float(d.std(ddof=1) / np.sqrt(N))))
        final = dict(top=res, passes=[n for n, g, s in res if g > 2 * s])
    return dict(variant=variant, seed=seed, hist=hist, final=final, games=games)


def oracle():
    """Plancher des moteurs de référence, ajustés sur le jeu de test (200 stratégies près de l'optimum)."""
    out = {}
    m0 = Model(G.PSI0.copy(), {})
    for name, names in (('base', []), ('mix', ['eff:bal']), ('truth', ['eff:bal', 'capital:opp', 'delay2', 'adapt'])):
        m = fit(UT[200:], CT[200:], JT[200:], m0, names)
        out[name] = dict(pred=float(np.mean(np.abs(JT - m.ja(UT, CT))[200:])), ext={n: float(v) for n, v in m.ext.items()})
    return out


if __name__ == '__main__':
    t0 = time.time()
    jobs = [(v, s) for v in ('discover', 'none') for s in range(RUNS)]
    if '--quick' in sys.argv:
        K_ITER = 8
        print(run(('discover', 0))['hist'][-1]); sys.exit()
    with Pool(12) as pool:
        runs = pool.map(run, jobs)
    res = dict(runs=runs, oracle=oracle(), grammar=G.GRAMMAR, truth=G.TRUTH, vopt=VOPT, k_iter=K_ITER, seconds=time.time() - t0)
    json.dump(res, open(os.path.join(OUT, 'discover.json'), 'w'), indent=0)
    print('done in %.0f s' % (time.time() - t0), res['oracle'])
