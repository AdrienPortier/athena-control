import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from hoi import fuel, industry
from hoi.engine import Engine
from hoi.setup import new_world
from hoi.world import Settings


class Fuel(unittest.TestCase):
    def setUp(self):
        self.w = new_world(Settings(seed=1))
        engine = Engine(self.w)
        engine.start()
        self.theatre = engine.theatre
        self.ger = self.w.countries["GER"]
        self.theatre.prepare(self.ger)
        industry.refresh(self.w)
        stats = lambda d: self.theatre.stats(self.ger, d["template"])
        self.tank = next(d for d in self.ger.divisions if stats(d)["fuel"])
        self.foot = next(d for d in self.ger.divisions if not stats(d)["fuel"])

    def test_capacity_silos_and_the_ratio_written_in_the_history(self):
        cap = fuel.capacity(self.w, self.ger)
        self.assertGreater(cap, 250000)
        self.assertAlmostEqual(self.ger.fuel, 0.8 * cap, delta=0.2 * cap)   # set_fuel_ratio = 0.8
        self.ger.fuel = None
        self.assertAlmostEqual(fuel.stock(self.w, self.ger), 0.25 * cap)    # STARTING_FUEL_RATIO

    def test_only_moving_or_fighting_motorised_divisions_burn(self):
        m = self.theatre.military
        stats = self.theatre.stats(self.ger, self.tank["template"])
        self.assertEqual(fuel.burn(m, stats, self.tank), 0.0)
        self.tank["marching"] = True
        marching = fuel.burn(m, stats, self.tank)
        self.tank["fighting"] = True
        self.assertAlmostEqual(fuel.burn(m, stats, self.tank), 2 * marching)
        self.assertEqual(self.theatre.stats(self.ger, self.foot["template"])["fuel"], 0.0)

    def test_an_empty_reserve_slows_and_weakens_tanks_only(self):
        self.ger.fuel = 0.0
        self.tank["fighting"] = self.foot["fighting"] = True
        gain = fuel.gain_per_day(self.w, self.ger)
        for d in self.ger.divisions:
            d["fighting"] = True
        fuel.daily(self.w, self.theatre)
        self.assertGreater(self.ger.fuel_burn, gain)
        self.assertGreater(self.tank["dry"], 0.0)
        self.assertEqual(self.ger.fuel, 0.0)
        q = self.tank["province"]
        strong = self.theatre.array([("GER", dict(self.tank, dry=0.0))], q, True, set())[0]
        weak = self.theatre.array([("GER", dict(self.tank, dry=1.0))], q, True, set())[0]
        self.assertLess(weak[0][3], strong[0][3])

    def test_a_low_reserve_asks_for_oil(self):
        self.ger.fuel, self.ger.fuel_burn = 0.0, 5000.0
        self.assertGreater(fuel.oil_wanted(self.w, self.ger), 0)
        self.ger.fuel = fuel.capacity(self.w, self.ger)
        self.assertEqual(fuel.oil_wanted(self.w, self.ger), 0)


if __name__ == "__main__":
    unittest.main()
