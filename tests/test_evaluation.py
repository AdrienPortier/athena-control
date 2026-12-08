import numpy as np
import pytest

from hoi import evaluation as E


def test_seed_sets_disjoint_and_deterministic():
    a = E.make_seed_sets()
    b = E.make_seed_sets()
    assert a == b
    a.check_disjoint()
    assert len(a.search) == 64 and len(a.sel) == 16 and len(a.test) == 24
    assert not ({104729, 224737, 350377, 479909} & set(a.search + a.sel + a.test))


def test_renew_keeps_disjoint():
    s = E.make_seed_sets()
    s2 = E.renew_search(s, 3)
    s2.check_disjoint()
    assert len(s2.search) == 64 and s2.search != s.search and s2.test == s.test


def test_test_ledger_limits(tmp_path):
    L = E.TestLedger(str(tmp_path / "l.json"), limit=2)
    L.consult("a"); L.consult("b")
    with pytest.raises(RuntimeError):
        L.consult("c")


def test_norm_quantile():
    assert abs(E.z_two_sided(0.05) - 1.959964) < 1e-5
    assert abs(E.z_two_sided(0.01) - 2.575829) < 1e-5


def test_wilson_known_value():
    p, lo, hi = E.wilson(8, 10)
    assert abs(lo - 0.4902) < 1e-3 and abs(hi - 0.9433) < 1e-3
    assert E.wilson(0, 10)[1] == 0.0 and E.wilson(10, 10)[2] == 1.0


@pytest.mark.parametrize("p,n", [(0.1, 24), (0.5, 24), (0.8, 16), (0.3, 64)])
def test_wilson_coverage_near_nominal(p, n):
    cov = E.wilson_coverage(p, n, alpha=0.05, trials=20000)
    assert cov > 0.92  # Wilson peut être légèrement sous 0,95 à petit n, jamais très en dessous


def test_common_random_numbers_reduce_variance():
    rng = np.random.default_rng(1)
    shared = rng.normal(size=200)           # effet de graine commun
    a = shared + 0.30 + 0.1 * rng.normal(size=200)
    b = shared + 0.00 + 0.1 * rng.normal(size=200)
    r = E.paired_diff(a, b)
    assert r.variance_reduction < 0.1 and r.low > 0.2


def test_promote_rejects_noise_and_accepts_signal():
    rng = np.random.default_rng(2)
    base = rng.binomial(1, 0.5, 24).astype(float)
    noise = base.copy(); noise[:2] = 1 - noise[:2]
    assert not E.promote(noise, base)["promote"]
    clear = np.minimum(1.0, base + (rng.random(24) < 0.8))
    assert E.promote(clear, base)["promote"]
    # Bonferroni durcit : même écart, 100 comparaisons
    weak = base.copy(); weak[:6] = 1.0
    assert E.promote(weak, base, n_comparisons=1)["low"] > E.promote(weak, base, n_comparisons=100)["low"]


def test_winners_curse_positive():
    r = E.winners_curse(np.full(20, 0.5), n=10)
    assert r["bias"] > 0.08
