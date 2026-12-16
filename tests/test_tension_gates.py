"""Tension gates (specials.tension_gate) on war declaration, guarantees, factions, volunteers; script constants; basic research."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from clausewitz import parse_text
from hoi import effects_economy as eco, justify, majors, research
from hoi.engine import Engine
from hoi.script import Ctx
from hoi.setup import new_world
from hoi.world import Settings


class TensionGates(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.w = new_world(Settings(seed=1))

    def setUp(self):
        self.t = self.w.tension

    def tearDown(self):
        self.w.tension = self.t

    def test_justify_refusal(self):
        w = self.w
        w.aggressors.add("GER")
        try:
            w.tension = 0.0
            self.assertIn("tension mondiale", justify.refusal(w, "ENG", "GER") or "")
            w.tension = 100.0
            self.assertNotIn("tension mondiale", justify.refusal(w, "ENG", "GER") or "")
        finally:
            w.aggressors.discard("GER")

    def test_guarantee(self):
        w = self.w
        e = Engine(w)
        c = w.countries["FRA"]
        c.political_power = 1000
        c.guarantees.discard("BEL")
        w.tension = 11.0                      # over the AI minimum, under the 0.25 the democracy wants
        self.assertFalse(e.may_guarantee(c, "BEL"))
        w.tension = 30.0
        self.assertTrue(e.may_guarantee(c, "BEL"))

    def test_join_faction(self):
        w = self.w
        if w.countries["USA"].faction:
            w.leave_faction("USA")
        w.tension = 0.0
        w.join_faction("USA", "ENG")
        self.assertIsNone(w.countries["USA"].faction)
        w.join_faction("USA", "ENG", scripted=True)          # focus and event effects ignore the tension rule
        self.assertIsNotNone(w.countries["USA"].faction)
        w.leave_faction("USA")
        w.tension = 150.0
        w.join_faction("USA", "ENG")
        self.assertEqual(w.countries["USA"].faction, w.countries["ENG"].faction)
        w.leave_faction("USA")

    def test_start_matches_recorded_game(self):
        """Values of 1 January 1936 in output/hoi4_telemetry_1936_1943_run1.log."""
        from hoi import modifiers
        for tag, support in (("GER", 0.35), ("FRA", 0.10), ("ENG", 0.15), ("SOV", 0.40), ("USA", 0.05)):
            self.assertAlmostEqual(modifiers.war_support(self.w, self.w.countries[tag]), support, places=3)
        for tag, stability in (("GER", 0.81), ("FRA", 0.496)):
            self.assertAlmostEqual(modifiers.stability(self.w, self.w.countries[tag]), stability, places=2)

    def test_volunteers(self):
        w = self.w
        c = w.countries["USA"]
        w.tension = 0.0
        self.assertFalse(majors.can_send_volunteers(w, "USA", "FRA"))
        from hoi import specials
        self.assertIsNotNone(specials.tension_gate(w, "USA", "send_volunteers"))

    def test_constant_prefix(self):
        w = self.w
        ctx = Ctx(w, w.countries["GER"])
        self.assertEqual(eco._num(ctx, "constant:sp_progress.gain.medium"), 0.1)
        self.assertEqual(eco._num(ctx, "constant:no.such.key", 7.0), 7.0)
        self.assertEqual(eco._num(ctx, "0.5"), 0.5)

    def test_basic_research_bonus_read(self):
        w = self.w
        c = w.countries["GER"]
        c.research = []
        name = next(iter(research.available(w, c)))
        from hoi import projects
        saved = projects.basic_research_bonus
        projects.basic_research_bonus = lambda w, c, specs: 0.25
        try:
            research.start(w, c, name)
            self.assertGreaterEqual(c.research[-1]["bonus"], 0.25)
        finally:
            projects.basic_research_bonus = saved
            c.research = []


if __name__ == "__main__":
    unittest.main()
