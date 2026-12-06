"""Networks must affect the player's filtered view, without bypassing its thresholds."""
import unittest

from hoi import intel, view
from hoi.setup import new_world
from hoi.world import Country, State, World


def walk(value):
    yield value
    if hasattr(value, "items"):
        for key, child in value.items():
            yield from walk(key)
            yield from walk(child)
    elif isinstance(value, (tuple, list, set, frozenset)):
        for child in value:
            yield from walk(child)


class IntelViewIntegration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.w = new_world()

    def setUp(self):
        for country in self.w.countries.values():
            country.intel = None

    def foreign(self, observer="GER", target="FRA", levels=None):
        return view.snapshot(self.w, observer, levels)["countries"][target]

    def network(self):
        c = self.w.countries["GER"]
        intel.create_agency(self.w, c)
        intel.create_operative(self.w, c).target = "FRA"
        intel.add_network(c, "FRA", 90)
        intel.weekly(self.w)
        return c

    def test_without_network_the_cipher_base_and_visibility_are_preserved(self):
        known = self.foreign()
        base = view.intel(self.w, "GER", "FRA")
        self.assertEqual(known["intel"], base)
        self.assertEqual(dict(known), dict(view._foreign(self.w, "GER", "FRA", base)))

    def test_a_network_reveals_industry_in_the_default_snapshot(self):
        before = self.foreign()
        self.assertIsNone(before["factories"])
        self.network()
        after = self.foreign()
        self.assertGreater(after["intel"]["civilian"], before["intel"]["civilian"])
        low, high = after["factories"]
        self.assertLessEqual(low, self.w.factories("FRA"))
        self.assertGreaterEqual(high, self.w.factories("FRA"))
        self.assertIsNone(after["focuses"])
        self.assertIsNone(after["current_focus"])

    def test_intelligence_applies_only_to_the_observer_and_target(self):
        self.network()
        self.assertEqual(self.foreign(target="SOV")["intel"], view.intel(self.w, "GER", "SOV"))
        self.assertEqual(self.foreign(observer="FRA", target="GER")["intel"], view.intel(self.w, "FRA", "GER"))

    def test_complete_intelligence_and_explicit_overrides_obey_the_focus_thresholds(self):
        c = self.network()
        target = self.w.countries["FRA"]
        saved = target.focus
        target.focus = "secret_current_focus"
        try:
            intel.add_cypher(c, "FRA", 1.0)
            intel.weekly(self.w)
            self.assertEqual(self.foreign()["current_focus"], target.focus)
            d = self.w.c.defines["NIntel"]
            threshold = d["CIVILIAN_INTEL_NEEDED_TO_SHOW_CURRENT_FOCUS"]
            self.assertIsNone(self.foreign(levels={"FRA": {"civilian": threshold - 0.001}})["current_focus"])
            self.assertEqual(self.foreign(levels={"FRA": {"civilian": threshold}})["current_focus"], target.focus)
        finally:
            target.focus = saved

    def test_hidden_focuses_do_not_leak_and_view_has_no_world_references(self):
        self.network()
        before = self.foreign()
        c = self.w.countries["FRA"]
        saved = c.focus, c.done
        try:
            c.focus, c.done = "hidden", {"other_hidden": self.w.date}
            after = self.foreign()
            self.assertEqual(dict(before), dict(after))
        finally:
            c.focus, c.done = saved
        snapshot = view.snapshot(self.w, "GER")
        self.assertFalse(any(isinstance(x, (World, Country, State)) for x in walk(snapshot)))
        with self.assertRaises(TypeError):
            snapshot["countries"]["FRA"]["current_focus"] = "leak"


if __name__ == "__main__":
    unittest.main()
