"""Lots 7.5, 7.6, 8.4: special projects, agency operations, paradrops and raids execution cycles."""
import os
import pickle
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from hoi import air, intel, operations as ops
from hoi.engine import Engine
from hoi.script import Ctx, check
from hoi.setup import new_world
from hoi.world import Settings

WARSAW = 3544
WARSAW_STATE = 10


class OperationsFileLoadingTests(unittest.TestCase):
    def test_real_special_projects_and_operations_load(self):
        projs = ops.special_projects()
        self.assertGreaterEqual(len(projs), 30)
        self.assertIn("sp_land_flamethrower_tank", projs)
        ft = projs["sp_land_flamethrower_tank"]
        self.assertEqual(ft["specialization"], "specialization_land")
        self.assertEqual(ft["breakthrough_cost"], {"specialization_land": 1.0})
        self.assertEqual(ft["prototype_time"], 45.0)
        self.assertTrue(ft["project_output"])

        all_ops = ops.agency_operations()
        self.assertGreaterEqual(len(all_ops), 20)
        self.assertIn("operation_collaboration_government", all_ops)
        collab = all_ops["operation_collaboration_government"]
        self.assertEqual(collab["days"], 90.0)
        self.assertEqual(collab["operatives"], 2)
        self.assertEqual(collab["network_strength"], 50.0)
        self.assertAlmostEqual(collab["cost_multiplier"], 0.25)
        self.assertTrue(collab["outcome_execute"])


class SpecialProjectsCycleTests(unittest.TestCase):
    def setUp(self):
        self.w = new_world(Settings(seed=1))
        self.ger = self.w.countries["GER"]
        self.ger.breakthrough_points.clear()

    def test_start_rejects_illegal_cases(self):
        self.assertFalse(ops.start_project(self.w, "GER", "no_such_project"))
        # No breakthrough points yet
        self.assertFalse(ops.start_project(self.w, "GER", "sp_land_flamethrower_tank"))
        # Missing prerequisite tech for sp_air_radar
        self.ger.breakthrough_points["specialization_air"] = 5
        self.ger.techs.discard("electronic_mechanical_engineering")
        self.assertFalse(ops.start_project(self.w, "GER", "sp_air_radar"))

    def test_full_lifecycle_and_logging(self):
        self.ger.breakthrough_points["specialization_land"] = 2
        self.assertTrue(ops.start_project(self.w, "GER", "sp_land_flamethrower_tank"))
        self.assertEqual(self.ger.breakthrough_points["specialization_land"], 1)
        # Cannot start duplicate while active
        self.assertFalse(ops.start_project(self.w, "GER", "sp_land_flamethrower_tank"))

        # 6 weeks = 42 days < 45 days: still active
        for _ in range(6):
            ops.weekly_projects(self.w)
        self.assertNotIn("sp_land_flamethrower_tank", self.ger.projects)

        # 7th week = 49 days >= 45 days: completes
        ops.weekly_projects(self.w)
        self.assertIn("sp_land_flamethrower_tank", self.ger.projects)
        self.assertIn("sp:sp_land_flamethrower_tank", self.ger.techs)
        self.assertIs(check(Ctx(self.w, self.ger), [("is_special_project_completed", "=", "sp:sp_land_flamethrower_tank")]), True)
        self.assertFalse(ops.start_project(self.w, "GER", "sp_land_flamethrower_tank"))

        done_logs = self.w.journal.select(tag="GER", domain="research", action="special_project_done")
        self.assertEqual(len(done_logs), 1)
        self.assertEqual(done_logs[0][4], "sp_land_flamethrower_tank")


class AgencyOperationsCycleTests(unittest.TestCase):
    def setUp(self):
        self.w = new_world(Settings(seed=2))
        self.ger = self.w.countries["GER"]
        self.ger.intel = None

    def test_legality_and_collaboration_lifecycle(self):
        # No agency yet
        self.assertFalse(ops.start_operation(self.w, "GER", "FRA", "operation_collaboration_government"))

        intel.create_agency(self.w, self.ger)
        intel.create_operative(self.w, self.ger)
        # Only 1 operative, needs 2
        self.assertFalse(ops.start_operation(self.w, "GER", "FRA", "operation_collaboration_government"))

        intel.create_operative(self.w, self.ger)
        # Network < 50
        intel.add_network(self.ger, "FRA", 30.0)
        self.assertFalse(ops.start_operation(self.w, "GER", "FRA", "operation_collaboration_government"))

        # Missing rule can_create_collaboration_government
        intel.add_network(self.ger, "FRA", 30.0)
        self.assertFalse(ops.start_operation(self.w, "GER", "FRA", "operation_collaboration_government"))

        self.ger.rules["can_create_collaboration_government"] = True
        self.assertTrue(ops.start_operation(self.w, "GER", "FRA", "operation_collaboration_government"))
        # Operatives are reserved, cannot start another op simultaneously
        self.assertFalse(ops.start_operation(self.w, "GER", "FRA", "operation_infiltrate_civilian"))

        # 12 weeks = 84 days < 90 days
        for _ in range(12):
            ops.weekly_operations(self.w)
        self.assertEqual(ops.collaboration_bonus(self.w, "GER", "FRA"), 0.0)

        # 13th week = 91 days >= 90 days: finishes, adds +0.30 collaboration and frees operatives
        ops.weekly_operations(self.w)
        self.assertAlmostEqual(ops.collaboration_bonus(self.w, "GER", "FRA"), 0.30)
        self.assertAlmostEqual(intel.collaboration(self.ger, "FRA"), 0.30)

        logs = self.w.journal.select(tag="GER", domain="intel", action="operation_done")
        self.assertEqual(len(logs), 1)
        self.assertEqual(logs[0][4], "FRA:operation_collaboration_government")

        # Repeat 3 more times -> 0.3 -> 0.6 -> 0.9 -> capped at 1.0, then available rejects further starts
        for _ in range(3):
            self.assertTrue(ops.start_operation(self.w, "GER", "FRA", "operation_collaboration_government"))
            for _ in range(13):
                ops.weekly_operations(self.w)
        self.assertAlmostEqual(ops.collaboration_bonus(self.w, "GER", "FRA"), 1.0)
        self.assertFalse(ops.start_operation(self.w, "GER", "FRA", "operation_collaboration_government"))


class ParadropAndRaidCycleTests(unittest.TestCase):
    def setUp(self):
        self.w = new_world(Settings(seed=3))
        engine = Engine(self.w)
        engine.start()
        self.theatre = engine.theatre
        self.theatre._control_map()
        self.air = self.theatre.air
        self.ger = self.w.countries["GER"]
        self.pol = self.w.countries["POL"]
        self.region = self.air.region_of[WARSAW]

    def test_paradrop_unguarded_and_defended_and_rejections(self):
        self.assertFalse(ops.plan_paradrop(self.w, "GER", -1, WARSAW))
        self.assertFalse(ops.plan_paradrop(self.w, "GER", 9999, WARSAW))

        # Not at war -> rejected at execution
        self.ger.air[air.TRANSPORT] = 60.0
        self.assertTrue(ops.plan_paradrop(self.w, "GER", 0, WARSAW))
        ops.execute_paradrops(self.w, self.theatre)
        self.assertNotEqual(self.ger.divisions[0]["province"], WARSAW)

        self.w.add_war("GER", "POL")
        # Superiority too low -> rejected
        self.air.superiority = {self.region: {"GER": 20.0, "POL": 80.0}}
        self.assertTrue(ops.plan_paradrop(self.w, "GER", 0, WARSAW))
        ops.execute_paradrops(self.w, self.theatre)
        self.assertNotEqual(self.ger.divisions[0]["province"], WARSAW)

        # Insufficient transports -> rejected
        self.air.superiority = {self.region: {"GER": 80.0, "POL": 20.0}}
        self.ger.air[air.TRANSPORT] = 10.0
        self.assertTrue(ops.plan_paradrop(self.w, "GER", 0, WARSAW))
        ops.execute_paradrops(self.w, self.theatre)
        self.assertNotEqual(self.ger.divisions[0]["province"], WARSAW)

        # Unguarded Warsaw -> paradrop succeeds, takes province, burns fuel, logs
        for d in self.pol.divisions:
            if d["province"] == WARSAW:
                d["province"] = next(p for p in self.theatre.geo.near[WARSAW] if p != WARSAW)
        self.ger.air[air.TRANSPORT] = 60.0
        self.ger.fuel = 5000.0
        fuel_before = self.ger.fuel
        self.assertTrue(ops.plan_paradrop(self.w, "GER", 0, WARSAW))
        ops.execute_paradrops(self.w, self.theatre)
        self.assertEqual(self.ger.divisions[0]["province"], WARSAW)
        self.assertEqual(self.theatre.controller(WARSAW), "GER")
        self.assertLess(self.ger.fuel, fuel_before)
        logs = self.w.journal.select(tag="GER", domain="war", action="paradrop")
        self.assertEqual(len(logs), 1)
        self.assertEqual(logs[0][4], str(WARSAW))

        # Defended province -> enters combat
        target = next(p for p in self.theatre.geo.near[WARSAW] if self.theatre.controller(p) == "POL")
        self.pol.divisions[0]["province"] = target
        battles_before = self.theatre.battles
        self.assertTrue(ops.plan_paradrop(self.w, "GER", 1, target))
        ops.execute_paradrops(self.w, self.theatre)
        self.assertEqual(self.ger.divisions[1]["province"], target)
        self.assertEqual(self.theatre.battles, battles_before + 1)

    def test_raid_lifecycle_success_failure_and_pickle(self):
        self.assertFalse(ops.plan_raid(self.w, "GER", "no_such_raid", "POL"))
        self.assertTrue(ops.plan_raid(self.w, "GER", "facility_strike", "POL", WARSAW_STATE))
        # Not at war -> launch rejected, no CP spent
        self.ger.command_power = 50.0
        ops.execute_raids(self.w, self.theatre)
        self.assertEqual(self.ger.command_power, 50.0)

        self.w.add_war("GER", "POL")
        self.ger.air["medium_plane_airframe"] = 200.0
        self.ger.air["large_plane_airframe"] = 200.0
        st = self.w.states[WARSAW_STATE]
        st.buildings["industrial_complex"] = max(st.buildings["industrial_complex"], 4)

        # Insufficient command power (facility_strike costs 25)
        self.ger.command_power = 10.0
        self.assertTrue(ops.plan_raid(self.w, "GER", "facility_strike", "POL", WARSAW_STATE))
        ops.execute_raids(self.w, self.theatre)
        self.assertEqual(self.ger.command_power, 10.0)

        # Forced success via raid_chance=(1.0, 0.0)
        self.ger.command_power = 60.0
        self.assertTrue(ops.plan_raid(self.w, "GER", "facility_strike", "POL", WARSAW_STATE))
        with mock.patch.object(self.air, "raid_chance", return_value=(1.0, 0.0)):
            ops.weekly(self.w, self.theatre)
        self.assertAlmostEqual(self.ger.command_power, 35.0)
        self.assertGreater(self.air.bombed["POL"], 0.0)
        self.assertGreater(self.air.lost["GER"], 0)
        logs = self.w.journal.select(tag="GER", domain="air", action="raid")
        self.assertEqual(len(logs), 1)
        self.assertEqual(logs[0][4], "facility_strike:POL")
        self.assertEqual(logs[0][5], "success")

        # Forced failure via raid_chance=(0.0, 0.0)
        lost_before = self.air.lost["GER"]
        self.assertTrue(ops.plan_raid(self.w, "GER", "facility_strike", "POL", WARSAW_STATE))
        with mock.patch.object(self.air, "raid_chance", return_value=(0.0, 0.0)):
            ops.weekly(self.w, self.theatre)
        self.assertGreater(self.air.lost["GER"], lost_before)
        logs = self.w.journal.select(tag="GER", domain="air", action="raid")
        self.assertEqual(logs[-1][5], "failure")

        # Pickle preservation of World + operations state
        self.ger.breakthrough_points["specialization_land"] = 1
        self.assertTrue(ops.start_project(self.w, "GER", "sp_land_flamethrower_tank"))
        restored = pickle.loads(pickle.dumps(self.w))
        self.assertIn("sp_land_flamethrower_tank", ops.state(restored)["projects"]["GER"])


if __name__ == "__main__":
    unittest.main()
