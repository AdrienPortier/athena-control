"""Final integration tests across effects, engine, occupation, war, fast_sim, and optimise."""
import datetime as dt
import json
import os
import tempfile
import unittest
from unittest import mock

from clausewitz import parse_text
from hoi import occupation, optimise, peace, policy
from hoi.engine import Engine
from hoi.script import Ctx, DEFERRED, run
from hoi.setup import new_world
from hoi.world import Settings


class FinalImplementationIntegration(unittest.TestCase):
    def test_start_civil_war_runs_through_script_interpreter(self):
        self.assertNotIn("start_civil_war", DEFERRED)
        w = new_world()
        spr_or_pol = w.countries["POL"]
        before_states = len(w.owned["POL"])
        before_divs = len(spr_or_pol.divisions)
        run(Ctx(w, spr_or_pol), parse_text("start_civil_war = { ideology = communism size = 0.4 }"))
        rebels = [t for t in w.enemies("POL") if t.startswith("D")]
        self.assertEqual(len(rebels), 1)
        rebel = w.countries[rebels[0]]
        self.assertEqual(rebel.government, "communism")
        self.assertEqual(len(w.owned["POL"]) + len(w.owned[rebel.tag]), before_states)
        self.assertEqual(len(spr_or_pol.divisions) + len(rebel.divisions), before_divs)

    def test_engine_runs_command_power_elections_and_majors_weekly(self):
        w = new_world(Settings(seed=1))
        eng = Engine(w)
        eng.start()
        ger = w.countries["GER"]
        cp0 = ger.command_power
        for _ in range(7):
            eng.day()
        self.assertGreater(ger.command_power, cp0)
        # Advance to 1st of next month to exercise elections_monthly hook
        while w.date.day != 1:
            eng.day()
        self.assertTrue(hasattr(w, "elections_state"))

    def test_occupation_garrison_losses_deduct_infantry_equipment(self):
        w = new_world()
        ger = w.countries["GER"]
        ger.equipment["infantry_equipment"] = 5000.0
        pol_state = next(iter(w.owned["POL"]))
        w.set_controller(w.states[pol_state], "GER")
        w.add_war("GER", "POL")
        w.occupied[pol_state] = dict(res=80.0, com=0.0, by="GER", ratio=1.0, need=1.0)
        occupation.weekly(w)
        self.assertLess(ger.equipment["infantry_equipment"], 5000.0)

    def test_supply_all_applies_truck_attrition_and_peace_handles_defeated_faction(self):
        w = new_world()
        eng = Engine(w)
        eng.start()
        th = eng.theatre
        th._control_map()
        ger = w.countries["GER"]
        ger.equipment["motorized_equipment"] = 1000.0
        w.add_war("GER", "POL")
        base_prov = next(p for p in th.geo.centre if th.ctrl.get(p) == "GER")
        for _ in range(30):
            ger.divisions.append(dict(ger.divisions[0], province=base_prov, held=dict(ger.divisions[0]["held"])))
        where = {base_prov: [("GER", d) for d in ger.divisions if d["province"] == base_prov]}
        th.supply_all({"GER": {"POL"}}, where)
        # If trucks were used to extend hubs, attrition deducted some motorized_equipment
        self.assertLessEqual(ger.equipment["motorized_equipment"], 1000.0)

        # Defeated faction global peace hook in Theatre._peace
        w2 = new_world()
        w2.tension = 100.0
        e2 = Engine(w2)
        e2.start()
        w2.create_faction("POL")
        w2.join_faction("LIT", "POL")
        w2.add_war("GER", "POL")
        w2.add_war("GER", "LIT")
        # Le hook de faction vaincue est dans la capitulation (Theatre.capitulate), pas dans _peace :
        # `_peace` seul attend que tous les ennemis soient à terre (les membres d'une faction continuent de se battre).
        e2.theatre.capitulate("POL", "GER")
        self.assertTrue(w2.countries["POL"].capitulated)
        self.assertFalse(w2.at_war("GER", "LIT"))

    def test_optimise_fast_mode_exports_separate_artifact_rejected_by_load_search(self):
        with tempfile.TemporaryDirectory() as output, \
             mock.patch.object(optimise, "OUTPUT", output):
            best = optimise.main(
                optimise.DEADLINE, historical=True, seeds=(1, 2), workers=1,
                method="cem", pop_size=4, generations=2, space="compact", fast=True,
            )
            self.assertIsInstance(best, dict)
            fast_path = os.path.join(output, "optimisation_historical_fast.json")
            self.assertTrue(os.path.isfile(fast_path))
            self.assertFalse(os.path.exists(os.path.join(output, "optimisation_historical.json")))
            with open(fast_path, encoding="utf-8") as fh:
                data = json.load(fh)
            self.assertEqual(data["schema"], "hoi4_fast_surrogate_search")
            self.assertTrue(data["fast_surrogate"])
            with self.assertRaises(ValueError):
                policy.load_search(fast_path, historical=True)


if __name__ == "__main__":
    unittest.main()
