"""The script interpreter routes doctrine effects and conditions to land or air."""
import copy
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from clausewitz import parse_text
from hoi.setup import new_world
from hoi import air_doctrine, doctrine
from hoi.script import Ctx, check, run


class DoctrineScripts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.w = new_world()
        cls.air = air_doctrine.doctrines(cls.w.c)
        cls.land = doctrine.doctrines(cls.w.c)
        cls.air_sub = next(n for n in sorted(cls.air.subs) if len(cls.air.mastery_needed[n]) >= 2)
        cls.air_grand = next(iter(sorted(cls.air.grand)))
        cls.land_sub = next(n for n in sorted(cls.land.subs) if cls.land.mastery_needed[n])

    def setUp(self):
        self.c = self.w.countries["GER"]
        self.before = copy.deepcopy(self.c.doctrine)
        self.c.doctrine.pop("air", None)
        self.ctx = Ctx(self.w, self.c)

    def tearDown(self):
        self.c.doctrine = self.before

    def apply(self, text):
        run(self.ctx, parse_text(text))

    def condition(self, text):
        return check(self.ctx, parse_text(text))

    def test_air_grand_and_sub_are_visible_to_script_conditions(self):
        self.assertFalse(self.condition(f"has_doctrine = {self.air_sub}"))
        self.apply(f"set_grand_doctrine = {self.air_grand} set_sub_doctrine = {self.air_sub}")
        state = air_doctrine.state(self.c)
        self.assertEqual(state["grand"], self.air_grand)
        self.assertEqual(state["subs"][self.air.track_of[self.air_sub]], self.air_sub)
        for text in (f"has_doctrine = {self.air_grand}", f"has_doctrine = {self.air_sub}",
                     f"has_grand_doctrine = {self.air_grand}",
                     f"has_subdoctrine_in_track = {self.air.track_of[self.air_sub]}"):
            self.assertTrue(self.condition(text), text)
        self.assertFalse(self.condition(f"has_grand_doctrine = {self.air_sub}"))
        self.assertEqual(self.c.doctrine["grand"], self.before["grand"])
        self.assertEqual(self.c.doctrine["subs"], self.before["subs"])

    def test_air_mastery_crosses_real_reward_thresholds_and_invalidates_effects(self):
        self.apply(f"set_sub_doctrine = {self.air_sub}")
        before = air_doctrine.effects(self.w, self.c)
        amount = sum(self.air.mastery_needed[self.air_sub][:2])
        self.apply(f"add_mastery = {{ sub_doctrine = {self.air_sub} amount = {amount} }}")
        self.assertEqual(air_doctrine.state(self.c)["mastery"][self.air_sub], amount)
        self.assertTrue(self.condition(f"has_mastery_level = {{ sub_doctrine = {self.air_sub} amount = 2 }}"))
        self.assertFalse(self.condition(f"has_mastery_level = {{ sub_doctrine = {self.air_sub} amount > 2 }}"))
        self.assertIsNot(air_doctrine.effects(self.w, self.c), before)
        self.assertNotIn(self.air_sub, self.c.doctrine["mastery"])

    def test_air_mastery_condition_before_selection_does_not_create_air_state(self):
        self.assertFalse(self.condition(f"has_mastery_level = {{ sub_doctrine = {self.air_sub} amount = 1 }}"))
        self.assertNotIn("air", self.c.doctrine)

    def test_land_effects_and_conditions_still_use_land_state(self):
        grand = next(iter(sorted(self.land.land)))
        self.apply(f"set_grand_doctrine = {grand} set_sub_doctrine = {self.land_sub}")
        amount = self.land.mastery_needed[self.land_sub][0]
        self.apply(f"add_mastery = {{ sub_doctrine = {self.land_sub} amount = {amount} }}")
        self.assertEqual(self.c.doctrine["grand"]["land"], grand)
        self.assertEqual(self.c.doctrine["subs"][self.land.track_of[self.land_sub]], self.land_sub)
        for text in (f"has_doctrine = {grand}", f"has_doctrine = {self.land_sub}",
                     f"has_grand_doctrine = {grand}",
                     f"has_subdoctrine_in_track = {self.land.track_of[self.land_sub]}",
                     f"has_mastery_level = {{ sub_doctrine = {self.land_sub} amount = 1 }}"):
            self.assertTrue(self.condition(text), text)
        self.assertNotIn("air", self.c.doctrine)

    def test_unknown_doctrine_identifiers_do_not_mutate_either_domain(self):
        before = copy.deepcopy(self.c.doctrine)
        self.apply("set_grand_doctrine = unknown_doctrine set_sub_doctrine = unknown_doctrine "
                   "add_mastery = { sub_doctrine = unknown_doctrine amount = 100 }")
        self.assertEqual(self.c.doctrine, before)


if __name__ == "__main__":
    unittest.main()
