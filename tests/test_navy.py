import unittest
from collections import Counter
from hoi import navy


class Navy(unittest.TestCase):
    def test_fleets_load_and_rank(self):
        ger, eng = navy.power(navy.fleet_of("GER")), navy.power(navy.fleet_of("ENG"))
        self.assertGreater(eng[0], 3 * ger[0])
        self.assertGreater(ger[1], 0)

    def test_no_fleet_without_file(self):
        self.assertEqual(sum(navy.fleet_of("XXX").values()), 0)

    def test_power_counts_submarines_apart(self):
        s, u = navy.power(Counter({"ship_hull_submarine_1": 5}))
        self.assertEqual((s, u), (0.0, 5.0))


if __name__ == "__main__":
    unittest.main()
