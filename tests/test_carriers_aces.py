"""Carrier air groups, aces and player air orders: quick unit tests on one shared world."""
import copy
import os
import sys
import unittest
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from hoi import air, air_aces, carriers, navy
from hoi.engine import Engine
from hoi.player import Player
from hoi.setup import new_world
from hoi.world import Settings

_WORLD = []


def world():
    if not _WORLD:
        w = new_world(Settings(seed=1))
        Engine(w).start()
        _WORLD.append(w)
    return _WORLD[0]


class Case(unittest.TestCase):
    def setUp(self):
        w = world()
        self._saved = {t: (copy.copy(w.countries[t].fleet), copy.copy(w.countries[t].air),
                           copy.copy(w.countries[t].equipment)) for t in ("ENG", "GER")}
        self._rng = w.rng.random
        w.__dict__.pop("air_orders", None)
        w.__dict__.pop("air_aces", None)

    def tearDown(self):
        w = world()
        for t, (f, a, e) in self._saved.items():
            c = w.countries[t]
            c.fleet, c.air, c.equipment = f, a, e
        w.rng.random = self._rng
        w.__dict__.pop("air_orders", None)
        w.__dict__.pop("air_aces", None)

    def test_capacity_and_embarked(self):
        w = world()
        c = w.countries["ENG"]
        self.assertGreater(carriers.capacity(w, c), 0)
        c.fleet = Counter({"ship_hull_carrier_1": 2})
        c.air["cv_small_plane_airframe"] = 1000.0
        c.air[carriers.CV_BOMBER] = 0.0
        cap = carriers.capacity(w, c)
        self.assertAlmostEqual(sum(carriers.embarked(w, c).values()), cap)
        c.fleet = Counter()
        self.assertEqual(sum(carriers.embarked(w, c).values()), 0)

    def test_strike_and_stance_order(self):
        w = world()
        a, b = w.countries["ENG"], w.countries["GER"]
        a.fleet = Counter({"ship_hull_carrier_1": 3})
        a.air[carriers.CV_BOMBER] = 60.0
        b.fleet = Counter({"ship_hull_light_1": 20})
        r0 = carriers.strike(w, "ENG", enemies={"GER"})
        self.assertGreater(r0["hits"], 0)
        self.assertTrue(r0["hulls"])
        air_aces.set_orders(w, "ENG", {"carrier_stance": 0})
        self.assertEqual(carriers.strike(w, "ENG", enemies={"GER"})["hits"], 0)
        air_aces.set_orders(w, "ENG", {"carrier_stance": 4, "naval_targets": ["FRA"]})
        self.assertEqual(carriers.strike(w, "ENG", enemies={"GER"})["hits"], 0)      # target not allowed
        air_aces.set_orders(w, "ENG", {"carrier_stance": 4})
        self.assertGreater(carriers.strike(w, "ENG", enemies={"GER"})["hits"], r0["hits"])

    def test_apply_removes_planes_and_ships(self):
        w = world()
        a, b = w.countries["ENG"], w.countries["GER"]
        a.fleet = Counter({"ship_hull_carrier_1": 3})
        a.air[carriers.CV_BOMBER] = 80.0
        b.fleet = Counter({"ship_hull_light_1": 20})
        r = carriers.strike(w, "ENG", enemies={"GER"}, apply=True)
        self.assertLessEqual(a.air[carriers.CV_BOMBER], 80.0)
        self.assertAlmostEqual(b.fleet["ship_hull_light_1"], 20 - r["hulls"]["ship_hull_light_1"])

    def test_planes_lost_with_sunk_carrier(self):
        w = world()
        c = w.countries["ENG"]
        c.fleet = Counter({"ship_hull_carrier_1": 4})
        for item in carriers.CV_ITEMS:
            c.air[item] = 0.0
        c.air[carriers.CV_BOMBER] = 100.0
        gone = carriers.on_sunk(w, c, "ship_hull_carrier_1", 1.0)
        self.assertAlmostEqual(gone, 25.0)
        self.assertAlmostEqual(c.air[carriers.CV_BOMBER], 75.0)
        self.assertEqual(carriers.on_sunk(w, c, "ship_hull_light_1", 5.0), 0.0)

    def test_hurt_sinks_aircraft(self):
        w = world()
        c = w.countries["ENG"]
        c.fleet = Counter({"ship_hull_carrier_1": 4})
        c.air[carriers.CV_BOMBER] = 100.0
        navy._hurt(w, c, navy.state(w), 0.5)
        self.assertLess(c.air[carriers.CV_BOMBER], 100.0)

    def test_aces_earn_bonus_and_death(self):
        w = world()
        types = {t[0] for t in air_aces.types()}
        self.assertIn("fighter_genius", types)
        w.rng.random = lambda: 0.0
        ace = air_aces.earn(w, "GER", "fighter", 50)
        self.assertEqual(ace["kind"], "fighter_good")
        s = {"air_attack": 10.0, "air_agility": 10.0}
        small = air_aces.apply(w, "GER", "small_plane_airframe", "fighter", 50, s)["air_attack"]
        large = air_aces.apply(w, "GER", "small_plane_airframe", "fighter", 400, s)["air_attack"]
        self.assertAlmostEqual(small, 10.0 * 1.06)       # wing of 50 -> x2 (cap) of 0.03
        self.assertAlmostEqual(large, 10.0 * (1 + 0.03 * 0.25))
        self.assertEqual(air_aces.bonus(w, "GER", "small_plane_airframe", "cas", 50), {})
        self.assertEqual(air_aces.lose(w, "GER", "fighter", 10), 1)
        self.assertEqual(air_aces.roster(w, "GER"), [])

    def test_ace_item_order(self):
        w = world()
        w.rng.random = lambda: 0.0
        air_aces.earn(w, "GER", "fighter", 50)
        air_aces.set_orders(w, "GER", {"ace_item": "other_plane"})
        self.assertEqual(air_aces.bonus(w, "GER", "small_plane_airframe", "fighter", 50), {})

    def test_player_air_orders(self):
        p = Player(None)
        self.assertIsNone(p.air_orders)
        p.set_air_orders({"carrier_stance": 3, "naval_targets": ["GER", "GER"]})
        self.assertEqual(p.air_orders["naval_targets"], ["GER"])
        for bad in ({"carrier_stance": 7}, {"nope": 1}, {"naval_targets": "GER"}):
            with self.assertRaises(ValueError):
                p.set_air_orders(bad)
        w = world()
        p.push_air_orders(w, "ENG")
        self.assertEqual(air_aces.orders(w, "ENG")["carrier_stance"], 3)

    def test_trained_uses_aces(self):
        w = world()
        w.rng.random = lambda: 0.0
        air_aces.earn(w, "GER", "naval_bomber", 50)
        c = w.countries["GER"]
        s = air.plane(w, c, "small_plane_naval_bomber_airframe", "naval_bomber")
        base = s["naval_strike_targetting"]
        new = air_aces.apply(w, "GER", "small_plane_naval_bomber_airframe", "naval_bomber", 50, s)
        self.assertGreater(new["naval_strike_targetting"], base)


if __name__ == "__main__":
    unittest.main()
