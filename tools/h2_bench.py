"""Lot H2c, second banc : les méthodes de recherche sur le moteur répliqué (Athena qui joue HOI4), à l'échelle d'un budget réel.

Boîte noire : la « copie cachée », le même moteur avec des facteurs secrets sur six constantes branchées (`output/h2bench/secret.json`,
tirés une fois, jamais lus par les méthodes). Athena : le moteur avec ses constantes par défaut (ψ = 1). Une méthode cherche dans
Athena avec un budget de B campagnes complètes 1936 → 1946, puis sa stratégie est jouée N_EVAL fois dans la copie cachée.

Stratégie : u ∈ [0,1]^42 (`athena_v2.unit_point_to_strategy`), éventuellement découpé en phases (k vecteurs, appliqués aux dates
PHASE_DATES par `Player.update_strategy`) ; la v1 compare en k = 1 (42 coordonnées), le découpage est codé pour la suite.
Point de départ u0 : la meilleure stratégie survivante de la mesure de durée (`output/h2bench/timing.json`), car les stratégies
tirées au hasard capitulent 8 fois sur 12.

Méthodes v1 (évaluent des campagnes entières, par lots de 12 pour occuper la machine) :
  - local  : entonnoir local, tirages gaussiens autour du meilleur courant, écart-type qui rétrécit (0,15 → 0,05) ;
  - cmaes  : CMA-ES de `search_ml.CMA`, départ u0, σ0 = 0,15, λ = 15 (sa valeur par défaut en dimension 42) ;
  - bo     : processus gaussien + amélioration espérée, lots de 12 (menteur constant), 24 points initiaux autour de u0.
  - tree   : l'arbre à quatre phases (u par phase, 4 × 42 coordonnées), reprise des états sauvés à chaque date de phase
             (49 Mo par état, 2 s d'écriture), un déroulé par enfant ; la méthode retenue pour le vrai jeu (exp:search).

Coût : une campagne ≈ 40 min quand 12 tournent sur les 6 cœurs, soit ≈ 16 campagnes/h. B = 96 campagnes ≈ 6 h par méthode et
par graine ; plus 12 campagnes dans la copie cachée ≈ 45 min.

    python tools/h2_bench.py smoke                       # vérifie le code sur des campagnes de deux mois (lancement seulement)
    python tools/h2_bench.py run local 96 0              # méthode, budget en campagnes, graine
"""
import datetime as dt, json, os, sys, time, warnings
from multiprocessing import Pool

os.environ.setdefault("PYTHONHASHSEED", "0")
os.environ.setdefault('OMP_NUM_THREADS', '1'); os.environ.setdefault('OPENBLAS_NUM_THREADS', '1')
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, 'tools'))
import numpy as np

OUT = os.path.join(ROOT, 'output', 'h2bench')
END = "1946-01-01"
D = 42
PHASE_DATES = ("1936-01-01", "1938-01-01", "1939-09-01", "1941-06-01")
SECRET_KEYS = ("industry.speed_civ", "industry.speed_mil", "supply.out_of_supply_attrition", "combat.retreat_org",
               "industry.efficiency_gain", "industry.model_change_keep")
N_EVAL = 12
WORKERS = int(os.environ.get('WORKERS', '12'))


def secret():
    p = os.path.join(OUT, 'secret.json')
    if not os.path.exists(p):
        r = np.random.default_rng(2026)
        json.dump({k: float(np.exp(r.uniform(np.log(0.8), np.log(1.25)))) for k in SECRET_KEYS}, open(p, 'w'), indent=1)
    return json.load(open(p))


def campaign(args):
    """Une campagne complète. args = (U (k,42), seed, factors ψ ou None, end). Rend z, la survie et la durée."""
    warnings.filterwarnings('ignore')
    U, seed, factors, end = args
    from hoi import athena_v2 as a, psi as P
    from hoi.ai import AI
    from hoi.engine import Engine
    from hoi.objective_ger import ObjectiveGer
    from hoi.player import Player
    from hoi.setup import new_world
    from hoi.world import Settings
    t0 = time.time()
    U = np.atleast_2d(np.asarray(U, float))
    w = new_world(Settings(seed=int(seed), historical=True, player="GER"), journal=False)
    ai = AI(w)
    player = Player(ai, a.unit_point_to_strategy(U[0], tag="GER"))
    eng = Engine(w, ai, {"GER": player})
    if factors:
        P.apply(eng, factors)
    eng.start()
    switches = [(dt.date.fromisoformat(d), k) for k, d in enumerate(PHASE_DATES[:len(U)]) if k > 0]
    end_d = dt.date.fromisoformat(end)
    obj = ObjectiveGer(deadline=end)
    while w.date < end_d:
        eng.day()
        for d, k in switches:
            if w.date == d:
                player.update_strategy(a.unit_point_to_strategy(U[k], tag="GER"))
        if w.countries["GER"].capitulated:
            break
    o = obj.outcome(eng, end_d)
    z = float(obj.score_features(o["final_x"], o["survived"], o["peace_month"], o["end_month"]))
    return dict(z=z, survived=bool(o["survived"]), end=str(w.date), t=round(time.time() - t0, 1))


class Bench:
    """Compte les campagnes jouées dans Athena et journalise tout (pour reprendre et pour le compte rendu)."""

    def __init__(self, pool, budget, rng, log, end=END):
        self.pool, self.budget, self.rng, self.log, self.end, self.used = pool, budget, rng, log, end, 0
        self.hist = []                                                  # (u, z)

    def left(self):
        return self.budget - self.used

    def eval(self, X):
        X = np.clip(np.atleast_2d(X), 0, 1)[:max(0, self.left())]
        seeds = self.rng.integers(10**6, size=len(X))
        res = self.pool.map(campaign, [(x[None], int(s), None, self.end) for x, s in zip(X, seeds)])
        z = np.array([r['z'] for r in res]); self.used += len(X)
        self.hist += [(x.tolist(), float(v)) for x, v in zip(X, z)]
        self.log(f'  {self.used}/{self.budget} campagnes, lot : max {z.max():.3f}, médiane {np.median(z):.3f}, '
                 f'capitulations {sum(not r["survived"] for r in res)}/{len(res)}')
        return z

    def best(self, k=1):
        h = sorted(self.hist, key=lambda t: -t[1])
        return [np.array(u) for u, _ in h[:k]]


def m_local(b, u0, batch=12):
    cur = np.array(u0); sd = 0.15
    b.eval(cur[None])
    while b.left() > 0:
        X = cur + sd * b.rng.normal(size=(min(batch, b.left()), D))
        b.eval(X)
        cur = b.best()[0]; sd = max(0.05, sd * 0.8)


def m_cmaes(b, u0, batch=12):
    from search_ml import CMA
    es = CMA(D, b.rng, sigma=0.15); es.m = np.array(u0, float)       # λ = 4 + 3 ln 42 = 15 (valeur par défaut de CMA-ES)
    while b.left() >= 2:
        X = es.ask()[:b.left()]
        z = b.eval(X)
        if len(z) < len(X):
            break
        es.tell(X, z)


def m_bo(b, u0, batch=12, n0=24):
    from sklearn.gaussian_process import GaussianProcessRegressor
    from sklearn.gaussian_process.kernels import Matern, WhiteKernel, ConstantKernel
    from scipy.stats import norm
    b.eval(np.vstack([np.array(u0)[None], np.array(u0) + 0.15 * b.rng.normal(size=(n0 - 1, D))]))
    while b.left() > 0:
        X = np.array([u for u, _ in b.hist]); y = np.array([z for _, z in b.hist])
        gp = GaussianProcessRegressor(ConstantKernel(1.0) * Matern(length_scale=np.full(D, 0.5), nu=2.5) + WhiteKernel(1e-2),
                                      normalize_y=True, n_restarts_optimizer=2, random_state=0)
        picks = []
        Xa, ya = X.copy(), y.copy()
        for _ in range(min(batch, b.left())):                           # menteur constant : la valeur prédite tient lieu de résultat
            gp.fit(Xa, ya)
            best = ya.max()
            cand = np.clip(np.vstack([b.rng.uniform(size=(1500, D)),
                                      X[np.argsort(-y)[:5]][b.rng.integers(5, size=1500)] + 0.08 * b.rng.normal(size=(1500, D))]), 0, 1)
            mu, s = gp.predict(cand, return_std=True)
            g = (mu - best) / np.maximum(s, 1e-9)
            ei = (mu - best) * norm.cdf(g) + s * norm.pdf(g)
            x = cand[int(np.argmax(ei))]
            picks.append(x); Xa = np.vstack([Xa, x]); ya = np.append(ya, gp.predict(x[None])[0])
        b.eval(np.array(picks))


def segment(args):
    """Un enfant de l'arbre : repart de l'état sauvé du parent (ou d'un monde neuf), joue la phase avec u, sauve l'état à la fin
    de la phase, puis déroule jusqu'à END avec le même u (la fin par défaut). Rend z et le chemin de l'état sauvé."""
    warnings.filterwarnings('ignore')
    import pickle
    path_in, u, seed, t_end, path_out, end = args
    from hoi import athena_v2 as a
    from hoi.ai import AI
    from hoi.engine import Engine
    from hoi.objective_ger import ObjectiveGer
    from hoi.player import Player
    from hoi.setup import new_world
    from hoi.world import Settings
    strat = a.unit_point_to_strategy(np.asarray(u, float), tag="GER")
    if path_in:
        eng = pickle.load(open(path_in, 'rb')); w = eng.w
        eng.policies["GER"].update_strategy(strat)
    else:
        w = new_world(Settings(seed=int(seed), historical=True, player="GER"), journal=False)
        ai = AI(w); eng = Engine(w, ai, {"GER": Player(ai, strat)}); eng.start()
    te, end_d = dt.date.fromisoformat(t_end), dt.date.fromisoformat(end)
    while w.date < min(te, end_d) and not w.countries["GER"].capitulated:
        eng.day()
    saved = None
    if not w.countries["GER"].capitulated and te < end_d:
        pickle.dump(eng, open(path_out, 'wb'), protocol=5); saved = path_out
    while w.date < end_d and not w.countries["GER"].capitulated:
        eng.day()
    obj = ObjectiveGer(deadline=end)
    o = obj.outcome(eng, end_d)
    return dict(z=float(obj.score_features(o["final_x"], o["survived"], o["peace_month"], o["end_month"])), saved=saved)


def m_tree(b, u0, beam=3, sd=(0.15, 0.10, 0.10, 0.10), final_share=0.15):
    """L'arbre sur le moteur : quatre phases (PHASE_DATES), un déroulé par enfant depuis l'état sauvé du parent (même graine
    pour tous : les enfants d'un même parent sont comparés sur le même hasard), faisceau de 3, choix final rejoué sur graines neuves.
    Coût d'un enfant : la fraction de campagne qu'il simule, de sa date de départ à END."""
    import shutil
    d0, dE = dt.date.fromisoformat(PHASE_DATES[0]), dt.date.fromisoformat(b.end)
    cache = os.path.join(ROOT, 'cache', 'h2tree', f'{os.getpid()}_{int(time.time())}'); os.makedirs(cache, exist_ok=True)
    seed = int(b.rng.integers(10**6))
    dates = list(PHASE_DATES) + [b.end]
    nodes = [(None, [])]                                               # (état sauvé, u des phases déjà fixées)
    per_phase = (1 - final_share) * b.budget / len(PHASE_DATES)
    for ph in range(len(PHASE_DATES)):
        t0 = dt.date.fromisoformat(dates[ph])
        if t0 >= dE:
            break
        cost = (dE - t0).days / (dE - d0).days
        n_child = max(2, int(per_phase / cost / len(nodes)))
        jobs, meta = [], []
        for j, (state, us) in enumerate(nodes):
            base = np.array(us[-1]) if us else np.array(u0)
            for m in range(n_child):
                u = base if m == 0 else np.clip(base + sd[ph] * b.rng.normal(size=D), 0, 1)   # l'enfant 0 garde le parent
                out = os.path.join(cache, f'p{ph}_n{j}_c{m}.pkl')
                jobs.append((state, u.tolist(), seed, dates[ph + 1], out, b.end)); meta.append(us + [u.tolist()])
        res = b.pool.map(segment, jobs)
        b.used += len(jobs) * cost
        z = np.array([r['z'] for r in res])
        b.hist += [(m_[-1], float(v)) for m_, v in zip(meta, z)]
        b.log(f'  phase {ph + 1} : {len(jobs)} enfants à {cost:.2f} campagne, max {z.max():.3f}, médiane {np.median(z):.3f}, '
              f'{b.used:.0f}/{b.budget} campagnes')
        order = [i for i in np.argsort(-z) if res[i]['saved'] or dates[ph + 1] >= b.end][:beam]
        old = [n[0] for n in nodes]
        nodes = [(res[i]['saved'], meta[i]) for i in order]
        keep = {n[0] for n in nodes}
        for r in res:
            if r['saved'] and r['saved'] not in keep:
                os.remove(r['saved'])
        for o in old:
            if o and os.path.exists(o):
                os.remove(o)
        if not nodes:
            break
    # choix final : les stratégies par phases du faisceau rejouées en entier sur des graines neuves
    Us = [np.array(us) for _, us in nodes]
    n = max(1, int(b.left() / max(1, len(Us))))
    seeds = b.rng.integers(10**6, size=n)
    rr = b.pool.map(campaign, [(U, int(s), None, b.end) for U in Us for s in seeds])
    b.used += len(rr)
    sc = np.array([r['z'] for r in rr]).reshape(len(Us), n).mean(1)
    b.log(f'  choix final : {len(Us)} stratégies × {n} graines, scores {np.round(sc, 3).tolist()}')
    b.tree_pick = Us[int(np.argmax(sc))]
    shutil.rmtree(cache, ignore_errors=True)


METHODS = {'local': m_local, 'cmaes': m_cmaes, 'bo': m_bo, 'tree': m_tree}


def u_start():
    t = json.load(open(os.path.join(OUT, 'timing.json')))
    return max(t, key=lambda r: r['z'])['u']


def run(method, budget, seed, end=END):
    os.makedirs(OUT, exist_ok=True)
    tag = f'{method}_B{budget}_s{seed}' + ('' if end == END else '_smoke')
    logp = os.path.join(OUT, f'bench_{tag}.log')

    def log(s):
        line = f'{time.strftime("%H:%M")} {s}'
        print(line, flush=True); open(logp, 'a', encoding='utf-8').write(line + '\n')
    sec = secret(); t0 = time.time()
    with Pool(WORKERS) as pool:
        b = Bench(pool, budget, np.random.default_rng(1000 + seed), log, end)
        log(f'{method}, budget {budget} campagnes, graine {seed}, fin {end}')
        METHODS[method](b, u_start())
        # choix : les 3 meilleures dans Athena rejouées 4 fois chacune serait plus sûr ; v1 prend la meilleure observée
        u_hat = getattr(b, 'tree_pick', None)
        u_hat = b.best()[0][None] if u_hat is None else np.atleast_2d(u_hat)   # (k,42) : k phases
        log('évaluation dans la copie cachée')
        seeds = np.random.default_rng(99).integers(10**6, size=N_EVAL)
        ev = pool.map(campaign, [(u_hat, int(s), sec, end) for s in seeds])
        ea = pool.map(campaign, [(u_hat, int(s), None, end) for s in seeds])   # même graines dans Athena : l'erreur d'Athena
    res = dict(method=method, budget=budget, seed=seed, end=end, u_hat=u_hat.tolist(), hist=b.hist,
               z_hidden=[r['z'] for r in ev], z_athena=[r['z'] for r in ea], seconds=time.time() - t0)
    json.dump(res, open(os.path.join(OUT, f'bench_{tag}.json'), 'w'))
    log(f'fini : z caché {np.mean(res["z_hidden"]):.3f}, z Athena {np.mean(res["z_athena"]):.3f}, {res["seconds"]/3600:.1f} h')
    return res


if __name__ == '__main__':
    if sys.argv[1] == 'smoke':
        for m in (sys.argv[2:] or METHODS):
            run(m, 26 if m == "bo" else 8 if m == "tree" else 16, 0, end="1938-03-01" if m == "tree" else "1936-03-01")
    else:
        run(sys.argv[2], int(sys.argv[3]), int(sys.argv[4]))
