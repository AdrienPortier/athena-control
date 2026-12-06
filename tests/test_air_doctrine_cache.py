"""Air consumers observe scripted doctrine changes without waiting for the weekly cache reset."""
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from clausewitz import parse_text
from hoi import air, air_doctrine
from hoi.script import Ctx, run
from hoi.setup import new_world


class AirDoctrineCache(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.w = new_world()

    def setUp(self):
        self.ger = self.w.countries["GER"]
        self.ger.doctrine.pop("air", None)
        self.ctx = Ctx(self.w, "GER")
        self.subject = air.AirWar.__new__(air.AirWar)
        self.subject.w = self.w
        self.subject._mods = {}
        self.subject._mods_revision = {}

    def script(self, text):
        run(self.ctx, parse_text(text))

    def test_scripted_grand_doctrine_updates_plain_modifiers_immediately(self):
        before = self.subject.mods("GER")
        date = self.w.date
        self.script("set_grand_doctrine = new_strategic_destruction")
        after = self.subject.mods("GER")
        self.assertAlmostEqual(after["air_escort_efficiency"], before["air_escort_efficiency"] + 0.25)
        self.assertEqual(self.w.date, date)
        national = air.total_modifiers(self.w, self.ger, *air.AIR_MODS)
        doctrine = air_doctrine.effects(self.w, self.ger).plain
        for key in air.AIR_MODS:
            self.assertAlmostEqual(after[key], national.get(key, 0.0) + doctrine.get(key, 0.0), msg=key)

    def test_scripted_mastery_updates_consumed_bonus_without_reset(self):
        definitions = air_doctrine.doctrines(self.w.c)
        sub = next(n for n, track in definitions.track_of.items() if track == "strike_aircraft")
        self.script(f"set_grand_doctrine = new_strategic_destruction set_sub_doctrine = {sub}")
        before = self.subject.mods("GER")
        needed = sum(definitions.mastery_needed[sub])
        self.script(f"add_mastery = {{ sub_doctrine = {sub} amount = {needed} }}")
        after = self.subject.mods("GER")
        self.assertGreater(after["air_nav_efficiency"], before["air_nav_efficiency"])
        self.assertGreater(after["army_bonus_air_superiority_factor"], before["army_bonus_air_superiority_factor"])

    def test_unchanged_doctrine_keeps_cache_and_national_modifiers(self):
        national = {"air_mission_efficiency": 0.12, "air_escort_efficiency": 0.07}
        with mock.patch.object(air, "total_modifiers", return_value=national) as read:
            before = self.subject.mods("GER")
            self.assertIs(self.subject.mods("GER"), before)
            self.assertEqual(read.call_count, 1)
            self.script("set_grand_doctrine = new_strategic_destruction")
            after = self.subject.mods("GER")
            self.assertIs(self.subject.mods("GER"), after)
            self.assertEqual(read.call_count, 2)
        self.assertEqual(after["air_mission_efficiency"], 0.12)
        self.assertAlmostEqual(after["air_escort_efficiency"], 0.32)

    def test_replaced_state_with_same_revision_cannot_reuse_old_doctrine(self):
        self.script("set_grand_doctrine = new_strategic_destruction")
        before = self.subject.mods("GER")
        revision = air_doctrine.state(self.ger)["rev"]
        self.ger.doctrine.pop("air")
        self.script("set_grand_doctrine = new_battlefield_support")
        self.assertEqual(air_doctrine.state(self.ger)["rev"], revision)
        after = self.subject.mods("GER")
        self.assertNotEqual(before["air_escort_efficiency"], after["air_escort_efficiency"])


if __name__ == "__main__":
    unittest.main()
