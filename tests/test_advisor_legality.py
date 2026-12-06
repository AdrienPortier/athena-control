"""Advisor hiring legality: unknown or unparsed conditions must block hiring."""
import unittest
from unittest import mock

from clausewitz import parse_text
from hoi import characters as C
from hoi.setup import new_world


class AdvisorLegality(unittest.TestCase):
    def setUp(self):
        self.w = new_world()
        self.ger = self.w.countries["GER"]
        self.ger.political_power = 500.0

    def test_true_condition_allows_hiring(self):
        self.assertIsNone(C.hire_advisor(self.w, self.ger, "hjalmar_schacht"))
        self.assertIn("hjalmar_schacht", self.ger.ideas)

    def test_false_condition_blocks_hiring(self):
        ch_name = C.advisor_index(self.w)["hjalmar_schacht"][0]
        body = parse_text("""
            advisor = {
                slot = political_advisor
                idea_token = hjalmar_schacht
                cost = 75
                allowed = { tag = GER }
                available = { tag = FRA }
            }
        """)
        with mock.patch.dict(C.defs().bodies, {ch_name: body}):
            err = C.hire_advisor(self.w, self.ger, "hjalmar_schacht")
        self.assertEqual(err, "available fails")
        self.assertNotIn("hjalmar_schacht", self.ger.ideas)

    def test_unknown_condition_returning_none_blocks_hiring(self):
        ch_name = C.advisor_index(self.w)["hjalmar_schacht"][0]
        body = parse_text("""
            advisor = {
                slot = political_advisor
                idea_token = hjalmar_schacht
                cost = 75
                allowed = { tag = GER }
                available = { some_unknown_trigger_xyz = yes }
            }
        """)
        with mock.patch.dict(C.defs().bodies, {ch_name: body}):
            err = C.hire_advisor(self.w, self.ger, "hjalmar_schacht")
        self.assertEqual(err, "available fails")
        self.assertNotIn("hjalmar_schacht", self.ger.ideas)


if __name__ == "__main__":
    unittest.main()
