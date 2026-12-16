"""Peace conferences and subjects (lots 8.1 and 8.2). One world, countries kept apart from test to test."""
import unittest
from types import SimpleNamespace
from unittest import mock

from hoi import factions, intel, peace, subjects
from hoi.setup import new_world


def occupy(w, loser, who, ids=None):
    for i in sorted(w.owned[loser]) if ids is None else ids:
        w.set_controller(w.states[i], who)
    w.add_war(who, loser)


class Peace(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.w = new_world()

    def test_the_files_give_the_constants(self):
        self.assertEqual(peace.table("PEACE_SCORE_DISTRIBUTION"), [0.2] * 5)
        self.assertEqual(peace.table("PEACE_COST_FACTOR_COMPLIANCE_STEPS"), [0, 1.0, 30, 0.9, 70, 0.8])
        self.assertAlmostEqual(peace.mult("generic_is_core"), 0.25)
        self.assertAlmostEqual(peace.mult("democracy_take_state"), 1.3)

    def test_two_winners_share_poland_by_what_they_hold(self):
        w = self.w
        pol = sorted(w.owned["POL"])
        occupy(w, "POL", "GER", pol[:len(pol) // 2])
        occupy(w, "POL", "SOV", pol[len(pol) // 2:])
        c = peace.contributions(w, "POL")
        self.assertGreater(c["score"]["GER"], 0)
        self.assertGreater(c["score"]["SOV"], 0)
        r = peace.conference(w, "POL", ["GER", "SOV"], c["score"], c["held"])
        self.assertFalse(w.owned["POL"])
        self.assertEqual(set(r["taken"]) | set(r["liberated"]), set(pol))
        self.assertEqual(set(r["taken"].values()), {"GER", "SOV"})
        for i, who in r["taken"].items():
            self.assertEqual(w.states[i].owner, who)
            self.assertEqual(w.states[i].controller, who)
        for v, left in r["unspent"].items():                      # nobody spends more than the points received
            self.assertGreaterEqual(left, -1e-6)
            self.assertLessEqual(left, r["score"][v] + 1e-6)
        self.assertFalse(w.at_war("GER", "POL"))
        self.assertTrue(w.countries["POL"].capitulated)

    def test_a_country_without_states_goes_into_exile_with_an_ally(self):
        w = self.w
        saved_tension = w.tension
        w.tension = 100.0
        try:
            w.create_faction("FRA")
            w.join_faction("ENG", "FRA")
            subjects_before = w.subjects("FRA")
            occupy(w, "FRA", "GER")
            c = peace.contributions(w, "FRA")
            r = peace.conference(w, "FRA", ["GER"], c["score"], c["held"])
            self.assertFalse(w.exists("FRA"))
            self.assertEqual(r["exile"][0], "ENG")
            self.assertGreater(r["exile"][1], 0)
            self.assertLessEqual(r["exile"][1], 100)
            self.assertEqual(intel.exile_in(w.countries["FRA"]), "ENG")
            self.assertIsNone(w.countries["FRA"].faction)
            self.assertFalse(any(w.countries[s].overlord == "FRA" for s in subjects_before))
        finally:
            w.tension = saved_tension

    def test_a_democracy_liberates_colonies_instead_of_taking_them(self):
        w = self.w
        occupy(w, "ITA", "ENG")
        c = peace.contributions(w, "ITA")
        r = peace.conference(w, "ITA", ["ENG"], c["score"], c["held"])
        self.assertIn("LBA", set(r["liberated"].values()))
        for i, tag in r["liberated"].items():
            self.assertEqual(w.states[i].owner, tag)
            self.assertNotIn("ITA", w.states[i].cores)
        self.assertTrue(w.exists("LBA"))

    def test_what_nobody_takes_becomes_a_puppet(self):
        w = self.w
        occupy(w, "BEL", "GER")
        left = sorted(w.owned["BEL"])
        held = {i: "GER" for i in left}
        r = dict(puppet=None, government=None, demilitarized=[])
        peace._rump(w, "BEL", ["GER"], "GER", {"GER": 10 ** 6}, left, held, r, {})
        self.assertEqual(r["puppet"][0], "GER")
        self.assertEqual(w.countries["BEL"].overlord, "GER")
        self.assertIn(w.countries["BEL"].autonomy, subjects.levels())
        self.assertIsNotNone(subjects.freedom(w.countries["BEL"]))

    def test_the_war_engine_hook_brings_its_maps_in_line(self):
        w = self.w
        occupy(w, "LUX", "GER")
        ids = sorted(w.owned["LUX"])
        provinces = [p for i in ids for p in w.states[i].provinces]
        war = SimpleNamespace(w=w, ctrl={p: "GER" for p in provinces}, held={p: "LUX" for p in provinces})
        shares = peace.contributions(w, "LUX", war.ctrl)
        peace.after_capitulation(war, "LUX", "GER", shares)
        self.assertTrue(all(w.states[i].owner == "GER" for i in ids))
        self.assertEqual(war.held, {})
        self.assertTrue(all(war.ctrl[p] == "GER" for p in provinces))


class Subjects(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.w = new_world()

    def test_levels_come_from_the_files(self):
        levels = subjects.levels()
        self.assertAlmostEqual(levels["autonomy_puppet"].floor, 0.4)
        self.assertAlmostEqual(levels["autonomy_dominion"].floor, 0.8)
        self.assertEqual(subjects.next_level(levels["autonomy_puppet"]).id, "autonomy_colony")
        self.assertEqual(subjects.next_level(levels["autonomy_reichskommissariat"]).id, "autonomy_puppet")
        self.assertIsNone(subjects.next_level(levels["autonomy_dominion"]))

    def test_an_overlord_gets_men_and_resources_from_its_puppet(self):
        w = self.w
        w.set_overlord("HOL", "GER", "autonomy_dominion")               # autonomy_manpower_share = 0
        men, goods = subjects.manpower_share(w, "GER"), sum(subjects.resources_for(w, "GER").values())
        w.set_overlord("HOL", "GER", "autonomy_puppet")                 # 0.9 and extra trade 1.0
        self.assertGreater(subjects.manpower_share(w, "GER"), men)
        self.assertGreater(sum(subjects.resources_for(w, "GER").values()), goods)

    def test_freedom_rises_levels_change_and_the_subject_breaks_free(self):
        w = self.w
        w.set_overlord("DEN", "GER", "autonomy_puppet")
        country = w.countries["DEN"]
        self.assertAlmostEqual(subjects.freedom(country), 0.5)        # middle of the level, as in the saves
        country.freedom = 0.55
        with mock.patch.object(subjects, "daily_gain", return_value=0.01):
            subjects.weekly(w)                                          # 0.55 + 0.07 passes the colony floor
            self.assertEqual(country.autonomy, "autonomy_colony")
            country.freedom = 0.999
            country.autonomy_changed = None
            subjects.weekly(w)
        self.assertIsNone(country.overlord)
        self.assertIsNone(country.freedom)

    def test_a_subject_without_gain_does_not_move(self):
        w = self.w
        w.set_overlord("SWE", "GER", "autonomy_puppet")
        with mock.patch.object(subjects, "daily_gain", return_value=0.0):
            subjects.weekly(w)
        self.assertAlmostEqual(w.countries["SWE"].freedom, 0.5)

    def test_the_capitulation_of_an_overlord_frees_its_subjects(self):
        w = self.w
        w.set_overlord("NOR", "POR", "autonomy_puppet")
        w.countries["NOR"].freedom = 0.7
        freed = subjects.on_overlord_capitulation(w, "POR")
        self.assertEqual(freed, ["NOR"])
        self.assertIsNone(w.countries["NOR"].overlord)

    def test_levels_decide_who_declares_and_who_follows(self):
        w = self.w
        w.set_overlord("SAF", "ENG", "autonomy_dominion")
        w.set_overlord("CAN", "ENG", "autonomy_puppet")
        self.assertFalse(factions.may_declare(w, "SAF", "GER"))
        self.assertTrue(subjects.follows_call(w, "CAN", "ENG"))
        self.assertTrue(subjects.follows_call(w, "SAF", "ENG"))         # defensive war: follows
        w.aggressors.add("ENG")
        self.assertTrue(subjects.follows_call(w, "CAN", "ENG"))         # cannot decline
        self.assertFalse(subjects.follows_call(w, "SAF", "ENG"))        # dominion declines an offensive war

    def test_the_conference_puppet_level_comes_from_the_weights(self):
        w = self.w
        self.assertEqual(subjects.peace_level(w, "ALB", "GER"), "autonomy_puppet")


if __name__ == "__main__":
    unittest.main()
