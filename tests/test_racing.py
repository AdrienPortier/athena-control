import numpy as np

from hoi import evaluation as E
from hoi import racing as R


def make():
    return R.PlantedBench(dim=6, n_decoys=4, seed=3)


def test_planted_landscape():
    b = make()
    assert abs(b.J(b.optimum) - 0.85) < 1e-9
    assert all(b.J(c) < 0.7 for c in b.centers[1:])


def test_common_random_numbers_monotone():
    b = make()
    # même graine : si J(x) <= J(y), alors évaluation(x) <= évaluation(y)
    x, y = b.centers[1], b.optimum
    assert b.J(x) < b.J(y)
    assert all(b.evaluate(x, s) <= b.evaluate(y, s) for s in range(200))


def test_successive_halving_keeps_best_among_known():
    b = make()
    rng = np.random.default_rng(0)
    arms = [b.optimum + rng.normal(0, 0.03, 6) for _ in range(3)] + [rng.random(6) for _ in range(29)]
    seeds = E.make_seed_sets().search
    res = R.successive_halving(arms, b.evaluate, seeds, ((0.25, 4), (0.5, 12), (1.0, 32)))
    assert any(i in res.alive for i in (0, 1, 2))
    full = 32 * len(arms)
    assert res.n_evals < full  # moins coûteux que 32 graines sur tous les bras


def test_near_optimal_set_contains_true_best():
    # 5 bras de vraie valeur connue ; le meilleur doit être dans Ŝ
    rng = np.random.default_rng(1)
    p = [0.8, 0.78, 0.6, 0.4, 0.2]
    hits = 0
    for t in range(200):
        sc = {i: list(rng.random(48) < p[i]) for i in range(5)}
        sc = {i: [float(v) for v in s] for i, s in sc.items()}
        hits += 0 in R.near_optimal_set(sc, eps=0.0, alpha=0.05)["set"]
    assert hits >= 190  # ≥ 95 % (asymptotique ; marge pour n=48)


def test_restarts_beat_single_run_on_planted_optima():
    """Paysage à optimum planté (dim 4, largeur 0,25) + 4 leurres : un CEM seul réussit environ 1 fois sur 3 ;
    8 redémarrages indépendants réussissent presque toujours (mesuré : 0,33 vs 0,83 sur 6 paysages)."""
    seeds = E.make_seed_sets().search
    single, multi = [], []
    for bs in range(6):
        b = R.PlantedBench(dim=4, n_decoys=4, seed=bs)
        b.widths[0] = 0.25
        runs = R.independent_restarts(b.evaluate, 4, seeds, r=8, generations=12, pop=40, n_seeds=8)
        for run in runs:
            assert all(run.curve[i] <= run.curve[i + 1] for i in range(len(run.curve) - 1))  # anytime monotone
        ok = [b.J(r.best_x) > 0.75 for r in runs]
        single += ok
        multi.append(any(ok))
    assert np.mean(single) < 0.6          # un seul lancement échoue souvent (pièges locaux)
    assert np.mean(multi) >= 0.66         # les redémarrages retrouvent le pic planté
    assert np.mean(multi) > np.mean(single)


def test_hit_probability():
    assert abs(R.hit_probability(0.3, 4) - (1 - 0.7 ** 4)) < 1e-12
