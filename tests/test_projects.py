"""Special projects, scientists, rockets and nuclear weapons (lot 7.6): quick checks on the 1936 world."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from clausewitz import get, parse_text
from hoi import characters as C
from hoi import projects as P
from hoi.script import Ctx, run, check, DEFERRED, EFFECTS, TRIGGERS, COLLECTIONS
from hoi.setup import new_world


def block(text):
    return parse_text(text)


class Projects(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.w = new_world()

    def setUp(self):
        w = self.w
        for tag in ("GER", "POR", "ITA", "USA", "ENG"):
            c = w.countries[tag]
            for name in [n for n in c.characters if "_generated_" in n]:
                del c.characters[name]
                C.chars(w).pop(name, None)
            for name in c.characters:
                ch = C.chars(w).get(name)
                if ch is not None:
                    ch.scientist, ch.scientist_loaded = None, False

    def ctx(self, tag="GER"):
        return Ctx(self.w, self.w.countries[tag])

    def fresh(self, tag="GER", spec="specialization_nuclear", state=None):
        """A country with one facility and no running project; returns (country, facility state id)."""
        w = self.w
        c = w.countries[tag]
        w.sp = None
        P.state(w)
        c.projects.clear()
        c.techs.add("atomic_research")
        owned = sorted(w.owned[tag])
        i = state or owned[0]
        b = P.facility_building(spec)
        w.states[i].buildings[b] = 1
        w.controlled[tag].add(i)
        return c, i

    # ------------------------------------------------------------ the files
    def test_names_are_wired(self):
        for name in ("add_scientist_xp", "add_scientist_level", "generate_scientist_character", "add_nuclear_bombs",
                     "add_nukes", "launch_nuke", "set_project_flag", "add_project_progress_ratio",
                     "injure_scientist_for_days", "raid_reduce_project_progress_ratio"):
            self.assertIn(name, EFFECTS)
            self.assertNotIn(name, DEFERRED)
        self.assertNotIn("random_scientist", DEFERRED)
        for name in ("has_scientist_level", "is_active_scientist", "has_project_flag", "var:scientist"):
            self.assertIn(name, TRIGGERS)
        self.assertIn("scientist", COLLECTIONS)

    def test_projects_and_constants_come_from_the_files(self):
        c = self.w.c
        defs = P.project_defs(c)
        self.assertEqual(len(defs), 49)
        bomb = defs["sp_nuclear_bomb"]
        self.assertEqual(bomb["spec"], "specialization_nuclear")
        self.assertEqual(bomb["time"], 100.0)
        self.assertEqual(bomb["complexity"], (10.0, 15.0))
        self.assertEqual(bomb["parents"], ["sp_nuclear_reactor"])
        self.assertEqual(bomb["resources"], {"steel": 2.0, "tungsten": 8.0, "chromium": 2.0})
        self.assertEqual(P.project_defs(c)["sp_rockets_flying_bomb"]["breakthrough_cost"], {"specialization_air": 2.0})
        self.assertEqual(P.constant(c, "constant:sp_progress.gain.medium"), 0.1)
        self.assertEqual(P.thresholds(), (100.0, 100.0, 300.0, 700.0, 1500.0))
        self.assertEqual(P.level_speed()[-1], 0.25)
        self.assertEqual(P.recruit_costs(), (25.0, 50.0, 75.0, 100.0))
        self.assertGreater(len(P.reward_defs(c)), 20)
        self.assertIn("scientist_trait_genius", P.trait_defs(c))

    # ------------------------------------------------------------ scientists
    def test_scientist_role_comes_from_the_character_files(self):
        w = self.w
        ch = C.char(w, "GER_heisenberg")
        self.assertEqual(P.level(w, ch, "specialization_nuclear"), 2)
        self.assertIn("scientist_trait_bright", P.role(w, ch)["traits"])
        self.assertIn(ch, P.scientists(w, w.countries["GER"]))
        self.assertIsNone(P.role(w, C.char(w, "GER_adolf_hitler")))

    def test_xp_levels_up_and_traits_scale_it(self):
        w = self.w
        c = w.countries["GER"]
        ch = P.generate(w, c, {"specialization_air": 1}, ["scientist_trait_genius"])
        run(Ctx(w, c, this=ch), block("add_scientist_xp = { experience = 150 specialization = specialization_air }"))
        self.assertEqual(P.level(w, ch, "specialization_air"), 2)             # 150 xp, 100 needed for 1 -> 2
        run(Ctx(w, c, this=ch), block("add_scientist_level = { specialization = specialization_air level = 2 }"))
        self.assertEqual(P.level(w, ch, "specialization_air"), 4)
        run(Ctx(w, c, this=ch), block("add_scientist_xp = { experience = constant:sp_scientist_xp_gain.low specialization = specialization_land }"))
        self.assertAlmostEqual(P.role(w, ch)["xp"]["specialization_land"], 70.0)
        self.assertTrue(check(Ctx(w, c, this=ch), block("has_scientist_level = { level > 3 specialization = specialization_air }")))
        self.assertFalse(check(Ctx(w, c, this=ch), block("has_scientist_level = { level > 4 specialization = specialization_air }")))

    def test_generate_and_iterators(self):
        w = self.w
        c = w.countries["POR"]
        before = len(P.scientists(w, c))
        run(self.ctx("POR"), block("generate_scientist_character = { skills = { specialization_nuclear = 2 } traits = { scientist_trait_bright } }"))
        self.assertEqual(len(P.scientists(w, c)), before + 1)
        self.assertTrue(check(self.ctx("POR"), block("any_scientist = { has_scientist_level = { level > 1 specialization = specialization_nuclear } }")))
        run(self.ctx("POR"), block("random_scientist = { limit = { has_scientist_level = { level > 1 specialization = specialization_nuclear } } add_scientist_level = { specialization = specialization_nuclear level = 1 } }"))
        self.assertTrue(check(self.ctx("POR"), block("any_scientist = { has_scientist_level = { level > 2 specialization = specialization_nuclear } }")))

    def test_recruiting_costs_political_power(self):
        w = self.w
        c = w.countries["ITA"]
        c.political_power = 500.0
        cost = P.recruit_cost(w, c)
        ch = P.recruit(w, "ITA", "specialization_air")
        self.assertIsNotNone(ch)
        self.assertEqual(c.political_power, 500.0 - cost)
        self.assertEqual(P.level(w, ch, "specialization_air"), 1)
        c.political_power = 0.0
        self.assertIsNone(P.recruit(w, "ITA", "specialization_air"))

    # ------------------------------------------------------------ starting and running a project
    def test_start_needs_breakthrough_facility_scientist_and_parent(self):
        w = self.w
        c, i = self.fresh()
        self.assertEqual(P.can_start(w, "GER", "sp_nuclear_bomb"), (False, "parent"))
        c.techs.discard("atomic_research")
        self.assertEqual(P.can_start(w, "GER", "sp_nuclear_reactor")[1], "available")
        c.techs.add("atomic_research")
        self.assertEqual(P.can_start(w, "GER", "sp_nuclear_reactor"), (True, ""))
        w.states[i].buildings["nuclear_facility"] = 0
        self.assertEqual(P.can_start(w, "GER", "sp_nuclear_reactor")[1], "facility")
        w.states[i].buildings["nuclear_facility"] = 1
        c.techs.add("experimental_rockets")
        w.states[i].buildings["air_facility"] = 1
        c.breakthrough_points["specialization_air"] = 1
        self.assertEqual(P.can_start(w, "GER", "sp_rockets_flying_bomb")[1], "breakthrough")
        c.breakthrough_points["specialization_air"] = 2
        self.assertNotEqual(P.can_start(w, "GER", "sp_rockets_flying_bomb")[1], "breakthrough")
        c.techs.discard("experimental_rockets")
        w.states[i].buildings["air_facility"] = 0
        for ch in P.scientists(w, c):
            P.role(w, ch)["skills"]["specialization_nuclear"] = 0
        self.assertEqual(P.can_start(w, "GER", "sp_nuclear_reactor")[1], "scientist")

    def test_speed_follows_the_scientist_level_and_traits(self):
        w = self.w
        c, i = self.fresh()
        for ch in P.scientists(w, c):
            P.role(w, ch)["skills"]["specialization_nuclear"] = 0
        ch = P.generate(w, c, {"specialization_nuclear": 1}, [])
        rec = P.start(w, "GER", "sp_nuclear_reactor")
        self.assertIsNotNone(rec)
        self.assertEqual(rec["scientist"], ch.name)
        eco, c.eco = c.eco, None                                              # no resource shortage here
        slow = P.speed_factor(w, c, rec)
        self.assertAlmostEqual(slow, 1 + P.level_speed()[1], places=2)
        P.add_level(w, ch, "specialization_nuclear", 4)
        P.role(w, ch)["traits"].append("scientist_trait_genius")
        fast = P.speed_factor(w, c, rec)
        self.assertGreater(fast, slow + 0.2)
        P.injure(w, ch, 30)
        self.assertEqual(P.speed_factor(w, c, rec), 0.0)
        c.eco = eco

    def test_iterations_progress_and_complete_the_project(self):
        w = self.w
        c, i = self.fresh()
        for ch in P.scientists(w, c):
            P.role(w, ch)["skills"]["specialization_nuclear"] = 0
        sci = P.generate(w, c, {"specialization_nuclear": 3}, [])
        rec = P.start(w, "GER", "sp_nuclear_reactor")
        p = P.project_defs(w.c)["sp_nuclear_reactor"]
        xp_before = P.role(w, sci)["xp"]["specialization_nuclear"]
        P.advance(w, c, 1.0)
        self.assertGreater(rec["iter"], 0.0)                                   # a fraction of the first iteration
        self.assertEqual(rec["iterations"], 0)
        speed = P.speed_factor(w, c, rec)
        P.advance(w, c, p["time"] / speed)
        self.assertGreaterEqual(rec["iterations"], 1)
        self.assertGreater(rec["progress"] + (100 if "sp_nuclear_reactor" in c.projects else 0), 0)
        for _ in range(60):
            if "sp_nuclear_reactor" in c.projects:
                break
            P.advance(w, c, p["time"])
        self.assertIn("sp_nuclear_reactor", c.projects)
        self.assertEqual(P.active(w, "GER"), {})                              # facility and scientist freed
        self.assertIn("sp:sp_nuclear_reactor", c.techs)
        self.assertTrue(check(self.ctx(), block("is_special_project_completed = sp:sp_nuclear_reactor")))
        level_or_xp = P.level(w, sci, "specialization_nuclear") > 3 or P.role(w, sci)["xp"]["specialization_nuclear"] > xp_before
        self.assertTrue(level_or_xp)                                          # completion experience went to the scientist

    def test_rewards_use_thresholds_flags_and_weights(self):
        w = self.w
        c, i = self.fresh(spec="specialization_air")
        c.breakthrough_points["specialization_air"] = 5
        c.techs.add("experimental_rockets")
        P.generate(w, c, {"specialization_air": 2}, [])
        rec = P.start(w, "GER", "sp_rockets_flying_bomb")
        self.assertIsNotNone(rec)
        names = {n for n, _, _ in P.eligible_rewards(w, c, rec)}
        self.assertIn("sp_rocket_design_choice_reward", names)               # unique reward, threshold 0..50
        rec["progress"] = 60.0
        names = {n for n, _, _ in P.eligible_rewards(w, c, rec)}
        self.assertNotIn("sp_rocket_design_choice_reward", names)
        rec["progress"] = 10.0
        rec["fired"].append("sp_rocket_design_choice_reward")
        names = {n for n, _, _ in P.eligible_rewards(w, c, rec)}
        self.assertNotIn("sp_rocket_design_choice_reward", names)             # fire_only_once
        run(P.context(w, c, rec), block("FROM = { add_project_progress_ratio = constant:sp_progress.gain.medium set_project_flag = test_flag }"))
        self.assertAlmostEqual(rec["progress"], 20.0)
        self.assertIn("test_flag", rec["flags"])
        self.assertTrue(check(P.context(w, c, rec), block("has_project_flag = test_flag")))
        run(P.context(w, c, rec), block("FROM = { add_project_progress_ratio = constant:sp_progress.loss.high }"))
        self.assertAlmostEqual(rec["progress"], 5.0)

    def test_player_chooses_the_option(self):
        w = self.w
        c, i = self.fresh(spec="specialization_air")
        c.breakthrough_points["specialization_air"] = 5
        c.techs.add("experimental_rockets")
        P.generate(w, c, {"specialization_air": 2}, [])
        rec = P.start(w, "GER", "sp_rockets_flying_bomb")
        body = P.project_defs(w.c)["sp_rockets_flying_bomb"]["unique"]["sp_rocket_design_choice_reward"]
        self.assertEqual(get(P._choose_option(w, c, rec, "x", body), "token"), "sp_rocket_design_choice_reward_balanced")
        P.state(w)["manual"].add("GER")
        old, P.CHOOSE = P.CHOOSE, lambda *a: "sp_rocket_design_choice_reward_payload"
        try:
            self.assertEqual(get(P._choose_option(w, c, rec, "x", body), "token"), "sp_rocket_design_choice_reward_payload")
        finally:
            P.CHOOSE = old
        before = len(c.equipment_bonuses)
        P.apply_output(w, c, rec, [("equipment_bonus", "=", [("guided_missile_equipment", "=", [("air_bombing", "=", "0.15")])])])
        self.assertEqual(len(c.equipment_bonuses), before + 1)

    def test_a_lost_facility_suspends_the_project_and_a_raid_sets_it_back(self):
        w = self.w
        c, i = self.fresh()
        for ch in P.scientists(w, c):
            P.role(w, ch)["skills"]["specialization_nuclear"] = 0
        P.generate(w, c, {"specialization_nuclear": 2}, [])
        rec = P.start(w, "GER", "sp_nuclear_reactor")
        rec["progress"] = 40.0
        run(Ctx(w, c, this=w.states[i]), block("raid_reduce_project_progress_ratio = 0.15"))
        self.assertAlmostEqual(rec["progress"], 25.0)
        w.controlled["GER"].discard(i)
        try:
            P.advance(w, c, 30.0)
            self.assertTrue(rec["halted"])
            self.assertEqual(rec["iter"], 0.0)
        finally:
            w.controlled["GER"].add(i)

    def test_basic_research_gives_breakthrough_points_and_xp(self):
        w = self.w
        c, i = self.fresh(spec="specialization_naval")
        for ch in P.scientists(w, c):
            P.role(w, ch)["skills"]["specialization_naval"] = 0
        sci = P.generate(w, c, {"specialization_naval": 2}, [])
        c.breakthrough["specialization_naval"] = 0.0
        c.breakthrough_points["specialization_naval"] = 0
        got = P.basic_research(w, c, 365.0)
        self.assertIn(("specialization_naval", sci.name), got)
        expected = 365 * (12 + 5 * 2) / 10000.0
        total = c.breakthrough_points["specialization_naval"] + c.breakthrough["specialization_naval"]
        self.assertAlmostEqual(total, expected, places=6)
        self.assertAlmostEqual(P.role(w, sci)["xp"]["specialization_naval"], 365 * 0.28, places=6)   # level 2 -> 3 needs 300
        self.assertEqual(P.level(w, sci, "specialization_naval"), 2)
        self.assertGreater(P.basic_research_bonus(w, c, ["specialization_naval"]), 0.0)

    def test_ai_starts_by_ai_will_do_and_the_week_runs(self):
        w = self.w
        c, i = self.fresh(spec="specialization_air")
        c.breakthrough_points["specialization_air"] = 6
        for ch in P.scientists(w, c):
            P.role(w, ch)["skills"]["specialization_air"] = 0
        P.generate(w, c, {"specialization_air": 2}, [])
        c.techs.add("experimental_rockets")
        ranked = P.ai_choices(w, c)
        self.assertTrue(ranked)
        self.assertIn("sp_rockets_flying_bomb", ranked)
        P.weekly(w)
        self.assertEqual(len(P.active(w, "GER")), 1)
        self.assertEqual(len(P.describe(w, "GER")), 1)
        c.techs.discard("experimental_rockets")

    # ------------------------------------------------------------ nuclear weapons and rockets
    def test_bomb_production_follows_tech_and_reactors(self):
        w = self.w
        c = w.countries["USA"]
        w.sp = None
        c.techs.discard("nukes")
        P.produce_nukes(w, c, 100.0)
        self.assertEqual(P.nukes(w, "USA")["nuclear_bomb"], 0.0)
        c.techs.add("nukes")
        c.tech_mods = None
        before = P.production_per_day(w, c)[0]
        self.assertAlmostEqual(before, 0.5 / 2555.0, places=9)
        i = sorted(w.owned["USA"])[0]
        w.controlled["USA"].add(i)
        w.states[i].buildings["nuclear_reactor"] = 1
        try:
            self.assertAlmostEqual(P.production_per_day(w, c)[0], 0.5 * (1 + 3) / 2555.0, places=9)
        finally:
            w.states[i].buildings["nuclear_reactor"] = 0
            c.techs.discard("nukes")
            c.tech_mods = None
        run(self.ctx("USA"), block("add_nuclear_bombs = 2"))
        self.assertEqual(P.nukes(w, "USA")["nuclear_bomb"], 2.0)

    def test_nuke_consumes_a_bomb_and_hurts_war_support_and_divisions(self):
        w = self.w
        w.sp = None
        w.global_flags.pop("first_nuke_dropped", None)
        target = next(s for s in w.states.values() if s.owner == "ENG" and s.controller == "ENG")
        target.buildings["infrastructure"] = 5
        target.victory_points = {1: 10}
        w.countries["ENG"].war_support = 0.8
        p = target.provinces[0]
        w.countries["ENG"].divisions.append(dict(template="x", province=p, str=1.0))
        P.add_nukes(w, "USA", 1)
        self.assertIsNone(P.launch_nuke(w, "USA", state_id=target.id, use_nuke=True, nuke_type="thermonuclear_bomb"))
        report = P.launch_nuke(w, "USA", state_id=target.id, use_nuke=True)
        self.assertEqual(P.nukes(w, "USA")["nuclear_bomb"], 0.0)
        self.assertGreaterEqual(report["damage"], 0.1)
        self.assertLessEqual(report["damage"], 0.9)
        self.assertAlmostEqual(w.countries["ENG"].war_support, 0.8 - 0.2)
        d = w.countries["ENG"].divisions[-1]
        self.assertAlmostEqual(d["str"], 1.0 - report["damage"])
        self.assertTrue(report["first"])
        self.assertIn("first_nuke_dropped", w.global_flags)
        w.countries["ENG"].divisions.pop()
        run(self.ctx("USA"), block(f"launch_nuke = {{ state = {target.id} use_nuke = no }}"))
        self.assertEqual(len(P.state(w)["dropped"]), 2)

    def test_design_bonus_is_recorded_and_used_up(self):
        w = self.w
        w.sp = None
        run(self.ctx("GER"), block("add_design_template_bonus = { name = x uses = 2 cost_factor = 0.5 equipment = a equipment = b }"))
        self.assertEqual(P.design_bonus(w, "GER", "b"), 0.5)
        self.assertEqual(P.use_design_bonus(w, "GER", "a"), 0.5)
        self.assertEqual(P.use_design_bonus(w, "GER", "a"), 0.5)
        self.assertEqual(P.use_design_bonus(w, "GER", "a"), 1.0)

    def test_rockets_are_limited_by_sites_and_stock(self):
        w = self.w
        c = w.countries["GER"]
        eng = next(s for s in w.states.values() if s.owner == "ENG" and s.controller == "ENG")
        eng.buildings["arms_factory"] = 4
        eng.damage["arms_factory"] = 0
        i = sorted(w.owned["GER"])[0]
        w.controlled["GER"].add(i)
        w.states[i].buildings["rocket_site"] = 0
        c.equipment["guided_missile_equipment_1"] = 300
        self.assertIsNone(P.rocket_barrage(w, "GER", eng.id))                   # no rocket site, no capacity
        w.states[i].buildings["rocket_site"] = 2
        try:
            self.assertEqual(P.rocket_capacity(w, "GER"), 200.0)
            report = P.rocket_barrage(w, "GER", eng.id, wanted=500)
            self.assertEqual(report["fired"], 200.0)
            self.assertEqual(c.equipment["guided_missile_equipment_1"], 100)
            self.assertGreater(eng.damage["arms_factory"], 0.0)
        finally:
            w.states[i].buildings["rocket_site"] = 0
            c.equipment["guided_missile_equipment_1"] = 0


if __name__ == "__main__":
    unittest.main()
