"""Lot H2c, première étape : toutes les méthodes de recherche comparées à budget égal sur le jeu de référence.

Méthodes du papier (control_search) : funnel, tree, mix, flat ; méthodes de l'apprentissage automatique (search_ml) : cmaes, vtree, bo ;
oracle hors concours. Budgets en périodes simulées 1e4 … 3e6, 20 graines, Athena par défaut et calibré (ψ de la boucle à 7 constantes).
Mesures : écart dans Athena max J_A - J_A(choix), G* = VOPT - J_H(choix), et pour vtree l'erreur de la valeur apprise.

PRÉDICTION (écrite avant le run, 13/12/2026, d'après les définitions de la Partie IV et un essai à une graine par méthode à 1e4 et 1e5) :
  - petits budgets (1e4, 3e4) : l'optimisation bayésienne a le plus petit écart dans Athena, car elle modélise J_A au lieu de le
    sonder ; CMA-ES est la plus mauvaise, faute de générations (une dizaine par combinaison au mieux) ; vtree vaut l'arbre.
  - grands budgets (≥ 3e5) : CMA-ES a le plus petit écart dans Athena, à moins de 0,01 de l'oracle, par son raffinement local des
    choix continus ; l'optimisation bayésienne plafonne (500 points en 31 dimensions) ; vtree bat l'arbre à budget égal, car un enfant
    noté par la valeur coûte t1 - t0 périodes au lieu de R (T - t0), tant que l'erreur de la valeur reste sous les écarts entre enfants.
  - G* : dominé par l'erreur d'Athena dès le budget moyen ; les méthodes se séparent dans Athena bien plus que dans le jeu.

    python tools/search_compare.py            # écrit output/control/search_all.json
    python tools/search_compare.py summary
"""
import json, os, sys, time, warnings
from multiprocessing import Pool

os.environ.setdefault('OMP_NUM_THREADS', '1'); os.environ.setdefault('OPENBLAS_NUM_THREADS', '1'); os.environ.setdefault('MKL_NUM_THREADS', '1')
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, 'tools'))
from hoi import control_game as G
import control_search as CS
import search_ml as ML

OUT = os.path.join(ROOT, 'output', 'control')
BUDGETS = [3e3, 1e4, 3e4, 1e5, 3e5, 1e6, 3e6]   # 3e3 ≈ 375 campagnes ≈ une journée sur HOI4 (1 période = 1/8 de campagne) ; à 1e3, quatre méthodes dépassent leur budget
SEEDS = 20
PAPER = ('funnel', 'tree', 'mix', 'flat')
MLM = ('cmaes', 'vtree', 'bo')


def one(args):
    warnings.filterwarnings('ignore')
    method, budget, seed, psi = args
    psi = np.array(psi)
    rng = np.random.default_rng(seed * 7919 + int(budget) + 17)
    t0 = time.time(); extra = {}
    if method == 'oracle':
        u, c, cost = CS.oracle(psi, seed)
    elif method in PAPER:
        u, c, cost = (CS.tree if method == 'tree' else CS.mix if method == 'mix' else
                      (lambda b, p, r: CS.funnel(b, p, r, flat=(method == 'flat'))))(budget, psi, rng)
    else:
        u, c, cost = ML.METHODS[method](budget, psi, rng)
        if method == 'vtree':
            extra['value_rmse'] = getattr(ML.vtree, 'last_err', [])
    return dict(method=method, budget=budget, seed=seed, cost=float(cost), ja=float(G.ja(u[None], c[None], psi)[0]),
                jh=float(G.jh(u[None], c[None])[0]), c=list(map(int, c)), u=list(map(float, u)), seconds=time.time() - t0, **extra)


def main():
    t0 = time.time()
    opt = json.load(open(os.path.join(OUT, 'optimum.json')))
    loop = json.load(open(os.path.join(OUT, 'loop.json')))
    res = dict(vopt=opt['value'], budgets=BUDGETS)
    for name, psi in (('default', G.PSI0.tolist()), ('calibrated', loop['floors']['seven']['psi'])):
        vA, _, _, _ = G.optimum(lambda X, Cx: G.ja(X, Cx, psi), starts=6, seed=0)
        jobs = [(m, b, s, psi) for m in PAPER + MLM for b in BUDGETS for s in range(SEEDS)]
        jobs += [('oracle', 0, s, psi) for s in range(SEEDS)]
        jobs.sort(key=lambda j: -(j[1] * (30 if j[0] == 'bo' else 1)))         # les plus longs d'abord
        runs = []
        with Pool(int(os.environ.get('WORKERS', '12'))) as pool:
            for k, r in enumerate(pool.imap_unordered(one, jobs)):
                runs.append(r)
                if k % 50 == 0:
                    print(f'{name}: {k}/{len(jobs)}  {time.time()-t0:.0f}s', flush=True)
        res[name] = dict(psi=psi, vA=float(vA), runs=runs)
        res['seconds'] = time.time() - t0
        json.dump(res, open(os.path.join(OUT, 'search_all.json'), 'w'), indent=0)
    summarize(res)


def summarize(res=None):
    res = res or json.load(open(os.path.join(OUT, 'search_all.json')))
    for name in ('default', 'calibrated'):
        if name not in res:
            continue
        r = res[name]; vA = r['vA']
        print(f'--- Athena {name}: max J_A {vA:.3f}, VOPT {res["vopt"]:.3f}')
        for m in PAPER + MLM + ('oracle',):
            for b in (res['budgets'] if m != 'oracle' else [0]):
                x = [q for q in r['runs'] if q['method'] == m and q['budget'] == b]
                if not x:
                    continue
                ga = np.array([vA - q['ja'] for q in x]); gh = np.array([res['vopt'] - q['jh'] for q in x])
                print(f'{m:7s} B={b:8.0f}  gap in Athena {np.median(ga):.3f} [{np.quantile(ga, .25):.3f},{np.quantile(ga, .75):.3f}]'
                      f'  G* {np.median(gh):.3f}  {np.median([q["seconds"] for q in x]):.1f}s')


if __name__ == '__main__':
    if len(sys.argv) > 1 and sys.argv[1] == 'summary':
        summarize()
    else:
        main()
