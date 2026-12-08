"""Porte GA (PLAN_V8) : propriétés de Z_GER et de la valeur J. Aucune simulation, aucun jeu."""
import datetime as dt
import random
import types

import pytest

from hoi import objective_ger as og
from hoi.value_learner import victorious_peace_outcome

OBJ = og.ObjectiveGer()


def features(**kw):
    x = dict(focus_tree_conquest=0.0, cap_pol=0.0, cap_fra=0.0, cap_eng=0.0, cap_sov=0.0,
             rel_ind_prob=0.5, lives_score=0.5, core_provinces_lost=0.0, avg_div_str=1.0,
             avg_div_lack=0.0, fuel_ratio=0.5)
    x.update(kw)
    return x


def perfect():
    return features(focus_tree_conquest=1.0, cap_pol=1.0, cap_fra=1.0, cap_eng=1.0, cap_sov=1.0,
                    rel_ind_prob=1.0, lives_score=1.0, fuel_ratio=1.0)


def random_features(rng):
    return features(focus_tree_conquest=rng.random(), cap_pol=rng.random(), cap_fra=rng.random(),
                    cap_eng=rng.random(), cap_sov=rng.random(), rel_ind_prob=rng.random(),
                    lives_score=rng.random(), core_provinces_lost=rng.random() * 30,
                    avg_div_str=rng.random(), avg_div_lack=rng.random(), fuel_ratio=rng.random())


def test_maximum_is_exactly_one():
    assert OBJ.score_features(perfect(), True, 44.0, 120.0) == pytest.approx(1.0)


def test_defeat_scores_zero():
    assert OBJ.score_features(perfect(), False, 44.0, 120.0) == 0.0


def test_partial_war_cannot_exceed_070():
    rng = random.Random(1)
    for _ in range(500):
        assert OBJ.score_features(random_features(rng), True, None, 120.0) <= 0.70 + 1e-12


def test_total_peace_adds_at_least_the_base_bonus():
    rng = random.Random(2)
    for _ in range(200):
        x = random_features(rng)
        base = OBJ.score_features(x, True, None, 120.0)
        assert OBJ.score_features(x, True, 120.0, 120.0) >= base + 0.20 - 1e-12


def test_earlier_peace_is_better():
    x = random_features(random.Random(3))
    scores = [OBJ.score_features(x, True, m, 120.0) for m in (50.0, 70.0, 90.0, 110.0, 120.0)]
    assert all(a >= b for a, b in zip(scores, scores[1:]))
    assert scores[0] > scores[-1]


def test_score_always_in_unit_interval_even_for_out_of_range_features():
    rng = random.Random(4)
    for _ in range(500):
        x = random_features(rng)
        x["focus_tree_conquest"] = 1.4            # attribut qui déborde
        x["rel_ind_prob"] = 1.3
        x["cap_fra"] = 2.0
        for pm in (None, 60.0, 130.0):
            assert 0.0 <= OBJ.score_features(x, True, pm, 120.0) <= 1.0


def test_agrees_with_legacy_formula_on_in_range_features():
    """Même valeur que value_learner.victorious_peace_outcome (qui tronquait par min) quand les facteurs sont dans [0, 1]."""
    rng = random.Random(5)
    for _ in range(300):
        x = random_features(rng)
        pm = rng.choice([None, rng.uniform(44.0, 120.0)])
        old = victorious_peace_outcome(x, True, pm, 120.0, war_start_month=44.0)
        assert OBJ.score_features(x, True, pm, 120.0) == pytest.approx(old, abs=1e-12)


def test_mean_cvar_limits():
    xs = [0.1, 0.4, 0.5, 0.9]
    assert og.mean_cvar(xs, eta=0.0) == pytest.approx(sum(xs) / 4)
    assert og.mean_cvar(xs, eta=1.0, alpha=0.25) == pytest.approx(0.1)          # le pire quart
    assert og.mean_cvar(xs, eta=1.0, alpha=0.5) == pytest.approx(0.25)          # les 2 pires
    assert og.mean_cvar(xs, eta=0.3, alpha=1.0) == pytest.approx(sum(xs) / 4)   # α = 1 : la moyenne
    assert og.mean_cvar(xs) <= sum(xs) / 4 + 1e-12                              # le CVaR ne dépasse pas la moyenne


def test_value_uses_objective_constants():
    obj = og.get("GER")
    xs = [0.2, 0.4, 0.6, 0.8]
    assert obj.value(xs) == pytest.approx(0.7 * 0.5 + 0.3 * 0.2)


def test_registry_override_and_defaults():
    assert og.get().deadline == "1946-01-01"
    assert og.get(deadline="1944-01-01").deadline == "1944-01-01"
    assert og.get().country == "GER"


def _engine(survived=True, enemies=(), caps=(), date=dt.date(1943, 6, 1), exists=True):
    cs = types.SimpleNamespace(capitulated=not survived)
    w = types.SimpleNamespace(
        date=date, countries={t: types.SimpleNamespace(capitulated=False) for t in ("POL", "FRA", "ENG", "SOV")},
        owned={"GER": [1]}, enemies=lambda tag: list(enemies), exists=lambda t: exists)
    w.countries["GER"] = cs
    caps = [(dt.date(1940, 6, 22), t, "GER") for t in caps]
    return types.SimpleNamespace(w=w, theatre=None, capitulations=caps)


def test_outcome_total_peace_needs_all_majors_and_no_enemy(monkeypatch):
    from hoi import athena_v2
    monkeypatch.setattr(athena_v2, "extract_state_features", lambda w, th, tag: features())
    end = dt.date(1946, 1, 1)
    full = _engine(caps=("POL", "FRA", "ENG", "SOV"))
    assert OBJ.outcome(full, end)["peace_month"] == pytest.approx((dt.date(1943, 6, 1) - og.EPOCH).days / og.MONTH)
    assert OBJ.outcome(_engine(caps=("POL", "FRA", "ENG")), end)["peace_month"] is None
    assert OBJ.outcome(_engine(caps=("POL", "FRA", "ENG", "SOV"), enemies=("USA",)), end)["peace_month"] is None
    assert OBJ.outcome(_engine(survived=False, caps=("POL", "FRA", "ENG", "SOV")), end)["peace_month"] is None
