import numpy as np

from hoi import evaluation as E
from hoi import loop as L
from hoi.athena_problem import AthenaProblem, factories_score
from hoi.player import Player


def fake_runner(args):
    strat, seed, end, hist = args
    base = 150 if strat["economy"] == "growth" else 120
    return {"series": [{"civ": base, "mil": 40, "dock": 10}]}


def test_arm_decodes_to_valid_player_strategy():
    p = AthenaProblem(runner=fake_runner)
    rng = np.random.default_rng(0)
    for _ in range(30):
        Player(None, p.strategy(rng.random(p.dim)))   # ne lève pas
    assert p.strategy(np.zeros(p.dim))["economy"] == "ai" and p.strategy(np.ones(p.dim))["economy"] == "growth"


def test_score_in_unit_interval_and_loop_runs_on_adapter():
    p = AthenaProblem(runner=fake_runner)
    assert 0.0 <= factories_score({"series": [{"civ": 1e6}]}) <= 1.0
    cfg = L.LoopConfig(pop=6, schedule=((1.0, 2),), seed=0)
    lp = L.Loop(p, cfg, seeds=E.make_seed_sets(n_search=6, n_sel=4, n_test=4))
    lp.run(3)
    assert len(lp.logs) == 3
    # le faux moteur récompense economy='growth' : la boucle doit y aller
    assert p.strategy(lp.incumbent)["economy"] == "growth"
