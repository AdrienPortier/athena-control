"""The armistice of the La Resistance branch founds a French state in the south."""
import unittest

from hoi.engine import Engine
from hoi.setup import new_world


class Armistice(unittest.TestCase):
    def test_accepting_the_armistice_founds_vichy(self):
        w = new_world()
        engine = Engine(w)
        engine.start()
        engine.fire("GER", "france.14")          # historical AI: only the La Resistance armistice has a weight
        made = [c for t, c in w.countries.items() if t != "FRA" and c.original_tag == "FRA" and w.owned[t]]
        self.assertEqual(len(made), 1)
        vichy = made[0]
        self.assertEqual(vichy.government, "fascism")
        self.assertEqual(vichy.cosmetic, "FRA_VICHY")
        self.assertIn(vichy.capital, w.owned[vichy.tag])
        self.assertIn(26, w.owned[vichy.tag])
        self.assertTrue(w.owned["FRA"])


if __name__ == "__main__":
    unittest.main()
