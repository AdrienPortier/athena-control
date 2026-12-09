"""Lot H1 : quantités du théorème sur un jeu planté jouet (aucun moteur)."""
import numpy as np
import pytest

from hoi import conv_quantities as Q
from hoi import schema as S
from hoi import slot_space as SS

SLOTS = S.build_slots(with_coords=False)
REAL = [s.name for s in SLOTS if s.kind == "real"]


def policies(n, seed):
    rng = np.random.default_rng(seed)
    return [SS.sample(rng, SLOTS) for _ in range(n)]


def jh_true(p):                    # fonction jouet lipschitzienne en la distance du schéma (somme pondérée des réels normalisés)
    return float(np.mean([(p[s.name] - s.domain[0]) / (s.domain[1] - s.domain[0]) for s in SLOTS if s.kind == "real"]))


def test_distance_is_a_metric():
    a, b, c = policies(3, 0)
    assert Q.policy_distance(a, a) == 0 and Q.policy_distance(a, b) == pytest.approx(Q.policy_distance(b, a))
    assert Q.policy_distance(a, c) <= Q.policy_distance(a, b) + Q.policy_distance(b, c) + 1e-12


def test_nu_lower_bound_and_accuracy():
    assert Q.nu_lower_bound(0.05, 0.02) == pytest.approx(0.03) and Q.nu_lower_bound(0.01, 0.02) == 0.0
    assert Q.audit_accuracy(50, 20) < Q.audit_accuracy(10, 20) and Q.audit_accuracy(50, 40) > Q.audit_accuracy(50, 20)


def test_fill_distance_decreases_with_more_audits():
    probes = policies(60, 1)
    d = lambda a, b: Q.policy_distance(a, b, SLOTS)
    h_small = Q.fill_distance(policies(5, 2), probes, d)
    h_big = Q.fill_distance(policies(40, 2), probes, d)
    assert 0 < h_big < h_small <= 1.0


def test_bound_holds_on_planted_game():
    """J_A = J_H + planté (décalage constant nu0 + terme lipschitzien) : le δ_k calculé borne le vrai sup sur des politiques fraîches."""
    rng = np.random.default_rng(5)
    nu0, n_games = 0.02, 400
    audits = policies(60, 3)
    off = lambda p: nu0 + 0.03 * jh_true(p)                       # écart de simulateur
    jh = [jh_true(p) + rng.normal(0, 0.5 / np.sqrt(n_games)) for p in audits]          # estimations bruitées dans le jeu
    ja = [jh_true(p) + off(p) for p in audits]
    probes = policies(300, 4)
    r = Q.report(audits, jh, ja, n_games, probes, eps_opt=0.0)
    true_sup = max(abs(jh_true(p) - (jh_true(p) + off(p))) for p in probes)
    assert r["delta_k"] >= true_sup - 1e-9 and r["certified"] is False
    assert r["loss_bound"] == pytest.approx(2 * r["delta_k"]) and r["nu_hat"] <= nu0 + 0.03 + 1e-9


def test_report_fields_are_finite_and_ordered():
    audits = policies(10, 6)
    r = Q.report(audits, [0.5] * 10, [0.5] * 10, 30, policies(20, 7), 0.01)
    assert r["discrepancy"] == 0 and r["nu_hat"] == 0 and r["L_H"] == 0 and r["delta_k"] == pytest.approx(2 * r["t_k"])
    assert all(np.isfinite(v) for v in r.values() if isinstance(v, float))


def test_vectorized_distances_equal_the_reference_implementation():
    from hoi import slot_space as SS
    rng = np.random.default_rng(3)
    pols = [SS.sample_pi0(rng) for _ in range(9)]
    m = Q.pair_matrix(pols, pols)
    assert m is not None
    ref = np.array([[Q.policy_distance(a, b) for b in pols] for a in pols])
    assert np.allclose(m, ref)
    vals = rng.uniform(size=9)
    assert abs(Q.lipschitz_lower(vals, pols, Q.policy_distance, matrix=m) - Q.lipschitz_lower(vals, pols, Q.policy_distance)) < 1e-12
    probes = [SS.sample_pi0(rng) for _ in range(5)]
    assert abs(Q.fill_distance(pols, probes, Q.policy_distance, Q.pair_matrix(probes, pols)) - Q.fill_distance(pols, probes, Q.policy_distance)) < 1e-12
