"""Objectif défensif et joueur non allemand."""
import datetime as dt
from types import SimpleNamespace

import pytest

from hoi import choices, objective_ger, objective_hold as oh
from hoi.player import Player
from tools.france_hold import STRATEGIES

OBJ = oh.ObjectiveHold()
GOOD = dict(rel_ind_prob=1.0, lives_score=1.0, core_provinces_lost=0.0, avg_div_str=1.0, avg_div_lack=0.0, fuel_ratio=1.0)
BAD = dict(rel_ind_prob=0.0, lives_score=0.0, core_provinces_lost=999.0, avg_div_str=0.0, avg_div_lack=1.0, fuel_ratio=0.0)


def test_bounds_and_perfect_game():
    assert OBJ.score_hold(None, 1.0, GOOD) == pytest.approx(1.0)
    assert OBJ.score_hold(dt.date(1938, 1, 1), 0.0, BAD) == 0.0


def test_falling_later_is_better_and_holding_always_beats_falling():
    days = [dt.date(1939, 10, 1), dt.date(1940, 6, 1), dt.date(1941, 12, 30)]
    z = [OBJ.score_hold(d, 1.0, GOOD) for d in days]
    assert z == sorted(z) and len(set(z)) == 3
    assert z[-1] < OBJ.score_hold(None, 0.0, BAD)


def test_objective_is_registered():
    assert objective_ger.get("FRA").country == "FRA" and objective_ger.get().country == "GER"


def test_player_choices_apply_to_its_own_country_only():
    ai = SimpleNamespace(choose_training=lambda w, c: "ai", choose_law=lambda c, x: "ai")
    p = Player(ai, {"law_priorities": {"war_economy": 5.0}}, "FRA")
    law = [("war_economy", None)]
    assert p._parametric_law(SimpleNamespace(tag="FRA"), law) == "war_economy"
    assert p._parametric_law(SimpleNamespace(tag="GER"), law) == "ai"
    assert Player(ai, {}).tag == "GER"


@pytest.mark.parametrize("name", list(STRATEGIES))
def test_strategies_are_legal_for_france(name):
    assert choices.validate(STRATEGIES[name], "FRA") == []
    Player(None, STRATEGIES[name], "FRA")
