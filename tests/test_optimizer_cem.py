"""Tests for CEMOptimizer, EvolutionaryOptimizer, SuccessiveHalvingEvaluator, checkpoints, held-out, and ablation."""
import datetime as dt
import json
import os
import tempfile
import unittest
from unittest import mock

from hoi import optimise, policy
from hoi.ai import AI
from hoi.engine import Engine
from hoi.optimizer import (
    CEMOptimizer,
    EvolutionaryOptimizer,
    SuccessiveHalvingEvaluator,
    ablation_study,
    compact_german_space,
    default_german_space,
    load_checkpoint,
    save_checkpoint,
)
from hoi.player import DEFAULT, Player
from hoi.setup import new_world
from hoi.world import Settings


def _synthetic_runner(args):
    """Noisy mixed continuous + discrete + date objective with known optimum:
    economy='growth', growth_after=None, air_share≈0.30, armor_share≈0.25, refineries≈6, civ_until≈1937-07-01.
    """
    strategy, seed, end = args[:3]
    historical = args[3] if len(args) > 3 else True
    air = strategy.get("air_share")
    air = 0.15 if air is None else air
    armor = strategy.get("armor_share")
    armor = 0.05 if armor is None else armor
    refs = strategy.get("refineries")
    refs = 8 if refs is None else refs
    civ_day = (dt.date.fromisoformat(strategy["civ_until"]) - dt.date(1937, 7, 1)).days / 365.0
    eco_bonus = 0.0 if (strategy["economy"] == "growth" and strategy["growth_after"] is None) else 1.2
    loss = (
        eco_bonus
        + 6.0 * (air - 0.30) ** 2
        + 6.0 * (armor - 0.25) ** 2
        + 0.03 * (refs - 6) ** 2
        + 0.8 * civ_day ** 2
    )
    # Seed-dependent common random noise on victory threshold
    noise = ((seed * 37) % 11 - 5) * 0.04
    won = (loss + noise) < 0.35
    events = (("1943-06-01", "ENG", "GER"), ("1944-06-01", "SOV", "GER")) if won else ()
    objective = optimise.campaign_objective(events, True, end)
    casualties = 100000.0 * (1.0 + loss) + seed * 100.0
    industry_days = 50000.0 * (1.0 + loss)
    return dict(
        seed=seed,
        historical=historical,
        mode="historical" if historical else "non_historical",
        end=str(end),
        observed_until=str(end),
        objective=objective,
        costs=dict(german_casualties=casualties, industrial_factory_days=industry_days),
    )


class OptimizerTests(unittest.TestCase):
    def test_search_spaces_round_trip_and_validate(self):
        for builder in (compact_german_space, default_german_space):
            space = builder()
            encoded = space.encode(DEFAULT)
            decoded = space.decode(encoded)
            self.assertIsInstance(Player(None, decoded), Player)
            # Non-growth economy clears growth_after
            encoded["economy"] = "ai"
            encoded["growth_after"] = "GER_remilitarize_the_rhineland"
            self.assertIsNone(space.decode(encoded)["growth_after"])

    def test_cem_and_evo_converge_monotonically_on_noisy_mixed_benchmark(self):
        space = compact_german_space()
        seeds = (1, 2, 3, 4)
        base_res = [_synthetic_runner((dict(DEFAULT), s, optimise.DEADLINE, True)) for s in seeds]
        base_score = optimise.score(base_res)

        cem = CEMOptimizer(space, pop_size=12, generations=5, elite_frac=0.3, seed=7)
        cem_res = cem.optimize(seeds, optimise.DEADLINE, runner=_synthetic_runner, score_fn=optimise.score)
        self.assertGreater(cem_res["score"], base_score)
        self.assertEqual(cem_res["best"]["economy"], "growth")
        self.assertIsNone(cem_res["best"]["growth_after"])
        hist_scores = [tuple(row["best_score"]) for row in cem_res["convergence_history"]]
        self.assertEqual(hist_scores, sorted(hist_scores))
        self.assertGreaterEqual(cem_res["score"][0], 0.75)

        evo = EvolutionaryOptimizer(space, pop_size=12, generations=5, elite_frac=0.25, seed=7)
        evo_res = evo.optimize(seeds, optimise.DEADLINE, runner=_synthetic_runner, score_fn=optimise.score)
        self.assertGreater(evo_res["score"], base_score)
        self.assertGreaterEqual(evo_res["score"][0], 0.75)

    def test_successive_halving_saves_simulations_and_keeps_best(self):
        space = compact_german_space()
        rng = __import__("random").Random(11)
        cands = [space.decode(space.sample_uniform(rng)) for _ in range(7)]
        near_opt = space.decode({
            "economy": "growth", "growth_after": None, "civ_until": 395.0,
            "refineries": 6, "air_share": 0.30, "armor_share": 0.25, "ussr_date": -100.0,
        })
        cands.append(near_opt)
        seeds = (1, 2, 3, 4)
        racer = SuccessiveHalvingEvaluator(halving_factor=2)
        ranked, full_by_key = racer.evaluate(
            cands, seeds, optimise.DEADLINE, True, _synthetic_runner, optimise.score
        )
        total_evals = sum(len(v) for v in full_by_key.values())
        self.assertLess(len(full_by_key), len(cands))  # some eliminated early
        self.assertEqual(ranked[0][2], near_opt)
        self.assertGreater(total_evals, 0)

    def test_ablation_study_classifies_profitable_costly_and_indecisive(self):
        best = dict(DEFAULT, economy="growth", air_share=0.30, armor_share=0.25, refineries=6, silos=4)
        baseline = dict(DEFAULT, economy="ai", air_share=0.05, armor_share=0.25, refineries=0, silos=0)
        # Note: _synthetic_runner ignores silos -> indécis; air_share=0.30 vs 0.05 -> rentable;
        # make a custom candidate where refineries=16 is worse than baseline refineries=8 -> coûteux
        tested = dict(best, refineries=16)
        base_with_8 = dict(baseline, refineries=8)
        rows = {
            r["param"]: r for r in ablation_study(
                tested, base_with_8, ("air_share", "armor_share", "refineries", "silos"),
                (1, 2, 3), optimise.DEADLINE, runner=_synthetic_runner, score_fn=optimise.score,
            )
        }
        self.assertEqual(rows["air_share"]["verdict"], "rentable")
        self.assertEqual(rows["armor_share"]["verdict"], "indécis")
        self.assertEqual(rows["refineries"]["verdict"], "coûteux")
        self.assertEqual(rows["silos"]["verdict"], "indécis")

    def test_checkpoint_save_and_load_reproduces_continuous_engine_run(self):
        strategy = {"economy": "growth", "civ_until": "1937-07-01", "air_share": 0.25}
        w1 = new_world(Settings(seed=1, historical=True, player="GER"))
        ai1 = AI(w1)
        e1 = Engine(w1, ai1, {"GER": Player(ai1, strategy)})
        e1.start()
        e1.run_until(dt.date(1936, 1, 20))

        w2 = new_world(Settings(seed=1, historical=True, player="GER"))
        ai2 = AI(w2)
        e2 = Engine(w2, ai2, {"GER": Player(ai2, strategy)})
        e2.start()
        e2.run_until(dt.date(1936, 1, 10))
        with tempfile.TemporaryDirectory() as tmp:
            ckpt = os.path.join(tmp, "mid.ckpt")
            save_checkpoint(e2, ckpt)
            e2_resumed = load_checkpoint(ckpt, strategy=strategy)
            e2_resumed.run_until(dt.date(1936, 1, 20))

        g1, g2 = e1.w.countries["GER"], e2_resumed.w.countries["GER"]
        self.assertEqual(e1.w.date, e2_resumed.w.date)
        self.assertAlmostEqual(g1.political_power, g2.political_power, delta=1e-9)
        self.assertEqual(g1.done, g2.done)
        self.assertEqual(g1.focus, g2.focus)
        self.assertEqual(g1.techs, g2.techs)
        self.assertEqual(len(g1.divisions), len(g2.divisions))
        self.assertEqual(g1.equipment, g2.equipment)
        self.assertEqual(e1.w.journal.rows, e2_resumed.w.journal.rows)

    def test_optimise_cem_export_with_held_out_loads_with_policy_load_search(self):
        with tempfile.TemporaryDirectory() as output, \
             mock.patch.object(optimise, "OUTPUT", output):
            best = optimise.main(
                optimise.DEADLINE, historical=True, seeds=(1, 2, 3), workers=1,
                method="cem", pop_size=6, generations=3, elite_frac=0.4,
                val_seeds=(10, 11), racing=True, space="compact", search_seed=5,
                runner=_synthetic_runner,
            )
            path = os.path.join(output, "optimisation_historical.json")
            with open(path, encoding="utf-8") as fh:
                artifact = json.load(fh)
            self.assertEqual(artifact["method"], "cem")
            self.assertTrue(artifact["held_out_validated"])
            self.assertEqual(artifact["held_out_seeds"], [10, 11])
            self.assertEqual(artifact["held_out_summary"]["trials"], 2)
            loaded = policy.load_search(path, historical=True)
            self.assertEqual(loaded["strategy"], best)


if __name__ == "__main__":
    unittest.main()
