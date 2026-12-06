"""Tests for early simulation stop once ENG, SOV, and all active enemy majors capitulate."""
import datetime as dt
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from hoi import fast_sim, optimise
from hoi.player import DEFAULT

WON = (("1942-05-01", "ENG", "GER"), ("1944-06-01", "SOV", "GER"))


class EarlyVictoryStopTests(unittest.TestCase):
    def test_campaign_objective_marks_early_victory_complete_only_when_enabled(self):
        early_off = optimise.campaign_objective(WON, True, optimise.DEADLINE, observed_until=dt.date(1944, 6, 1))
        self.assertTrue(early_off["won"])
        self.assertFalse(early_off["complete"])
        self.assertFalse(early_off["ended_early_on_majors_defeated"])

        early_on = optimise.campaign_objective(
            WON, True, optimise.DEADLINE, observed_until=dt.date(1944, 6, 1), early_victory=True,
        )
        self.assertTrue(early_on["won"])
        self.assertTrue(early_on["complete"])
        self.assertTrue(early_on["ended_early_on_majors_defeated"])
        score = optimise.score([dict(
            seed=1, mode="historical", historical=True, end=str(optimise.DEADLINE),
            objective=early_on, costs=dict(german_casualties=100.0, industrial_factory_days=200.0),
        )])
        self.assertEqual(score[0], 1.0)

    def test_fast_sim_stops_early_after_majors_defeat(self):
        strat = dict(DEFAULT, economy="growth", civ_until="1937-04-01", refineries=10, air_share=0.5, armor_share=0.25)
        res = fast_sim.run_fast((strat, 1, optimise.DEADLINE, False))
        self.assertTrue(res["objective"]["complete"])
        if res["objective"]["won"]:
            self.assertTrue(res["objective"]["ended_early_on_majors_defeated"])
            self.assertLess(res["observed_until"], str(optimise.DEADLINE))
        self.assertEqual(optimise.score([res])[0], 1.0 if res["objective"]["won"] else 0.0)


if __name__ == "__main__":
    unittest.main()
