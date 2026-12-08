"""Lot S4 : générateurs de candidats sur fonction jouet (aucun moteur)."""
import numpy as np
import pytest

from hoi.candidates import CrossEntropy, LatinHypercube, MapElites, lhs

DIM = 10
TARGET = np.linspace(0.2, 0.8, DIM)
f = lambda u: 1.0 - float(np.mean(np.abs(np.asarray(u) - TARGET)))


def test_lhs_one_point_per_stratum_and_in_cube():
    x = lhs(20, 5, np.random.default_rng(0))
    assert x.shape == (20, 5) and x.min() >= 0 and x.max() < 1
    for j in range(5):
        assert sorted((x[:, j] * 20).astype(int)) == list(range(20))


def test_generators_are_reproducible_and_stay_in_cube():
    for mk in (lambda: LatinHypercube(DIM, 3), lambda: CrossEntropy(DIM, seed=3), lambda: MapElites(DIM, lambda u: (u[0], u[1]), seed=3)):
        a, b = mk().ask(7), mk().ask(7)
        assert np.array_equal(a, b) and a.min() >= 0 and a.max() <= 1


def test_cem_improves_over_generations_and_beats_lhs():
    cem, lh = CrossEntropy(DIM, seed=1), LatinHypercube(DIM, seed=1)
    best_l, means = -1.0, []
    for g in range(8):
        pts = cem.ask(40)
        v = [f(p) for p in pts]
        cem.tell(pts, v)
        means.append(np.mean(v))
        best_l = max(best_l, max(f(p) for p in lh.ask(40)))
    assert means[-1] > means[0] + 0.05 and max(f(p) for p in cem.ask(40)) > best_l


def test_map_elites_keeps_best_per_cell_and_covers_more_than_one_cell():
    me = MapElites(DIM, lambda u: (u[0], u[1]), bins=4, seed=2)
    for _ in range(10):
        pts = me.ask(30)
        me.tell(pts, [f(p) for p in pts])
    assert len(me.archive) > 4 and 0 < me.coverage() <= 1
    for c, (v, p) in me.archive.items():
        assert me.cell(p) == c and v == pytest.approx(f(p))
    p0 = np.full(DIM, 0.1)
    me.tell([p0], [99.0]); me.tell([p0], [1.0])
    assert me.archive[me.cell(p0)][0] == 99.0
