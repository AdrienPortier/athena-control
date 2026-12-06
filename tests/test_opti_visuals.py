"""Tests for dedicated optimization visuals: focus/tech path and iterative convergence renders."""
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from hoi import fast_sim, opti_visuals, optimise
from hoi.optimizer import CEMOptimizer, ablation_study, compact_german_space
from hoi.player import DEFAULT


class OptiVisualsTests(unittest.TestCase):
    def test_renders_focus_tech_and_iterative_optimization(self):
        with tempfile.TemporaryDirectory() as tmp:
            space = compact_german_space()
            cem = CEMOptimizer(space, pop_size=4, generations=3, elite_frac=0.5, seed=7)
            res = cem.optimize(
                (1, 2), optimise.DEADLINE, historical=False,
                runner=fast_sim.run_fast, score_fn=optimise.score,
            )
            abl = ablation_study(
                res["best"], DEFAULT, ("economy", "civ_until", "refineries"),
                (1, 2), optimise.DEADLINE, historical=False,
                runner=fast_sim.run_fast, score_fn=optimise.score,
            )
            bkey = optimise.key(res["best"])
            traj = res["results"][bkey][0]
            self.assertTrue(traj.get("techs"), "fast_sim must record dated techs")

            png1 = os.path.join(tmp, "focus_tech.png")
            mp4_1 = os.path.join(tmp, "focus_tech.mp4")
            r1 = opti_visuals.render_tech_focus_path(traj, png1, mp4_1, title="Test Focus & Tech", secs_per_focus=0.1, fps=8)
            self.assertTrue(os.path.isfile(png1) and os.path.getsize(png1) > 10000)
            self.assertTrue(os.path.isfile(mp4_1) and os.path.getsize(mp4_1) > 10000)
            self.assertEqual(r1["techs"], len(traj["techs"]))

            artifact = {
                "mode": "non_historical",
                "historical": False,
                "best": res["best"],
                "best_summary": optimise.summary(res["results"][bkey]),
                "convergence_history": res["convergence_history"],
                "results": res["results"],
            }
            png2 = os.path.join(tmp, "opti_iter.png")
            mp4_2 = os.path.join(tmp, "opti_iter.mp4")
            r2 = opti_visuals.render_iterative_optimization(artifact, png2, mp4_2, ablation_rows=abl, secs_per_gen=0.5)
            self.assertTrue(os.path.isfile(png2) and os.path.getsize(png2) > 10000)
            self.assertTrue(os.path.isfile(mp4_2) and os.path.getsize(mp4_2) > 10000)
            self.assertEqual(r2["iterations"], len(res["results"]))
            self.assertGreaterEqual(r2["total_simulations"], 6)


if __name__ == "__main__":
    unittest.main()
