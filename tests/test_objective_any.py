import pytest

from hoi.objective_any import ObjectiveAny, from_preferences


def test_any_function_is_a_score():
    obj = ObjectiveAny("FRA", "FRA", "1942-01-01", score=lambda y: float(y["fall"] is None))
    assert obj.value([obj.of({"fall": None}), obj.of({"fall": "1940-06-22"})]) == 0.5      # J = probability of holding


def test_a_score_outside_the_unit_interval_is_refused():
    with pytest.raises(ValueError):
        ObjectiveAny("FRA", "FRA", "1942-01-01", score=lambda y: 2.0).of({})


def test_score_from_the_players_answers():
    z = from_preferences(lambda y: y["kept"], {0.0: 0.0, 0.5: 0.8, 1.0: 1.0})
    assert [round(z({"kept": k}), 3) for k in (-1, 0, 0.25, 0.5, 0.75, 1, 2)] == [0, 0, 0.4, 0.8, 0.9, 1, 1]
