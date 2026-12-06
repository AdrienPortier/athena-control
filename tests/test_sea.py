import datetime as dt
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from hoi.engine import Engine
from hoi.setup import new_world
from hoi.world import Settings

NAPLES, MASSAWA = 11837, 12766


class Transport(unittest.TestCase):
    def setUp(self):
        self.w = new_world(Settings(seed=1))
        engine = Engine(self.w)
        engine.start()
        self.theatre = engine.theatre
        self.theatre._control_map()
        self.ita = self.w.countries["ITA"]
        self.theatre.prepare(self.ita)
        self.d = self.ita.divisions[0]
        self.d["province"] = NAPLES

    def test_suez_is_the_short_way_and_its_owner_can_close_it(self):
        sea = self.theatre.sea
        short = sea.distances(NAPLES)[MASSAWA]
        long = sea.distances(NAPLES, frozenset({"SUEZ_CANAL"}))[MASSAWA]
        self.assertTrue(short < 6000 < long, (short, long))
        self.assertNotIn("SUEZ_CANAL", self.theatre.closed_for("ITA"))
        self.w.add_war("ITA", "ENG")
        self.assertIn("SUEZ_CANAL", self.theatre.closed_for("ITA"))

    def test_a_division_takes_weeks_and_ties_up_convoys(self):
        before = self.theatre.free_convoys(["ITA"])
        self.assertTrue(self.theatre.embark("ITA", self.d, MASSAWA))
        self.assertIsNone(self.d["province"])
        self.assertLess(self.theatre.free_convoys(["ITA"]), before)
        days = (self.d["sea"]["arrive"] - self.w.date).days
        self.assertTrue(10 <= days <= 60, days)
        self.theatre.day()
        self.assertIsNone(self.d["province"])
        self.w.date = self.d["sea"]["arrive"]
        self.theatre._control_map()
        self.theatre.disembark()
        self.assertEqual(self.d["province"], MASSAWA)
        self.assertEqual(self.theatre.free_convoys(["ITA"]), before)

    def test_no_convoys_no_voyage_and_no_overseas_supply(self):
        self.ita.equipment["convoy"] = 0
        self.assertFalse(self.theatre.embark("ITA", self.d, MASSAWA))
        friendly = {p for p, t in self.theatre.ctrl.items() if t == "ITA"}
        capital = self.theatre.home(self.ita)
        share = self.theatre.sea_share(frozenset({"ITA"}), friendly, {capital: 1}, {MASSAWA: 5.0, capital: 5.0})
        self.assertEqual(share, {MASSAWA: 0.0})
        self.ita.equipment["convoy"] = 200
        share = self.theatre.sea_share(frozenset({"ITA"}), friendly, {capital: 1}, {MASSAWA: 5.0, capital: 5.0})
        self.assertEqual(share, {MASSAWA: 1.0})


if __name__ == "__main__":
    unittest.main()
