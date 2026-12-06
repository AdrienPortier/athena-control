"""Ideas that cost political power or move stability every week."""
import unittest

from hoi.engine import Engine
from hoi.modifiers import total
from hoi.setup import new_world


class Upkeep(unittest.TestCase):
    def test_disjointed_government_slows_french_political_power(self):
        w = new_world()
        engine = Engine(w)
        engine.start()
        france = w.countries["FRA"]
        self.assertGreater(total(w, france, "political_power_cost")["political_power_cost"], 0)
        before = france.political_power
        engine._politics(france)
        self.assertLess(france.political_power - before, 2.0 - 0.7)


if __name__ == "__main__":
    unittest.main()
