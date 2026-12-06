import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from hoi import view
from hoi.engine import Engine
from hoi.setup import new_world
from hoi.world import Country, State, Settings, World


def walk(value):
    yield value
    if hasattr(value, "items"):
        for k, v in value.items():
            yield from walk(k)
            yield from walk(v)
    elif isinstance(value, (list, tuple, set, frozenset)):
        for v in value:
            yield from walk(v)


class View(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.w = new_world(Settings(seed=1))
        Engine(cls.w).start()

    def test_nothing_in_the_view_leads_back_to_the_world(self):
        seen = view.snapshot(self.w, "GER")
        self.assertFalse(any(isinstance(x, (World, Country, State)) for x in walk(seen)))
        with self.assertRaises(TypeError):
            seen["tension"] = 0

    def test_without_intelligence_hidden_things_stay_hidden(self):
        sov = self.w.countries["SOV"]
        before = view.snapshot(self.w, "GER", {"SOV": dict(civilian=0, army=0)})["countries"]["SOV"]
        self.assertIsNone(before["focuses"])
        self.assertIsNone(before["current_focus"])
        self.assertIsNone(before["factories"])
        self.assertIsNone(before["divisions"])
        self.assertIsNone(before["stockpile"])
        kept = sov.done, sov.focus
        sov.done, sov.focus = {"secret": self.w.date}, "another_secret"
        after = view.snapshot(self.w, "GER", {"SOV": dict(civilian=0, army=0)})["countries"]["SOV"]
        sov.done, sov.focus = kept
        self.assertEqual(dict(before), dict(after))

    def test_the_thresholds_of_the_files(self):
        sov = self.w.countries["SOV"]
        at = lambda civ: view.snapshot(self.w, "GER", {"SOV": dict(civilian=civ)})["countries"]["SOV"]
        sov.focus = "x"
        self.assertIsNone(at(0.49)["focuses"])
        self.assertIsNotNone(at(0.5)["focuses"])
        self.assertIsNone(at(0.69)["current_focus"])
        self.assertEqual(at(0.7)["current_focus"], "x")
        sov.focus = None
        exact = self.w.factories("SOV")
        low, high = at(0.2)["factories"]
        self.assertTrue(low < exact < high)
        self.assertEqual(at(0.5)["factories"], (exact, exact))


if __name__ == "__main__":
    unittest.main()
