import numpy as np

from hoi import attribution as A
from hoi.player import DEFAULT

SEEDS = list(range(40))


def make_score():
    """Score jouet : production (+0.2), recherche (+0.1), synergie production×recherche (+0.1), bruit par graine."""
    def score(st, seed):
        prod = st.get("air_share") != DEFAULT["air_share"]
        res = st.get("research_priorities") != DEFAULT["research_priorities"]
        noise = 0.02 * np.random.default_rng(seed).normal()
        return 0.3 + 0.2 * prod + 0.1 * res + 0.1 * (prod and res) + noise
    return score


STRAT = dict(DEFAULT, air_share=0.3, research_priorities={"industry": 2.0}, refineries=None)


def test_groups_present():
    assert A._groups_present(STRAT) == ["production", "recherche"]


def test_ablation_values_and_significance():
    r = A.ablation(make_score(), STRAT, SEEDS)
    assert abs(r["groups"]["production"]["gain"] - 0.3) < 1e-6      # 0.2 + synergie 0.1
    assert abs(r["groups"]["recherche"]["gain"] - 0.2) < 1e-6       # 0.1 + synergie 0.1
    assert all(v["significant"] for v in r["groups"].values())
    assert abs(r["J_full"] - 0.7) < 0.02


def test_shapley_splits_the_synergy():
    r = A.shapley(make_score(), STRAT, SEEDS, permutations=40)
    sp, sr = r["groups"]["production"]["shapley"], r["groups"]["recherche"]["shapley"]
    assert abs(sp - 0.25) < 0.02 and abs(sr - 0.15) < 0.02          # 0.2 + 0.05 et 0.1 + 0.05
    assert abs(r["efficiency_gap"]) < 1e-9                           # somme des parts = gain total
