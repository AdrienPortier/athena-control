"""Calculated candidates have explicit provenance; diagnostics cannot silently replace them."""
import copy
import json
from pathlib import Path
import tempfile
import unittest
from unittest import mock

from hoi import policy
from hoi.engine import Engine
from hoi.optimise import campaign_objective, key, OBJECTIVE
from hoi.player import DEFAULT
from hoi.plots import Follow
from hoi.script import Ctx, check
from hoi.setup import new_world
from clausewitz import parse_text


class SearchArtifact(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.path = Path(self.folder.name) / "policy.json"
        self.strategy = copy.deepcopy(DEFAULT)
        rows = [dict(seed=seed, historical=True, mode="historical", end="1948-01-01",
                     objective=campaign_objective([("1943-01-01", "ENG", "GER"),
                                                   ("1944-01-01", "SOV", "GER")], True),
                     costs=dict(german_casualties=100, industrial_factory_days=1000)) for seed in (1, 2)]
        self.data = dict(schema="hoi4_campaign_search", version=1, mode="historical", historical=True,
                         end="1948-01-01", deadline="1948-01-01", seeds=[1, 2], best=self.strategy,
                         mechanics_fingerprint=policy.mechanics_fingerprint(), objective=OBJECTIVE,
                         game_inputs_fingerprint=policy.game_inputs_fingerprint(),
                         limitations=["synthetic test, not a calculated campaign"], results={key(self.strategy): rows})

    def save(self):
        self.path.write_text(json.dumps(self.data), encoding="utf-8")

    def test_complete_comparison_loads_strategy_and_provenance(self):
        self.save()
        loaded = policy.load_search(self.path)
        self.assertEqual(loaded["strategy"], self.strategy)
        self.assertEqual(loaded["info"]["kind"], "searched_candidate")
        self.assertEqual(loaded["info"]["limitations"], self.data["limitations"])

    def test_absence_legacy_mode_and_changed_code_are_rejected(self):
        with self.assertRaises(FileNotFoundError):
            policy.load_search(self.path)
        self.path.write_text('{"best": {}}', encoding="utf-8")
        with self.assertRaises(ValueError):
            policy.load_search(self.path)
        self.save()
        with self.assertRaises(ValueError):
            policy.load_search(self.path, historical=False)
        with mock.patch.object(policy, "mechanics_fingerprint", return_value="changed"):
            with self.assertRaises(ValueError):
                policy.load_search(self.path)
        with mock.patch.object(policy, "game_inputs_fingerprint", return_value="changed"):
            with self.assertRaises(ValueError):
                policy.load_search(self.path)

    def test_short_or_missing_seed_results_cannot_be_used(self):
        self.data["end"] = "1943-12-31"
        self.save()
        with self.assertRaises(ValueError):
            policy.load_search(self.path)
        self.data["end"] = "1948-01-01"
        self.data["results"][key(self.strategy)].pop()
        self.save()
        with self.assertRaises(ValueError):
            policy.load_search(self.path)

    def test_result_with_incomplete_objective_is_rejected(self):
        self.data["results"][key(self.strategy)][0]["objective"]["complete"] = False
        self.save()
        with self.assertRaises(ValueError):
            policy.load_search(self.path)

    def test_follow_does_not_fall_back_to_a_heuristic(self):
        with mock.patch("hoi.plots.new_world") as create:
            with self.assertRaises(FileNotFoundError):
                Follow(policy_path=self.path)
            create.assert_not_called()


class InputFingerprint(unittest.TestCase):
    def test_native_data_changes_and_new_files_change_the_fingerprint(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "common").mkdir()
            rule = root / "common" / "rules.txt"
            rule.write_text("first", encoding="utf-8")
            before = policy.game_inputs_fingerprint(root)
            self.assertEqual(policy.game_inputs_fingerprint(root), before)
            rule.write_text("modified rule", encoding="utf-8")
            after = policy.game_inputs_fingerprint(root)
            self.assertNotEqual(before, after)
            (root / "common" / "extra.txt").write_text("new", encoding="utf-8")
            self.assertNotEqual(after, policy.game_inputs_fingerprint(root))


class PlayerIdentity(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.w = new_world()

    def test_single_player_policy_sets_identity_without_replacing_other_choosers(self):
        self.w.settings.player = None
        chosen = object()
        engine = Engine(self.w, policies={"GER": chosen})
        self.assertEqual(self.w.settings.player, "GER")
        self.assertIs(engine.chooser("GER"), chosen)
        self.assertIs(engine.chooser("FRA"), engine.ai)
        self.assertFalse(check(Ctx(self.w, "GER"), parse_text("is_ai = yes")))
        self.assertTrue(check(Ctx(self.w, "FRA"), parse_text("is_ai = yes")))

    def test_explicit_baseline_is_labelled_and_identified_as_the_player(self):
        with mock.patch("hoi.plots.new_world", return_value=self.w) as create:
            follow = Follow(baseline=True)
        self.assertEqual(create.call_args.args[0].player, "GER")
        self.assertEqual(follow.policy_info["kind"], "heuristic_baseline")
        self.assertTrue(any(row[3] == "heuristic_baseline" for row in follow.w.journal.rows))


if __name__ == "__main__":
    unittest.main()
