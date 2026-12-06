"""Lot 0 acceptance: the world of 1936 matches an independent reader of the files.

Run from sim/:  python -m unittest discover -s tests
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import gamedata as g                                   # noqa: E402
from hoi.script import Ctx, check, run, value          # noqa: E402
from hoi.setup import new_world                        # noqa: E402
from clausewitz import parse_text                      # noqa: E402


class Totals(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.w = new_world()
        cls.reference = g.country_totals(g.load_states()[0])

    def test_every_country_matches_the_files(self):
        wrong = {}
        for tag, ref in self.reference.items():
            if tag is None:
                continue
            got = self.w.totals(tag)
            pairs = {"states": ref["states"], "manpower": ref["manpower"], "slots": ref["slots"],
                     "civ": ref["industrial_complex"], "mil": ref["arms_factory"], "dock": ref["dockyard"]}
            diff = {k: (got[k], v) for k, v in pairs.items() if got[k] != v}
            if diff:
                wrong[tag] = diff
        self.assertEqual(wrong, {})

    def test_germany_start(self):
        c = self.w.countries["GER"]
        self.assertEqual((c.government, c.capital, c.tree, c.research_slots), ("fascism", 64, "german_focus", 4))
        self.assertIn("partial_economic_mobilisation", c.ideas)


class Interpreter(unittest.TestCase):
    def setUp(self):
        self.w = new_world()
        self.ctx = Ctx(self.w, "GER")

    def check(self, text):
        return check(self.ctx, parse_text(text))

    def run_(self, text):
        run(self.ctx, parse_text(text))

    def test_logic_is_three_valued(self):
        self.assertIs(self.check("not_a_real_trigger = yes"), None)
        self.assertIs(self.check("OR = { not_a_real_trigger = yes always = yes }"), True)
        self.assertIs(self.check("AND = { not_a_real_trigger = yes always = no }"), False)
        self.assertIs(self.check("NOT = { always = no has_war = yes }"), True)      # NOT is NOR

    def test_scopes(self):
        self.assertIs(self.check("64 = { is_controlled_by = ROOT is_core_of = GER }"), True)
        self.assertIs(self.check("FRA = { has_government = democratic ROOT = { tag = GER } }"), True)
        self.assertIs(self.check("capital_scope = { state = 64 }"), True)
        self.assertIs(self.check("any_neighbor_country = { tag = FRA }"), True)
        self.assertIs(self.check("any_owned_state = { is_core_of = PRE }"), True)
        self.assertIs(self.check("any_owned_state = { is_core_of = POL }"), False)

    def test_if_and_variables(self):
        self.run_("set_variable = { x = 2 } if = { limit = { check_variable = { x > 1 } } add_to_variable = { x = 3 } }"
                  " else = { set_variable = { x = 0 } }")
        self.assertEqual(value(self.ctx, "x"), 5)
        self.run_("set_temp_variable = { y = { value = x multiply = 2 add = 1 } } set_variable = { z = y }")
        self.assertEqual(value(self.ctx, "z"), 11)

    def test_effects_change_the_world(self):
        self.run_("add_political_power = 120 add_ideas = war_economy")
        ger = self.w.countries["GER"]
        self.assertEqual(ger.political_power, 120)
        self.assertIn("war_economy", ger.ideas)
        self.assertNotIn("partial_economic_mobilisation", ger.ideas)       # one law per category
        before = self.w.totals("GER")
        self.run_("64 = { add_extra_state_shared_building_slots = 2 "
                  "add_building_construction = { type = arms_factory level = 2 instant_build = yes } }")
        after = self.w.totals("GER")
        self.assertEqual((after["mil"] - before["mil"], after["slots"] - before["slots"]), (2, 2))
        austria = len(self.w.owned["AUS"])
        self.run_("annex_country = { target = AUS }")
        self.assertFalse(self.w.exists("AUS"))
        self.assertEqual(self.w.totals("GER")["states"], before["states"] + austria)

    def test_war_brings_in_guarantors_and_faction(self):
        self.run_("ENG = { give_guarantee = POL } declare_war_on = { target = POL type = annex_everything }")
        self.assertTrue(self.w.at_war("GER", "POL"))
        self.assertTrue(self.w.at_war("GER", "ENG"))
        self.assertTrue(self.w.at_war("GER", "CAN"))


if __name__ == "__main__":
    unittest.main()
