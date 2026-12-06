"""Fast tests of civil-war registry, script interface, factions and end (lot 1.5)."""
import unittest

from clausewitz import parse_text

from hoi import civil_war
from hoi.script import Ctx, check, run
from hoi.setup import new_world


class CivilWarRegistryTests(unittest.TestCase):
    def setUp(self):
        self.w = new_world()
        self.fra = self.w.countries["FRA"]

    def split(self, text="ideology = fascism size = 0.4"):
        return civil_war.start_civil_war(Ctx(self.w, self.fra), self.fra, parse_text(text))

    def test_split_registers_and_conditions(self):
        w = self.w
        self.assertFalse(check(Ctx(w, self.fra), parse_text("has_civil_war = yes")))
        n_lines = len(self.fra.lines)
        tag = self.split()
        rec = civil_war.registry(w)[-1]
        self.assertEqual((rec["origin"], rec["rebel"], rec["active"]), ("FRA", tag, True))
        self.assertTrue(check(Ctx(w, self.fra), parse_text("has_civil_war = yes")))
        self.assertTrue(check(Ctx(w, w.countries[tag]), parse_text("has_civil_war = yes")))
        self.assertTrue(check(Ctx(w, self.fra), parse_text("civil_war_involved_tag = FRA")))
        self.assertFalse(check(Ctx(w, w.countries["GER"]), parse_text("has_civil_war = yes")))
        self.assertEqual(len(self.fra.lines) + len(w.countries[tag].lines), n_lines)

    def test_add_civil_war_target_before_and_after_split(self):
        w = self.w
        run(Ctx(w, self.fra), parse_text("add_civil_war_target = SPD"))     # unknown tag: nothing registered
        self.assertEqual(civil_war.registry(w), [])
        tag = self.split()
        run(Ctx(w, self.fra), parse_text("add_civil_war_target = SPD"))
        rec = civil_war.registry(w)[-1]
        self.assertIn("SPD", rec["targets"])
        self.assertEqual(rec["rebel"], tag)
        run(Ctx(w, self.fra), parse_text(f"add_civil_war_target = {tag}"))
        self.assertEqual(len(civil_war.registry(w)), 1)

    def test_faction_accord(self):
        w = self.w
        w.tension = 100.0
        w.join_faction("FRA", "ENG")
        w.countries["ENG"].government = "fascism"
        tag = self.split("ideology = fascism size = 0.3")
        self.assertEqual(w.countries[tag].faction, w.countries["ENG"].faction)
        self.assertIsNone(self.fra.faction)

    def test_end_by_capitulation_annexes_loser(self):
        w = self.w
        tag = self.split()
        rebel_states = len(w.owned[tag])
        fra_states = len(w.owned["FRA"])
        self.assertEqual(civil_war.civil_wars_monthly(w), [])        # still raging
        w.countries[tag].capitulated = True
        ended = civil_war.civil_wars_monthly(w)
        self.assertEqual(ended, [("FRA", tag, "FRA")])
        self.assertFalse(w.exists(tag))
        self.assertEqual(len(w.owned["FRA"]), fra_states + rebel_states)
        self.assertFalse(civil_war.registry(w)[-1]["active"])
        self.assertFalse(check(Ctx(w, self.fra), parse_text("has_civil_war = yes")))


if __name__ == "__main__":
    unittest.main()
