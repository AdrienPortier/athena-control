"""Tests for per-equipment production weights, dockyard construction, and Panzer template upgrade."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from hoi import fast_sim, optimise
from hoi.ai import AI
from hoi.optimizer import default_german_space
from hoi.player import DEFAULT, Player
from hoi.setup import new_world
from hoi.world import Settings


class GranularProductionTests(unittest.TestCase):
    def test_zero_medium_bombers_and_upgrade_panzer_to_medium(self):
        w = new_world(Settings(historical=True, player="GER", seed=1))
        ger = w.countries["GER"]
        ger.eco = dict(civ=40, mil=40, dock=10)
        strat = dict(
            DEFAULT,
            upgrade_panzer_to_medium=True,
            dockyards_build=4,
            production_weights={
                "small_plane_airframe": 0.35,
                "small_plane_cas_airframe": 0.15,
                "medium_plane_airframe": 0.0,
                "medium_tank_chassis": 0.25,
                "light_tank_chassis": 0.0,
                "infantry_equipment": 0.15,
                "artillery_equipment": 0.05,
                "support_equipment": 0.05,
            },
        )
        p = Player(AI(w), strat)
        # Before basic_medium_tank_chassis is researched, Panzer-Division stays light_armor
        # and medium_tank_chassis redirects to light_tank_chassis
        alloc_early = p.choose_production(w, ger)
        self.assertEqual(alloc_early.get("medium_plane_airframe", 0), 0)
        self.assertGreater(alloc_early.get("small_plane_airframe", 0), 0)
        self.assertIn("light_armor", ger.templates["Panzer-Division"]["battalions"])

        # Unlock basic medium tank -> template upgrades to medium_armor and production flips to medium_tank_chassis
        ger.techs.add("basic_medium_tank_chassis")
        alloc_mid = p.choose_production(w, ger)
        self.assertIn("medium_armor", ger.templates["Panzer-Division"]["battalions"])
        self.assertNotIn("light_armor", ger.templates["Panzer-Division"]["battalions"])
        self.assertGreater(alloc_mid.get("medium_tank_chassis", 0), 0)
        self.assertEqual(alloc_mid.get("light_tank_chassis", 0), 0)
        self.assertEqual(alloc_mid.get("medium_plane_airframe", 0), 0)

    def test_granular_search_space_and_fast_sim(self):
        sp = default_german_space(allow_manual_justify=True)
        names = [param.name for param in sp.params]
        for expected in ("prod_fighter", "prod_cas", "prod_tac", "prod_medium_tank", "prod_light_tank",
                         "dockyards_build", "upgrade_panzer_to_medium", "early_justify_target"):
            self.assertIn(expected, names)
        res = fast_sim.run_fast((dict(DEFAULT, upgrade_panzer_to_medium=True, dockyards_build=3,
                                      production_weights={"small_plane_airframe": 0.4, "medium_tank_chassis": 0.3,
                                                          "infantry_equipment": 0.3}),
                                 1, optimise.DEADLINE, True))
        self.assertTrue(res["objective"]["complete"])


if __name__ == "__main__":
    unittest.main()
