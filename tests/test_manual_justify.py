"""Tests for non-historical manual war justifications (Player, Engine, Optimizer, FastSim)."""
import datetime as dt
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from hoi import fast_sim, justify
from hoi.ai import AI
from hoi.engine import Engine
from hoi.optimizer import default_german_space
from hoi.player import DEFAULT, Player
from hoi.setup import new_world
from hoi.world import Settings


class ManualJustifyTests(unittest.TestCase):
    def test_player_validation_and_backward_compatibility(self):
        p0 = Player(None)
        self.assertIsNone(p0.strategy["early_justify_target"])
        self.assertIsNone(p0.strategy["early_justify_date"])
        self.assertIsNone(p0.strategy["manual_justifications"])

        p1 = Player(None, {
            "early_justify_target": "HOL",
            "early_justify_date": "1936-02-01",
            "manual_justifications": [{"target": "BEL", "date": "1936-11-01", "declare": False}],
        })
        self.assertEqual(p1.strategy["early_justify_target"], "HOL")
        self.assertEqual(p1.strategy["early_justify_date"], "1936-02-01")
        self.assertEqual(
            p1.strategy["manual_justifications"],
            [{"target": "BEL", "date": "1936-11-01", "declare": False}],
        )

        with self.assertRaises(ValueError):
            Player(None, {"early_justify_target": "hol"})
        with self.assertRaises(ValueError):
            Player(None, {"manual_justifications": [{"target": "POL", "unknown": 1}]})

    def test_engine_starts_and_executes_manual_war_justification(self):
        w = new_world(Settings(historical=False, player="GER", seed=1))
        strategy = dict(
            DEFAULT,
            early_justify_target="HOL",
            early_justify_date="1936-01-10",
            manual_justifications=[{"target": "LUX", "date": "1936-01-12", "declare": False}],
        )
        ai = AI(w)
        policy = Player(ai, strategy)
        engine = Engine(w, ai, policies={"GER": policy})
        engine.start()
        with mock.patch.object(justify, "days", return_value=4):
            engine.run_until(dt.date(1936, 1, 20))
        self.assertTrue(w.at_war("GER", "HOL"))
        self.assertIn("LUX", w.countries["GER"].wargoals)
        self.assertFalse(w.at_war("GER", "LUX"))

    def test_non_historical_search_space_and_fast_sim(self):
        hist_space = default_german_space(allow_manual_justify=False)
        non_hist_space = default_german_space(allow_manual_justify=True)
        self.assertNotIn("early_justify_target", [p.name for p in hist_space.params])
        self.assertIn("early_justify_target", [p.name for p in non_hist_space.params])
        self.assertIn("early_justify_date", [p.name for p in non_hist_space.params])

        early = dict(DEFAULT, early_justify_target="HOL", early_justify_date="1936-02-01")
        res = fast_sim.run_fast((early, 1, dt.date(1940, 1, 1), False))
        self.assertIn("HOL", [c["loser"] for c in res["capitulations"]])
        self.assertIn("series", res)


if __name__ == "__main__":
    unittest.main()
