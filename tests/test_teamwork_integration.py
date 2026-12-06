"""Integration tests for teamwork hooks across engine, effects, industry, occupation, war, and optimise."""
import datetime as dt
import unittest

from clausewitz import parse_text
from hoi import industry, naval_doctrine, navy, occupation, operations, subjects
from hoi.engine import Engine
from hoi.script import Ctx, check, run
from hoi.setup import new_world
from hoi.world import Settings
from hoi import optimise


class TeamworkIntegration(unittest.TestCase):
    def test_naval_doctrine_scripts_route_effects_and_triggers(self):
        w = new_world()
        ger = w.countries["GER"]
        ctx = Ctx(w, ger)
        d = naval_doctrine.doctrines(w.c)
        grand = next(iter(d.grand))
        sub = next(iter(d.subs))
        track = d.track_of[sub]
        run(ctx, parse_text(f"""
            set_grand_doctrine = {grand}
            set_sub_doctrine = {sub}
            add_mastery = {{ sub_doctrine = {sub} amount = 150 }}
            add_doctrine_cost_reduction = {{ name = nav_cut cost_reduction = 0.5 uses = 1 category = naval_doctrine }}
        """))
        self.assertTrue(check(ctx, parse_text(f"has_grand_doctrine = {grand}")))
        self.assertTrue(check(ctx, parse_text(f"has_subdoctrine_in_track = {track}")))
        self.assertTrue(check(ctx, parse_text(f"has_doctrine = {sub}")))
        self.assertTrue(check(ctx, parse_text(f"has_mastery_level = {{ sub_doctrine = {sub} amount >= 1 }}")))
        self.assertLess(naval_doctrine.cost(w, ger, 100.0), 100.0)

    def test_hull_resources_feed_industry_balance(self):
        w = new_world()
        ger = w.countries["GER"]
        ger.dock_lines = []
        industry.refresh(w)
        base_need = dict(ger.eco["needed"])
        ger.dock_lines = [{"item": "ship_hull_heavy", "model": "ship_hull_heavy_1",
                           "modules": None, "factories": 5, "efficiency": 0.5, "progress": 0.0}]
        hull_req = navy.hull_resources(w, ger)
        self.assertTrue(any(v > 0 for v in hull_req.values()))
        industry.refresh(w)
        for res, amt in hull_req.items():
            self.assertGreaterEqual(ger.eco["needed"][res], base_need.get(res, 0.0) + amt - 1e-6)

    def test_collaboration_increases_occupation_compliance(self):
        w_base = new_world()
        pol_state = next(iter(w_base.owned["POL"]))
        w_base.set_controller(w_base.states[pol_state], "GER")
        w_base.add_war("GER", "POL")
        occupation.weekly(w_base)
        base_com = w_base.occupied[pol_state]["com"]

        w = new_world()
        w.set_controller(w.states[pol_state], "GER")
        w.add_war("GER", "POL")
        operations.state(w)["collaboration"][("GER", "POL")] = 0.45
        occupation.weekly(w)
        self.assertLess(base_com, 5.0)
        self.assertGreater(w.occupied[pol_state]["com"], 40.0)
        self.assertGreater(w.occupied[pol_state]["com"], base_com)

    def test_subjects_troops_commanded_by_overlord_in_theatre(self):
        w = new_world()
        engine = Engine(w)
        engine.start()
        th = engine.theatre
        th._control_map()
        # Verify integrated puppet's troops transfer to overlord's commanded_divisions
        bel = w.countries["BEL"]
        self.assertTrue(bel.divisions)
        w.set_overlord("BEL", "GER", "autonomy_integrated_puppet")
        if subjects.rule(bel, "units_deployed_to_overlord"):
            self.assertEqual(th.commanded_divisions("BEL"), [])
            ger_cmd = th.commanded_divisions("GER")
            self.assertGreaterEqual(len(ger_cmd), len(w.countries["GER"].divisions) + len(bel.divisions))

    def test_optimise_run_evaluates_defensibility_and_accepts_human_profile(self):
        res = optimise.run(({}, 1, dt.date(1936, 1, 10), True, None, "confirmed"))
        self.assertIn("defensibility", res["objective"])
        self.assertIn("min_hold_prob", res["objective"]["defensibility"])
        self.assertIn("defensible", res["objective"]["defensibility"])


if __name__ == "__main__":
    unittest.main()
