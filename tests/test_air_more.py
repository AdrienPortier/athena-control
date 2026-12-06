"""Lot 5, second part: training, redeployment, weather, strikes on supply, air supply, naval strikes, paradrops, raids,
air doctrines. Quick unit tests on one shared world (no long simulation)."""
import copy
import os
import sys
import unittest
from collections import Counter
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from hoi import air, air_doctrine
from hoi.engine import Engine
from hoi.setup import new_world
from hoi.world import Settings

WARSAW = 3544


class Shared(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.w = new_world(Settings(seed=1))
        engine = Engine(cls.w)
        engine.start()
        cls.theatre = engine.theatre
        cls.theatre._control_map()
        cls.air = cls.theatre.air
        cls.stock = {t: Counter(c.air) for t, c in cls.w.countries.items()}

    def setUp(self):
        a = self.air
        a.xp.clear(), a._stock.clear(), a.eff.clear(), a.disrupt.clear(), a.rail.clear(), a._mods.clear()
        a._plane.clear()
        a.superiority, a.enemies, a.sorties = {}, {}, {}
        for t, c in self.w.countries.items():
            c.air.clear()
            c.air.update(self.stock[t])
            c.doctrine.pop("air", None)
            c.xp["air"] = 0.0
        self.ger = self.w.countries["GER"]
        self.region = a.region_of[WARSAW]

    def group(self, tag, item, role, mission, n, region=None, effect=1.0, stats=None):
        s = air.plane(self.w, self.w.countries[tag], item, stats or mission)
        return dict(tag=tag, item=item, role=role, mission=mission, region=region or self.region, n=float(n),
                    cover=1.0, effect=effect, hit=0.0, s=self.air.trained(tag, item, role, mission, s))


class Training(Shared):
    def test_idle_wings_train_up_to_the_cap_and_new_aircraft_dilute_it(self):
        cap = self.w.c.defines["NAir"]["AIR_WING_XP_TRAINING_MAX"]
        self.air.after_day([])
        self.assertAlmostEqual(self.air.xp["GER"], self.w.c.defines["NAir"]["AIR_WING_XP_TRAINING_MISSION_GAIN_DAILY"], 4)
        self.assertGreater(self.ger.xp["air"], 0)
        for _ in range(60):
            self.air.after_day([])
        self.assertAlmostEqual(self.air.xp["GER"], cap)
        before = self.air.xp["GER"]
        self.ger.air["small_plane_airframe"] += sum(self.ger.air.values())      # doubling the stock
        self.air.after_day([])
        gain = self.w.c.defines["NAir"]["AIR_WING_XP_TRAINING_MISSION_GAIN_DAILY"]
        self.assertAlmostEqual(self.air.xp["GER"], before / 2 + gain, delta=1.0)

    def test_a_pilot_shot_down_takes_experience_with_him(self):
        self.air.after_day([])
        self.air.xp["GER"] = 800.0
        total = sum(self.ger.air.values())
        self.air.lose("GER", "small_plane_airframe", 10)
        loss = self.w.c.defines["NAir"]["AIR_WING_XP_LOSS_WHEN_KILLED"]
        self.assertAlmostEqual(self.air.xp["GER"], (800.0 * total - loss * 10) / (total - 10), 4)

    def test_experience_moves_the_statistics_between_the_two_static_modifiers(self):
        bonus, malus = air.xp_modifiers()
        self.assertEqual(malus["air_attack_factor"], -0.15)
        self.assertEqual(bonus["air_agility_factor"], 0.3)
        s = air.plane(self.w, self.ger, "small_plane_airframe", "air_superiority")
        attack = []
        for xp in (0.0, 300.0, 1000.0):
            self.air.xp["GER"] = xp
            attack.append(self.air.trained("GER", "small_plane_airframe", air.FIGHTER, "air_superiority", s)["air_attack"])
        self.assertAlmostEqual(attack[0], s["air_attack"] * 0.85)
        self.assertAlmostEqual(attack[1], s["air_attack"])
        self.assertAlmostEqual(attack[2], s["air_attack"] * 1.2)


class Redeploy(Shared):
    def test_first_posting_is_free_a_change_of_region_costs_and_bombers_heal_slowly(self):
        other = next(r for r in self.air.land if r != self.region)
        for item, role, mission in (("small_plane_airframe", air.FIGHTER, "air_superiority"),
                                    ("large_plane_airframe", air.STRATEGIC, "strategic_bomber")):
            self.air.eff.clear()
            first = [self.group("GER", item, role, mission, 100)]
            self.air.redeploy(first)
            self.assertEqual(first[0]["effect"], 1.0)
            moved = [self.group("GER", item, role, mission, 100, region=other)]
            self.air.redeploy(moved)
            penalty = self.w.c.defines["NAir"]["EFFICIENCY_REGION_CHANGE_PENALTY_FACTOR"]
            self.assertAlmostEqual(moved[0]["effect"], 1 - penalty)
            self.air.redeploy([self.group("GER", item, role, mission, 100, region=other)])
            gain = self.air.eff[("GER", item)][other][1]
            if role == air.FIGHTER:
                self.assertAlmostEqual(gain, 1.0)                  # 0.1 + 0.9 a day
            else:
                self.assertLess(gain, 0.4)                         # 0.1 + 0.072 + 0.072


class Weather(Shared):
    def test_bad_weather_cuts_missions_detection_bombs_and_adds_accidents_but_not_close_support(self):
        wx = {"air_mission_efficiency": -0.3, "air_detection": -0.2, "air_bombing_targetting": -0.5, "air_accidents": 0.3}
        fighters = self.group("GER", "small_plane_airframe", air.FIGHTER, "air_superiority", 100)
        support = self.group("GER", "small_plane_cas_airframe", air.CAS, "cas", 100)
        calm = self.air.detection("GER", self.region, 500)
        with mock.patch.object(self.theatre.weather, "at", return_value=wx):
            self.assertEqual(self.air.region_weather(self.region), wx)
            self.air.weather_effects([fighters, support])
            rainy = self.air.detection("GER", self.region, 500)
        self.assertAlmostEqual(fighters["effect"], 0.7)
        self.assertEqual(support["effect"], 1.0)
        self.assertAlmostEqual(rainy, calm * 0.8)
        self.assertAlmostEqual(self.air._acc["GER"], 0.3)


class Logistics(Shared):
    def test_tactical_bombers_cut_the_supply_of_the_enemy_front_and_it_heals(self):
        self.air.enemies = {"GER": {"POL"}, "POL": {"GER"}}
        grp = self.group("GER", "medium_plane_airframe", air.TACTICAL, air.LOGISTICS, 300, stats="cas")
        fronts = {"POL": Counter({self.region: 4})}
        self.assertEqual(self.air.supply_factor("POL", WARSAW), 1.0)
        self.air.logistics([grp], fronts)
        cut = self.air.supply_factor("POL", WARSAW)
        self.assertLess(cut, 1.0)
        self.assertGreater(self.air.supply_factor("GER", WARSAW), cut)       # rails serve both sides, trucks only the victim
        self.assertGreater(self.air.struck["POL"], 0)
        self.assertGreater(sum(self.air.rail.values()), 0)
        for _ in range(40):
            self.air.after_day([])
        self.assertGreater(self.air.supply_factor("POL", WARSAW), cut)
        self.assertEqual(self.air.supply_factor("POL", WARSAW), 1.0)
        self.air.logistics([dict(grp, mission="cas")], fronts)         # not a logistic mission: nothing
        self.assertEqual(self.air.supply_factor("POL", WARSAW), 1.0)

    def test_cut_is_capped_by_the_files_and_strategic_bombers_hit_rails(self):
        self.air.enemies = {"GER": {"POL"}, "POL": {"GER"}}
        grp = self.group("GER", "medium_plane_airframe", air.TACTICAL, air.LOGISTICS, 100000, stats="cas")
        self.air.logistics([grp], {"POL": Counter({self.region: 4})})
        cap = self.w.c.defines["NAir"]["AIR_WING_ATTACK_LOGISTICS_TRUCK_MAX_FACTOR"]
        self.assertGreaterEqual(self.air.supply_factor("POL", WARSAW), (1 - cap) * (1 - air.RAIL_LOSS_CAP) - 1e-9)
        self.air.rail.clear()
        self.air.rails_bombed([self.w.states[3544 if 3544 in self.w.states else 64]], 1e6)
        self.assertGreater(sum(self.air.rail.values()), 0)


class Supply(Shared):
    def test_transport_aircraft_carry_a_share_of_the_demand_and_burn_fuel(self):
        scale = self.w.c.defines["NCountry"]["AIR_SUPPLY_CONVERSION_SCALE"]
        planes = self.ger.air[air.TRANSPORT]
        self.assertAlmostEqual(self.air.air_supply("GER", 2 * planes * scale, commit=False), 0.5)
        self.assertEqual(self.air.air_supply("GER", planes * scale / 2, commit=False), 1.0)
        self.assertEqual(self.air.air_supply("POL", 1.0, commit=False), 0.0)       # no transports
        self.ger.fuel = 1000.0
        before = self.ger.fuel
        self.assertGreater(self.air.air_supply("GER", planes * scale), 0)
        self.assertLess(self.ger.fuel, before)


class Naval(Shared):
    def test_torpedo_bombers_sink_hulls_and_convoys_without_touching_the_fleets(self):
        eng = self.w.countries["ENG"]
        fleet, convoys = Counter(eng.fleet), eng.equipment["convoy"]
        self.assertGreater(sum(fleet.values()), 0)
        self.ger.air[air.NAVAL_BOMBER] = 72
        out = air.naval_strikes(self.w, "GER", self.air, enemies={"ENG"})
        self.assertGreater(out["hits"], 0)
        self.assertGreater(sum(out["hulls"].values()), 0)
        self.assertGreater(out["convoys"], 0)
        self.assertNotIn("ship_hull_submarine_1", out["hulls"])
        self.assertEqual(out["victims"]["ENG"]["convoys"], out["convoys"])
        self.assertEqual(Counter(eng.fleet), fleet)
        self.assertEqual(eng.equipment["convoy"], convoys)
        self.ger.air[air.NAVAL_BOMBER] = 144
        double = air.naval_strikes(self.w, "GER", self.air, enemies={"ENG"})
        self.assertGreater(double["damage"], out["damage"])
        self.ger.air[air.NAVAL_BOMBER] = 0
        self.assertEqual(air.naval_strikes(self.w, "GER", self.air, enemies={"ENG"})["damage"], 0.0)
        self.assertEqual(air.naval_strikes(self.w, "GER", self.air, enemies=set())["hits"], 0.0)

    def test_losses_of_aircraft_can_be_applied(self):
        self.ger.air[air.NAVAL_BOMBER] = 72
        out = air.naval_strikes(self.w, "GER", self.air, enemies={"ENG"}, apply=True)
        self.assertGreater(out["planes_lost"], 0)
        self.assertGreaterEqual(self.air.lost["GER"], 0)


class Paradrop(Shared):
    def test_needs_transports_seventy_percent_of_the_sky_and_range(self):
        self.air.enemies = {"GER": {"POL"}, "POL": {"GER"}}
        self.air.superiority = {self.region: {"GER": 10.0, "POL": 90.0}}
        self.assertEqual(self.air.paradrop("GER", self.region), (False, "superiority"))
        self.air.superiority = {self.region: {"GER": 70.0, "POL": 30.0}}
        self.assertAlmostEqual(self.air.superiority_ratio("GER", self.region), 0.7)
        ok, why = self.air.paradrop("GER", self.region)
        self.assertIn(why, ("ok", "range"))
        self.air.superiority = {}                                            # nobody contests the sky
        self.assertEqual(self.air.superiority_ratio("GER", self.region), 1.0)
        self.ger.air[air.TRANSPORT] = 40                                     # under MIN_PLANE_COUNT_PARADROP
        self.assertEqual(self.air.paradrop("GER", self.region), (False, "transports"))
        self.ger.air[air.TRANSPORT] = 80
        self.assertEqual(self.air.paradrop("GER", self.region, divisions=3), (False, "transports"))   # 3 x 45 > 80


class Raids(Shared):
    def test_raid_files_are_read_and_chances_follow_the_formula(self):
        raids = air.raid_types()
        self.assertIn("facility_strike", raids)
        self.assertGreaterEqual(len(raids), 10)
        facility = raids["facility_strike"]
        self.assertEqual(facility.category, "air_raids")
        self.assertEqual(facility.plane_loss("failure"), 70.0)
        self.assertEqual(len(facility.requirements), 2)
        low = facility.chance("success", dict(experience=0, air_agility=0, reliability=0, air_defence=0, air_superiority=0))
        high = facility.chance("success", dict(experience=1, air_agility=100, reliability=1, air_defence=100,
                                               air_superiority=1, intel=100))
        self.assertLess(low, 0.65)
        self.assertEqual(high, 1.0)
        self.assertGreater(facility.chance("success", dict(air_superiority=1)), facility.chance("success", dict(air_superiority=0)))
        para = [r for r in raids.values() if r.category == "paratrooper_raids"]
        self.assertTrue(para and all(r.essential.get("transport_plane_equipment", 0) > 0 for r in para if r.essential))

    def test_launch_conditions_come_from_the_files(self):
        self.assertEqual(self.air.raid_can_launch("GER", "facility_strike", "POL"), (False, "launchable"))   # no war
        self.w.add_war("GER", "POL")
        try:
            self.assertEqual(self.air.raid_can_launch("GER", "facility_strike", "POL"), (True, "ok"))
            self.ger.air["medium_plane_airframe"] = 10
            self.ger.air["large_plane_airframe"] = 10
            self.assertEqual(self.air.raid_can_launch("GER", "facility_strike", "POL"), (False, "units"))
            self.assertEqual(self.air.raid_can_launch("GER", "no_such_raid", "POL"), (False, "unknown"))
            para = next(k for k, r in air.raid_types().items() if r.category == "paratrooper_raids" and r.essential)
            self.air.superiority = {self.region: {"GER": 1.0, "POL": 9.0}}
            ok, why = self.air.raid_can_launch("GER", para, "POL", region=self.region)
            self.assertFalse(ok)
            self.assertIn(why, ("category", "allowed", "available", "launchable", "units", "superiority", "essential"))
        finally:
            self.w.wars.discard(frozenset(("GER", "POL")))


class Doctrine(Shared):
    def test_files_are_read(self):
        d = air_doctrine.doctrines(self.w.c)
        self.assertEqual(set(d.grand), {"new_strategic_destruction", "new_battlefield_support", "new_operational_integrity"})
        self.assertEqual(set(d.tracks), {"fighter_aircraft", "strike_aircraft", "medium_aircraft", "heavy_aircraft"})
        self.assertGreaterEqual(len(d.subs), 20)
        self.assertTrue(all(len(v) == 5 for v in d.rewards.values()))

    def test_grand_doctrine_subdoctrine_mastery_and_milestone_give_bonuses_to_the_air_war(self):
        d = air_doctrine.doctrines(self.w.c)
        self.assertEqual(air_doctrine.bonus(self.w, self.ger, "air_escort_efficiency"), 0.0)
        air_doctrine.set_grand(self.ger, "new_strategic_destruction")
        self.assertEqual(air_doctrine.bonus(self.w, self.ger, "air_escort_efficiency"), 0.25)
        sub = next(n for n, t in d.track_of.items() if t == "fighter_aircraft")
        self.assertTrue(air_doctrine.set_sub(self.w, self.ger, sub))
        before = air_doctrine.bonus(self.w, self.ger, "air_intercept_efficiency")
        self.assertEqual(air_doctrine.unit_bonus(self.w, self.ger, "small_plane_airframe", "air_agility"), 0.0)
        self.ger.doctrine["air"]["mastery"][sub] = sum(d.mastery_needed[sub])     # all five rewards: milestone
        self.ger.doctrine["air"]["rev"] += 1
        self.assertAlmostEqual(air_doctrine.unit_bonus(self.w, self.ger, "small_plane_airframe", "air_agility"), 0.1)
        self.assertGreater(air_doctrine.bonus(self.w, self.ger, "air_intercept_efficiency"), before)
        s = air.plane(self.w, self.ger, "small_plane_airframe", "air_superiority")
        self.air._mods.clear()
        self.air.xp["GER"] = 300.0
        out = self.air.trained("GER", "small_plane_airframe", air.FIGHTER, "air_superiority", s)
        self.assertGreater(out["air_agility"], s["air_agility"])
        self.assertGreater(self.air.efficiency("GER", air.FIGHTER), 1.0 - 1e-9)
        self.assertEqual(air_doctrine.category_of("large_plane_airframe"), "category_strat_bomber")

    def test_mastery_grows_with_aircraft_and_the_ai_buys_with_air_experience(self):
        d = air_doctrine.doctrines(self.w.c)
        air_doctrine.set_grand(self.ger, "new_strategic_destruction")
        sub = next(n for n, t in d.track_of.items() if t == "fighter_aircraft")
        air_doctrine.set_sub(self.w, self.ger, sub)
        flying, training = air_doctrine.mastery_gain(self.w, self.ger, True)[sub], air_doctrine.mastery_gain(self.w, self.ger, False)[sub]
        self.assertGreater(flying, 0)
        self.assertAlmostEqual(training, flying * d.training)
        other = self.w.countries["POL"]
        self.assertIsNone(air_doctrine.state(other)["grand"])
        other.xp["air"] = 1000.0
        from hoi.script import Ctx, weight
        air_doctrine._buy(self.w, other, d, Ctx(self.w, other), weight)
        self.assertIn(air_doctrine.state(other)["grand"], d.grand)
        self.assertLess(other.xp["air"], 1000.0)
        air_doctrine._buy(self.w, other, d, Ctx(self.w, other), weight)
        self.assertEqual(len(air_doctrine.state(other)["subs"]), 1)
        self.w.countries["POL"].doctrine.pop("air", None)


class Day(Shared):
    def test_a_day_with_everything_wired_runs_and_trains(self):
        for c in self.w.countries.values():
            if c.tag not in ("GER", "POL"):
                c.air.clear()
        self.theatre.prepare(self.ger)
        poland = self.w.countries["POL"]
        self.theatre.prepare(poland)
        self.w.add_war("GER", "POL")
        try:
            where = {}
            for tag in ("GER", "POL"):
                for dv in self.w.countries[tag].divisions:
                    where.setdefault(dv["province"], []).append((tag, dv))
            for _ in range(3):
                self.air.day(self.theatre.active(), {}, where)
        finally:
            self.w.wars.discard(frozenset(("GER", "POL")))
        self.assertIn("GER", self.air.xp)
        self.assertTrue(self.air.eff)


if __name__ == "__main__":
    unittest.main()
