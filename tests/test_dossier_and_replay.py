"""Tests for hoi.dossier: action extraction, branch tree, dossier export, and bit-for-bit replay."""
import copy
import datetime as dt
import json
from pathlib import Path
import tempfile
import unittest

from hoi import dossier
from hoi.ai import AI
from hoi.engine import Engine
from hoi.player import DEFAULT, Player
from hoi.setup import new_world
from hoi.world import Settings


class DossierAndReplayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.end = dt.date(1936, 1, 25)
        cls.seed = 1
        cls.strategy = dict(
            DEFAULT,
            economy="growth",
            civ_until="1937-07-01",
            air_share=0.25,
            armor_share=0.20,
        )
        cls.world = new_world(Settings(seed=cls.seed, historical=True, player="GER"))
        cls.ai = AI(cls.world)
        cls.engine = Engine(cls.world, cls.ai, {"GER": Player(cls.ai, cls.strategy)})
        cls.engine.start()
        cls.engine.run_until(cls.end)
        cls.original_snap = dossier.snapshot_state(cls.engine, tag="GER")
        cls.real_actions = dossier.extract_player_actions(cls.world, tag="GER")

    def test_extract_player_actions_from_real_engine_and_involved_diplomacy(self):
        actions = self.real_actions
        self.assertGreater(len(actions), 0)
        dates = [a["date"] for a in actions]
        self.assertEqual(dates, sorted(dates))
        required_keys = {"date", "who", "domain", "action", "target", "detail"}
        for act in actions:
            self.assertEqual(set(act), required_keys)

        # Real 1936-01-01 -> 1936-01-25 run takes GER_prioritize_economic_growth and starts research/construction
        self.assertTrue(
            any(
                a["who"] == "GER"
                and a["domain"] == "focus"
                and a["action"] == "start"
                and a["target"] == "GER_prioritize_economic_growth"
                for a in actions
            )
        )
        self.assertTrue(any(a["who"] == "GER" and a["domain"] == "production" for a in actions))
        self.assertTrue(any(a["who"] == "GER" and a["domain"] == "research" for a in actions))

        # Foreign diplomatic/war events involving GER must be included; unrelated foreign events excluded
        w_copy = copy.copy(self.world)
        w_copy.journal = copy.deepcopy(self.world.journal)
        w_copy.journal.add(dt.date(1936, 1, 10), "ENG", "war", "declare_war", "GER", "test_war")
        w_copy.journal.add(dt.date(1936, 1, 11), "FRA", "diplomacy", "guarantee", "POL", "unrelated")
        w_copy.journal.add(dt.date(1936, 1, 12), "SOV", "peace", "take_state", "64", "from GER")

        filtered = dossier.extract_player_actions(w_copy, tag="GER")
        self.assertTrue(
            any(a["who"] == "ENG" and a["action"] == "declare_war" and a["target"] == "GER" for a in filtered)
        )
        self.assertTrue(
            any(a["who"] == "SOV" and a["domain"] == "peace" and a["detail"] == "from GER" for a in filtered)
        )
        self.assertFalse(
            any(a["who"] == "FRA" and a["target"] == "POL" for a in filtered)
        )

    def test_build_branch_tree_detects_prefix_and_divergences(self):
        trajectories = [
            {
                "seed": 1,
                "mode": "historical",
                "focuses": [
                    ("1936-03-11", "GER_prioritize_economic_growth"),
                    ("1936-05-20", "GER_currency_reforms"),
                    ("1939-09-01", "GER_danzig_or_war"),
                ],
                "capitulations": [{"date": "1940-06-15", "loser": "FRA", "victor": "GER", "credited": True}],
                "objective": {"won": True, "survived": True, "victory_date": "1943-08-01"},
            },
            {
                "seed": 2,
                "mode": "historical",
                "focuses": [
                    ("1936-03-11", "GER_prioritize_economic_growth"),
                    ("1936-05-20", "GER_currency_reforms"),
                    ("1939-09-01", "GER_danzig_or_war"),
                ],
                "capitulations": [],
                "objective": {"won": False, "survived": True, "victory_date": None},
            },
            {
                "seed": 3,
                "mode": "historical",
                "focuses": [
                    ("1936-03-11", "GER_prioritize_economic_growth"),
                    ("1936-05-20", "GER_remilitarize_the_rhineland"),
                ],
                "capitulations": [],
                "objective": {"won": False, "survived": False, "victory_date": None},
            },
        ]

        tree = dossier.build_branch_tree(trajectories, tag="GER")
        self.assertEqual(tree["trajectory_count"], 3)
        self.assertEqual(tree["seeds"], [1, 2, 3])
        self.assertEqual(len(tree["common_prefix"]), 1)
        self.assertEqual(tree["common_prefix"][0]["target"], "GER_prioritize_economic_growth")

        bps = tree["branch_points"]
        self.assertEqual(len(bps), 2)
        self.assertEqual(bps[0]["date"], "1936-05-20")
        self.assertEqual(len(bps[0]["branches"]), 2)
        branches_0 = {b["event"]["target"]: b for b in bps[0]["branches"]}
        self.assertEqual(branches_0["GER_currency_reforms"]["seeds"], [1, 2])
        self.assertEqual(branches_0["GER_currency_reforms"]["outcomes"]["wins"], 1)
        self.assertEqual(branches_0["GER_remilitarize_the_rhineland"]["seeds"], [3])
        self.assertEqual(branches_0["GER_remilitarize_the_rhineland"]["outcomes"]["wins"], 0)

        # Second divergence between seed 1 (FRA capitulation) and seed 2 (<fin>)
        self.assertEqual(bps[1]["date"], "1940-06-15")
        seeds_in_bp1 = sorted(s for br in bps[1]["branches"] for s in br["seeds"])
        self.assertEqual(seeds_in_bp1, [1, 2])

        # Identical trajectories yield 0 branch points
        identical = dossier.build_branch_tree([trajectories[0], copy.deepcopy(trajectories[0])], tag="GER")
        self.assertEqual(identical["branch_points"], [])
        self.assertEqual(len(identical["common_prefix"]), 4)

    def test_export_dossier_and_exact_replay_on_real_engine(self):
        trajectories = [
            {
                "seed": self.seed,
                "mode": "historical",
                "end": str(self.end),
                "observed_until": str(self.end),
                "actions": self.real_actions,
                "focuses": [(str(d), n) for n, d in self.world.countries["GER"].done.items() if d.year > 1935],
                "capitulations": [],
                "objective": {
                    "complete": False,
                    "won": False,
                    "survived": True,
                    "target_capitulations": {},
                    "joint_capitulation_date": None,
                    "victory_date": None,
                },
            },
            {
                "seed": 2,
                "mode": "historical",
                "end": str(self.end),
                "observed_until": str(self.end),
                "actions": self.real_actions[:-1] + [
                    {
                        "date": "1936-01-22",
                        "who": "GER",
                        "domain": "army",
                        "action": "train",
                        "target": "Infanterie-Division",
                        "detail": "",
                    }
                ],
                "capitulations": [],
                "objective": {
                    "complete": False,
                    "won": False,
                    "survived": True,
                    "target_capitulations": {},
                    "joint_capitulation_date": None,
                    "victory_date": None,
                },
            },
        ]
        ablation_rows = [
            {
                "param": "air_share",
                "with_value": 0.25,
                "without_value": None,
                "verdict": "rentable",
                "victory_freq_with": 0.75,
                "victory_freq_without": 0.50,
            },
            {
                "param": "refineries",
                "with_value": 16,
                "without_value": None,
                "verdict": "coûteux",
                "victory_freq_with": 0.25,
                "victory_freq_without": 0.75,
            },
            {
                "param": "silos",
                "with_value": 4,
                "without_value": None,
                "verdict": "indécis",
                "victory_freq_with": 0.75,
                "victory_freq_without": 0.75,
            },
        ]
        held_out = {
            "seeds": [101, 102, 103, 104],
            "summary": {
                "wins": 3,
                "trials": 4,
                "victory_frequency": 0.75,
                "wilson_95": [0.3006, 0.9544],
            },
        }

        with tempfile.TemporaryDirectory() as tmp:
            md_path = Path(tmp) / "dossier.md"
            json_path = Path(tmp) / "dossier.json"
            payload = dossier.export_dossier(
                md_path,
                json_path,
                self.strategy,
                trajectories,
                ablation_rows=ablation_rows,
                held_out=held_out,
                mode="historical",
            )

            self.assertTrue(json_path.is_file())
            self.assertTrue(md_path.is_file())

            loaded_json = json.loads(json_path.read_text(encoding="utf-8"))
            self.assertEqual(loaded_json["schema"], "hoi4_player_dossier")
            self.assertEqual(loaded_json["version"], 1)
            self.assertEqual(loaded_json["mode"], "historical")
            for key in (
                "strategy",
                "held_out",
                "ablation",
                "branch_tree",
                "trajectories",
                "actions_by_seed",
                "limitations",
            ):
                self.assertIn(key, loaded_json)
            self.assertEqual(loaded_json["strategy"], self.strategy)
            self.assertEqual(len(loaded_json["ablation"]), 3)
            self.assertEqual(loaded_json["held_out"]["summary"]["wins"], 3)
            self.assertEqual(len(loaded_json["branch_tree"]["branch_points"]), 1)
            self.assertEqual(loaded_json, payload)

            md_text = md_path.read_text(encoding="utf-8")
            self.assertIn("Wilson", md_text)
            self.assertIn("75.0%", md_text)
            self.assertIn("30.1%", md_text)
            self.assertIn("rentable", md_text)
            self.assertIn("coûteux", md_text)
            self.assertIn("indécis", md_text)
            self.assertIn("Point de divergence 1", md_text)
            self.assertIn("GER_prioritize_economic_growth", md_text)

            # Bit-for-bit replay from the exported JSON dossier on a real Engine
            replayed = dossier.replay_from_dossier(json_path, seed=self.seed, end=self.end)
            self.assertTrue(dossier.verify_replay(self.original_snap, replayed))

            # verify_replay detects exact diffs and raises AssertionError
            perturbed = dict(replayed)
            perturbed["focus"] = "DIFFERENT_FOCUS"
            perturbed["equipment"] = dict(replayed["equipment"], infantry_equipment=-999)
            with self.assertRaises(AssertionError) as ctx:
                dossier.verify_replay(self.original_snap, perturbed)
            msg = str(ctx.exception)
            self.assertIn("focus:", msg)
            self.assertIn("equipment:", msg)

            # Verify dict replay input also matches bit-for-bit (reusing loaded JSON dict)
            # and verify_replay catches journal_rows / divisions diffs cleanly
            perturbed_list = dict(replayed)
            perturbed_list["journal_rows"] = list(replayed["journal_rows"][:-1])
            perturbed_list["divisions"] = list(replayed["divisions"]) + [
                {"template": "Extra", "province": 1, "experience": 0.0, "held": {}}
            ]
            with self.assertRaises(AssertionError) as ctx2:
                dossier.verify_replay(self.original_snap, perturbed_list)
            self.assertIn("journal_rows:", str(ctx2.exception))
            self.assertIn("divisions:", str(ctx2.exception))

    def test_edge_cases_empty_tree_and_minimal_export(self):
        empty_tree = dossier.build_branch_tree([], tag="GER")
        self.assertEqual(empty_tree["trajectory_count"], 0)
        self.assertEqual(empty_tree["common_prefix"], [])
        self.assertEqual(empty_tree["branch_points"], [])
        self.assertIsNone(empty_tree["tree"])

        with tempfile.TemporaryDirectory() as tmp:
            md_path = Path(tmp) / "minimal.md"
            json_path = Path(tmp) / "minimal.json"
            payload = dossier.export_dossier(
                md_path,
                json_path,
                {"economy": "ai"},
                [],
                ablation_rows=None,
                held_out=None,
                mode="non_historical",
            )
            self.assertEqual(payload["mode"], "non_historical")
            self.assertFalse(payload["historical"])
            self.assertIsNone(payload["held_out"])
            self.assertEqual(payload["ablation"], [])
            md_text = md_path.read_text(encoding="utf-8")
            self.assertIn("non historique", md_text)
            self.assertIn("Aucune validation hors échantillon", md_text)
            self.assertIn("Aucune étude d'ablation", md_text)


if __name__ == "__main__":
    unittest.main()
