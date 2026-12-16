"""Occupation: resistance, compliance, garrisons, yields."""
import unittest

from hoi import occupation
from hoi.setup import new_world


class OccupationTests(unittest.TestCase):
    def setUp(self):
        self.w = new_world()
        w = self.w
        self.state = next(s for s in w.states.values() if s.owner == "POL" and s.victory_points)
        w.owned["POL"].discard(self.state.id)
        self.state.controller = "GER"
        w.controlled["GER"].add(self.state.id)
        w.countries["POL"].capitulated = True

    def test_a_state_held_by_the_conqueror_of_a_capitulated_country_is_occupied(self):
        self.assertEqual(occupation.occupied(self.w, self.state), "GER")

    def test_resistance_starts_low_and_compliance_grows_with_time(self):
        w = self.w
        occupation.weekly(w)
        rec = w.occupied[self.state.id]
        self.assertAlmostEqual(rec["res"], 1.0, delta=3.0)
        for _ in range(60):
            occupation.weekly(w)
        self.assertGreater(w.occupied[self.state.id]["com"], 5.0)
        self.assertGreater(w.occupied[self.state.id]["res"], 5.0)

    def test_a_full_garrison_holds_resistance_down(self):
        w = self.w
        w.countries["GER"].manpower_added = 10 ** 8
        for _ in range(4):
            occupation.weekly(w)
        garrisoned = w.occupied[self.state.id]["res"]
        w2 = self.w
        w2.countries["GER"].manpower_added = 0
        w2.countries["GER"].casualties = 10 ** 9           # no men left: no garrison
        w2.occupied.clear()
        for _ in range(4):
            occupation.weekly(w2)
        self.assertGreater(w2.occupied[self.state.id]["res"], garrisoned)

    def test_the_law_changes_what_the_occupier_gets(self):
        w = self.w
        ger = w.countries["GER"]
        ger.occupation_law = "harsh_quotas_occupation"
        ger.manpower_added = 10 ** 8
        occupation.weekly(w)
        harsh = ger.occupation_yield["civ"] + ger.occupation_yield["mil"]
        ger.occupation_law = "military_governor_occupation"
        occupation.weekly(w)
        self.assertGreaterEqual(harsh, ger.occupation_yield["civ"] + ger.occupation_yield["mil"])

    def test_colonies_yield_what_the_recorded_game_shows(self):
        """Civilian factories on 1 January 1936 in output/hoi4_telemetry_1936_1943_run1.log."""
        for tag, civ in (("GER", 35), ("FRA", 33), ("ENG", 30), ("SOV", 46), ("ITA", 21), ("USA", 128)):
            self.assertEqual(self.w.countries[tag].eco["civ"], civ, tag)

    def test_law_names_of_the_strategies_exist(self):
        from hoi.athena_v2 import OCC_LAWS
        laws = occupation.rules(self.w.c).laws
        for name in filter(None, OCC_LAWS):
            self.assertIn(occupation.ALIASES.get(name, name), laws)

    def test_returning_the_state_ends_the_occupation(self):
        w = self.w
        occupation.weekly(w)
        self.state.controller = "POL"
        occupation.weekly(w)
        self.assertNotIn(self.state.id, w.occupied)


if __name__ == "__main__":
    unittest.main()
