"""Navy, more: the yards, the AI's mix of ships, battles by sea region, the convoy war, repairs (lot 7.1 to 7.3)."""
import datetime as dt
import os
import sys
import unittest
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from hoi import navy, sea
from hoi.engine import Engine
from hoi.setup import new_world
from hoi.world import Settings


_WORLD = []


def world():
    """One world for the whole module (building it takes ~10 s)."""
    if not _WORLD:
        w = new_world(Settings(seed=1))
        Engine(w).start()
        _WORLD.append(w)
    return _WORLD[0]


class Case(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.w = world()

    def setUp(self):
        w = self.w
        self.saved = {t: (Counter(c.fleet), c.equipment["convoy"], [dict(l) for l in c.dock_lines])
                      for t, c in w.countries.items()}
        self.date = w.date
        w.__dict__.pop("navy_state", None)

    def tearDown(self):
        w = self.w
        for t, (fleet, convoys, lines) in self.saved.items():
            c = w.countries[t]
            c.fleet, c.equipment["convoy"], c.dock_lines = fleet, convoys, lines
        w.date = self.date
        for pair in list(w.war_dates):
            a, b = tuple(pair)
            if w.at_war(a, b):
                w.end_war(a, b)
        w.__dict__.pop("navy_state", None)

    def weeks(self, n):
        for _ in range(n):
            self.w.date += dt.timedelta(days=7)
            navy.weekly(self.w)


class Yards(Case):
    def test_ai_mix_follows_the_templates(self):
        ger, eng = navy.ai_mix("GER"), navy.ai_mix("ENG")
        self.assertGreater(ger["ship_hull_submarine"], 0)
        self.assertGreater(eng["ship_hull_carrier"], 0)
        self.assertEqual(sum(navy.ai_mix("XXX").values()) > 0, True)

    def test_available_hulls_follow_the_technologies(self):
        ger, jap = navy.available(self.w, self.w.countries["GER"]), navy.available(self.w, self.w.countries["JAP"])
        self.assertIn("ship_hull_submarine", ger)
        self.assertNotIn("ship_hull_carrier", ger)
        self.assertIn("ship_hull_carrier", jap)
        stat = navy.hulls().stat
        self.assertGreaterEqual(stat[ger["ship_hull_light"]][0], stat["ship_hull_light_1"][0])

    def test_yards_build_ships_and_convoys(self):
        c = self.w.countries["GER"]
        before = navy.power(c.fleet)[0] + navy.power(c.fleet)[1]
        c.equipment["convoy"] = 0.0
        self.weeks(80)
        self.assertGreater(navy.power(c.fleet)[0] + navy.power(c.fleet)[1], before)
        self.assertGreater(c.equipment["convoy"], 0)
        items = [l["item"] for l in c.dock_lines]
        self.assertEqual(len(items), len(set(items)))
        self.assertLessEqual(sum(l["factories"] for l in c.dock_lines), navy.count(self.w, "GER", "dockyard") + 1e-6)
        self.assertTrue(all(0 < l["efficiency"] <= 0.5 + 1e-9 for l in c.dock_lines if l["factories"]))

    def test_no_dockyard_no_ship(self):
        c = self.w.countries["FIN"]
        before = sum(c.fleet.values())
        self.weeks(8)
        if not navy.count(self.w, "FIN", "dockyard"):
            self.assertEqual(sum(c.fleet.values()), before)


class Sea(Case):
    def test_zones_and_homes(self):
        s = sea.current(self.w)
        eng, ger = navy.home_zone(self.w, "ENG"), navy.home_zone(self.w, "GER")
        self.assertIsNotNone(eng)
        self.assertIsNotNone(ger)
        path = s.zone_path(ger, eng)
        self.assertTrue(path and path[0] == ger and path[-1] == eng)
        self.assertEqual(s.zone_path(eng, ger), path[::-1])

    def test_a_battle_has_a_master_and_losses_that_heal(self):
        w = self.w
        w.add_war("GER", "ENG")
        ger, eng = w.countries["GER"], w.countries["ENG"]
        start = navy.power(eng.fleet)[0]
        self.weeks(1)
        st = navy.state(w)
        self.assertTrue(st["master"])
        self.assertGreater(st["sunk"]["GER"] + st["sunk"]["ENG"], 0)
        self.assertTrue(st["repair"].get("GER") or st["repair"].get("ENG"))
        self.assertGreater(navy.power(eng.fleet)[0], 0.5 * start)
        waiting = sum(sum(p.values()) for p in st["repair"].values())
        self.weeks(6)
        self.assertGreater(navy.state(w)["crew"]["GER"], 0.0)
        self.assertGreater(ger.xp["navy"], 0)
        self.assertLess(sum(sum(p.values()) for p in navy.state(w)["repair"].values()), waiting * 6)

    def test_bigger_fleet_takes_fewer_losses(self):
        w = self.w
        w.add_war("GER", "ENG")
        self.weeks(1)
        st = navy.state(w)
        ratio = lambda t: st["sunk"][t] / max(1e-9, navy.power(w.countries[t].fleet)[0])
        self.assertLess(ratio("ENG"), ratio("GER"))


class Convoys(Case):
    def test_peace_is_safe(self):
        self.assertEqual(navy.blockade(self.w, "GER"), 0.0)
        self.assertEqual(navy.safety(self.w, ["GER"], set()), 1.0)

    def test_submarines_sink_convoys_and_escorts_help(self):
        w = self.w
        w.add_war("GER", "ENG")
        ger, eng = w.countries["GER"], w.countries["ENG"]
        ger.fleet["ship_hull_submarine_1"] += 100
        eng.equipment["convoy"] = 1000.0
        eng.fleet = Counter({"ship_hull_light_2": 5})
        bare = navy.blockade(w, "ENG")
        self.weeks(3)
        self.assertLess(eng.equipment["convoy"], 1000.0)
        self.assertGreater(navy.blockade(w, "ENG"), 0.1)
        self.assertGreater(navy.state(w)["sunk_convoys"]["ENG"], 0)
        eng.fleet["ship_hull_light_2"] = 400
        eng.fleet = Counter({"ship_hull_light_2": 5})
        weak = navy.blockade(w, "ENG")
        eng.fleet = Counter({"ship_hull_light_2": 400})
        strong = navy.blockade(w, "ENG")
        self.assertLess(strong, weak)
        self.assertGreaterEqual(bare, 0.0)

    def test_losing_the_home_sea_locks_trade(self):
        w = self.w
        w.add_war("GER", "ENG")
        ger, eng = w.countries["GER"], w.countries["ENG"]
        eng.fleet = Counter({"ship_hull_heavy_1": 1})
        ger.fleet = Counter({"ship_hull_heavy_1": 200})
        self.weeks(1)
        st = navy.state(w)
        self.assertIn("GER", st["master"].values())
        self.assertGreater(st["lock"].get("ENG", 0), 0)


if __name__ == "__main__":
    unittest.main()
