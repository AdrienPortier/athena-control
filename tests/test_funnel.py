"""Lot S1 : entonnoir sur fonction jouet (aucun moteur)."""
import numpy as np
import pytest

from hoi.funnel import Pass, search
from hoi.objective_ger import ObjectiveGer
from hoi.seed_roles import SeedBook

OBJ = ObjectiveGer()


def toy(u, seed, level):
    """Z jouet dans [0,1] : qualité = 1 − distance à 0,7 ; bruit de graine ; moins de bruit aux niveaux élevés."""
    rng = np.random.default_rng(seed)
    z = 1.0 - abs(float(u[0]) - 0.7)
    return float(np.clip(z + rng.normal(0, 0.10 / (1 + level)), 0, 1))


def cands(n=16):
    return [[x] for x in np.linspace(0.0, 1.0, n)]


def test_finds_the_best_candidate_and_keeps_roles_disjoint():
    book = SeedBook()
    res = search(toy, cands(), [Pass(0, 4, 8), Pass(1, 6, 3), Pass(2, 10, 1)], book, OBJ, n_test=20)
    assert abs(cands()[res.winner][0] - 0.7) < 0.08
    book.check_disjoint()
    assert len(book.roles["test"]) == 20 and not set(book.roles["test"]) & set(book.roles["select"])
    assert res.games == 16 * 4 + 8 * 6 + 3 * 10 + 20


def test_fresh_seeds_each_pass_and_common_seeds_across_candidates():
    book = SeedBook()
    seen = []
    def ev(u, s, l):
        seen.append((l, s)); return toy(u, s, l)
    res = search(ev, cands(8), [Pass(0, 3, 4), Pass(1, 3, 2)], book, OBJ, n_test=4)
    s0, s1 = res.history[0]["seeds"], res.history[1]["seeds"]
    assert not set(s0) & set(s1)
    assert {s for l, s in seen if l == 0 and s in s0} == set(s0)


def test_test_draw_is_journaled_and_reported_interval_contains_value():
    book = SeedBook()
    res = search(toy, cands(), [Pass(0, 4, 4), Pass(1, 8, 1)], book, OBJ, n_test=30)
    assert book.test_journal() and "entonnoir" in book.test_journal()[0]["purpose"]
    lo, hi = res.ci
    assert 0.0 <= lo <= hi <= 1.0 and hi - lo < 0.6


def test_stops_on_budget_and_on_single_survivor():
    r = search(toy, cands(), [Pass(0, 4, 8), Pass(1, 50, 1)], SeedBook(), OBJ, n_test=5, budget_games=100)
    assert r.stopped == "budget" and r.games <= 100
    r = search(toy, cands(1), [Pass(0, 4, 1)], SeedBook(), OBJ, n_test=5)
    assert r.stopped == "single" and r.winner == 0


def test_deterministic_for_same_book():
    a = search(toy, cands(), [Pass(0, 4, 6), Pass(1, 6, 1)], SeedBook(), OBJ, n_test=10)
    b = search(toy, cands(), [Pass(0, 4, 6), Pass(1, 6, 1)], SeedBook(), OBJ, n_test=10)
    assert (a.winner, a.winner_value, a.ci) == (b.winner, b.winner_value, b.ci)
