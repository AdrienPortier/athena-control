"""Lot H3 : la règle maximin réduit h_k plus vite qu'un tirage aléatoire (espace planté jouet, aucun moteur)."""
import numpy as np
import pytest

from hoi import conv_quantities as Q
from hoi import schema as S
from hoi import slot_space as SS
from hoi.audit_rule import select_audits

SLOTS = S.build_slots(with_coords=False)
D = lambda a, b: Q.policy_distance(a, b, SLOTS)


def pool(n, seed, free=None):
    rng = np.random.default_rng(seed)
    return [SS.sample(rng, SLOTS, free=free) for _ in range(n)]


FREE = {"training_cap_factor", "armor_training_weight", "attack_exchange_ratio", "min_attack_ready"}   # sous-espace réel de dimension 4


def test_maximin_beats_random_on_fill_distance():
    pl, probes = pool(200, 0, FREE), pool(150, 1, FREE)
    k, wins = 12, 0
    h_max = Q.fill_distance([pl[i] for i in select_audits(pl, [], k, D)], probes, D)
    for s in range(10):
        idx = np.random.default_rng(100 + s).choice(len(pl), k, replace=False)
        wins += h_max <= Q.fill_distance([pl[i] for i in idx], probes, D)
    assert wins >= 9


def test_fill_distance_nonincreasing_along_the_greedy_sequence():
    pl, probes = pool(120, 2), pool(100, 3)
    order = select_audits(pl, [], 15, D)
    hs = [Q.fill_distance([pl[i] for i in order[:m]], probes, D) for m in range(1, 16)]
    assert all(b <= a + 1e-12 for a, b in zip(hs, hs[1:]))


def test_respects_existing_audits_and_never_repeats():
    pl = pool(60, 4)
    first = select_audits(pl, [], 5, D)
    more = select_audits(pl, [pl[i] for i in first], 5, D)
    assert not set(first) & set(more) and len(set(more)) == 5


def test_zeta_pulls_towards_high_ja_and_zero_is_pure_maximin():
    pl = pool(80, 5)
    ja = np.linspace(0, 1, 80)
    pure = select_audits(pl, pl[:3], 6, D)
    assert select_audits(pl, pl[:3], 6, D, ja=ja, zeta=0.0) == pure
    pulled = select_audits(pl, pl[:3], 6, D, ja=ja, zeta=5.0)
    assert np.mean([ja[i] for i in pulled]) > np.mean([ja[i] for i in pure])


def test_argument_checks():
    pl = pool(5, 6)
    with pytest.raises(ValueError):
        select_audits(pl, [], 6, D)
    with pytest.raises(ValueError):
        select_audits(pl, [], 2, D, zeta=1.0)


def test_in_the_full_space_fill_distance_barely_moves_with_few_audits():
    """Constat (dimension 58, créneaux surtout catégoriels) : les distances se concentrent autour de 0,5, donc ni maximin ni le hasard ne
    réduisent h_k de façon sensible avec ≤ 48 audits (le sup de la Remarque « Convergence » n'est pas certifiable sur tout l'espace)."""
    pl, probes = pool(200, 0), pool(150, 1)
    h = [Q.fill_distance([pl[i] for i in select_audits(pl, [], k, D)], probes, D) for k in (6, 48)]
    assert 0.45 < h[1] <= h[0] < 0.7
