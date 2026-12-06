"""Campaign ranking uses the real joint event, paired seeds and an exclusive deadline."""
import copy
import datetime as dt
import json
import os
import sys
import tempfile
import unittest
from types import SimpleNamespace
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from hoi import optimise


def result(events=(), *, seed=1, mode="historical", survived=True, end=optimise.DEADLINE,
           losses=0.0, industry=0.0, observed_until=None):
    return dict(seed=seed, mode=mode, historical=mode == "historical", end=str(end),
                objective=optimise.campaign_objective(events, survived, end, observed_until=observed_until),
                costs=dict(german_casualties=losses, industrial_factory_days=industry))


WON = (("1943-01-01", "ENG", "GER"), ("1944-01-01", "SOV", "GER"))


class Objective(unittest.TestCase):
    def test_both_targets_and_survival_are_required_not_small_country_count(self):
        small = [("1942-01-01", tag, "GER") for tag in ("POL", "FRA", "BEL", "HOL", "LUX", "DEN")]
        self.assertFalse(optimise.campaign_objective(small, True)["won"])
        self.assertFalse(optimise.campaign_objective(WON[:1], True)["won"])
        self.assertTrue(optimise.campaign_objective(WON, True)["won"])
        self.assertFalse(optimise.campaign_objective(WON, False)["won"])

    def test_deadline_is_exclusive_and_joint_date_is_later_capitulation(self):
        events = (WON[0], ("1947-12-31", "SOV", "GER"))
        self.assertEqual(optimise.campaign_objective(events, True)["victory_date"], "1947-12-31")
        self.assertFalse(optimise.campaign_objective((WON[0], ("1948-01-01", "SOV", "GER")), True)["won"])
        self.assertTrue(optimise.campaign_objective(events + (("1948-01-01", "GER", "USA"),), True)["won"])
        self.assertFalse(optimise.campaign_objective(events + (("1947-12-31", "GER", "USA"),), True)["won"])

    def test_unrelated_victor_does_not_count_and_allied_credit_is_dated(self):
        events = (WON[0], ("1944-01-01", "SOV", "USA"))
        self.assertFalse(optimise.campaign_objective(events, True)["won"])
        self.assertTrue(optimise.campaign_objective(events, True, friendly_victors=("GER", "USA"))["won"])
        recorded = [dict(date=d, loser=t, victor=v, credited=(t == "ENG")) for d, t, v in events]
        self.assertFalse(optimise.campaign_objective(recorded, True, friendly_victors=("GER", "USA"))["won"])

    def test_short_horizons_and_unfinished_observation_cannot_be_ranked(self):
        early = result(WON, end=dt.date(1945, 1, 1))
        self.assertTrue(early["objective"]["won"])
        with self.assertRaisesRegex(ValueError, "Incomplete"):
            optimise.score([early])
        unfinished = result(WON, observed_until=dt.date(1945, 1, 1))
        with self.assertRaisesRegex(ValueError, "Incomplete"):
            optimise.score([unfinished])
        failed = result(survived=False, observed_until=dt.date(1941, 1, 1))
        self.assertTrue(failed["objective"]["complete"])
        self.assertEqual(optimise.score([failed])[0], 0.0)
        with self.assertRaisesRegex(ValueError, "Incomplete"):
            optimise.score([result(survived=False, end=dt.date(1941, 1, 1))])

    def test_victory_cannot_be_traded_for_lower_losses_or_industry(self):
        expensive_win = result(WON, losses=1e9, industry=1e12)
        cheap_failure = result()
        self.assertGreater(optimise.score([expensive_win]), optimise.score([cheap_failure]))
        self.assertGreater(optimise.score([expensive_win, result(seed=2)]),
                           optimise.score([result(), result(seed=2)]))

    def test_secondary_order_is_date_then_losses_then_factory_days(self):
        early = result(WON, losses=1e6, industry=1e9)
        late = result((WON[0], ("1945-01-01", "SOV", "GER")))
        self.assertGreater(optimise.score([early]), optimise.score([late]))
        self.assertGreater(optimise.score([result(WON, losses=1, industry=100)]),
                           optimise.score([result(WON, losses=2, industry=0)]))
        self.assertGreater(optimise.score([result(WON, losses=1, industry=10)]),
                           optimise.score([result(WON, losses=1, industry=100)]))

    def test_modes_must_not_be_pooled(self):
        with self.assertRaisesRegex(ValueError, "separately"):
            optimise.score([result(WON), result(WON, seed=2, mode="non_historical")])

    def test_incumbent_is_kept_on_tie_or_inferior_production_candidate(self):
        incumbent, retain = {"production": "ai"}, {"production": "retain"}
        done = {optimise.key(incumbent): [result(WON)], optimise.key(retain): [result(WON)]}
        self.assertIs(optimise.select_incumbent(incumbent, [retain, incumbent], done), incumbent)
        done[optimise.key(retain)] = [result()]
        self.assertIs(optimise.select_incumbent(incumbent, [retain], done), incumbent)
        done[optimise.key(retain)] = [result(WON, seed=2)]
        with self.assertRaisesRegex(ValueError, "same distinct seeds"):
            optimise.select_incumbent(incumbent, [retain], done)

    def test_production_candidates_preserve_the_optional_schedule(self):
        best = dict(optimise.DEFAULT, production_schedule={"1940-01-01": {"infantry_equipment": 1}})
        trials = optimise.candidates(best, ("production",))
        self.assertEqual({s["production"] for s in trials}, {"ai", "retain"})
        self.assertTrue(all(s["production_schedule"] == best["production_schedule"] for s in trials))


class RunBoundary(unittest.TestCase):
    def run_world(self, *, disappeared=False):
        country = SimpleNamespace(eco=dict(mil=2, dock=1), lines=[dict(factories=2)],
                                  casualties=0.0, capitulated=False, divisions=[], done={}, fuel=0.0)
        world = SimpleNamespace(date=dt.date(1947, 12, 29), countries={"GER": country},
                                owned={"GER": {1}}, allies=lambda tag: set())
        engine = SimpleNamespace(start=lambda: None, capitulations=[])
        visited = []

        def day():
            world.date += dt.timedelta(days=1)
            visited.append(world.date)
            loser = "ENG" if world.date.day == 30 else "SOV"
            engine.capitulations.append((world.date, loser, "GER"))
            country.casualties += 10
            if disappeared and world.date.day == 31:
                world.owned["GER"] = set()

        engine.day = day
        with mock.patch("hoi.setup.new_world", return_value=world) as setup, \
             mock.patch("hoi.ai.AI", return_value=object()), \
             mock.patch("hoi.player.Player", return_value=object()), \
             mock.patch("hoi.engine.Engine", return_value=engine):
            measured = optimise.run(({}, 19, optimise.DEADLINE, False))
        settings = setup.call_args.args[0]
        self.assertEqual(settings.player, "GER")
        self.assertFalse(settings.historical)
        self.assertEqual(settings.seed, 19)
        self.assertEqual(visited, [dt.date(1947, 12, 30), dt.date(1947, 12, 31)])
        return measured

    def test_run_stops_before_deadline_day_and_exports_real_objective(self):
        measured = self.run_world()
        self.assertTrue(measured["objective"]["complete"])
        self.assertTrue(measured["objective"]["won"])
        self.assertEqual(measured["objective"]["victory_date"], "1947-12-31")
        self.assertEqual(measured["observed_until"], "1948-01-01")
        self.assertEqual(measured["costs"]["german_casualties"], 20)
        self.assertEqual(measured["costs"]["industrial_factory_days"], 6)
        self.assertEqual(optimise.score([measured])[0], 1.0)

    def test_script_annexation_without_capitulation_event_invalidates_survival(self):
        measured = self.run_world(disappeared=True)
        self.assertFalse(measured["objective"]["won"])
        self.assertFalse(measured["objective"]["survived"])


class SearchExport(unittest.TestCase):
    def compare_schedules(self, schedule_wins, *, tie=False):
        class Pool:
            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def map(self, fn, jobs, chunksize=1):
                return [fn(job) for job in jobs]

        schedule = {"1940-01-01": {"infantry_equipment": 1}}
        candidate = {"production_schedule": schedule}

        def fake_run(args):
            strategy, seed, end, historical = args
            scheduled = strategy.get("production_schedule") is not None
            wins = True if tie else (schedule_wins if scheduled else not schedule_wins)
            return result(WON if wins else (), seed=seed, end=end,
                          losses=0.0, industry=0.0 if tie else (1e12 if scheduled else 0.0))

        with tempfile.TemporaryDirectory() as output, \
             mock.patch.object(optimise, "OUTPUT", output), \
             mock.patch.object(optimise, "STAGES", ()), \
             mock.patch.object(optimise.multiprocessing, "Pool", return_value=Pool()), \
             mock.patch.object(optimise, "run", side_effect=fake_run):
            best = optimise.main(seeds=(4, 8), max_passes=1, extra_candidates=[candidate])
            with open(os.path.join(output, "optimisation_historical.json"), encoding="utf-8") as source:
                artifact = json.load(source)
        self.assertEqual(len(artifact["explicit_candidates"]), 1)
        self.assertEqual(artifact["explicit_candidates"][0]["production_schedule"], schedule)
        return best

    def test_explicit_schedule_that_reduces_victory_is_rejected(self):
        self.assertIsNone(self.compare_schedules(False)["production_schedule"])

    def test_explicit_schedule_that_improves_victory_wins_despite_industrial_cost(self):
        self.assertIsNotNone(self.compare_schedules(True)["production_schedule"])

    def test_explicit_schedule_tie_keeps_incumbent(self):
        self.assertIsNone(self.compare_schedules(True, tie=True)["production_schedule"])

    def test_explicit_candidates_are_validated_before_starting_a_worker(self):
        with mock.patch.object(optimise.multiprocessing, "Pool") as pool:
            with self.assertRaises(ValueError):
                optimise.main(extra_candidates=[{"production_schedule": {"bad date": {"infantry_equipment": 1}}}])
            pool.assert_not_called()

    def test_temporary_export_has_mode_objective_limits_and_replayable_strategy(self):
        class Pool:
            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def map(self, fn, jobs, chunksize=1):
                return [fn(job) for job in jobs]

        def fake_run(args):
            strategy, seed, end, historical = args
            return result(WON if strategy["production"] == "ai" else (), seed=seed, end=end,
                          mode="historical" if historical else "non_historical")

        with tempfile.TemporaryDirectory() as output, \
             mock.patch.object(optimise, "OUTPUT", output), \
             mock.patch.object(optimise, "STAGES", (("production",),)), \
             mock.patch.object(optimise.multiprocessing, "Pool", return_value=Pool()), \
             mock.patch.object(optimise, "run", side_effect=fake_run):
            best = optimise.main(historical=False, seeds=(4, 8), max_passes=1)
            with open(os.path.join(output, "optimisation_non_historical.json"), encoding="utf-8") as f:
                artifact = json.load(f)
        self.assertEqual(best["production"], "ai")
        self.assertEqual(artifact["schema"], "hoi4_campaign_search")
        self.assertEqual(artifact["end"], "1948-01-01")
        self.assertEqual(artifact["seeds"], [4, 8])
        self.assertFalse(artifact["historical"])
        self.assertFalse(artifact["held_out_validated"])
        self.assertFalse(artifact["defensibility_evaluated"])
        self.assertEqual(len(artifact["mechanics_fingerprint"]), 64)
        self.assertEqual(artifact["objective"]["targets"], ["ENG", "SOV"])
        self.assertEqual(len(artifact["replay_commands"]), 2)
        self.assertIn("--mode non_historical", artifact["replay_commands"][0])


if __name__ == "__main__":
    unittest.main()
