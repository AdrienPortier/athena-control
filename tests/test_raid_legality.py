"""Raid launch gates must establish every scripted condition, including category gates."""
import os
import sys
import unittest
from types import SimpleNamespace
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from clausewitz import parse_text
from hoi import air
from hoi.setup import new_world


class RaidLegality(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.w = new_world()

    def can_launch(self, gate, condition):
        raid = SimpleNamespace(category="test_raids", allowed=[], available=[], launchable=[],
                               essential={}, requirements=[])
        category = []
        if gate == "category":
            category = [("available", "=", condition)]
        else:
            setattr(raid, gate, condition)
        subject = air.AirWar.__new__(air.AirWar)
        subject.w = self.w
        with mock.patch.object(air, "raid_types", return_value={"test": raid}), \
             mock.patch.object(air, "raid_categories", return_value={"test_raids": category}):
            return subject.raid_can_launch("GER", "test", "POL")

    def test_true_conditions_allow_each_gate(self):
        for gate in ("category", "allowed", "available", "launchable"):
            with self.subTest(gate=gate):
                self.assertEqual(self.can_launch(gate, parse_text("always = yes")), (True, "ok"))

    def test_false_conditions_reject_each_gate(self):
        for gate in ("category", "allowed", "available", "launchable"):
            with self.subTest(gate=gate):
                self.assertEqual(self.can_launch(gate, parse_text("always = no")), (False, gate))

    def test_unknown_conditions_reject_each_gate_and_remain_recorded(self):
        key = "unimplemented_raid_legality_test_condition"
        for gate in ("category", "allowed", "available", "launchable"):
            with self.subTest(gate=gate):
                before = self.w.unknown_triggers[key]
                self.assertEqual(self.can_launch(gate, parse_text(f"{key} = yes")), (False, gate))
                self.assertEqual(self.w.unknown_triggers[key], before + 1)


if __name__ == "__main__":
    unittest.main()
