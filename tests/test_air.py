import os
import sys
import unittest

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from hoi import air, combat, industry
from hoi.arsenal import arsenal
from hoi.engine import Engine
from hoi.modifiers import war_support
from hoi.setup import new_world
from hoi.world import Settings

WARSAW, LONDON_STATE = 3544, 126


class AirCase(unittest.TestCase):
    def setUp(self):
        self.w = new_world(Settings(seed=1))
        engine = Engine(self.w)
        engine.start()
        self.theatre = engine.theatre
        self.theatre._control_map()
        self.air = self.theatre.air
        self.ger = self.w.countries["GER"]


class Reach(AirCase):
    def test_percentages_of_several_modules_add_up(self):
        tank = next(n for n, body in arsenal(self.w.c).modules.items()
                    if n.startswith("fuel_tanks") and "air_range" in str(body))
        base = air.plane(self.w, self.ger, "small_plane_airframe", "air_superiority")["air_range"]
        ranges = []
        for count in (1, 2):
            modules = {"fixed_main_weapon_slot": "light_mg_4x", "engine_type_slot": "engine_1_1x"}
            modules.update({f"special_type_slot_{i}": tank for i in range(1, count + 1)})
            self.ger.variants["essai"] = dict(model="small_plane_airframe_1", modules=modules, obsolete=False)
            ranges.append(air.plane(self.w, self.ger, "small_plane_airframe", "air_superiority")["air_range"])
        self.assertAlmostEqual(ranges[1] - ranges[0], ranges[0] - base)
        self.assertGreater(ranges[0], base)

    def test_roles_and_mission_statistics(self):
        self.assertEqual(air.role_of("small_plane_airframe"), air.FIGHTER)
        self.assertEqual(air.role_of("small_plane_cas_airframe"), air.CAS)
        self.assertIsNone(air.role_of("small_plane_naval_bomber_airframe"))
        ground = air.plane(self.w, self.ger, "medium_plane_airframe", "cas")
        bombing = air.plane(self.w, self.ger, "medium_plane_airframe", "strategic_bomber")
        self.assertGreater(ground["air_ground_attack"], 0)
        self.assertEqual(ground["air_bombing"], 0)
        self.assertGreater(bombing["air_bombing"], 0)

    def test_an_aircraft_out_of_range_serves_nothing(self):
        bases = self.air.bases("GER")
        berlin = self.air.state_region[64]
        moscow = self.air.state_region[219]
        self.assertGreater(self.air.reach(bases, berlin, 550), 0.9)
        self.assertEqual(self.air.reach(bases, moscow, 550), 0.0)


class War(AirCase):
    def setUp(self):
        super().setUp()
        self.w.add_war("GER", "POL")
        self.air.enemies = {"GER": {"POL"}, "POL": {"GER"}}
        self.region = self.air.region_of[WARSAW]

    def test_no_aircraft_no_effect(self):
        for c in self.w.countries.values():
            c.air.clear()
        self.air.day(self.theatre.active(), {}, {})
        self.assertEqual(self.air.superiority, {})
        self.assertEqual(self.air.pressure("POL", WARSAW), 0.0)
        self.assertEqual(self.air.take_support(["GER"], WARSAW, 40.0), (0.0, 0.0))

    def test_superiority_weighs_as_the_constants_say_and_anti_air_lightens_it(self):
        full = self.air.pixels[self.region] * 0.04
        self.air.superiority = {self.region: {"GER": 2 * full}}
        self.assertAlmostEqual(self.air.pressure("POL", WARSAW), self.air.terrain(WARSAW))   # a city: halved
        self.assertEqual(self.air.pressure("GER", WARSAW), 0.0)
        self.air.superiority = {self.region: {"GER": full / 2}}
        self.assertAlmostEqual(self.air.pressure("POL", WARSAW), 0.5 * self.air.terrain(WARSAW))
        self.assertLess(self.air.pressure("POL", WARSAW, anti_air=100.0), 0.3)

    def groups(self, *wings):
        """(tag, role, planes) -> groups of the German designs, all in Warsaw's region."""
        item = {air.FIGHTER: ("small_plane_airframe", "air_superiority"), air.CAS: ("small_plane_cas_airframe", "cas")}
        out = []
        for tag, role, n in wings:
            name, mission = item[role]
            out.append(dict(tag=tag, item=name, role=role, mission=mission, region=self.region, n=float(n),
                            cover=1.0, effect=1.0, hit=0.0, s=air.plane(self.w, self.ger, name, mission)))
        return out

    def test_damage_follows_the_formula(self):
        a = air.plane(self.w, self.ger, "small_plane_airframe", "air_superiority")
        self.assertAlmostEqual(self.air.kills(900, a, a), 900 * a["air_attack"] * 0.2 * 0.01 / a["air_defence"])
        quicker = dict(a, maximum_speed=a["maximum_speed"] * 1.2)
        self.assertGreater(self.air.kills(900, quicker, a), self.air.kills(900, a, a))
        nimble = dict(a, air_agility=a["air_agility"] * 4)
        self.assertEqual(self.air.kills(900, a, nimble), 0.0)

    def test_numbers_win_and_nobody_shoots_more_than_three_to_one(self):
        groups = self.groups(("GER", air.FIGHTER, 900), ("POL", air.FIGHTER, 100))
        self.air.combat(groups)
        self.assertGreater(groups[1]["hit"] / 100, groups[0]["hit"] / 900)
        seen = self.air.detection("GER", self.region, 900)
        dark = 1 - 0.5 * air.NIGHT_SHARE
        a = groups[0]["s"]
        self.assertAlmostEqual(groups[1]["hit"], self.air.kills(min(900, 3 * 100 * seen), a, a) * dark * 3)

    def test_fighters_disrupt_bombers_and_an_escort_helps(self):
        alone = self.groups(("GER", air.CAS, 100), ("POL", air.FIGHTER, 100))
        self.air.combat(alone)
        escorted = self.groups(("GER", air.CAS, 100), ("POL", air.FIGHTER, 100), ("GER", air.FIGHTER, 20))
        self.air.combat(escorted)
        self.assertTrue(0 < escorted[0]["spoil"] < alone[0]["spoil"] <= 1)

    def test_state_anti_air_shoots_bombers_down(self):
        self.ger.air["medium_plane_airframe"] = 500
        s = air.plane(self.w, self.ger, "medium_plane_airframe", "strategic_bomber")
        grp = dict(tag="GER", item="medium_plane_airframe", n=500.0, s=s)
        state = self.w.states[LONDON_STATE]
        state.buildings["anti_air_building"] = 5
        for _ in range(5):
            self.air.state_fire(grp, [state])
        self.assertLess(self.ger.air["medium_plane_airframe"], 500)

    def test_support_wears_the_target_down_and_anti_air_softens_it(self):
        hp = np.array([25.0, 25.0])
        org, strength = self.air.strafe(200, 6.0, 0.0, hp)
        self.assertTrue((org > 0).all() and (strength > 0).all())
        self.assertAlmostEqual(self.air.strafe(400, 6.0, 0.0, hp)[0][0], 2 * org[0])
        self.assertAlmostEqual(self.air.strafe(200, 6.0, 2.0, hp)[0][0], org[0] * (1 - 2.0 * 0.07 * 2.5))
        self.assertAlmostEqual(self.air.strafe(200, 6.0, 50.0, hp)[0][0], org[0] * 0.25)   # 75 % at most

    def test_planes_in_a_battle_follow_width_and_terrain(self):
        room = 3 * 20.0 * self.air.terrain(WARSAW)
        self.assertEqual(self.air.room(WARSAW, 20.0), room)
        self.assertLessEqual(room, 60.0)
        self.air.support = {self.region: {"GER": [room + 5, 6.0]}}
        self.assertEqual(self.air.take_support(["GER"], WARSAW, 20.0), (room, 6.0))
        self.assertEqual(self.air.take_support(["GER"], WARSAW, 20.0), (5.0, 6.0))
        self.assertEqual(self.air.take_support(["GER"], WARSAW, 20.0), (0.0, 0.0))

    def test_bombs_destroy_factories_lower_war_support_and_get_repaired(self):
        self.w.add_war("GER", "ENG")
        self.air.enemies = {"GER": {"ENG", "POL"}, "ENG": {"GER"}}
        eng = self.w.countries["ENG"]
        before, support = self.w.factories("ENG"), war_support(self.w, eng)
        region = self.air.state_region[LONDON_STATE]
        s = air.plane(self.w, self.ger, "medium_plane_airframe", "strategic_bomber")
        groups = [dict(tag="GER", item="medium_plane_airframe", role=air.STRATEGIC, mission="strategic_bomber",
                       region=region, n=500.0, cover=1.0, effect=1.0, s=s)]
        for _ in range(10):
            self.air.bomb(groups, self.air.targets())
        self.air.morale()
        self.assertLess(self.w.factories("ENG"), before)
        self.assertLess(war_support(self.w, eng), support)
        damage = sum(sum(x.damage.values()) for x in self.w.states.values())
        industry.repair(self.w, eng, 30, 4.0)
        self.assertLess(sum(sum(x.damage.values()) for x in self.w.states.values()), damage)

    def test_support_changes_a_battle(self):
        poland = self.w.countries["POL"]
        for c in (self.ger, poland):
            self.theatre.prepare(c)
        attacker, defender = self.ger.divisions[0], poland.divisions[0]
        q = WARSAW
        attacker["province"] = next(iter(self.theatre.geo.near[q]))
        left = []
        for planes in (0.0, 200.0):
            attacker.update(org=1.0, str=1.0)
            defender.update(org=1.0, str=1.0, province=q, dug=0)
            self.air.support = {self.region: {"GER": [planes, 12.0]}} if planes else {}
            combat.seed(7)
            self.theatre.battle(q, [("GER", attacker)], [("POL", defender)])
            left.append(defender["org"] + defender["str"])
        self.assertLess(left[1], left[0])

    def test_planes_also_cover_the_enemy_side_of_the_front(self):
        from collections import Counter
        groups = self.air.deploy("GER", {"small_plane_airframe": 100}, {"POL": Counter({self.region: 5})}, {}, {})
        self.assertIn(self.region, [g["region"] for g in groups])

    def test_support_aircraft_stay_on_the_ground_without_a_battle(self):
        for c in self.w.countries.values():
            if c.tag != "GER":
                c.air.clear()
        self.ger.air.clear()
        self.ger.air["small_plane_cas_airframe"] = 100
        self.theatre.prepare(self.ger)
        where = {}
        for d in self.ger.divisions:
            where.setdefault(d["province"], []).append(("GER", d))
        self.air.day(self.theatre.active(), {}, where)          # nobody faces the German divisions
        self.assertEqual(self.air.fuel_used, {})

    def test_a_day_of_air_war_costs_planes_and_fuel(self):
        self.theatre.prepare(self.ger)
        poland = self.w.countries["POL"]
        self.theatre.prepare(poland)
        self.theatre._control_map()
        where = {}
        for tag in ("GER", "POL"):
            for d in self.w.countries[tag].divisions:
                where.setdefault(d["province"], []).append((tag, d))
        planes = sum(poland.air.values())
        for _ in range(30):
            self.air.day(self.theatre.active(), {}, where)
        self.assertLess(sum(poland.air.values()), planes)
        self.assertGreater(self.air.lost["GER"] + self.air.lost["POL"], 0)


if __name__ == "__main__":
    unittest.main()
