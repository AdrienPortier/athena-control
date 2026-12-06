"""Air doctrine cost reductions, temporary mastery bonuses, and land non-regression."""
import datetime as dt
import unittest

from clausewitz import parse_text
from hoi import air_doctrine, doctrine
from hoi.script import Ctx, run
from hoi.setup import new_world


class AirDoctrineBonuses(unittest.TestCase):
    def setUp(self):
        self.w = new_world()
        self.ger = self.w.countries["GER"]
        self.ctx = Ctx(self.w, self.ger)

    def test_air_doctrine_cost_reduction_is_routed_consumed_and_does_not_affect_land(self):
        base_land = doctrine.cost(self.w, self.ger, 100.0)
        base_air = air_doctrine.cost(self.w, self.ger, 100.0)
        run(self.ctx, parse_text("""
            add_doctrine_cost_reduction = {
                name = test_air_cut
                cost_reduction = 0.5
                uses = 1
                category = air_doctrine
            }
        """))
        self.assertAlmostEqual(doctrine.cost(self.w, self.ger, 100.0), base_land)
        self.assertAlmostEqual(air_doctrine.cost(self.w, self.ger, 100.0), base_air * 0.5, delta=1e-6)
        self.ger.xp["air"] = 500.0
        air_doctrine.state(self.ger)["grand"] = None
        d = air_doctrine.doctrines(self.w.c)
        air_doctrine._buy(self.w, self.ger, d, self.ctx, lambda *a: 1.0)
        self.assertIsNotNone(air_doctrine.state(self.ger)["grand"])
        self.assertAlmostEqual(self.ger.xp["air"], 500.0 - base_air * 0.5, delta=1e-6)
        self.assertAlmostEqual(air_doctrine.cost(self.w, self.ger, 100.0), base_air, delta=1e-6)

    def test_air_mastery_bonus_boosts_gain_and_expires(self):
        self.ger.air["small_plane_airframe"] = 500.0
        air_doctrine.set_grand(self.ger, "new_strategic_destruction")
        sub = next(n for n, t in air_doctrine.doctrines(self.w.c).track_of.items() if t == "fighter_aircraft")
        air_doctrine.set_sub(self.w, self.ger, sub)
        base_gain = air_doctrine.mastery_gain(self.w, self.ger, True)[sub]
        self.assertGreater(base_gain, 0.0)
        run(self.ctx, parse_text("""
            add_mastery_bonus = {
                name = test_fighter_boost
                bonus = 0.5
                days = 10
                track = fighter_aircraft
            }
        """))
        self.assertFalse(self.ger.doctrine.get("bonuses"))
        boosted = air_doctrine.mastery_gain(self.w, self.ger, True)[sub]
        self.assertAlmostEqual(boosted, base_gain * 1.5, delta=1e-9)
        self.w.date += dt.timedelta(days=11)
        air_doctrine.daily(self.w, {"GER"})
        expired = air_doctrine.mastery_gain(self.w, self.ger, True)[sub]
        self.assertAlmostEqual(expired, base_gain, delta=1e-9)

    def test_land_mastery_bonus_and_reduction_still_work(self):
        base_land = doctrine.cost(self.w, self.ger, 100.0)
        run(self.ctx, parse_text("""
            add_doctrine_cost_reduction = {
                name = test_land_cut
                cost_reduction = 0.25
                uses = 1
                category = land_doctrine
            }
            add_mastery_bonus = {
                name = test_land_boost
                bonus = 0.4
                days = 15
                track = armor
            }
        """))
        self.assertAlmostEqual(doctrine.cost(self.w, self.ger, 100.0), base_land * 0.75, delta=1e-6)
        self.assertEqual(len(self.ger.doctrine.get("bonuses", [])), 1)
        self.assertFalse(air_doctrine.state(self.ger).get("bonuses"))


if __name__ == "__main__":
    unittest.main()
