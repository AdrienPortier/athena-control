"""Land war, more: objectives and pockets, armour and terrain, air in the attack decision, landings, the Dutch road."""
import os
import sys
import unittest
from unittest import mock

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from hoi import combat, war
from hoi.engine import Engine
from hoi.setup import new_world
from hoi.world import Settings


class Case(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.w = new_world(Settings(seed=1))
        cls.engine = Engine(cls.w)
        cls.engine.start()
        cls.t = cls.engine.theatre
        cls.ger, cls.fra = cls.w.countries["GER"], cls.w.countries["FRA"]
        cls.t._control_map()
        cls.t.prepare(cls.ger)
        cls.t.prepare(cls.fra)

    def tank(self):
        return next(d for d in self.ger.divisions if self.t.stats(self.ger, d["template"])["fuel_share"] > 0.3)

    def foot(self):
        return next(d for d in self.ger.divisions if not self.t.stats(self.ger, d["template"])["fuel"])

    def ground(self, kind):
        return next(p for p in sorted(self.t.geo.land) if self.t.geo.terrain[p] == kind)

    def inland(self, owner="FRA"):
        """A province of `owner`, far from its capital and from the sea, whose neighbours all exist."""
        t = self.t
        home = t.home(self.w.countries[owner])
        return next(p for p in sorted(t.geo.land) if t.ctrl.get(p) == owner and p != home and p not in t.sea.coast
                    and t.geo.near.get(p) and not t.vp(p) and all(q in t.geo.land for q in t.geo.near[p]))


class Armour(Case):
    def test_tanks_read_their_terrain_rows_from_the_files(self):
        s = self.t.stats(self.ger, self.tank()["template"])
        self.assertLess(s["terrain"]["forest"]["attack"], 0)
        self.assertLess(s["terrain"]["forest"]["movement"], 0)
        self.assertLess(s["terrain"]["amphibious"]["attack"], 0)
        foot = self.t.stats(self.ger, self.foot()["template"])
        self.assertGreater(foot["terrain"].get("forest", {}).get("attack", 0.0), s["terrain"]["forest"]["attack"])

    def test_tanks_attack_worse_in_a_forest_than_without_the_file_row(self):
        d, q = self.tank(), self.ground("forest")
        s = self.t.stats(self.ger, d["template"])
        with_rows = self.t.array([("GER", d)], q, True, set())[0][0, combat.ATK_F]
        saved, s["terrain"] = s["terrain"], {}
        try:
            without = self.t.array([("GER", d)], q, True, set())[0][0, combat.ATK_F]
        finally:
            s["terrain"] = saved
        self.assertLess(with_rows, without)

    def test_tanks_without_fuel_are_slower_and_weaker(self):
        d, q = self.tank(), self.ground("plains")
        fed = self.t.array([("GER", dict(d, dry=0.0))], q, True, set())[0]
        dry = self.t.array([("GER", dict(d, dry=1.0))], q, True, set())[0]
        self.assertLess(dry[0, combat.SOFT], fed[0, combat.SOFT])

    def test_the_fittest_number_of_divisions_follows_the_province_width(self):
        group = [self.foot()] * 12
        few = self.t.fit("GER", self.ground("mountain"), group)
        many = self.t.fit("GER", self.ground("plains"), group)
        self.assertGreaterEqual(many, few)
        self.assertLessEqual(many, 12)
        self.assertGreaterEqual(few, 1)


class Pockets(Case):
    def setUp(self):
        self.w.add_war("GER", "FRA")
        self.t._control_map()

    def tearDown(self):
        self.w.wars.discard(frozenset(("GER", "FRA")))
        self.t._control_map()

    def ring(self, p):
        """Every neighbour of `p` falls to Germany."""
        old = {q: self.t.ctrl[q] for q in self.t.geo.near[p]}
        for q in old:
            self.t.ctrl[q] = "GER"
        return old

    def test_a_province_cut_off_from_the_capital_is_a_pocket(self):
        p = self.inland()
        old = self.ring(p)
        try:
            d = self.fra.divisions[0]
            keep = d["province"]
            d["province"] = p
            self.t.find_pockets({"FRA": {"GER"}, "GER": {"FRA"}})
            self.assertIn(p, self.t.pockets[self.t.coalition("FRA")])
            self.assertTrue(d["pocket"])
            self.assertIn(id(d), self.t.encircled([("FRA", d)], p))
            d["province"] = keep
        finally:
            self.t.ctrl.update(old)

    def test_the_capital_is_never_in_a_pocket(self):
        self.t.find_pockets({"FRA": {"GER"}, "GER": {"FRA"}})
        self.assertNotIn(self.t.home(self.fra), self.t.pockets[self.t.coalition("FRA")])

    def test_encircled_divisions_fight_with_the_penalty(self):
        d, q = self.fra.divisions[0], self.inland()
        free = self.t.array([("FRA", d)], q, False, set())[0][0, combat.DEF_F]
        held = self.t.array([("FRA", d)], q, False, {id(d)})[0][0, combat.DEF_F]
        self.assertAlmostEqual(held / free, 1 + self.t.military["ENCIRCLED_PENALTY"], places=6)

    def test_taking_the_only_road_closes_a_pocket(self):
        p = self.inland()
        old = {q: self.t.ctrl[q] for q in self.t.geo.near[p]}
        door = sorted(old)[0]
        for q in old:
            if q != door:
                self.t.ctrl[q] = "GER"
        try:
            theirs, homes, pull = self.t.objectives({"FRA"})
            self.assertGreater(self.t.cut_value(door, theirs, homes), 0.0)
        finally:
            self.t.ctrl.update(old)

    def test_victory_points_draw_the_attack(self):
        theirs, homes, pull = self.t.objectives({"FRA"})
        paris = self.t.home(self.fra)
        self.assertIn(paris, homes)
        self.assertGreaterEqual(pull[paris], 0.3)
        near = next(q for q in self.t.geo.near[paris] if self.t.ctrl.get(q) == "FRA" and not self.t.vp(q))
        self.assertLess(pull[near], pull[paris])


class Air(Case):
    def test_the_trial_counts_the_support_aircraft_without_using_them(self):
        q = self.ground("plains")
        region = self.t.air.region_of.get(q)
        pool = [100.0, 40.0]
        with mock.patch.object(self.t.air, "support", {region: {"GER": pool}}):
            a, _ = self.t.array([("GER", self.foot())], q, True, set())
            b, _ = self.t.array([("FRA", self.fra.divisions[0])], q, False, set())
            before = a[0, combat.ATK_F]
            flown = self.t.air_support(q, a, b, [("GER", self.foot())], [("FRA", self.fra.divisions[0])], False)
            self.assertTrue(flown)
            self.assertGreater(a[0, combat.ATK_F], before)
            self.assertEqual(pool[0], 100.0)
            planes, _ = self.t.air.peek_support(["GER"], q, 100.0)
            self.assertGreater(planes, 0)
            self.assertEqual(pool[0], 100.0)
            self.t.air.take_support(["GER"], q, 100.0)
            self.assertLess(pool[0], 100.0)


class Landings(Case):
    def test_undefended_landing_needs_an_organised_attacker(self):
        q = self.ground("plains")
        d = self.foot()
        with mock.patch.object(self.t, "use_tactics", side_effect=AssertionError("No battle to evaluate")):
            self.assertTrue(self.t.favourable("GER", q, [("GER", dict(d, org=1.0))], {}, {}))
            self.assertFalse(self.t.favourable("GER", q, [("GER", dict(d, org=0.0))], {}, {}))
            self.assertFalse(self.t.favourable("GER", q, [], {}, {}))

    def setUp(self):
        self.w.add_war("GER", "FRA")
        self.t._control_map()
        self.port = next(iter(self.t.ports(self.t.piece_of(self.t.home(self.ger), self.t.friends("GER")))))
        self.coast = next(p for p in sorted(self.t.sea.coast) if self.t.ctrl.get(p) == "FRA" and not self.t.vp(p))

    def tearDown(self):
        self.w.wars.discard(frozenset(("GER", "FRA")))
        self.t.held.pop(self.coast, None)
        self.t._control_map()

    def sent(self, n=1):
        group = [d for d in self.ger.divisions if not self.t.stats(self.ger, d["template"])["fuel"]][:n]
        for d in group:
            d["sea"] = dict(to=self.coast, back=self.port, convoys=1, arrive=self.w.date)
            d["province"] = None
        return group

    def test_the_landing_penalty_weakens_the_attack_and_strengthens_the_defence(self):
        d, f = self.foot(), self.fra.divisions[0]
        scales = self.t.landing_scales()
        self.assertEqual(scales["penalty"], self.w.c.defines["NNavy"]["AMPHIBIOUS_LANDING_PENALTY"])
        plain = self.t.array([("GER", d)], self.coast, True, set())[0][0]
        landed = self.t.array([("GER", d)], self.coast, True, set(), scales)[0][0]
        self.assertLess(landed[combat.SOFT], plain[combat.SOFT])
        self.assertLess(landed[combat.ATK_F], plain[combat.ATK_F])
        guard = self.t.array([("FRA", f)], self.coast, False, set(), scales)[0][0]
        base = self.t.array([("FRA", f)], self.coast, False, set())[0][0]
        self.assertGreater(guard[combat.DEFENSE], base[combat.DEFENSE])

    def test_landing_on_an_empty_coast_takes_it(self):
        for x in self.fra.divisions:
            if x["province"] == self.coast:
                x["province"] = self.t.home(self.fra)
        group = self.sent()
        self.t.disembark()
        self.assertEqual(group[0]["province"], self.coast)
        self.assertEqual(self.t.ctrl[self.coast], "GER")

    def test_a_weak_landing_on_a_defended_coast_goes_back_to_port(self):
        combat.seed(1)
        guards = self.fra.divisions[:5]
        saved = [x["province"] for x in guards]
        for x in guards:
            x["province"] = self.coast
            x["org"] = x["str"] = 1.0
        try:
            group = self.sent()
            battles = self.t.battles
            self.t.disembark()
            self.assertEqual(self.t.battles, battles + 1)
            self.assertEqual(group[0]["province"], self.port)
            self.assertEqual(self.t.ctrl[self.coast], "FRA")
            self.assertNotIn("sea", group[0])
        finally:
            for x, p in zip(guards, saved):
                x["province"] = p

    def test_a_broken_defence_gives_up_the_coast(self):
        guards = self.fra.divisions[:1]
        saved = [(x["province"], x["org"]) for x in guards]
        for x in guards:
            x["province"], x["org"] = self.coast, 0.0
        try:
            group = self.sent(2)
            self.t.disembark()
            self.assertTrue(all(d["province"] == self.coast for d in group if d in self.ger.divisions))
            self.assertEqual(self.t.ctrl[self.coast], "GER")
        finally:
            for x, (p, o) in zip(guards, saved):
                x["province"], x["org"] = p, o

    def test_the_navy_conditions_the_plan(self):
        edge = self.t.naval_edge("GER", {"ENG"})
        self.assertLess(edge, war.NAVAL_EDGE)
        self.assertGreater(self.t.naval_edge("ENG", {"GER"}), 1 - edge - 1e-9)
        spare = [d for d in self.ger.divisions][:3]
        where = {self.coast: [("FRA", self.fra.divisions[0])]}
        self.t.invasions.pop("GER", None)
        with mock.patch.object(self.t, "favourable", return_value=True):
            self.t.invade("GER", self.ger, {"ENG"}, where, spare, self.port)
            self.assertNotIn("GER", self.t.invasions)                       # too weak at sea
            with mock.patch.object(self.t, "naval_edge", return_value=0.9):
                self.t.invade("GER", self.ger, {"FRA"}, where, spare, self.port)
        plan = self.t.invasions.pop("GER")
        days = self.w.c.defines["NNavy"]["NAVAL_INVASION_PREPARE_DAYS"]
        self.assertGreater((plan["ready"] - plan["since"]).days, 0.5 * days)      # shortened by the country's modifiers
        self.assertLessEqual((plan["ready"] - plan["since"]).days, int(days))


class DutchRoad(Case):
    def test_the_wehrmacht_faces_the_netherlands_when_the_war_comes(self):
        w, t = self.w, self.t
        if not w.exists("HOL"):
            self.skipTest("no Netherlands")
        w.declare_war("GER", "HOL", "test")
        try:
            self.assertTrue(w.at_war("GER", "HOL"))
            t._control_map()
            self.assertIn("HOL", t.active().get("GER", set()))
            front = t.front_of("GER", {"HOL"}, t.borders())
            self.assertTrue(front, "no German province touches the Netherlands")
            facing = {q for qs in front.values() for q in qs}
            self.assertTrue(all(t.ctrl.get(q) == "HOL" for q in facing))
        finally:
            for pair in [p for p in w.wars if "HOL" in p]:
                w.wars.discard(pair)
            t._control_map()


class DutchWar(unittest.TestCase):
    def test_twelve_days_of_war_take_dutch_ground_and_set_the_order_of_battle(self):
        import datetime as dt
        w = new_world(Settings(seed=1))
        engine = Engine(w)
        engine.start()
        t = engine.theatre
        w.declare_war("GER", "HOL", "test")
        for _ in range(12):
            w.date += dt.timedelta(days=1)
            t.day()
        self.assertGreater(t.battles, 0)
        self.assertTrue(t.orders_of_battle["GER"])
        taken = [p for p in t.geo.land if t.ctrl.get(p) == "GER" and w.states[t.geo.state_of[p]].owner == "HOL"]
        self.assertTrue(taken, "the German army took nothing of the Netherlands")
        goals = [d.get("goal") for d in w.countries["GER"].divisions]
        self.assertTrue(any(g is not None for g in goals))


if __name__ == "__main__":
    unittest.main()
