"""A subject hands part of its factories to its overlord, by autonomy level."""
import unittest

from hoi import industry
from hoi.setup import new_world


class Subjects(unittest.TestCase):
    def test_reichskommissariat_shares_come_from_the_files(self):
        civ, mil = industry.autonomy_shares("autonomy_reichskommissariat")
        self.assertGreater(civ, 0)
        self.assertGreater(mil, civ)

    def test_factories_move_to_the_overlord(self):
        w = new_world()
        industry.refresh(w)
        germany, belgium = w.countries["GER"], w.countries["BEL"]
        before = germany.eco["civ"] + germany.eco["mil"], belgium.eco["civ"] + belgium.eco["mil"]
        w.set_overlord("BEL", "GER", "autonomy_reichskommissariat")
        industry.refresh(w)
        after = germany.eco["civ"] + germany.eco["mil"], belgium.eco["civ"] + belgium.eco["mil"]
        self.assertGreater(after[0], before[0])
        self.assertEqual(after[0] - before[0], before[1] - after[1])


if __name__ == "__main__":
    unittest.main()
