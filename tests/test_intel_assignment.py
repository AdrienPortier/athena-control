"""Agent assignment from wars, occupations and collaboration; detection, capture, death, promotion (fast unit tests)."""
import datetime as dt
import unittest

from hoi import intel
from hoi.player import DEFAULT, Player
from hoi.setup import new_world


class AssignmentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.w = new_world()

    def setUp(self):
        w = self.w
        for c in w.countries.values():
            c.intel = None
            c.wargoals = {}
            c.justifying = {}
        w.wars = set()
        w.occupied = {}
        w.intel_weights = {}
        self.c = w.countries["GER"]
        intel.create_agency(w, self.c)
        self.c.intel["agency"]["since"] = w.date - dt.timedelta(days=90)

    def test_war_and_wargoal_rank_above_peace(self):
        w, c = self.w, self.c
        peace = {t: v for v, m, t in intel.plan(w, c) if m == "build"}
        w.wars.add(frozenset(("GER", "POL")))
        war = {t: v for v, m, t in intel.plan(w, c) if m == "build"}
        self.assertGreaterEqual(war["POL"] - peace.get("POL", 0), 200)
        w.wars.clear()
        w.countries["FRA"].wargoals["GER"] = dict(type="x")
        self.assertGreater(intel.plan(w, c)[0][0], 0)
        self.assertGreaterEqual({t: v for v, m, t in intel.plan(w, c) if m == "build"}["FRA"] - peace["FRA"], 100)

    def test_occupation_drives_collaboration_and_resistance(self):
        w, c = self.w, self.c
        sid = next(i for i, s in w.states.items() if s.owner == "POL")
        w.occupied[sid] = dict(res=40.0, com=0.0, by="GER")
        rows = {(m, t): v for v, m, t in intel.plan(w, c)}
        self.assertGreaterEqual(rows[("build", "POL")], 800)
        self.assertAlmostEqual(rows[("root_out", "GER")], 400.0)
        intel.add_collaboration(c, "POL", 1.0)
        rows = {(m, t): v for v, m, t in intel.plan(w, c)}
        self.assertLess(rows[("build", "POL")], 800)

    def test_weights_and_weekly_assignment(self):
        w, c = self.w, self.c
        w.wars.add(frozenset(("GER", "POL")))
        for _ in range(2):
            intel.create_operative(w, c)
        intel.weekly(w)
        self.assertEqual({o.target for o in intel.operatives(c)} & {"POL"}, {"POL"})
        w.wars.clear()
        p = Player(None, dict(DEFAULT, intel_priorities={"counter": 50.0}))
        p.apply_intel(w)
        for o in intel.operatives(c):
            o.target = None
        intel.weekly(w)
        self.assertTrue(any(o.mission == "counter" for o in intel.operatives(c)))
        with self.assertRaises(ValueError):
            Player(None, dict(DEFAULT, intel_priorities={"nonsense": 1.0}))

    def test_explicit_order_is_kept(self):
        w, c = self.w, self.c
        o = intel.create_operative(w, c)
        intel.assign(c, o, "ITA")
        intel.weekly(w)
        self.assertEqual((o.target, o.mission), ("ITA", "build"))

    def test_detection_capture_death_and_promotion(self):
        w, c = self.w, self.c
        o = intel.create_operative(w, c)
        intel.assign(c, o, "FRA")
        self.assertEqual(intel.detection_chance(w, c, "FRA", 5.0), 0.0)
        p = intel.detection_chance(w, c, "FRA", 80.0)
        self.assertTrue(0.0 < p < 0.2)
        w.countries["FRA"].intel = None
        intel.create_agency(w, w.countries["FRA"])
        intel.add_upgrade(w.countries["FRA"], next(iter(intel.upgrades())), 1)
        for _ in range(16):
            intel.weekly(w)
        self.assertGreater(o.xp, 100)
        self.assertEqual(o.rank, 2)
        o.status, o.captured_by, o.captured_on = "captured", "FRA", w.date - dt.timedelta(days=intel.CAPTURE_DAYS)
        intel.weekly(w)
        self.assertEqual(o.status, "dead")

    def test_counter_intelligence_agent_raises_defence(self):
        w, c = self.w, self.c
        o = intel.create_operative(w, c)
        intel.assign(c, o, "GER", "counter")
        self.assertEqual(intel.counter_intelligence(c), 1.0)


if __name__ == "__main__":
    unittest.main()
