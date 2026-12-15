"""Fast unit tests for `hoi.grammar` and `Player` reactive program_rules (< 1s)."""
from __future__ import annotations

import datetime as dt

import pytest

from hoi import grammar
from hoi.player import Player


class _DummyAI:
    pass


def _mock_snapshot(tension=0.10, fra_cap=False, factories=60):
    return {
        "date": dt.date(1940, 6, 15),
        "tension": tension,
        "wars": frozenset(),
        "factions": {},
        "countries": {
            "FRA": {"capitulated": fra_cap, "factories": (40.0, 50.0), "divisions": (50.0, 60.0)},
        },
        "me": {
            "tag": "GER",
            "factories": factories,
            "political_power": 150.0,
            "stability": 0.75,
            "war_support": 0.65,
            "focuses": frozenset({"GER_rhineland"}),
            "divisions": 110,
            "wargoals": frozenset(),
        },
    }


def test_default_program_validates_and_converts():
    prog = grammar.default_program()
    assert grammar.validate(prog) == []
    strat = grammar.to_player_strategy(prog)
    p = Player(_DummyAI(), strat)
    assert p.strategy["economy"] == "growth"


def test_reactive_program_rule_validation_and_evaluation():
    prog = grammar.PolicyProgram(
        name="para_after_fra",
        base={"use_paradrops": True, "paradrop_share": 0.15, "early_justify_target": "HOL"},
        rules=[
            grammar.ReactiveRule(
                name="switch_air_after_france",
                when=(
                    grammar.Predicate("country.FRA.capitulated", "==", True),
                    grammar.Predicate("me.factories", ">=", 50),
                ),
                then={"air_share": 0.45, "tactical_doctrine": "armored_pincers"},
                once=True,
            )
        ],
    )
    assert grammar.validate(prog) == []
    assert not grammar.evaluate_rule(_mock_snapshot(fra_cap=False), prog.rules[0])
    assert grammar.evaluate_rule(_mock_snapshot(fra_cap=True, factories=60), prog.rules[0])

    strat = grammar.to_player_strategy(prog)
    p = Player(_DummyAI(), strat)
    assert "program_rules" in p.strategy["reactive_rules"]


def test_invalid_program_rejected():
    bad = {
        "name": "bad",
        "base": {"unknown_slot": 123, "air_share": 9.0},
        "rules": [{"name": "r", "when": [{"field": "secret.hack", "op": "==", "value": 1}], "then": {"economy": "ai"}}],
    }
    errs = grammar.validate(bad)
    assert len(errs) >= 3
    with pytest.raises(ValueError):
        grammar.to_player_strategy(bad)
