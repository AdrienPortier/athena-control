"""Tests for standalone interactive HTML campaign viewer (`hoi/viewer.py`)."""
import json
import os
import tempfile
import unittest

from hoi import viewer


class ViewerTests(unittest.TestCase):
    def test_build_viewer_data_and_render_html(self):
        with tempfile.TemporaryDirectory() as tmp:
            artifact = {
                "schema": "hoi4_campaign_search",
                "version": 1,
                "mode": "historical",
                "best": {"economy": "growth", "civ_until": "1937-07-01"},
                "best_summary": {"victory_frequency": 1.0, "wilson_95": [0.4, 1.0]},
                "results": {
                    '{"civ_until": "1937-07-01", "economy": "growth"}': [{
                        "seed": 1,
                        "mode": "historical",
                        "end": "1948-01-01",
                        "observed_until": "1948-01-01",
                        "objective": {
                            "won": True,
                            "survived": True,
                            "victory_date": "1944-06-01",
                            "target_capitulations": {"ENG": "1941-05-01", "SOV": "1944-06-01"},
                            "defensibility": {"defensible": True, "min_hold_prob": 0.96},
                        },
                        "costs": {"german_casualties": 500000.0, "industrial_factory_days": 120000.0},
                        "capitulations": [{"date": "1941-05-01", "loser": "ENG", "victor": "GER"}],
                        "focuses": [["1936-03-11", "GER_prioritize_economic_growth"]],
                        "series": [
                            {"date": "1936-02-01", "civ": 32, "mil": 28, "consumer": 8, "fuel": 12000.0,
                             "divisions": 36, "german_casualties": 0.0, "industrial_factory_days": 840.0},
                            {"date": "1944-06-01", "civ": 80, "mil": 140, "consumer": 22, "fuel": 45000.0,
                             "divisions": 180, "german_casualties": 500000.0, "industrial_factory_days": 120000.0},
                        ],
                    }],
                },
            }
            with open(os.path.join(tmp, "optimisation_historical.json"), "w", encoding="utf-8") as fh:
                json.dump(artifact, fh)
            dossier = {
                "ablation": [{"param": "economy", "with_value": "growth", "without_value": "ai", "verdict": "rentable"}],
                "branch_tree": {"common_prefix": [], "branch_points": []},
                "trajectories": [],
            }
            with open(os.path.join(tmp, "dossier_allemagne_historical.json"), "w", encoding="utf-8") as fh:
                json.dump(dossier, fh)

            out_html = os.path.join(tmp, "viewer.html")
            written = viewer.generate_viewer(out_html, output_dir=tmp)
            self.assertEqual(written, out_html)
            with open(out_html, encoding="utf-8") as fh:
                html_text = fh.read()
            self.assertIn("HOI4 Simulateur", html_text)
            self.assertIn("GER_prioritize_economic_growth", html_text)
            self.assertIn("timeSlider", html_text)
            self.assertIn("rentable", html_text)
            self.assertNotIn("__PAYLOAD__", html_text)


if __name__ == "__main__":
    unittest.main()
