import datetime as dt
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from hoi.trajectories import summarise, wilson


class Summary(unittest.TestCase):
    def test_frequency_median_and_interval(self):
        war = ("GER", "declare_war", "POL")
        worlds = [{war: dt.date(1939, m, 1)} for m in (8, 9, 10)] + [{}]
        (key, count, p, (low, high), first, median, last), = summarise(worlds)
        self.assertEqual((key, count, p, median), (war, 3, 0.75, dt.date(1939, 9, 1)))
        self.assertTrue(low < p < high)

    def test_interval_stays_between_zero_and_one(self):
        self.assertEqual(wilson(0, 10)[0], 0.0)
        self.assertAlmostEqual(wilson(10, 10)[1], 1.0)


if __name__ == "__main__":
    unittest.main()
