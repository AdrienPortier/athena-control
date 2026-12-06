"""Extended German player levers, strict validation, and reactive rules strictly under view.snapshot."""
import datetime as dt
import unittest
from unittest import mock

from hoi import industry, research, view
from hoi.ai import AI
from hoi.engine import Engine
from hoi.player import Player
from hoi.setup import new_world


class PlayerExtended(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base_w = new_world()

    def test_validation_rejects_bad_bounds_and_unknown_keys(self):
        bad_cases = [
            {"air_share": -0.1},
            {"air_share": 0.85},
            {"armor_share": -0.01},
            {"armor_share": 0.65},
            {"training_cap_factor": 0.1},
            {"training_cap_factor": 3.5},
            {"armor_training_weight": -1.0},
            {"armor_training_weight": 6.0},
            {"refineries": -1},
            {"refineries": True},
            {"silos": -2},
            {"civ_until": "19370701"},
            {"ussr_date": "bad-date"},
            {"focus_priorities": "GER_rhineland"},
            {"focus_priorities": [""]},
            {"advisors": [123]},
            {"research_priorities": {"": 1.0}},
            {"research_priorities": {"armor": -1.0}},
            {"law_priorities": {"war_economy": float("nan")}},
            {"reactive_rules": {"unknown_rule": 1}},
            {"reactive_rules": {"civ_switch_tension": 1.5}},
            {"reactive_rules": {"ussr_after_france_days": -5}},
            {"reactive_rules": {"ussr_min_army_ratio": 0.0}},
        ]
        for strat in bad_cases:
            with self.subTest(strat=strat), self.assertRaises(ValueError):
                Player(None, strat)

    def test_focus_priorities_and_silos_construction(self):
        w = new_world()
        ai = AI(w)
        player = Player(ai, {
            "focus_priorities": ["GER_remilitarize_the_rhineland"],
            "silos": 5,
            "refineries": 2,
        })
        Engine(w, ai, {"GER": player}).start()
        ger = w.countries["GER"]
        self.assertEqual(player.choose_focus(ger), "GER_remilitarize_the_rhineland")
        state_id, kind = player.choose_construction(w, ger, [])
        self.assertIn(kind, ("synthetic_refinery", "fuel_silo"))
        self.assertIn(state_id, w.owned["GER"])

    def test_parametric_production_air_and_armor_shares(self):
        w = new_world()
        ai = AI(w)
        Engine(w, ai).start()
        ger = w.countries["GER"]
        ger.eco["mil"] = 20
        player = Player(ai, {"air_share": 0.3, "armor_share": 0.5})
        alloc = player.choose_production(w, ger)
        self.assertEqual(sum(alloc.values()), 20)
        air_used = sum(v for k, v in alloc.items() if industry.PLANE in k)
        self.assertEqual(air_used, 6)
        armor_used = sum(v for k, v in alloc.items() if any(t in k for t in ("tank", "armor", "motorized", "mechanized")))
        self.assertGreaterEqual(armor_used, 6)

    def test_parametric_research_training_laws_and_advisors(self):
        w = new_world()
        ai = AI(w)
        player = Player(ai, {
            "research_priorities": {"industry": 10.0},
            "training_cap_factor": 2.0,
            "armor_training_weight": 3.0,
            "law_priorities": {"war_economy": 10.0, "free_trade": 5.0},
            "advisors": ["hjalmar_schacht"],
        })
        engine = Engine(w, ai, {"GER": player})
        engine.start()
        ger = w.countries["GER"]
        ger.political_power = 500.0
        options = research.available(w, ger)
        self.assertTrue(options)
        picked_research = player.choose_research(w, ger, options)
        self.assertIn(picked_research, options)
        for tpl in ger.templates.values():
            for item, need in tpl["need"].items():
                ger.equipment[item] = max(ger.equipment[item], need * 5.0)
        picked_training = player.choose_training(w, ger)
        self.assertIsNotNone(picked_training)
        hired = player.choose_advisors(w, ger)
        self.assertIn("hjalmar_schacht", hired)
        self.assertIn("hjalmar_schacht", ger.ideas)
        # Engine._laws allows law_priorities override when legal and affordable
        law = player.choose_law(ger, [("war_economy", w.c.ideas["war_economy"][1]),
                                      ("civilian_economy", w.c.ideas["civilian_economy"][1])])
        self.assertEqual(law, "war_economy")

    def test_reactive_rules_use_strictly_view_snapshot(self):
        w = new_world()
        ai = AI(w)
        player = Player(ai, {
            "civ_until": "1939-01-01",
            "refineries": 0,
            "reactive_rules": {
                "civ_switch_tension": 0.4,
                "ussr_after_france_days": 30,
                "ussr_min_army_ratio": 0.8,
            },
        })
        Engine(w, ai, {"GER": player}).start()
        ger = w.countries["GER"]

        fake_snap_low = {
            "date": w.date,
            "tension": 0.1,
            "countries": {
                "FRA": {"capitulated": False, "divisions": (50, 70)},
                "SOV": {"capitulated": False, "divisions": (100, 120)},
            },
            "me": {"divisions": 40},
        }
        with mock.patch.object(view, "snapshot", return_value=fake_snap_low) as snap_mock:
            _, kind = player.choose_construction(w, ger, [])
            self.assertEqual(kind, "industrial_complex")
            self.assertEqual(player.scheduled_wars(w), [])
            self.assertGreaterEqual(snap_mock.call_count, 1)

        # Tension hits 0.4 -> switches to arms_factory; FRA capitulates in snapshot
        w.date = dt.date(1938, 6, 1)
        fake_snap_fra = {
            "date": w.date,
            "tension": 0.5,
            "countries": {
                "FRA": {"capitulated": True, "divisions": (0, 0)},
                "SOV": {"capitulated": False, "divisions": (100, 100)},
            },
            "me": {"divisions": 40},
        }
        with mock.patch.object(view, "snapshot", return_value=fake_snap_fra):
            _, kind = player.choose_construction(w, ger, [])
            self.assertEqual(kind, "arms_factory")
            self.assertEqual(player.scheduled_wars(w), [])  # < 30 days

        # 30 days later, SOV army ratio 40/100 = 0.4 < 0.8 -> still held back
        w.date = dt.date(1938, 7, 1)
        with mock.patch.object(view, "snapshot", return_value=dict(fake_snap_fra, date=w.date)):
            self.assertEqual(player.scheduled_wars(w), [])

        # Army ratio reaches 90/100 = 0.9 >= 0.8 -> declares war on SOV
        w.date = dt.date(1938, 7, 2)
        snap_ready = dict(fake_snap_fra, date=w.date, me={"divisions": 90})
        with mock.patch.object(view, "snapshot", return_value=snap_ready):
            self.assertEqual(player.scheduled_wars(w), ["SOV"])


if __name__ == "__main__":
    unittest.main()
