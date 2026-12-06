"""Naval doctrines, mastery/cost reductions, carrier air groups, and dockyard hull resources (lot 7)."""
from collections import Counter
import datetime as dt
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from hoi import naval_doctrine, navy
from hoi.arsenal import arsenal
from hoi.setup import new_world


class NavalDoctrineAndCarriers(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base = new_world()

    def setUp(self):
        self.w = new_world()
        self.ger = self.w.countries["GER"]
        self.eng = self.w.countries["ENG"]
        navy.load(self.w)

    def test_loads_real_hoi4_naval_doctrines_tracks_and_subdoctrines(self):
        d = naval_doctrine.doctrines(self.w.c)
        self.assertEqual(set(d.grand), {"new_fleet_in_being", "new_convoy_raiding", "new_base_strike"})
        self.assertEqual(set(d.tracks), {"capital_ships", "carriers", "screens", "submarines"})
        self.assertGreaterEqual(len(d.subs), 20)
        self.assertEqual(d.track_of["line_of_battle"], "capital_ships")
        self.assertEqual(d.track_of["floating_airfields"], "carriers")
        self.assertEqual(d.track_of["convoy_escort"], "screens")
        self.assertEqual(d.track_of["wolfpacks"], "submarines")
        self.assertEqual(len(d.rewards["floating_airfields"]), 5)

    def test_purchase_cost_reductions_and_mastery_bonus_expiration(self):
        base_cost = naval_doctrine.cost(self.w, self.ger, 100.0)
        self.assertAlmostEqual(base_cost, 100.0, delta=1e-6)

        st = naval_doctrine.state(self.ger)
        st["reductions"] = [{"name": "test_nav_cut", "amount": 0.4, "uses": 1}]
        self.assertAlmostEqual(naval_doctrine.cost(self.w, self.ger, 100.0), 60.0, delta=1e-6)

        self.ger.xp["navy"] = 200.0
        naval_doctrine.weekly(self.w)
        self.assertIn(st["grand"], naval_doctrine.doctrines(self.w.c).grand)
        self.assertAlmostEqual(self.ger.xp["navy"], 140.0, delta=1e-6)
        self.assertAlmostEqual(naval_doctrine.cost(self.w, self.ger, 100.0), 100.0, delta=1e-6)
        self.assertFalse(st.get("reductions"))

        # Next week buys first track subdoctrine (submarines)
        naval_doctrine.weekly(self.w)
        self.assertIn("submarines", st["subs"])
        sub = st["subs"]["submarines"]
        self.assertAlmostEqual(self.ger.xp["navy"], 40.0, delta=1e-6)

        # Mastery gain scales by engaged vs peace and temporary bonus expires
        self.ger.fleet = Counter({"ship_hull_submarine_1": 50})
        idle_gain = naval_doctrine.mastery_gain(self.w, self.ger, False)[sub]
        war_gain = naval_doctrine.mastery_gain(self.w, self.ger, True)[sub]
        self.assertGreater(idle_gain, 0.0)
        self.assertAlmostEqual(war_gain, idle_gain / naval_doctrine.doctrines(self.w.c).training, delta=1e-9)

        st["bonuses"] = [{
            "name": "test_sub_boost",
            "bonus": 0.5,
            "track": "submarines",
            "until": self.w.date + dt.timedelta(days=5),
        }]
        boosted_gain = naval_doctrine.mastery_gain(self.w, self.ger, True)[sub]
        self.assertAlmostEqual(boosted_gain, war_gain * 1.5, delta=1e-9)

        # Advance past expiry and run weekly: expired bonus is pruned and weekly gain uses unboosted rate
        before_mastery = st["mastery"][sub]
        self.w.date += dt.timedelta(days=10)
        naval_doctrine.weekly(self.w, engaged={"GER"})
        self.assertEqual(st["bonuses"], [])
        self.assertAlmostEqual(st["mastery"][sub] - before_mastery, 7.0 * war_gain, delta=1e-9)

    def test_effects_rewards_milestones_and_navy_modifiers(self):
        # Test convoy raiding & submarine attack doctrines in safety() and power()
        self.ger.fleet = Counter({"ship_hull_submarine_1": 40})
        self.eng.fleet = Counter({"ship_hull_light_1": 10})
        self.eng.equipment["convoy"] = 500.0
        base_safety = navy.safety(self.w, ["ENG"], {"GER"})

        naval_doctrine.set_grand(self.ger, "new_convoy_raiding")
        self.assertAlmostEqual(naval_doctrine.bonus(self.w, self.ger, "convoy_raiding_efficiency_factor"), 0.15)
        naval_doctrine.set_sub(self.w, self.ger, "submarine_fleet_operations")
        naval_doctrine.add_mastery(self.w, self.ger, "submarine_fleet_operations", 500.0)

        self.assertAlmostEqual(naval_doctrine.bonus(self.w, self.ger, "navy_submarine_attack_factor"), 0.10)
        self.assertAlmostEqual(naval_doctrine.bonus(self.w, self.ger, "convoy_raiding_efficiency_factor"), 0.25)
        self.assertIn("submarines", naval_doctrine.effects(self.w, self.ger).milestones)

        raw_sub = navy.power(self.ger.fleet)[1]
        doc_sub = navy.power(self.ger.fleet, self.w, self.ger)[1]
        self.assertAlmostEqual(raw_sub, 40.0)
        self.assertAlmostEqual(doc_sub, 44.0)
        self.assertLess(navy.safety(self.w, ["ENG"], {"GER"}), base_safety)

        # Escort efficiency improves convoy safety
        after_raider = navy.safety(self.w, ["ENG"], {"GER"})
        naval_doctrine.set_grand(self.eng, "new_fleet_in_being")
        naval_doctrine.set_sub(self.w, self.eng, "convoy_escort")
        self.assertAlmostEqual(naval_doctrine.bonus(self.w, self.eng, "convoy_escort_efficiency"), 0.10)
        self.assertGreater(navy.safety(self.w, ["ENG"], {"GER"}), after_raider)

    def test_carrier_air_groups_bonus_and_cap(self):
        fleet = Counter({"ship_hull_carrier_1": 2})
        self.eng.fleet = Counter(fleet)
        self.eng.air.clear()

        # Backward-compatible 1-arg power and 0-plane graceful behavior
        base_1arg = navy.power(fleet)[0]
        base_no_planes = navy.power(fleet, self.w, self.eng)[0]
        self.assertEqual(base_1arg, base_no_planes)
        self.assertGreater(base_1arg, 0.0)

        # Partial deck load
        self.eng.air["cv_small_plane_airframe"] = 25.0
        self.eng.air["cv_small_plane_naval_bomber_airframe"] = 25.0
        half_loaded = navy.power(fleet, self.w, self.eng)[0]
        self.assertGreater(half_loaded, base_no_planes)

        # Full deck load (2 carriers * 50 capacity = 100 planes)
        self.eng.air["cv_small_plane_cas_airframe"] = 50.0
        full_loaded = navy.power(fleet, self.w, self.eng)[0]
        self.assertGreater(full_loaded, half_loaded)
        self.assertAlmostEqual(full_loaded, base_1arg * (1.0 + navy.CARRIER_AIR_BONUS), delta=1e-6)

        # Excess planes beyond deck capacity are capped
        self.eng.air["cv_small_plane_airframe"] = 500.0
        over_loaded = navy.power(fleet, self.w, self.eng)[0]
        self.assertAlmostEqual(over_loaded, full_loaded, delta=1e-6)

        # Carrier air doctrine further amplifies loaded carriers
        naval_doctrine.set_grand(self.eng, "new_base_strike")
        naval_doctrine.set_sub(self.w, self.eng, "floating_airfields")
        naval_doctrine.add_mastery(self.w, self.eng, "floating_airfields", 300.0)
        doc_loaded = navy.power(fleet, self.w, self.eng)[0]
        self.assertGreater(doc_loaded, full_loaded)

    def test_hull_resources_consumes_dock_lines(self):
        res_ger = navy.hull_resources(self.w, self.ger)
        self.assertGreater(sum(res_ger.values()), 0.0)
        self.assertGreater(res_ger["steel"], 0.0)

        # Verify exact product of arsenal design resources and factories on custom dock_lines
        self.ger.dock_lines = [
            {"item": "ship_hull_heavy", "model": "ship_hull_heavy_1", "modules": None, "factories": 3},
            {"item": "ship_hull_light", "model": "ship_hull_light_1", "modules": None, "factories": 2},
        ]
        expected = Counter()
        a = arsenal(self.w.c)
        for line in self.ger.dock_lines:
            for r, amt in a.design(line["model"], line["modules"])["resources"].items():
                expected[r] += amt * line["factories"]
        self.assertEqual(navy.hull_resources(self.w, self.ger), expected)

        self.ger.dock_lines = []
        self.assertEqual(navy.hull_resources(self.w, self.ger), Counter())


if __name__ == "__main__":
    unittest.main()
