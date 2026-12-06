"""Land war and supply: who defends, who is guarded against, the supply rule, one day of combat."""
import datetime as dt
import os
import sys
import unittest

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from hoi import combat, factions, justify, supply
from hoi.engine import Engine
from hoi.script import Ctx, check
from hoi.setup import new_world
from hoi.world import Settings


class Line:
    """Ten flat provinces in a row, a hub at one end."""
    near = {p: [q for q in (p - 1, p + 1) if 0 <= q < 10] for p in range(10)}
    terrain = {p: "plains" for p in range(10)}
    categories, rivers, rails, hubs = {}, {}, {}, set()


class Supply(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = new_world(Settings(seed=1)).c.defines["NSupply"]

    def ratios(self, demand, capacity):
        network = supply.Network(Line, self.d, set(range(10)), {0: capacity}, {})
        return supply.distribute(Line, self.d, network, demand, {}, set(), 0)[0]

    def test_reach_of_one_or_more_supplies_in_full(self):
        # CAPITAL flow 5 reaches the next province well above 1: demand above the flow is still met
        self.assertEqual(self.ratios({1: 20.0}, 100.0)[1], 1.0)

    def test_hub_over_capacity_is_shared(self):
        out = self.ratios({1: 20.0, 2: 20.0}, 20.0)
        self.assertAlmostEqual(out[1], 0.5)
        self.assertAlmostEqual(out[2], 0.5)

    def test_far_provinces_get_nothing(self):
        self.assertEqual(self.ratios({9: 1.0}, 100.0)[9], 0.0)


class Combat(unittest.TestCase):
    def side(self, n, attack):
        row = np.zeros(combat.COLUMNS)
        row[[combat.ORG, combat.ORG_MAX]] = 60
        row[[combat.STR, combat.ATK_F, combat.DEF_F]] = 1
        row[combat.SOFT], row[combat.DEFENSE], row[combat.BREAK] = attack, 200, 40
        row[combat.HP], row[combat.WIDTH] = 250, 20
        return np.tile(row, (n, 1))

    def test_stronger_attacker_wears_the_defender_down(self):
        w = new_world(Settings(seed=1))
        combat.seed(1)
        a, b = self.side(4, 300.0), self.side(2, 50.0)
        c = combat.constants(w)
        for _ in range(30):
            if combat.day(a, b, 90.0, c)[1]:
                break
        self.assertLess(b[:, combat.ORG].sum() / 2, a[:, combat.ORG].sum() / 4)
        self.assertTrue((b[:, combat.STR] >= 0).all())


class Fronts(unittest.TestCase):
    def test_guarantor_is_guarded_against_before_the_war(self):
        w = new_world(Settings(seed=1))
        theatre = Engine(w).theatre
        w.countries["FRA"].guarantees.add("POL")
        w.countries["GER"].wargoals["POL"] = dict(type="annex_everything", expires=None, states=[])
        self.assertIn("FRA", w.defenders_of("POL", "GER"))
        self.assertIn("FRA", theatre.active()["GER"])
        self.assertIn("GER", theatre.active()["FRA"])
        self.assertFalse(w.at_war("GER", "FRA"))

    def test_peacetime_divisions_stand_on_the_borders(self):
        w = new_world(Settings(seed=1))
        engine = Engine(w)
        engine.start()
        engine.run_until(dt.date(1936, 6, 1))
        theatre = engine.theatre
        near = theatre.geo.near
        border = {p for p, t in theatre.ctrl.items() if t == "GER"
                  and any(theatre.ctrl.get(q) not in (None, "GER") for q in near.get(p, ()))}
        french = {p for p in border if any(theatre.ctrl.get(q) == "FRA" for q in near[p])}
        places = [d["province"] for d in w.countries["GER"].divisions]
        close = border | {q for p in border for q in near[p]}
        self.assertGreater(sum(p in close for p in places), 0.8 * len(places))
        self.assertTrue(set(places) & french)

    def test_italy_may_join_a_faction(self):
        w = new_world(Settings(seed=1))
        self.assertTrue(check(Ctx(w, w.countries["ITA"]), [("has_rule", "=", "can_join_factions")]))

    def test_empty_front_province_takes_a_neighbour_s_spare_division(self):
        w = new_world(Settings(seed=1))
        engine = Engine(w)
        engine.start()
        engine.run_until(dt.date(1936, 2, 1))
        theatre = engine.theatre
        w.add_war("GER", "FRA", cause="test")
        theatre._control_map()
        borders = theatre.borders()
        germany = w.countries["GER"]
        front = [p for p, others in borders["GER"].items() if any(theatre.ctrl[q] == "FRA" for q in others)]
        empty, source = next((p, q) for p in front for q in theatre.geo.near[p] if theatre.ctrl.get(q) == "GER")
        germany.divisions = germany.divisions[:2]
        for d in germany.divisions:
            d.update(province=source, step=None, org=1.0)
        theatre.plug("GER", germany, {"GER": {empty: borders["GER"][empty]}})
        moving = [d for d in germany.divisions if d["step"] == empty]
        self.assertEqual(len(moving), 1)             # one goes, one stays


class AIStrategy(unittest.TestCase):
    def declared(self, **values):
        w = new_world(Settings(seed=1))
        engine = Engine(w)
        engine.start()
        ger = w.countries["GER"]
        ger.wargoals["POL"] = dict(type="take_state", expires=None, states=[], since=w.date - dt.timedelta(60))
        engine.ai.strategy_values = lambda country, kind: (
            {None if kind == "avoid_starting_wars" else "POL": values[kind]} if kind in values else {})
        engine._declare_wars(ger)
        return w.at_war("GER", "POL")

    def test_without_strategy_the_stronger_country_declares(self):
        self.assertTrue(self.declared())

    def test_negative_declare_war_strategy_blocks_the_war(self):
        self.assertFalse(self.declared(declare_war=-2000))

    def test_value_of_500_forces_it(self):
        self.assertTrue(self.declared(declare_war=500, avoid_starting_wars=-200))

    def test_avoiding_wars_adds_to_conquer(self):
        self.assertFalse(self.declared(avoid_starting_wars=-200))
        self.assertTrue(self.declared(avoid_starting_wars=-200, conquer=200))


class Factions(unittest.TestCase):
    def setUp(self):
        self.w = new_world(Settings(seed=1))
        self.engine = Engine(self.w)
        self.engine.start()
        self.ai = self.engine.ai
        for tag in ("GER", "ENG", "SOV", "ITA", "HUN", "POL"):
            if self.w.countries[tag].faction:
                self.w.leave_faction(tag)

    def faction(self, leader, template, *members):
        f = self.w.create_faction(leader, template=template)
        for tag in members:
            self.w.join_faction(tag, leader)
        return f

    def test_template_brings_its_rules(self):
        f = self.faction("GER", "faction_template_axis")
        self.assertIn("joining_rule_non_communist", f.rules)

    def test_axis_refuses_a_communist_and_takes_a_fascist(self):
        self.faction("GER", "faction_template_axis")
        self.assertEqual(factions.join_refusal(self.w, "SOV", "GER"), "joining_rule_non_communist")
        self.assertIsNone(factions.join_refusal(self.w, "ITA", "GER"))

    def test_offensive_war_does_not_bring_the_allies_by_itself(self):
        self.faction("GER", "faction_template_axis", "HUN")
        self.w.declare_war("GER", "POL")
        self.assertTrue(self.w.at_war("GER", "POL"))
        self.assertFalse(self.w.at_war("HUN", "POL"))

    def test_a_called_neighbour_of_the_enemy_comes(self):
        self.faction("GER", "faction_template_axis", "SOV")
        self.w.declare_war("GER", "POL")
        factions.weekly(self.w, self.ai)
        self.assertTrue(self.w.at_war("SOV", "POL"))
        self.assertIn("SOV", self.w.aggressors)

    def test_italy_stays_out_before_june_1940(self):
        self.faction("GER", "faction_template_axis", "ITA")
        self.w.date = dt.date(1939, 9, 1)
        self.w.declare_war("GER", "FRA")
        self.ai.refresh_plans(self.w.countries["ITA"])
        self.assertIsNotNone(factions.refuses(self.ai, "ITA", "GER", "FRA"))
        factions.weekly(self.w, self.ai)
        self.assertFalse(self.w.at_war("ITA", "FRA"))
        self.w.date = dt.date(1940, 7, 1)
        self.assertIsNone(factions.refuses(self.ai, "ITA", "GER", "FRA"))

    def test_democracy_does_not_follow_a_war_of_conquest(self):
        self.faction("ENG", "faction_template_allies", "AFG")
        self.w.declare_war("AFG", "PER")
        factions.weekly(self.w, self.ai)
        self.assertFalse(self.w.at_war("ENG", "PER"))

    def test_a_new_puppet_leaves_its_faction(self):
        self.faction("GER", "faction_template_axis", "HUN")
        self.faction("SOV", "faction_template_comintern", "POL")
        self.w.set_overlord("POL", "GER")
        self.assertEqual(self.w.countries["POL"].faction, self.w.countries["GER"].faction)
        self.assertNotIn("POL", self.w.allies("SOV"))

    def test_nobody_is_called_back_after_making_peace(self):
        self.faction("GER", "faction_template_axis", "SOV")
        self.w.declare_war("GER", "POL")
        factions.weekly(self.w, self.ai)
        self.w.end_war("SOV", "POL")
        factions.weekly(self.w, self.ai)
        self.assertFalse(self.w.at_war("SOV", "POL"))

    def test_added_strategy_keeps_the_country_not_the_word(self):
        from hoi.script import run
        run(Ctx(self.w, self.w.countries["PER"], froms=("AFG",)),
            [("add_ai_strategy", "=", [("type", "=", "befriend"), ("id", "=", "FROM"), ("value", "=", "50")])])
        self.assertIn(("id", "=", "AFG"), self.w.countries["PER"].ai_strategy[-1])


class Justification(unittest.TestCase):
    def setUp(self):
        self.w = new_world(Settings(seed=1))
        self.engine = Engine(self.w)
        self.engine.start()

    def test_taking_one_state_takes_200_to_250_days_and_tension_halves_it(self):
        self.w.tension = 0.0
        calm = justify.days(self.w, "GER", "POL")
        self.assertTrue(200 <= calm <= 250, calm)
        self.w.tension = 100.0
        self.assertAlmostEqual(justify.days(self.w, "GER", "POL"), calm / 2, delta=1)

    def test_democracy_cannot_target_a_quiet_country(self):
        self.assertIsNotNone(justify.refusal(self.w, "ENG", "POL"))
        self.assertIsNone(justify.start(self.w, "ENG", "POL"))

    def test_the_goal_arrives_after_the_days_and_costs_political_power(self):
        w = self.w
        ger = w.countries["GER"]
        length = justify.start(w, "GER", "POL")
        ger.political_power = 100.0
        ger.justifying["POL"]["ready"] = w.date + dt.timedelta(2)
        justify.daily(w)
        self.assertNotIn("POL", ger.wargoals)
        self.assertAlmostEqual(ger.political_power, 99.8)
        w.date += dt.timedelta(2)
        justify.daily(w)
        self.assertIn("POL", ger.wargoals)
        self.assertNotIn("POL", ger.justifying)
        self.assertGreater(length, 0)


if __name__ == "__main__":
    unittest.main()
