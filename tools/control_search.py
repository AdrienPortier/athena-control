"""Les méthodes de recherche de la partie IV (entonnoir, arbre à déroulés) sur le jeu de référence, à budget égal.

Le jeu de référence sert à éprouver, à bas coût, les méthodes qui serviront sur HOI (demande de l'auteur, 12/12/2026). Jusqu'ici sa
recherche était un oracle (les 23 combinaisons énumérées, gradient sur les choix continus) ; ici Athena est joué partie par partie
(control_game.ja_play : le type d'adversaire est tiré à chaque partie), comme le moteur de HOI, et chaque méthode ne voit que des
scores de parties simulées. Le coût est compté en périodes simulées (Prop. « Properties of the tree », point iii).

  funnel : passes à horizons 4, 6, 8 périodes ; chaque passe garde le meilleur tiers et ajoute autant de candidats tirés autour des
           survivants (rééchantillonnage d'entropie croisée) ; la dernière passe est jouée sur des graines neuves.
  tree   : 4 phases de 2 périodes ; un nœud fixe les choix des premières phases ; il est noté par R déroulés jusqu'à T avec une fin
           par défaut qui tourne tout vers l'objectif final (pas d'investissement, A et B à parts égales, pas de règle de réaction) ;
           faisceau b ; le chemin retenu est rejoué sur des graines neuves.
  mix    : 45 % du budget à l'entonnoir, 45 % à l'arbre, duel final des deux sur graines neuves.
  flat   : la même chose que le funnel en une seule passe à l'horizon complet (référence « recherche à plat »).
  oracle : énumération + gradient sur J_A exact (ce qu'utilisait le papier) ; son coût est compté de la même façon.

Mesures pour chaque méthode et budget, 20 graines : écart dans Athena max J_A - J_A(choix), et G* dans le jeu VOPT - J_H(choix).

PRÉDICTION (écrite avant le run, 12/12/2026) : à petit budget l'arbre bat l'entonnoir et la recherche à plat, parce qu'il partage
les préfixes et note à l'échéance ; l'entonnoir perd des candidats à sa première passe (horizon 4, corrélation 0,22 seulement avec la
valeur finale) ; à grand budget, les trois approchent l'oracle à mieux que 0,02 dans Athena ; G* dans le jeu est dominé par l'erreur
d'Athena (environ 0,1 avec ψ par défaut), pas par la recherche, dès le budget moyen. Le mélange (ajouté avant le run, sur demande de l'auteur) devrait suivre la meilleure des deux à un budget
deux fois plus grand, et la battre là où elles se trompent sur des stratégies différentes. Note : un essai à deux budgets (3e3, 3e4)
a été vu avant que cette prédiction soit écrite ; il montrait les trois méthodes entre 0,09 et 0,17 de l'optimum d'Athena.

    python tools/control_search.py      # écrit output/control/search.json
"""
import json, os, sys, time
from multiprocessing import Pool

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from hoi import control_game as G

OUT = os.path.join(ROOT, 'output', 'control')
BUDGETS = [1e4, 3e4, 1e5, 3e5, 1e6, 3e6]
SEEDS = 20
N_FINAL = 60          # parties du rejeu final, sur graines neuves (compté dans le budget)
PHASES = [(0, 2), (2, 4), (4, 6), (6, 8)]
PHASE_U = [[0, 1, 2, 3], [4, 5, 6, 7], [8, 9, 10, 11, 16, 17, 18], [12, 13, 14, 15]]   # la règle de réaction se décide en phase 2
PHASE_C = {0: 0, 1: 1, 2: 2}                                                          # c1 à la période 0, c2 à 2, c3 à 5


def default_end():
    u = np.zeros(G.D)
    u[0:16:2] = 0.0          # pas d'investissement
    u[1:16:2] = 0.5          # A et B à parts égales
    u[16] = 0.0              # règle de réaction éteinte (seuil au plus bas)
    u[17], u[18] = 0.0, 0.5
    return u


class Counter:
    def __init__(self):
        self.periods = 0

    def play(self, U, C, n, rng, psi, horizon=G.T):
        self.periods += len(np.atleast_2d(U)) * n * horizon
        return G.ja_play(U, C, n, rng, psi, horizon)


def valid_mask(prefix_c, phase):
    """Options valides pour le choix discret de la phase, sachant les choix déjà faits (les suivants à 0)."""
    out = []
    for o in range(4):
        c = list(prefix_c) + [o]
        c = c + [0] * (3 - len(c))
        if any((G.VALID == np.array(c)).all(1)):
            out.append(o)
    return out


def final_pick(cnt, U, C, rng, psi, budget_left):
    n = max(10, int(min(N_FINAL, budget_left / max(1, len(U) * G.T))))
    v = cnt.play(U, C, n, rng, psi).mean(1)
    return int(np.argmax(v))


def funnel(budget, psi, rng, horizons=(4, 6, 8), keep=1 / 3, flat=False):
    cnt = Counter()
    hs = (G.T,) if flat else horizons
    final_res = 0.25 * budget
    per = (budget - final_res) / len(hs)
    n = 8
    K = max(6, int(per / (n * hs[0])))
    U, C = G.random_policies(K, rng)
    for p, H in enumerate(hs):
        K = max(6, int(per / (n * H)))
        if len(U) < K:                                            # rééchantillonnage autour des survivants
            j = rng.integers(len(U), size=K - len(U))
            Un = np.clip(U[j] + 0.08 * rng.normal(size=(len(j), G.D)), 0, 1)
            U, C = np.vstack([U, Un]), np.vstack([C, C[j]])
        U, C = U[:K], C[:K]
        sc = cnt.play(U, C, n, rng, psi, H).mean(1)
        order = np.argsort(-sc)
        k = max(3, int(np.ceil(keep * len(U)))) if p < len(hs) - 1 else max(3, int(np.ceil(0.1 * len(U))))
        U, C = U[order[:k]], C[order[:k]]
    i = final_pick(cnt, U, C, np.random.default_rng(rng.integers(1 << 30)), psi, budget - cnt.periods)
    return U[i], C[i], cnt.periods


def tree(budget, psi, rng, beam=3, R=6):
    cnt = Counter()
    d = default_end()
    nodes = [(d.copy(), [])]                                     # (u, choix discrets faits)
    final_res = 0.2 * budget
    for ph, (t0, t1) in enumerate(PHASES):
        # coût d'un enfant : (t1 - t0) périodes de préfixe + R déroulés de T - t1 ; budget réparti également sur les phases
        cost_child = R * (G.T - t0)                              # R déroulés depuis l'état du parent en t0 (le type d'adversaire est redessiné)
        n_child = max(2, int((budget - final_res) / len(PHASES) / cost_child / len(nodes)))
        cand = []
        for u, cs in nodes:
            opts = valid_mask(cs, ph) if ph in PHASE_C else [None]
            for m in range(n_child):
                v = u.copy()
                v[PHASE_U[ph]] = rng.uniform(size=len(PHASE_U[ph]))
                cc = cs + ([opts[m % len(opts)]] if ph in PHASE_C else [])
                cand.append((v, cc))
        Uc = np.array([v for v, _ in cand])
        Cc = np.array([cc + [0] * (3 - len(cc)) for _, cc in cand])
        m_ = G.ja_play(Uc, Cc, R, rng, psi)                      # déroulés jusqu'à T avec la fin par défaut
        cnt.periods += len(cand) * cost_child                    # les périodes avant t0 (préfixe commun) ne sont pas rejouées
        sc = m_.mean(1)
        order = np.argsort(-sc)[:beam]
        nodes = [cand[i] for i in order]
    U = np.array([u for u, _ in nodes]); C = np.array([cs + [0] * (3 - len(cs)) for _, cs in nodes])
    i = final_pick(cnt, U, C, np.random.default_rng(rng.integers(1 << 30)), psi, budget - cnt.periods)
    return U[i], C[i], cnt.periods


def mix(budget, psi, rng):
    """Mélange (demande de l'auteur, 12/12/2026) : 45 % du budget à l'entonnoir, 45 % à l'arbre, puis les deux stratégies rendues
    sont rejouées sur des graines neuves avec le reste, et la meilleure est gardée."""
    u1, c1, k1 = funnel(0.45 * budget, psi, rng)
    u2, c2, k2 = tree(0.45 * budget, psi, rng)
    cnt = Counter(); cnt.periods = k1 + k2
    U, C = np.array([u1, u2]), np.array([c1, c2])
    i = final_pick(cnt, U, C, np.random.default_rng(rng.integers(1 << 30)), psi, budget - cnt.periods)
    return U[i], C[i], cnt.periods


def oracle(psi, seed):
    calls = [0]

    def f(X, Cx):
        calls[0] += len(X)
        return G.ja(X, Cx, psi)
    v, u, c, _ = G.optimum(f, starts=2, seed=seed)
    return u, c, calls[0] * 3 * G.T                               # 3 types d'adversaire par évaluation exacte


def one(args):
    method, budget, seed, psi = args
    rng = np.random.default_rng(seed * 7919 + int(budget))
    t0 = time.time()
    if method == 'oracle':
        u, c, cost = oracle(np.array(psi), seed)
    elif method == 'tree':
        u, c, cost = tree(budget, np.array(psi), rng)
    elif method == 'mix':
        u, c, cost = mix(budget, np.array(psi), rng)
    else:
        u, c, cost = funnel(budget, np.array(psi), rng, flat=(method == 'flat'))
    return dict(method=method, budget=budget, seed=seed, cost=float(cost), ja=float(G.ja(u[None], c[None], psi)[0]),
                jh=float(G.jh(u[None], c[None])[0]), c=list(map(int, c)), seconds=time.time() - t0)


def main():
    t0 = time.time()
    opt = json.load(open(os.path.join(OUT, 'optimum.json')))
    loop = json.load(open(os.path.join(OUT, 'loop.json')))
    res = {}
    for name, psi in (('default', G.PSI0.tolist()), ('calibrated', loop['floors']['seven']['psi'])):
        vA, _, _, _ = G.optimum(lambda X, Cx: G.ja(X, Cx, psi), starts=6, seed=0)
        jobs = [(m, b, s, psi) for m in ('funnel', 'tree', 'mix', 'flat') for b in BUDGETS for s in range(SEEDS)]
        jobs += [('oracle', 0, s, psi) for s in range(SEEDS)]
        with Pool(12) as pool:
            runs = pool.map(one, jobs)
        res[name] = dict(psi=psi, vA=float(vA), runs=runs)
        print(name, 'done', round(time.time() - t0), flush=True)
    res.update(vopt=opt['value'], budgets=BUDGETS, seconds=time.time() - t0)
    json.dump(res, open(os.path.join(OUT, 'search.json'), 'w'), indent=0)
    summarize(res)


def summarize(res=None):
    res = res or json.load(open(os.path.join(OUT, 'search.json')))
    for name in ('default', 'calibrated'):
        r = res[name]; vA = r['vA']
        print(f'--- Athena {name}: max J_A {vA:.3f}, VOPT {res["vopt"]:.3f}')
        for m in ('funnel', 'tree', 'mix', 'flat', 'oracle'):
            for b in (res['budgets'] if m != 'oracle' else [0]):
                x = [q for q in r['runs'] if q['method'] == m and q['budget'] == b]
                ga = np.array([vA - q['ja'] for q in x]); gh = np.array([res['vopt'] - q['jh'] for q in x])
                print(f'{m:7s} B={b:8.0f} cost {np.median([q["cost"] for q in x]):9.0f}  gap in Athena {np.median(ga):.3f} '
                      f'[{np.quantile(ga, .25):.3f},{np.quantile(ga, .75):.3f}]  G* {np.median(gh):.3f}')


if __name__ == '__main__':
    if len(sys.argv) > 1 and sys.argv[1] == 'summary':
        summarize()
    else:
        main()
