"""Lot 1: the mechanics of the peacetime world."""
import datetime as dt
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from clausewitz import parse_text                      # noqa: E402
from hoi import focus                                  # noqa: E402
from hoi.engine import Engine                          # noqa: E402
from hoi.script import Ctx, run                        # noqa: E402
from hoi.setup import new_world                        # noqa: E402
from hoi.world import Settings                         # noqa: E402


def engine(**settings):
    w = new_world(Settings(**settings))
    e = Engine(w)
    e.start()
    return w, e


class Focuses(unittest.TestCase):
    def setUp(self):
        self.w = new_world()
        self.ger = self.w.countries["GER"]

    def test_duration_is_cost_times_seven_days(self):
        self.assertEqual(focus.duration(self.w, self.ger, "GER_remilitarize_the_rhineland"), 35)

    def test_prerequisites_and_exclusions(self):
        names = focus.available(self.w, self.ger)
        self.assertIn("GER_remilitarize_the_rhineland", names)
        self.assertNotIn("GER_anschluss", names)

    def test_completion_after_its_duration_and_saved_days(self):
        for _ in range(30):                      # idle days are saved, ten at most
            focus.daily(self.w, self.ger)
        focus.start(self.w, self.ger, "GER_remilitarize_the_rhineland")
        days = 0
        while self.ger.focus:
            focus.daily(self.w, self.ger)
            days += 1
        self.assertEqual(days, 25)
        self.assertIn("GER_remilitarize_the_rhineland", self.ger.done)


class Peace(unittest.TestCase):
    def test_four_months(self):
        w, e = engine(seed=3)
        e.run_until(dt.date(1936, 5, 1))
        ger = w.countries["GER"]
        self.assertIn("GER_remilitarize_the_rhineland", ger.done)       # the historical plan's order
        self.assertGreater(ger.political_power, 0)
        self.assertTrue(w.at_war("ITA", "ETH"))
        self.assertTrue(any(r[2] == "event" for r in w.journal.rows))

    def test_same_seed_same_world(self):
        rows = []
        for _ in range(2):
            w, e = engine(seed=5, historical=False)
            e.run_until(dt.date(1936, 3, 1))
            rows.append(w.journal.rows)
        self.assertEqual(rows[0], rows[1])

    def test_non_historical_draws_depend_on_the_seed(self):
        seen = set()
        for seed in range(6):
            w, _ = engine(seed=seed, historical=False)
            seen.add(tuple(sorted(f for t in ("ITA", "JAP", "SOV", "ENG", "FRA", "USA")
                                  for f in w.countries[t].flags if "RANDOM" in f)))
        self.assertGreater(len(seen), 1)
        w, _ = engine(seed=0)
        self.assertFalse([f for f in w.countries["ITA"].flags if "AI_RANDOM" in f])

    def test_democracy_guarantees_only_under_tension(self):
        w, e = engine()
        eng = w.countries["ENG"]
        eng.political_power = 500
        self.assertFalse(e.may_guarantee(eng, "POL"))
        w.tension = 40
        self.assertTrue(e.may_guarantee(eng, "POL"))
        ger = w.countries["GER"]
        ger.political_power = 500
        self.assertFalse(e.may_guarantee(ger, "POL"))        # fascism: same ideology only

    def test_war_declaration_raises_tension(self):
        w, _ = engine()
        run(Ctx(w, "GER"), parse_text("declare_war_on = { target = POL type = annex_everything }"))
        self.assertTrue(w.at_war("GER", "POL"))
        self.assertGreater(w.tension, 10)


if __name__ == "__main__":
    unittest.main()
