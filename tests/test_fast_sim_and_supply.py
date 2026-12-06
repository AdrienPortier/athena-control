"""Tests for Lot 4.9 (supply optimizations, trains, truck attrition) and Lot 6.4 (fast_sim)."""
import datetime as dt
import heapq
import os
import sys
import time
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from hoi import optimise, supply
from hoi.defensibility import FastSurrogate
from hoi.fast_sim import run_fast, verify_concordance
from hoi.optimizer import CEMOptimizer, compact_german_space
from hoi.player import DEFAULT
from hoi.setup import new_world
from hoi.world import Settings


class _GraphGeo:
    """Synthetic province graph with terrain, rivers, rails, hubs, and distant provinces."""

    def __init__(self):
        # 0..19 linear chain plus branch 2 -> 20 -> 21, and disconnected 99
        self.near = {p: [] for p in range(22)}
        for p in range(19):
            self.near[p].append(p + 1)
            self.near[p + 1].append(p)
        self.near[2].append(20)
        self.near[20].extend([2, 21])
        self.near[21].append(20)
        self.near[99] = []
        self.near = {p: tuple(sorted(q)) for p, q in self.near.items()}

        self.terrain = {p: ("forest" if p % 3 == 1 else "hills" if p % 5 == 0 else "plains") for p in self.near}
        self.categories = {
            "plains": {"supply": 0.0},
            "forest": {"supply": 0.15},
            "hills": {"supply": 0.25},
        }
        self.rivers = {(1, 2): 1, (2, 1): 1, (7, 8): 2, (8, 7): 2}
        # Rail line 0 -> 1 -> 2 -> 3 -> 4 -> 5 -> 6 (level 3)
        self.rails = {
            0: {1: 3},
            1: {0: 3, 2: 3},
            2: {1: 3, 3: 3},
            3: {2: 3, 4: 3},
            4: {3: 3, 5: 3},
            5: {4: 3, 6: 3},
            6: {5: 3},
        }
        self.hubs = {4, 18}  # 4 is rail-connected, 18 is unreachable on rails


def _reference_reach(geo, d, friendly, sources, source, infra, bonus=0.0):
    """Unoptimized reference implementation of supply.Network.reach."""
    kind, flow, _ = sources[source]
    start = d[f"{kind}_STARTING_PENALTY_PER_PROVINCE"]
    added = d[f"{kind}_ADDED_PENALTY_PER_PROVINCE"]
    infra_cut = d["SUPPLY_FLOW_DROP_REDUCTION_AT_MAX_INFRA"]
    river = d["SUPPLY_FLOW_PENALTY_CROSSING_RIVERS"]
    out = {source: flow + bonus}
    steps = {source: 0}
    queue = [(-(flow + bonus), source)]
    while queue:
        value, p = heapq.heappop(queue)
        value = -value
        if value < out[p]:
            continue
        k = steps[p] + 1
        base = (start + added * (k - 1)) * supply.logistic_scale(d, k)
        for q in geo.near.get(p, ()):
            if q not in friendly:
                continue
            terrain = geo.categories.get(geo.terrain[q], {}).get("supply", 0.0)
            crossing = river if (p, q) in geo.rivers else 0.0
            loss = base * (1 + terrain + crossing) * (1 - infra_cut * infra.get(q, 0) / 5)
            left = value - loss
            if left > out.get(q, 0.0):
                out[q] = left
                steps[q] = k
                heapq.heappush(queue, (-left, q))
    return out


def _reference_distribute(geo, d, network, demand, infra, victory_points, trucks):
    """Unoptimized reference implementation of supply.distribute (trains=None)."""
    best = {}
    used = 0.0
    cost = d["SUPPLY_HUB_FULL_MOTORIZATION_TRUCK_COST"]
    for hub in sorted(network.sources):
        reach = _reference_reach(geo, d, network.friendly, network.sources, hub, infra)
        extended = None
        if trucks - used >= cost:
            motorised = _reference_reach(
                geo, d, network.friendly, network.sources, hub, infra, d["SUPPLY_HUB_FULL_MOTORIZATION_BONUS"]
            )
            if any(p in motorised and reach.get(p, 0.0) < demand[p] for p in demand):
                extended = motorised
        if extended is not None:
            used += cost
            reach = extended
        for p in demand:
            flow = reach.get(p, 0.0)
            if flow > best.get(p, (0.0, None))[0]:
                best[p] = (flow, hub)
    load = {}
    for p, (_, hub) in best.items():
        load[hub] = load.get(hub, 0.0) + demand[p]
    out = {}
    for p, wanted in demand.items():
        local = d["SUPPLY_BASE_MULT"] * d["INFRA_TO_SUPPLY"] * infra.get(p, 0)
        if p in victory_points:
            local += d["VP_TO_SUPPLY_BASE"]
        flow, hub = best.get(p, (0.0, None))
        delivered = wanted * min(1.0, flow)
        if hub is not None:
            capacity = network.sources[hub][2]
            if load[hub] > capacity:
                delivered *= capacity / load[hub]
        out[p] = min(1.0, (delivered + local) / wanted) if wanted > 0 else 1.0
    return out, used


class SupplyOptimizationAndTrainsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = new_world(Settings(seed=1)).c.defines["NSupply"]

    def test_distribute_preserves_exact_behavior_when_trains_is_none(self):
        geo = _GraphGeo()
        friendly = set(range(22)) | {99}
        # Include capital at 0, connected rail hub at 4, naval base at 6 & 12, and far hub at 18
        # Also include a distant capital at 15 (unreachable from demand)
        geo.hubs = {4, 18}
        network = supply.Network(geo, self.d, friendly, {0: 50.0, 15: 40.0}, {6: 2, 12: 3})
        demand = {2: 3.0, 5: 4.5, 6: 6.0, 12: 4.0, 21: 2.5}
        infra = {0: 5, 1: 4, 2: 3, 4: 4, 5: 2, 6: 3, 12: 3, 20: 1, 21: 1}
        vps = {2, 12}

        for trucks in (0.0, 60.0, 240.0):
            ref_out, ref_used = _reference_distribute(geo, self.d, network, demand, infra, vps, trucks)
            got_out, got_used = supply.distribute(geo, self.d, network, demand, infra, vps, trucks)
            self.assertEqual(got_used, ref_used)
            self.assertEqual(set(got_out), set(ref_out))
            for p in demand:
                self.assertAlmostEqual(got_out[p], ref_out[p], places=12)

        # Empty demand short-circuits cleanly
        self.assertEqual(supply.distribute(geo, self.d, network, {}, infra, vps, 120.0), ({}, 0.0))

    def test_trains_shortage_scales_non_capital_railway_hubs(self):
        geo = _GraphGeo()
        friendly = set(range(22))
        network = supply.Network(geo, self.d, friendly, {0: 100.0}, {6: 2, 14: 4})
        # Hub 4 is NODE (capacity = 10 + 5*3 = 25 -> needed_trains = 5.0)
        self.assertEqual(network.sources[4][0], "NODE")
        self.assertEqual(network.sources[0][0], "CAPITAL")
        self.assertEqual(network.sources[14][0], "NAVAL_BASE")

        demand = {0: 5.0, 4: 10.0, 14: 5.0}
        infra = {}
        vps = set()

        base_out, _ = supply.distribute(geo, self.d, network, demand, infra, vps, 0.0, trains=None)
        full_out, _ = supply.distribute(geo, self.d, network, demand, infra, vps, 0.0, trains=100.0)
        self.assertEqual(base_out, full_out)
        self.assertEqual(full_out[4], 1.0)

        # Needed trains for hub 4 is 25 / 5 = 5.0; provide 2.5 -> 0.5 delivery from NODE
        half_out, _ = supply.distribute(geo, self.d, network, demand, infra, vps, 0.0, trains=2.5)
        self.assertAlmostEqual(half_out[4], 0.5, places=6)
        self.assertEqual(half_out[0], 1.0)   # CAPITAL unaffected
        self.assertEqual(half_out[14], 1.0)  # NAVAL_BASE unaffected

        zero_out, _ = supply.distribute(geo, self.d, network, demand, infra, vps, 0.0, trains=0.0)
        self.assertAlmostEqual(zero_out[4], 0.0, places=6)
        self.assertEqual(zero_out[0], 1.0)

        # Custom SUPPLY_HUB_TRAIN_COST in defines
        custom_d = dict(self.d, SUPPLY_HUB_TRAIN_COST=10.0)
        # needed_trains = max(1.0, 25 / 10) = 2.5; trains=1.25 -> 0.5 delivery
        custom_out, _ = supply.distribute(geo, custom_d, network, demand, infra, vps, 0.0, trains=1.25)
        self.assertAlmostEqual(custom_out[4], 0.5, places=6)

    def test_truck_attrition(self):
        self.assertAlmostEqual(supply.truck_attrition(120.0), 0.24)
        self.assertAlmostEqual(supply.truck_attrition(120.0, days=10, rate=0.002), 2.4)
        self.assertEqual(supply.truck_attrition(0.0, days=30), 0.0)
        self.assertEqual(supply.truck_attrition(-50.0, days=5), 0.0)


def _surrogate_detailed_runner(args):
    """Deterministic surrogate-based runner returning optimise.run schema for concordance testing."""
    strategy, seed, end = args[:3]
    historical = args[3] if len(args) > 3 else True
    s = dict(DEFAULT, **(strategy or {}))
    score_val = FastSurrogate.score(s)
    # Map higher surrogate strength to earlier victory & fewer casualties
    won = score_val >= 2800.0
    if won:
        months_offset = max(0, min(60, int(round((5200.0 - score_val) / 50.0))))
        vic_year = 1941 + (6 + months_offset) // 12
        vic_month = (6 + months_offset) % 12 + 1
        vic_date = dt.date(min(1947, vic_year), vic_month, 1)
        events = [
            dict(date=str(vic_date - dt.timedelta(days=90)), loser="ENG", victor="GER", credited=True),
            dict(date=str(vic_date), loser="SOV", victor="GER", credited=True),
        ]
    else:
        events = []
    survived = score_val >= 2100.0
    if not survived:
        events.append(dict(date="1944-06-01", loser="GER", victor="SOV", credited=False))
    objective = optimise.campaign_objective(events, survived, end)
    casualties = max(100000.0, 2_500_000.0 * (3500.0 / max(500.0, score_val)))
    ind_days = max(100000.0, 900_000.0 * (3500.0 / max(500.0, score_val)))
    return dict(
        seed=seed,
        historical=historical,
        mode="historical" if historical else "non_historical",
        end=str(end),
        observed_until=str(end),
        objective=objective,
        costs=dict(
            german_casualties=casualties,
            military_factory_days=ind_days * 0.9,
            dockyard_days=ind_days * 0.1,
            industrial_factory_days=ind_days,
        ),
        survived=objective["survived"],
        capitulations=events,
        series=[],
        focuses=[],
    )


class FastSimTests(unittest.TestCase):
    def test_run_fast_speed_and_schema(self):
        strat = dict(
            DEFAULT,
            economy="growth",
            growth_after=None,
            civ_until="1937-07-01",
            refineries=6,
            silos=3,
            air_share=0.28,
            armor_share=0.20,
            ussr_date="1941-06-22",
        )
        t0 = time.perf_counter()
        res = run_fast((strat, 1, optimise.DEADLINE, True, "ignored_ckpt", "ignored_profile"))
        elapsed = time.perf_counter() - t0
        self.assertLess(elapsed, 0.2)

        expected_keys = {
            "seed", "historical", "mode", "end", "observed_until",
            "objective", "costs", "survived", "capitulations", "series", "focuses", "techs",
        }
        self.assertEqual(set(res.keys()), expected_keys)
        self.assertEqual(res["mode"], "historical")
        self.assertTrue(res["objective"]["complete"])
        self.assertTrue(res["survived"])
        self.assertTrue(res["objective"]["won"])
        self.assertGreater(len(res["series"]), 50)
        self.assertGreater(len(res["focuses"]), 3)
        self.assertIn("defensibility", res["objective"])

        # Non-historical mode and short diagnostic horizon
        short_res = run_fast((dict(DEFAULT), 2, dt.date(1940, 1, 1), "non_historical"))
        self.assertEqual(short_res["mode"], "non_historical")
        self.assertFalse(short_res["objective"]["complete"])
        self.assertEqual(short_res["observed_until"], "1940-01-01")

    def test_strategy_differentiation_and_extended_parameters(self):
        strong = dict(
            DEFAULT,
            economy="growth",
            growth_after=None,
            civ_until="1937-07-01",
            refineries=6,
            silos=3,
            production="retain",
            air_share=0.28,
            armor_share=0.20,
            research_priorities={"industry": 2.5, "armor": 2.0, "air": 2.0},
            training_cap_factor=1.25,
            armor_training_weight=1.5,
            law_priorities={"war_economy": 3.0},
            advisors=["hjalmar_schacht"],
            reactive_rules={"civ_switch_tension": 0.45, "ussr_after_france_days": 360, "ussr_min_army_ratio": 0.8},
            production_schedule={"1939-09-01": {"small_plane_airframe": 0.30, "medium_tank_chassis": 0.22, "infantry_equipment": 0.48}},
        )
        weak = dict(
            DEFAULT,
            economy="ai",
            civ_until="1936-02-01",
            refineries=0,
            silos=0,
            air_share=0.05,
            armor_share=0.0,
            ussr_date="1939-10-01",
        )
        seeds = (1, 2, 3)
        strong_score = optimise.score([run_fast((strong, s, optimise.DEADLINE, True)) for s in seeds])
        weak_score = optimise.score([run_fast((weak, s, optimise.DEADLINE, True)) for s in seeds])
        self.assertGreater(strong_score, weak_score)

    def test_cem_optimizer_with_run_fast(self):
        space = compact_german_space()
        seeds = (1, 2, 3)
        t0 = time.perf_counter()
        cem = CEMOptimizer(space, pop_size=8, generations=3, elite_frac=0.35, seed=42)
        out = cem.optimize(seeds, optimise.DEADLINE, runner=run_fast, score_fn=optimise.score)
        elapsed = time.perf_counter() - t0
        self.assertLess(elapsed, 2.0)
        hist = [tuple(row["best_score"]) for row in out["convergence_history"]]
        self.assertEqual(hist, sorted(hist))
        self.assertGreaterEqual(out["score"][0], 1.0)

    def test_verify_concordance(self):
        strategies = [
            dict(DEFAULT, economy="ai", civ_until="1936-02-01", refineries=0, air_share=0.05, armor_share=0.0, ussr_date="1939-10-01"),
            dict(DEFAULT, economy="ai", civ_until="1937-01-01", refineries=2, air_share=0.10, armor_share=0.05, ussr_date="1940-04-01"),
            dict(DEFAULT, economy="ai", civ_until="1937-07-01", refineries=4, air_share=0.16, armor_share=0.10, ussr_date="1941-06-22"),
            dict(DEFAULT, economy="growth", growth_after="GER_remilitarize_the_rhineland", civ_until="1937-07-01", refineries=5, air_share=0.22, armor_share=0.15, ussr_date="1941-06-22"),
            dict(DEFAULT, economy="growth", growth_after=None, civ_until="1937-07-01", refineries=6, air_share=0.28, armor_share=0.20, ussr_date="1941-06-22"),
        ]
        res = verify_concordance(
            strategies, seeds=(1, 2), end=optimise.DEADLINE, detailed_runner=_surrogate_detailed_runner, historical=True, min_rho=0.6
        )
        self.assertEqual(set(res.keys()), {"rho", "concordant", "n", "fast_scores", "detailed_scores"})
        self.assertEqual(res["n"], len(strategies))
        self.assertEqual(len(res["fast_scores"]), len(strategies))
        self.assertEqual(len(res["detailed_scores"]), len(strategies))
        self.assertGreaterEqual(res["rho"], 0.6)
        self.assertTrue(res["concordant"])

        # Inverted detailed runner should fail concordance
        def inverted_runner(args):
            r = _surrogate_detailed_runner(args)
            # Flip win/loss & costs relative to strategy order
            won = args[0]["economy"] == "ai" and args[0]["refineries"] == 0
            events = [dict(date="1942-01-01", loser="ENG", victor="GER", credited=True),
                      dict(date="1942-02-01", loser="SOV", victor="GER", credited=True)] if won else []
            r["objective"] = optimise.campaign_objective(events, True, args[2])
            r["costs"]["german_casualties"] = 1e7 - r["costs"]["german_casualties"]
            return r

        bad = verify_concordance(
            strategies, seeds=(1,), end=optimise.DEADLINE, detailed_runner=inverted_runner, historical=True, min_rho=0.6
        )
        self.assertFalse(bad["concordant"])
        self.assertLess(bad["rho"], 0.6)


if __name__ == "__main__":
    unittest.main()
