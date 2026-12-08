"""Lot T1 : les outils statistiques du papier, testés sur des valeurs connues et par couverture (tirages aléatoires numpy,
quelques secondes ; aucun moteur ni jeu)."""
import math

import numpy as np
import pytest
from scipy import stats

from hoi import stats_tools as st


# --- Wilson ---------------------------------------------------------------------------------------------------------
def test_wilson_paper_example():
    lo, hi = st.wilson(40, 50, 0.05)                    # papier : environ [0,67 ; 0,89]
    assert lo == pytest.approx(0.67, abs=0.005) and hi == pytest.approx(0.89, abs=0.005)


def test_wilson_matches_scipy_everywhere():
    for n in (1, 5, 30, 200):
        for s in range(0, n + 1, max(1, n // 7)):
            ref = stats.binomtest(s, n).proportion_ci(confidence_level=0.95, method="wilson")
            lo, hi = st.wilson(s, n, 0.05)
            assert lo == pytest.approx(ref.low, abs=1e-9) and hi == pytest.approx(ref.high, abs=1e-9)


def test_wilson_stays_in_unit_interval_and_handles_edges():
    assert st.wilson(0, 20)[0] == 0.0 and 0 < st.wilson(0, 20)[1] < 0.2
    assert st.wilson(20, 20)[1] == 1.0
    with pytest.raises(ValueError):
        st.wilson(5, 3)


def test_wilson_coverage():
    rng = np.random.default_rng(0)
    n, hit, reps = 50, 0, 6000
    for _ in range(reps):
        p = rng.uniform(0.05, 0.95)
        s = rng.binomial(n, p)
        lo, hi = st.wilson(int(s), n, 0.05)
        hit += lo <= p <= hi
    assert hit / reps >= 0.93                           # nominal 0,95 ; Wilson est légèrement sous-nominal par endroits


# --- Hoeffding ------------------------------------------------------------------------------------------------------
def test_hoeffding_n_paper_example():
    n = st.hoeffding_n(0.05, 0.05, 50)                  # papier : ln(2000)/0,005 ≈ 1520
    assert n == 1521 and n == pytest.approx(math.log(2000) / 0.005, abs=1)


def test_hoeffding_accuracy_is_inverse_of_n():
    for t in (0.2, 0.05, 0.01):
        for k in (1, 10, 1000):
            n = st.hoeffding_n(t, 0.05, k)
            assert st.hoeffding_accuracy(n, 0.05, k) <= t + 1e-12
            assert st.hoeffding_accuracy(n - 1, 0.05, k) > t - 1e-12


def test_hoeffding_cost_is_quadratic_in_precision_and_logarithmic_in_k():
    assert st.hoeffding_n(0.025, 0.05, 10) == pytest.approx(4 * st.hoeffding_n(0.05, 0.05, 10), rel=0.01)
    ratio = st.hoeffding_n(0.05, 0.05, 1000) / st.hoeffding_n(0.05, 0.05, 10)
    assert ratio == pytest.approx(math.log(2000 / 0.05) / math.log(20 / 0.05), rel=0.01) and ratio < 2


def test_union_bound_holds_by_simulation():
    rng = np.random.default_rng(1)
    k, t, delta = 10, 0.10, 0.05
    n = st.hoeffding_n(t, delta, k)
    bad, reps = 0, 3000
    for _ in range(reps):
        p = rng.uniform(0.0, 1.0, size=k)
        est = rng.binomial(n, p) / n
        bad += np.any(np.abs(est - p) >= t)
    assert bad / reps <= delta                          # Hoeffding est conservateur : en pratique presque 0


# --- ensemble bon ---------------------------------------------------------------------------------------------------
def test_good_set_basic():
    assert st.good_set([0.2, 0.5, 0.48, 0.1], 0.05) == [1, 2]
    assert st.good_set([0.2, 0.5, 0.48, 0.1], 0.0) == [1]


def test_selection_accuracy_property():
    """Prop. « Selection accuracy » : si toutes les estimations sont à < t, S*_0 ⊂ Ŝ ⊂ S*_4t et J(θ̂) ≥ J* − 2t."""
    rng = np.random.default_rng(2)
    for _ in range(500):
        true = rng.uniform(0, 1, size=12)
        t = 0.05
        est = true + rng.uniform(-t, t, size=12) * 0.999
        s_hat = set(st.estimated_good_set(est, t))
        assert set(st.good_set(true, 0.0)) <= s_hat <= set(st.good_set(true, 4 * t))
        assert true[int(np.argmax(est))] >= true.max() - 2 * t - 1e-12


# --- différences appariées, Bonferroni, équivalence ----------------------------------------------------------------
def test_paired_interval_is_narrower_with_positive_correlation():
    rng = np.random.default_rng(3)
    common = rng.normal(0, 1, 40)
    a = 0.5 + common + rng.normal(0, 0.2, 40)
    b = 0.4 + common + rng.normal(0, 0.2, 40)
    _, lo_p, hi_p = st.paired_diff_ci(a, b)
    _, lo_i, hi_i = st.independent_diff_ci(a, b)
    assert (hi_p - lo_p) < (hi_i - lo_i) / 2


def test_paired_ci_matches_scipy():
    rng = np.random.default_rng(4)
    a, b = rng.normal(0.5, 0.3, 25), rng.normal(0.45, 0.3, 25)
    m, lo, hi = st.paired_diff_ci(a, b, 0.05)
    d = a - b
    ref = stats.t.interval(0.95, 24, loc=d.mean(), scale=stats.sem(d))
    assert m == pytest.approx(d.mean()) and lo == pytest.approx(ref[0]) and hi == pytest.approx(ref[1])


def test_bonferroni():
    assert st.bonferroni_level(0.05, 5) == pytest.approx(0.01)
    with pytest.raises(ValueError):
        st.bonferroni_level(0.05, 0)


def test_tost_error_control_at_the_margin():
    """Si |Δ| = ε_eq, la probabilité de déclarer l'équivalence est ≤ α (Prop. « Error control of equivalence »)."""
    rng = np.random.default_rng(5)
    eps, alpha, n, reps, wrong = 0.10, 0.05, 30, 4000, 0
    for _ in range(reps):
        common = rng.normal(0, 0.3, n)
        a = eps + common + rng.normal(0, 0.1, n)          # Δ = ε_eq exactement
        b = common + rng.normal(0, 0.1, n)
        wrong += st.tost_equivalent(a, b, eps, alpha)["equivalent"]
    assert wrong / reps <= alpha + 0.012                   # marge de Monte-Carlo (écart-type ≈ 0,0035)


def test_tost_detects_true_equivalence_and_difference():
    rng = np.random.default_rng(6)
    common = rng.normal(0, 0.3, 200)
    a = common + rng.normal(0, 0.05, 200)
    b = common + rng.normal(0, 0.05, 200)
    assert st.tost_equivalent(a, b, 0.10, 0.05)["equivalent"]
    assert not st.tost_equivalent(a + 0.3, b, 0.10, 0.05)["equivalent"]


def test_tost_not_significant_is_not_equivalence():
    rng = np.random.default_rng(7)
    a, b = rng.normal(0.5, 0.4, 5), rng.normal(0.5, 0.4, 5)    # peu de données : intervalle large
    assert not st.tost_equivalent(a, b, 0.05, 0.05, paired=False)["equivalent"]


# --- CVaR -----------------------------------------------------------------------------------------------------------
def test_cvar_known_values():
    xs = [0.0, 1.0, 2.0, 3.0]
    assert st.cvar(xs, 0.5) == pytest.approx(0.5)
    assert st.cvar(xs, 0.25) == pytest.approx(0.0)
    assert st.cvar(xs, 1.0) == pytest.approx(1.5)
    assert st.cvar(xs, 0.375) == pytest.approx((0.0 + 0.5 * 1.0) / 1.5)    # poids fractionnaire au bord


def test_cvar_equals_rockafellar_uryasev_variational_form():
    rng = np.random.default_rng(8)
    for _ in range(100):
        xs = rng.normal(0.5, 0.2, size=int(rng.integers(3, 30)))
        a = float(rng.uniform(0.05, 1.0))
        ru = max(s - np.mean(np.maximum(s - xs, 0.0)) / a for s in xs)
        assert st.cvar(xs, a) == pytest.approx(ru, abs=1e-9)


def test_cvar_never_exceeds_mean():
    rng = np.random.default_rng(9)
    for _ in range(100):
        xs = rng.uniform(size=15)
        assert st.cvar(xs, 0.25) <= xs.mean() + 1e-12


# --- Spearman -------------------------------------------------------------------------------------------------------
def test_spearman():
    assert st.spearman([1, 2, 3, 4], [10, 20, 30, 40]) == pytest.approx(1.0)
    assert st.spearman([1, 2, 3, 4], [4, 3, 2, 1]) == pytest.approx(-1.0)
    assert st.spearman([1, 2, 3, 4, 5], [2, 1, 4, 3, 5]) == pytest.approx(1 - 6 * 4 / (5 * 24))
