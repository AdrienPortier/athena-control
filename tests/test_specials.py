"""Lend-lease and the special systems of the US, the USSR and the German road east (lot 8.3): quick unit tests."""
import datetime as dt
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from hoi import lendlease, specials
from hoi.setup import new_world
from hoi.world import Settings


class Specials(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.w = new_world(Settings(seed=1))

    def setUp(self):
        w = self.w
        self.saved = (w.tension, w.date, dict(w.__dict__.get("lendlease", {})))
        w.__dict__.pop("lendlease", None)
        self.ideas = {t: set(w.countries[t].ideas) for t in ("USA", "GER", "ENG")}

    def tearDown(self):
        w = self.w
        w.tension, w.date = self.saved[0], self.saved[1]
        w.__dict__.pop("lendlease", None)
        for t, i in self.ideas.items():
            w.countries[t].ideas.clear()
            w.countries[t].ideas.update(i)

    def test_ideology_requirements_are_read(self):
        base = specials.ideology_base()
        self.assertEqual(base["democratic"]["generate_wargoal_tension"], 1.0)
        self.assertEqual(base["democratic"]["join_faction_tension"], 0.8)
        self.assertEqual(base["neutrality"]["lend_lease_tension"], 0.6)

    def test_us_gates_follow_its_laws(self):
        w = self.w
        usa = w.countries["USA"]
        usa.ideas.clear()
        self.assertEqual(specials.required_tension(w, "USA", "lend_lease"), 0.5)
        usa.ideas.add("USA_neutrality_act")
        self.assertAlmostEqual(specials.required_tension(w, "USA", "join_faction"), 1.05)
        usa.ideas.discard("USA_neutrality_act")
        usa.ideas.add("USA_lend_lease_act_dummy")
        self.assertEqual(specials.required_tension(w, "USA", "lend_lease"), 0.0)
        w.tension = 0.0
        self.assertIsNone(specials.tension_gate(w, "USA", "lend_lease"))
        usa.ideas.clear()
        self.assertIn("tension", specials.tension_gate(w, "USA", "lend_lease"))
        w.tension = 60.0
        self.assertIsNone(specials.tension_gate(w, "USA", "lend_lease"))

    def test_usa_and_ussr_status(self):
        s = specials.usa_status(self.w, "GER")
        self.assertEqual(s["government"], "democratic")
        self.assertIn("mandate_possible", s)
        self.assertFalse(s["mandate_possible"])
        u = specials.ussr_status(self.w)
        self.assertEqual(u["paranoia"]["level"], "low")
        self.assertTrue(u["politicised_army"])

    def test_german_road_to_the_ussr(self):
        g = specials.germany_ussr(self.w)
        self.assertIn("GER_war_with_the_ussr", g["chain"])
        self.assertIn("GER_anti_comintern_pact", g["chain"])
        self.assertGreater(g["days"], 0)
        self.assertFalse(g["at_war"])
        self.assertEqual(set(g["missing_for_mission"]), set(specials.BARBAROSSA_STATES))

    def test_lend_lease_takes_convoys_and_time(self):
        w = self.w
        w.tension = 100.0
        s, r = w.countries["USA"], w.countries["ENG"]
        s.equipment["infantry_equipment"] = 1000.0
        s.equipment["convoy"] = 100.0
        before = r.equipment["infantry_equipment"]
        self.assertIsNone(lendlease.offer(w, "USA", "ENG", "infantry_equipment", 400))
        lendlease.weekly(w)
        st = lendlease.state(w)
        self.assertEqual(len(st["transit"]), 1)
        shipment = st["transit"][0]
        self.assertEqual(s.equipment["infantry_equipment"], 600.0)
        self.assertGreaterEqual(shipment["convoys"], 0)
        self.assertEqual(r.equipment["infantry_equipment"], before)         # nothing has arrived yet
        w.date += dt.timedelta(days=lendlease.SEA_DAYS + 1)
        lendlease.weekly(w)
        self.assertEqual(st["transit"], [])
        self.assertGreater(r.equipment["infantry_equipment"], before)
        self.assertLessEqual(r.equipment["infantry_equipment"], before + 400.0)

    def test_gate_and_war_refuse_lend_lease(self):
        w = self.w
        w.tension = 0.0
        w.countries["USA"].ideas.clear()
        self.assertIn("tension", lendlease.offer(w, "USA", "ENG", "infantry_equipment", 10))
        self.assertIn("pays", lendlease.offer(w, "USA", "XXX", "infantry_equipment", 10))
        self.assertEqual(lendlease.state(w)["offers"], {})

    def test_cost_from_files(self):
        self.assertEqual(lendlease.period(self.w), 30)
        self.assertEqual(lendlease.unit_cost(self.w, "infantry_equipment"), 1.0)


if __name__ == "__main__":
    unittest.main()
