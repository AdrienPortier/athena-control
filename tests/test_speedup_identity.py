"""Bit-exact identity tests for Lot 3 speedups (`hoi.script` & `hoi.modifiers`)."""
from __future__ import annotations

from hoi import script, modifiers


class _DummyContent:
    def __init__(self):
        self.ideas = {
            "idea_a": (None, [("modifier", "=", [("stability_factor", "=", "0.10"), ("war_support_factor", "=", "0.05")])]),
            "idea_b": (None, [("modifier", "=", [("stability_factor", "=", "-0.03")])]),
        }
        self.technologies = {}
        self.decisions = {}
        self.dynamic_modifiers = {}
        self.buildings = {}
        self.scripted_triggers = {}
        self.characters = {}


class _DummyCountry:
    def __init__(self, ideas):
        self.tag = "GER"
        self.government = "fascism"
        self.ideas = list(ideas)
        self.techs = set()
        self.tech_mods = None
        self.decisions = {}
        self.characters = []
        self.dynamic = []


class _DummyWorld:
    def __init__(self):
        self.c = _DummyContent()
        self.countries = {}
        self.unknown_triggers = {}
        self.deferred = {}


def test_modifiers_idea_set_cache_bit_exact():
    w = _DummyWorld()
    c = _DummyCountry(["idea_a", "idea_b"])
    out1 = modifiers.total(w, c, "stability_factor", "war_support_factor")
    out2 = modifiers.total(w, c, "stability_factor", "war_support_factor")
    assert out1 == out2
    assert abs(out1["stability_factor"] - 0.07) < 1e-12
    assert abs(out1["war_support_factor"] - 0.05) < 1e-12
    # Mutating ideas must immediately reflect new values (no stale cache)
    c.ideas.append("idea_a")
    out3 = modifiers.total(w, c, "stability_factor")
    assert abs(out3["stability_factor"] - 0.17) < 1e-12


def test_script_compiled_block_matches_tuple_fallback():
    block = [("always", "=", "yes"), ("always", "=", "yes")]
    w = _DummyWorld()
    ctx = script.Ctx(w, _DummyCountry([]))
    # List uses compiled fast path; tuple uses direct interpreter fallback
    assert script.check(ctx, block) is True
    assert script.check(ctx, tuple(block)) is True
    block_false = [("always", "=", "yes"), ("always", "=", "no")]
    assert script.check(ctx, block_false) is False
    assert script.check(ctx, tuple(block_false)) is False
