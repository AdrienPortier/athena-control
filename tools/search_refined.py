"""Lot H2a : l'entonnoir et l'arbre raffinés, comparés aux autres méthodes (expérience exp:search, second run).

Diagnostic du premier run (Athena par défaut, B = 3e6, décomposition de l'écart max J_A - J_A(choix)) :
  - l'arbre et CMA-ES se trompent de combinaison discrète (0,044 perdus par le choix de la combinaison), parce que l'arbre note
    les options discrètes de la phase 0 avec la fin par défaut, qui n'est pas la fin qu'elles auront ;
  - l'entonnoir et l'optimisation bayésienne trouvent la bonne combinaison, mais règlent mal les choix continus (0,05 à 0,06
    perdus dans la combinaison), faute de raffinement local.

Raffinements :
  - funnel_ce : l'entonnoir avec la moitié du budget, puis une entropie croisée itérée sur l'horizon complet, combinaison par
    combinaison parmi les survivants : une loi normale diagonale ajustée aux 10 % meilleurs, tirée, réajustée, l'écart-type
    rétrécissant.
  - tree_pi : l'arbre avec un faisceau diversifié (au moins un nœud par option discrète gardée), puis des passes d'itération de
    politique : les déroulés suivent la meilleure stratégie trouvée (et non plus la fin par défaut), et les enfants sont tirés
    près du parent (écart-type 0,15 puis 0,07), avec les options discrètes encore valides.

PRÉDICTION (écrite avant le run, 13/12/2026) : funnel_ce garde la bonne combinaison et descend sous 0,03 dans Athena à partir de
1e5 ; tree_pi corrige le choix de combinaison et gagne au moins 0,02 sur l'arbre à partir de 3e4 ; au plus petit budget (3e3),
les deux valent leur version de base, faute de budget pour la seconde moitié.
Essai à deux graines vu APRÈS l'écriture de la prédiction (Athena par défaut) : tree_pi trouve la bonne combinaison (1,1,1) dans
les 6 essais, mais son écart reste 0,07–0,09 ; funnel_ce fait 0,055–0,067 à 3e5. Le bruit n'y est pour rien (écart-type d'une
partie à l'optimum 0,028, d'une moyenne de 6 parties 0,011) : l'écart restant est celui de l'optimisation en 19 dimensions.

    python tools/search_refined.py            # écrit output/control/search_refined.json
"""
import json, os, sys, time, warnings
from multiprocessing import Pool

os.environ.setdefault('OMP_NUM_THREADS', '1'); os.environ.setdefault('OPENBLAS_NUM_THREADS', '1'); os.environ.setdefault('MKL_NUM_THREADS', '1')
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, 'tools'))
from hoi import control_game as G
import control_search as CS
from control_search import Counter, final_pick, default_end, valid_mask, PHASES, PHASE_U, PHASE_C

OUT = os.path.join(ROOT, 'output', 'control')


def ce_refine(cnt, U, C, budget, psi, rng, n=6, elite=0.1, pop=40, sd0=0.12):
    """Entropie croisée itérée, par combinaison, sur l'horizon complet ; part des stratégies U, C ; s'arrête au budget."""
    combos = {}
    for u, c in zip(U, C):
        combos.setdefault(tuple(c), []).append(u)
    combos = dict(sorted(combos.items(), key=lambda kv: -len(kv[1]))[:3])          # les trois combinaisons les plus représentées
    state = {c: [np.mean(us, 0), np.maximum(np.std(us, 0), sd0)] for c, us in combos.items()}
    best = []                                                                       # (score, u, c)
    cost_gen = pop * n * G.T
    while cnt.periods + cost_gen * len(state) <= budget:
        for c, (mu, sd) in state.items():
            X = np.clip(mu + sd * rng.normal(size=(pop, G.D)), 0, 1)
            sc = cnt.play(X, np.tile(c, (pop, 1)), n, rng, psi).mean(1)
            k = max(2, int(elite * pop)); top = np.argsort(-sc)[:k]
            state[c] = [0.3 * mu + 0.7 * X[top].mean(0), np.maximum(0.3 * sd + 0.7 * X[top].std(0), 0.01)]
            best += [(sc[i], X[i], c) for i in top[:2]]
    best.sort(key=lambda t: -t[0])
    best = best[:12] or [(0, u, tuple(c)) for u, c in zip(U[:3], C[:3])]
    return np.array([b[1] for b in best]), np.array([b[2] for b in best])


def funnel_ce(budget, psi, rng):
    cnt = Counter()
    u0, c0, k0 = CS.funnel(0.5 * budget, psi, rng)
    cnt.periods = k0
    # les survivants de l'entonnoir ne sont pas rendus : on repart de son choix et de voisins tirés autour
    U = np.vstack([u0, np.clip(u0 + 0.08 * rng.normal(size=(7, G.D)), 0, 1)]); C = np.tile(c0, (8, 1))
    U2, C2 = ce_refine(cnt, U, C, 0.85 * budget, psi, rng)
    U, C = np.vstack([u0[None], U2]), np.vstack([c0[None], C2])
    i = final_pick(cnt, U, C, np.random.default_rng(rng.integers(1 << 30)), psi, budget - cnt.periods)
    return U[i], C[i], cnt.periods


def _sweep(cnt, budget_sweep, psi, rng, inc_u, inc_c, beam, R, sd, diverse):
    """Une descente de l'arbre. inc_u : la fin suivie par les déroulés (fin par défaut, ou la meilleure stratégie trouvée) ;
    inc_c : ses choix discrets ; sd None = enfants uniformes, sinon gaussiens autour du parent."""
    nodes = [(inc_u.copy(), [])]
    for ph, (t0, t1) in enumerate(PHASES):
        cost_child = R * (G.T - t0)
        n_child = max(2, int(budget_sweep / len(PHASES) / cost_child / len(nodes)))
        cand = []
        for u, cs in nodes:
            opts = valid_mask(cs, ph) if ph in PHASE_C else [None]
            for m in range(n_child):
                v = u.copy(); idx = PHASE_U[ph]
                v[idx] = rng.uniform(size=len(idx)) if sd is None else np.clip(u[idx] + sd * rng.normal(size=len(idx)), 0, 1)
                if ph in PHASE_C:
                    # option de l'incumbent une fois sur deux, les autres options valides en alternance
                    o = inc_c[PHASE_C[ph]] if (inc_c is not None and m % 2 == 0 and inc_c[PHASE_C[ph]] in opts) else opts[m % len(opts)]
                    cc = cs + [o]
                else:
                    cc = list(cs)
                cand.append((v, cc))
        Uc = np.array([v for v, _ in cand])
        Cc = np.array([cc + (list(inc_c[len(cc):]) if inc_c is not None and len(cc) < 3 and
                             any((G.VALID == np.array(cc + list(inc_c[len(cc):]))).all(1)) else [0] * (3 - len(cc)))
                       for _, cc in cand])
        sc = G.ja_play(Uc, Cc, R, rng, psi).mean(1)
        cnt.periods += len(cand) * cost_child
        order = list(np.argsort(-sc))
        if diverse and ph in PHASE_C:                                   # au moins un nœud par option discrète, puis les meilleurs
            keep, seen = [], set()
            for i in order:
                o = cand[i][1][-1]
                if o not in seen:
                    keep.append(i); seen.add(o)
            keep += [i for i in order if i not in keep][:max(0, beam - len(keep))]
            nodes = [cand[i] for i in keep[:max(beam, len(seen))]]
        else:
            nodes = [cand[i] for i in order[:beam]]
    return nodes


def tree_pi(budget, psi, rng, beam=3, R=6):
    cnt = Counter()
    final_res = 0.15 * budget
    avail = budget - final_res
    # descente 1 : fin par défaut, enfants uniformes, faisceau diversifié (40 % du budget)
    nodes = _sweep(cnt, 0.4 * avail, psi, rng, default_end(), None, beam, R, None, True)
    pool = list(nodes)
    for sd, share in ((0.15, 0.3), (0.07, 0.3)):                          # passes d'itération de politique
        U = np.array([u for u, _ in pool]); C = np.array([cs + [0] * (3 - len(cs)) for _, cs in pool])
        i = int(np.argmax(cnt.play(U, C, 8, rng, psi).mean(1)))
        inc_u, inc_c = U[i], C[i]
        pool = [(inc_u, list(inc_c))] + _sweep(cnt, share * avail - len(U) * 8 * G.T, psi, rng, inc_u, inc_c, beam, R, sd, False)
    U = np.array([u for u, _ in pool]); C = np.array([cs + [0] * (3 - len(cs)) for _, cs in pool])
    i = final_pick(cnt, U, C, np.random.default_rng(rng.integers(1 << 30)), psi, budget - cnt.periods)
    return U[i], C[i], cnt.periods


METHODS = {'funnel_ce': funnel_ce, 'tree_pi': tree_pi}


def one(args):
    warnings.filterwarnings('ignore')
    method, budget, seed, psi = args
    psi = np.array(psi)
    rng = np.random.default_rng(seed * 7919 + int(budget) + 17)
    t0 = time.time()
    u, c, cost = METHODS[method](budget, psi, rng)
    return dict(method=method, budget=budget, seed=seed, cost=float(cost), ja=float(G.ja(u[None], c[None], psi)[0]),
                jh=float(G.jh(u[None], c[None])[0]), c=list(map(int, c)), u=list(map(float, u)), seconds=time.time() - t0)


def main():
    import search_compare as SC
    t0 = time.time()
    loop = json.load(open(os.path.join(OUT, 'loop.json')))
    res = dict(budgets=SC.BUDGETS)
    for name, psi in (('default', G.PSI0.tolist()), ('calibrated', loop['floors']['seven']['psi'])):
        jobs = [(m, b, s, psi) for m in METHODS for b in SC.BUDGETS for s in range(SC.SEEDS)]
        jobs.sort(key=lambda j: -j[1])
        runs = []
        with Pool(int(os.environ.get('WORKERS', '12'))) as pool:
            for k, r in enumerate(pool.imap_unordered(one, jobs)):
                runs.append(r)
                if k % 40 == 0:
                    print(f'{name}: {k}/{len(jobs)}  {time.time()-t0:.0f}s', flush=True)
        res[name] = dict(psi=psi, runs=runs)
        json.dump(res, open(os.path.join(OUT, 'search_refined.json'), 'w'), indent=0)
    print('fini', round(time.time() - t0), 's')


if __name__ == '__main__':
    main()
