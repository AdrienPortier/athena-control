"""Germany's production candidates differ by explicit choices, not changes to the common AI."""
import copy
import datetime as dt
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from hoi import industry
from hoi.ai import AI
from hoi.player import CHOICES, DEFAULT, Player
from hoi.setup import new_world


class Production(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.w = new_world()
        cls.initial = {tag: (copy.deepcopy(cls.w.countries[tag].eco),
                             copy.deepcopy(cls.w.countries[tag].lines),
                             copy.deepcopy(cls.w.countries[tag].air_share)) for tag in ("GER", "FRA")}
        cls.ai_production = AI.choose_production

    def setUp(self):
        self.w.date = dt.date(1936, 1, 1)
        for tag, (eco, lines, share) in self.initial.items():
            country = self.w.countries[tag]
            country.eco, country.lines, country.air_share = copy.deepcopy(eco), copy.deepcopy(lines), copy.deepcopy(share)
        self.ger = self.w.countries["GER"]
        self.ai = mock.Mock()
        self.ai.choose_production.return_value = {"infantry_equipment": 1, "support_equipment": 5}

    def lines(self):
        self.ger.eco["mil"] = 6
        self.ger.lines = []
        for item, count, efficiency in (("infantry_equipment", 4, 0.42), ("support_equipment", 2, 0.36)):
            design = industry.design(self.w, self.ger, item)
            self.assertIsNotNone(design)
            self.ger.lines.append(dict(item=item, model=design["model"], modules=None,
                                       factories=count, efficiency=efficiency, progress=1.25))

    def test_baseline_and_search_choices_remain_explicit(self):
        self.assertEqual(DEFAULT["production"], "ai")
        self.assertEqual(CHOICES["production"], ("ai", "retain"))
        player = Player(self.ai)
        self.assertEqual(player.choose_production(self.w, self.ger), self.ai.choose_production.return_value)
        self.ai.choose_production.assert_called_once_with(self.w, self.ger)
        self.assertIsNone(player.strategy["production_schedule"])

    def test_retain_preserves_active_lines_and_efficiency_when_capacity_is_unchanged(self):
        self.lines()
        before = copy.deepcopy(self.ger.lines)
        player = Player(self.ai, {"production": "retain"})
        allocation = player.choose_production(self.w, self.ger)
        self.assertEqual(allocation, {"infantry_equipment": 4, "support_equipment": 2})
        industry.allocate(self.w, self.ger, allocation)
        self.assertEqual(self.ger.lines, before)
        self.ai.choose_production.assert_not_called()

    def test_ai_candidate_may_deliberately_close_an_existing_line(self):
        self.lines()
        self.ai.choose_production.return_value = {"support_equipment": 6}
        player = Player(self.ai, {"production": "ai"})
        industry.allocate(self.w, self.ger, player.choose_production(self.w, self.ger))
        self.assertEqual([line["item"] for line in self.ger.lines], ["support_equipment"])

    def test_new_capacity_follows_unmet_target_without_cutting_existing_lines(self):
        self.lines()
        self.ger.eco["mil"] = 9
        self.ai.choose_production.return_value = {"infantry_equipment": 1, "support_equipment": 8}
        player = Player(self.ai, {"production": "retain"})
        allocation = player.choose_production(self.w, self.ger)
        self.assertEqual(allocation, {"infantry_equipment": 4, "support_equipment": 5})
        industry.allocate(self.w, self.ger, allocation)
        inf, support = self.ger.lines
        self.assertAlmostEqual(inf["efficiency"], 0.42)
        start = industry.start_efficiency(self.ger.eco)
        self.assertAlmostEqual(support["efficiency"], (2 * 0.36 + 3 * start) / 5)

    def test_lost_capacity_is_feasible_including_unavoidable_line_closure(self):
        self.lines()
        player = Player(self.ai, {"production": "retain"})
        for capacity in (4, 2, 1, 0):
            with self.subTest(capacity=capacity):
                self.ger.eco["mil"] = capacity
                allocation = player.choose_production(self.w, self.ger)
                self.assertEqual(sum(allocation.values()), capacity)
                self.assertTrue(all(isinstance(n, int) and n > 0 for n in allocation.values()))
                if capacity >= 2:
                    self.assertEqual(set(allocation), {"infantry_equipment", "support_equipment"})

    def test_schedule_is_normalised_persistent_and_can_deliberately_close_a_line(self):
        self.lines()
        schedule = {"1936-02-01": {"infantry_equipment": 0, "support_equipment": 4},
                    "1936-04-01": {"infantry_equipment": 2, "support_equipment": 1}}
        player = Player(self.ai, {"production": "retain", "production_schedule": schedule})
        self.assertEqual(player.strategy["production_schedule"]["1936-02-01"]["support_equipment"], 1.0)
        schedule["1936-02-01"]["support_equipment"] = 0  # caller cannot mutate the stored strategy
        self.assertEqual(player.choose_production(self.w, self.ger), {"infantry_equipment": 4, "support_equipment": 2})
        for date in ("1936-02-01", "1936-03-31"):
            self.w.date = dt.date.fromisoformat(date)
            self.assertEqual(player.choose_production(self.w, self.ger), {"support_equipment": 6})
        industry.allocate(self.w, self.ger, player.choose_production(self.w, self.ger))
        self.assertEqual([line["item"] for line in self.ger.lines], ["support_equipment"])
        self.w.date = dt.date(1936, 4, 1)
        self.assertEqual(sum(player.choose_production(self.w, self.ger).values()), 6)
        self.ger.eco["mil"] = 2
        self.assertEqual(sum(player.choose_production(self.w, self.ger).values()), 2)

    def test_non_german_country_uses_the_same_ai_even_with_retain_and_schedule(self):
        player = Player(self.ai, {"production": "retain", "production_schedule": {
            "1936-01-01": {"infantry_equipment": 1}}})
        france = self.w.countries["FRA"]
        self.assertEqual(player.choose_production(self.w, france), self.ai.choose_production.return_value)
        self.ai.choose_production.assert_called_once_with(self.w, france)
        self.assertIs(AI.choose_production, type(self).ai_production)

    def test_invalid_mode_dates_and_budgets_are_refused(self):
        for mode in ("optimal", None, 1):
            with self.subTest(mode=mode), self.assertRaises(ValueError):
                Player(None, {"production": mode})
        invalid = [[], {"bad-date": {"infantry_equipment": 1}},
                   {"19360201": {"infantry_equipment": 1}},
                   {"1936-02-01": []}, {"1936-02-01": {}},
                   {"1936-02-01": {"": 1}}, {"1936-02-01": {"infantry_equipment": 0}}]
        invalid += [{"1936-02-01": {"infantry_equipment": value}} for value in
                    (-1, float("nan"), float("inf"), True, "1", 10 ** 1000)]
        for schedule in invalid:
            with self.subTest(schedule=schedule), self.assertRaises(ValueError):
                Player(None, {"production_schedule": schedule})

    def test_unknown_or_naval_equipment_cannot_silently_waste_scheduled_factories(self):
        for item in ("unavailable_equipment_for_player_test", "ship_hull_light", "convoy"):
            with self.subTest(item=item):
                player = Player(self.ai, {"production_schedule": {"1936-01-01": {item: 1}}})
                with self.assertRaises(ValueError):
                    player.choose_production(self.w, self.ger)


if __name__ == "__main__":
    unittest.main()
