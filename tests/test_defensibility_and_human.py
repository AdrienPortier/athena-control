"""Tests for Lot 6/8/9 defensibility S(s_t), HumanPolicy limits, and FastSurrogate ranking."""
import datetime as dt
import os
import pickle
import sys
import time
import unittest
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from hoi import navy
from hoi.ai import AI
from hoi.defensibility import (
    HUMAN_PROFILES,
    FastSurrogate,
    HumanPolicy,
    compare_rankings,
    evaluate_defensibility,
    spearman_rank_correlation,
)
from hoi.engine import Engine
from hoi.player import DEFAULT, Player
from hoi.setup import new_world
from hoi.world import Settings


def _make_stub_world_with_identical_sides():
    """Minimal real World where GER and SOV have identical owned state/army/air/fleet assets."""
    w = new_world(Settings(seed=1, historical=True, player="GER"))
    # Clear everyone except GER and SOV so no third-party major interferes
    for tag in list(w.countries):
        if tag in ("GER", "SOV"):
            continue
        for sid in list(w.owned.get(tag, ())):
            w.states[sid].owner = None
            w.states[sid].controller = None
        w.owned[tag] = set()
        w.controlled[tag] = set()
        c = w.countries[tag]
        c.divisions.clear()
        c.air.clear()
        c.fleet.clear()
        c.major = False

    # Copy GER's states/factories/divisions/air/fleet/fuel onto SOV after shrinking SOV to 1 state
    for sid in list(w.owned["SOV"]):
        w.states[sid].owner = None
        w.states[sid].controller = None
    w.owned["SOV"] = set()
    w.controlled["SOV"] = set()

    # Give GER and SOV identical synthetic states, divisions, air, fleet, fuel
    ger = w.countries["GER"]
    sov = w.countries["SOV"]
    for c in (ger, sov):
        c.ideas = {"volunteer_only"}
        c.dynamic.clear()
        c.techs.clear()
        c.tech_mods = None
        c.divisions = [dict(template="Infantry", province=0, held={}, experience=0.0) for _ in range(40)]
        c.templates = {"Infantry": {"manpower": 10000, "need": {}, "training_days": 90, "battalions": ["infantry"]}}
        c.air = Counter({"small_plane_airframe": 500})
        c.fleet = Counter()
        c.fuel = None
        c.major = True
        c.manpower_added = 0.0
        c.casualties = 0.0
        c.garrison = 0.0

    # Pick two disjoint state IDs with identical manpower and buildings
    sids = sorted(w.states)
    for tag, sid in (("GER", sids[0]), ("SOV", sids[1])):
        for old_sid in list(w.owned[tag]):
            w.states[old_sid].owner = None
            w.states[old_sid].controller = None
        w.owned[tag] = set()
        w.controlled[tag] = set()
        st = w.states[sid]
        st.buildings = Counter({"industrial_complex": 20, "arms_factory": 20, "dockyard": 5})
        st.damage = Counter()
        st.manpower = 100_000_000
        st.cores = {tag}
        w.set_owner(st, tag)
    return w


class DefensibilityTests(unittest.TestCase):
    def test_post_victory_germany_vs_depleted_germany(self):
        w = new_world(Settings(seed=1, historical=True, player="GER"))
        navy.load(w)
        # Capitulate ENG and SOV (the victory targets)
        w.countries["ENG"].capitulated = True
        w.countries["SOV"].capitulated = True
        # Also capitulate or annex other non-Axis majors except USA, and make GER post-victory strong
        for tag in ("FRA", "ITA", "JAP"):
            w.countries[tag].capitulated = True
        ger = w.countries["GER"]
        # Give GER strong post-victory army, air, industry, and full fuel
        tpl_name = next(iter(ger.templates))
        ger.divisions.extend([dict(template=tpl_name, province=0, held={}, experience=0.5) for _ in range(180)])
        ger.air["small_plane_airframe"] += 2500
        ger.fuel = 1e9
        for sid in list(w.owned["GER"])[:10]:
            w.states[sid].buildings["arms_factory"] += 15
            w.states[sid].buildings["industrial_complex"] += 10

        strong_res = evaluate_defensibility(w, tag="GER", threshold=0.90)
        self.assertTrue(strong_res["defensible"])
        self.assertGreaterEqual(strong_res["min_hold_prob"], 0.90)
        self.assertAlmostEqual(strong_res["margin"], strong_res["min_hold_prob"] - 0.90)
        self.assertIn("USA", strong_res["threats"])
        self.assertNotIn("ENG", strong_res["threats"])
        self.assertNotIn("SOV", strong_res["threats"])

        # Now deplete Germany against intact SOV + ENG
        w2 = new_world(Settings(seed=1, historical=True, player="GER"))
        navy.load(w2)
        ger2 = w2.countries["GER"]
        ger2.divisions = ger2.divisions[:5]
        ger2.air.clear()
        ger2.fleet.clear()
        ger2.fuel = 0.0
        for sid in list(w2.owned["GER"]):
            st = w2.states[sid]
            st.buildings["arms_factory"] = 0
            st.buildings["industrial_complex"] = 1
            st.buildings["dockyard"] = 0
        w2.declare_war("GER", "SOV")

        weak_res = evaluate_defensibility(w2, tag="GER", threshold=0.90)
        self.assertFalse(weak_res["defensible"])
        self.assertLess(weak_res["min_hold_prob"], 0.25)
        self.assertLess(weak_res["margin"], 0.0)
        self.assertIn("SOV", weak_res["threats"])
        self.assertTrue(weak_res["threats"]["SOV"]["at_war"])

    def test_logistic_parity_and_1_6x_advantage_calibration(self):
        w = _make_stub_world_with_identical_sides()
        parity = evaluate_defensibility(w, tag="GER", threshold=0.90)
        self.assertFalse(parity["defensible"])
        self.assertAlmostEqual(parity["min_hold_prob"], 0.5, places=6)
        self.assertTrue(0.0 < parity["threats"]["SOV"]["hold_prob"] < 1.0)

        # Scale all physical German assets by 1.6x at equal fuel ratio
        ger = w.countries["GER"]
        ger_sid = next(iter(w.owned["GER"]))
        st = w.states[ger_sid]
        st.buildings = Counter({"industrial_complex": 32, "arms_factory": 32, "dockyard": 8})
        st.manpower = 160_000_000
        ger.divisions = [dict(template="Infantry", province=0, held={}, experience=0.0) for _ in range(64)]
        ger.air = Counter({"small_plane_airframe": 800})

        adv = evaluate_defensibility(w, tag="GER", threshold=0.90)
        self.assertTrue(adv["defensible"])
        self.assertGreaterEqual(adv["min_hold_prob"], 0.90)
        self.assertLess(adv["min_hold_prob"], 1.0)

    def test_no_threats_and_coalition_exclusion(self):
        w = _make_stub_world_with_identical_sides()
        # Make SOV a subject/ally of GER -> no remaining threats
        w.create_faction("GER", name="Axis")
        w.join_faction("SOV", "GER")
        res = evaluate_defensibility(w, tag="GER", threshold=0.90)
        self.assertTrue(res["defensible"])
        self.assertEqual(res["min_hold_prob"], 1.0)
        self.assertAlmostEqual(res["margin"], 0.10)
        self.assertEqual(res["threats"], {})

        # Capitulated GER is never defensible
        w.countries["GER"].capitulated = True
        cap_res = evaluate_defensibility(w, tag="GER", threshold=0.90)
        self.assertFalse(cap_res["defensible"])
        self.assertEqual(cap_res["min_hold_prob"], 0.0)


class _DummyPolicy:
    ai_wars = True
    has_law_priorities = True

    def __init__(self):
        self.strategy = dict(DEFAULT, advisors=["hjalmar_schacht"])

    def observe(self, w):
        return {"date": w.date, "tag": "GER"}

    def scheduled_wars(self, w):
        return ["SOV"]

    def choose_focus(self, country):
        return "GER_prioritize_economic_growth"

    def choose_construction(self, w, country, queued):
        return (1, "arms_factory")

    def choose_production(self, w, country):
        return {"infantry_equipment": 10, "artillery_equipment": 2}

    def choose_research(self, w, country, options):
        return options[0] if options else None

    def choose_training(self, w, country):
        return "Infantry"

    def choose_law(self, country, candidates):
        return candidates[0][0] if candidates else None

    def choose_advisors(self, w, country):
        return ["hjalmar_schacht"]


class _DummyCountry:
    def __init__(self, tag="GER"):
        self.tag = tag
        self.lines = [{"item": "infantry_equipment", "factories": 8}]


class _DummyWorld:
    def __init__(self, seed=99):
        import random

        self.date = dt.date(1936, 1, 1)
        self.rng = random.Random(seed)


class HumanPolicyTests(unittest.TestCase):
    def test_profiles_rates_determinism_and_world_rng_isolation(self):
        self.assertEqual(HUMAN_PROFILES, {"expert": 0.0, "confirmed": 0.05, "distracted": 0.15})
        with self.assertRaises(ValueError):
            HumanPolicy(_DummyPolicy(), profile="novice")
        with self.assertRaises(ValueError):
            HumanPolicy(_DummyPolicy(), profile="confirmed", max_delay_days=-1)

        w = _DummyWorld(seed=12345)
        rng_before = w.rng.getstate()
        country = _DummyCountry("GER")

        # Expert: 0% delayed
        expert = HumanPolicy(_DummyPolicy(), profile="expert", seed=7)
        for _ in range(400):
            self.assertEqual(expert.choose_construction(w, country, []), (1, "arms_factory"))
            self.assertEqual(expert.choose_research(w, country, ["tech_a"]), "tech_a")
            self.assertEqual(expert.choose_training(w, country), "Infantry")
            self.assertEqual(expert.choose_law(country, [("war_economy", None)]), "war_economy")
            self.assertEqual(expert.choose_advisors(w, country), ["hjalmar_schacht"])
            self.assertEqual(expert.choose_production(w, country), {"infantry_equipment": 10, "artillery_equipment": 2})
        self.assertEqual(expert.stats["delayed"], 0)
        self.assertEqual(expert.stats["actions"], 2400)

        # Confirmed (~5%) and Distracted (~15%)
        rates = {}
        for prof in ("confirmed", "distracted"):
            hp = HumanPolicy(_DummyPolicy(), profile=prof, seed=42)
            for _ in range(2000):
                hp.choose_research(w, country, ["tech_a"])
            rates[prof] = hp.stats["delayed"] / hp.stats["actions"]
        self.assertGreater(rates["confirmed"], 0.025)
        self.assertLess(rates["confirmed"], 0.085)
        self.assertGreater(rates["distracted"], 0.11)
        self.assertLess(rates["distracted"], 0.20)
        self.assertEqual(w.rng.getstate(), rng_before)

        # Determinism with identical seed
        hp1 = HumanPolicy(_DummyPolicy(), profile="distracted", seed=99)
        hp2 = HumanPolicy(_DummyPolicy(), profile="distracted", seed=99)
        seq1 = [hp1.choose_law(country, [("war_economy", None)]) for _ in range(100)]
        seq2 = [hp2.choose_law(country, [("war_economy", None)]) for _ in range(100)]
        self.assertEqual(seq1, seq2)
        self.assertEqual(hp1.stats, hp2.stats)

    def test_production_keeps_previous_and_other_methods_defer_cleanly(self):
        # seed=0 with distracted profile triggers a delay on call #3 or similar; loop until at least one delay
        hp = HumanPolicy(_DummyPolicy(), profile="distracted", seed=0)
        w = _DummyWorld()
        country = _DummyCountry("GER")
        delayed_prod = []
        for _ in range(100):
            res = hp.choose_production(w, country)
            self.assertIsInstance(res, dict)
            delayed_prod.append(res)
        # Should contain both previous line allocation and policy allocation
        self.assertIn({"infantry_equipment": 8}, delayed_prod)
        self.assertIn({"infantry_equipment": 10, "artillery_equipment": 2}, delayed_prod)

        # Forwarding attributes & methods
        self.assertEqual(hp.strategy["advisors"], ["hjalmar_schacht"])
        self.assertTrue(hp.ai_wars)
        self.assertTrue(hp.has_law_priorities)
        self.assertEqual(hp.observe(w), {"date": w.date, "tag": "GER"})
        self.assertEqual(hp.scheduled_wars(w), ["SOV"])
        self.assertEqual(hp.choose_focus(country), "GER_prioritize_economic_growth")

        # Policy without choose_advisors returns [] without error
        no_adv_player = Player(None, dict(DEFAULT))
        hp_no_adv = HumanPolicy(no_adv_player, profile="expert", seed=0)
        self.assertEqual(hp_no_adv.choose_advisors(w, country), [])
        self.assertEqual(hp_no_adv.stats["actions"], 0)

    def test_pickle_roundtrip_and_engine_integration(self):
        player = Player(None, dict(DEFAULT, law_priorities={"war_economy": 5.0}))
        hp = HumanPolicy(player, profile="confirmed", seed=17, max_delay_days=14)
        hp.choose_law(_DummyCountry("GER"), [("war_economy", None)])

        restored = pickle.loads(pickle.dumps(hp))
        self.assertEqual(restored.profile, "confirmed")
        self.assertEqual(restored.seed, 17)
        self.assertEqual(restored.max_delay_days, 14)
        self.assertEqual(restored.stats, hp.stats)
        self.assertEqual(restored.strategy, player.strategy)
        self.assertTrue(restored.has_law_priorities)
        self.assertTrue(restored.ai_wars)

        # Full World + AI + Engine short integration
        w = new_world(Settings(seed=1, historical=True, player="GER"))
        ai = AI(w)
        hp_real = HumanPolicy(Player(ai, dict(DEFAULT)), profile="confirmed", seed=5)
        restored_real = pickle.loads(pickle.dumps(hp_real))
        self.assertEqual(restored_real.strategy, hp_real.strategy)

        engine = Engine(w, ai, {"GER": hp_real})
        engine.start()
        for _ in range(10):
            engine.day()
        self.assertGreater(hp_real.stats["actions"], 0)


class SurrogateAndSpearmanTests(unittest.TestCase):
    def test_fast_surrogate_speed_and_monotonic_sanity(self):
        strong = dict(
            DEFAULT,
            economy="growth",
            growth_after=None,
            civ_until="1938-01-01",
            refineries=6,
            air_share=0.26,
            armor_share=0.20,
            training_cap_factor=1.35,
            ussr_date="1941-06-22",
        )
        weak_ai = dict(
            DEFAULT,
            economy="ai",
            civ_until="1936-02-01",
            refineries=0,
            air_share=0.0,
            armor_share=0.0,
            training_cap_factor=0.3,
            ussr_date="1939-10-01",
        )
        t0 = time.perf_counter()
        scores = [FastSurrogate.score(strong) for _ in range(200)]
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        self.assertLess(elapsed_ms, 200.0)  # < 1 ms per call
        self.assertAlmostEqual(scores[0], FastSurrogate().score(strong))
        self.assertGreater(FastSurrogate.score(strong), FastSurrogate.score(weak_ai))
        self.assertGreater(
            FastSurrogate.score(dict(strong, growth_after=None)),
            FastSurrogate.score(dict(strong, growth_after="GER_remilitarize_the_rhineland")),
        )

    def test_spearman_rank_correlation_with_and_without_ties(self):
        self.assertAlmostEqual(spearman_rank_correlation([1, 2, 3, 4], [10, 20, 30, 40]), 1.0)
        self.assertAlmostEqual(spearman_rank_correlation([1, 2, 3, 4], [40, 30, 20, 10]), -1.0)
        self.assertAlmostEqual(spearman_rank_correlation([5, 5, 5], [1, 2, 3]), 0.0)

        # Ties: xs = [10, 20, 20, 30] -> rx = [1.0, 2.5, 2.5, 4.0]
        #       ys = [1.0, 2.0, 3.0, 4.0] -> ry = [1.0, 2.0, 3.0, 4.0]
        # sum((rx - 2.5)*(ry - 2.5)) = (-1.5)*(-1.5) + 0 + 0 + 1.5*1.5 = 4.5
        # sum((rx - 2.5)^2) = 2.25 + 0 + 0 + 2.25 = 4.5; sum((ry - 2.5)^2) = 2.25 + 0.25 + 0.25 + 2.25 = 5.0
        # rho = 4.5 / sqrt(4.5 * 5.0) = sqrt(4.5 / 5.0) = sqrt(0.9)
        expected_rho = (4.5 / (4.5 * 5.0) ** 0.5)
        self.assertAlmostEqual(spearman_rank_correlation([10, 20, 20, 30], [1, 2, 3, 4]), expected_rho, places=12)

        # Works on lexicographic tuples as produced by optimise.score
        tup_a = [(0.5, 1.0, -100), (1.0, 1.0, -200), (1.0, 1.0, -150)]
        tup_b = [1.0, 2.0, 3.0]
        self.assertAlmostEqual(spearman_rank_correlation(tup_a, tup_b), 1.0)

        with self.assertRaises(ValueError):
            spearman_rank_correlation([], [])
        with self.assertRaises(ValueError):
            spearman_rank_correlation([1, 2], [1])

    def test_compare_rankings(self):
        strategies = [
            dict(DEFAULT, economy="ai", air_share=0.05, ussr_date="1939-10-01"),
            dict(DEFAULT, economy="ai", air_share=0.15, ussr_date="1941-06-22"),
            dict(DEFAULT, economy="growth", growth_after="GER_remilitarize_the_rhineland", air_share=0.22),
            dict(DEFAULT, economy="growth", air_share=0.26, armor_share=0.20, refineries=6, ussr_date="1941-06-22"),
        ]
        fast = [FastSurrogate.score(s) for s in strategies]
        detailed = [10.0, 20.0, 30.0, 40.0]
        concordant = compare_rankings(strategies, fast, detailed, min_rho=0.6)
        self.assertEqual(set(concordant.keys()), {"rho", "concordant", "n"})
        self.assertTrue(concordant["concordant"])
        self.assertEqual(concordant["n"], 4)
        self.assertGreaterEqual(concordant["rho"], 0.6)

        discordant = compare_rankings(strategies, fast, [40.0, 30.0, 20.0, 10.0], min_rho=0.6)
        self.assertFalse(discordant["concordant"])
        self.assertLess(discordant["rho"], 0.0)

        with self.assertRaises(ValueError):
            compare_rankings(strategies, fast[:2], detailed)


if __name__ == "__main__":
    unittest.main()
