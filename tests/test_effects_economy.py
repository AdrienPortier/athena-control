"""Economy and technology effects: licences, subsidies, sharing, breakthroughs, railways, MIO, projects, conditions."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from clausewitz import parse_text
from hoi import effects_economy as eco, forces
from hoi.arsenal import arsenal
from hoi.geography import geography
from hoi.script import Ctx, run, check, DEFERRED, EFFECTS, TRIGGERS
from hoi.setup import new_world


def block(text):
    return parse_text(text)


class EffectsEconomy(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.w = new_world()

    def ctx(self, tag):
        return Ctx(self.w, self.w.countries[tag])

    def test_names_are_wired(self):
        for name in ("add_equipment_subsidy", "create_production_license", "add_cic", "build_railway",
                     "add_breakthrough_progress", "complete_special_project", "add_mio_size",
                     "set_variable_to_random"):
            self.assertIn(name, EFFECTS)
            self.assertNotIn(name, DEFERRED)
        for name in ("is_in_tech_sharing_group", "has_doctrine", "political_power_growth", "can_build_railway",
                     "has_market_access_with", "num_of_owned_factories", "has_mastery_level"):
            self.assertIn(name, TRIGGERS)
        self.assertIn("mio:GER_porsche_organization", EFFECTS)

    def test_cic_bank_and_subsidy(self):
        c = self.w.countries["POR"]
        run(self.ctx("POR"), block("add_cic = 100 add_cic = -30 add_equipment_subsidy = { cic = 50 equipment_type = support_equipment seller_tags = { ENG USA } }"))
        self.assertEqual(c.cic_bank, 70)
        self.assertEqual(c.subsidies[0]["sellers"], ["ENG", "USA"])
        run(self.ctx("POR"), block("add_cic = -500"))
        self.assertEqual(c.cic_bank, 0)

    def test_market_access_is_mutual(self):
        w = self.w
        self.assertFalse(check(self.ctx("POR"), block("has_market_access_with = BRA")))
        run(self.ctx("POR"), block("give_market_access = BRA"))
        self.assertTrue(check(self.ctx("BRA"), block("has_market_access_with = POR")))

    def test_licence_lets_a_country_build_a_model_it_cannot(self):
        w = self.w
        a = arsenal(w.c)
        c = w.countries["POR"]
        c.techs = {t for t in c.techs if not any(m.startswith("light_tank") for m in a.enables.get(t, ()))}
        self.assertIsNone(forces.design(w, c, "light_tank_chassis"))
        run(self.ctx("CZE"), block("create_production_license = { target = POR equipment = { type = light_tank_chassis_1 version = 1 } cost_factor = 0 }"))
        found = forces.design(w, c, "light_tank_chassis")
        self.assertIsNotNone(found)
        self.assertEqual(found["model"], "light_tank_chassis_1")
        self.assertEqual(c.licenses[0]["granter"], "CZE")

    def test_equipment_bonus_changes_the_design_not_the_shared_one(self):
        w = self.w
        a = arsenal(w.c)
        c = w.countries["ITA"]
        model = a.best_model("infantry_equipment", c.techs)
        base = a.design(model)["stats"]["soft_attack"]
        before = forces.design(w, c, "infantry_equipment")
        run(self.ctx("ITA"), block("add_equipment_bonus = { name = test bonus = { infantry_equipment = { soft_attack = 0.5 build_cost_ic = -0.5 } } }"))
        after = forces.design(w, c, "infantry_equipment")
        self.assertAlmostEqual(after["stats"]["soft_attack"], base * 1.5, places=6)
        self.assertAlmostEqual(after["ic"], before["ic"] * 0.5, places=6)
        self.assertAlmostEqual(a.design(model)["stats"]["soft_attack"], base, places=6)

    def test_equipment_fraction_keeps_the_accounts(self):
        c = self.w.countries["SWE"]
        c.equipment["infantry_equipment"] = 1000.0
        before, gain = c.equipment["infantry_equipment"], c.script_gain["infantry_equipment"]
        run(self.ctx("SWE"), block("set_equipment_fraction = 0.25"))
        self.assertAlmostEqual(c.equipment["infantry_equipment"], 250.0)
        self.assertAlmostEqual(c.script_gain["infantry_equipment"] - gain, c.equipment["infantry_equipment"] - before)

    def test_technology_sharing_bonus(self):
        w = self.w
        eco.groups(w.c)["test_group"] = dict(per=0.1, categories=set(), available=None, faction=False)
        a, b, d = (w.countries[t] for t in ("POR", "SPR", "BEL"))
        tech = next(iter(w.c.technologies))
        body = w.c.technologies[tech]
        for t in ("POR", "SPR", "BEL"):
            run(self.ctx(t), block("add_to_tech_sharing_group = test_group"))
        self.assertTrue(check(self.ctx("POR"), block("is_in_tech_sharing_group = test_group num_tech_sharing_groups > 0")))
        b.techs.add(tech)
        d.techs.add(tech)
        self.assertAlmostEqual(eco.sharing_bonus(w, a, tech, body), 0.2)
        run(self.ctx("POR"), block("modify_tech_sharing_bonus = { id = test_group bonus = 0.05 }"))
        self.assertAlmostEqual(eco.sharing_bonus(w, a, tech, body), 0.3)
        run(self.ctx("SPR"), block("remove_from_tech_sharing_group = test_group"))
        self.assertAlmostEqual(eco.sharing_bonus(w, a, tech, body), 0.15)
        self.assertFalse(check(self.ctx("SPR"), block("is_in_tech_sharing_group = test_group")))

    def test_breakthrough_progress_turns_into_points(self):
        c = self.w.countries["HOL"]
        run(self.ctx("HOL"), block("add_breakthrough_progress = { specialization = specialization_land value = 0.6 } add_breakthrough_progress = { specialization = specialization_land value = sp_breakthrough_progress.high }"))
        self.assertEqual(c.breakthrough_points["specialization_land"], 1)
        self.assertAlmostEqual(c.breakthrough["specialization_land"], 0.1)
        run(self.ctx("HOL"), block("add_breakthrough_points = { specialization = all value = 2 }"))
        self.assertEqual(c.breakthrough_points["specialization_air"], 2)

    def test_railways_are_per_world(self):
        w = new_world()
        shared = geography(w.c)
        state = w.states[w.countries["GER"].capital]
        other = next(i for i in w.c.state_neighbours[state.id] if w.states[i].owner == "GER")
        self.assertTrue(check(Ctx(w, w.countries["GER"]), block("can_build_railway = { start_state = %d target_state = %d }" % (state.id, other))))
        before = sum(sum(x.values()) for x in shared.rails.values())
        run(Ctx(w, w.countries["GER"]), block("build_railway = { level = 1 start_state = %d target_state = %d }" % (state.id, other)))
        self.assertEqual(sum(sum(x.values()) for x in shared.rails.values()), before)
        local = w._local_geography
        self.assertGreater(sum(sum(x.values()) for x in local.rails.values()), before)
        p, q = next((p, q) for p in local.rails for q in local.rails[p] if local.rails[p][q] != shared.rails.get(p, {}).get(q))
        self.assertLessEqual(local.rails[p][q], 5)
        listed = [x for x in shared.rails if shared.rails[x]][:1][0]
        nxt = next(iter(shared.rails[listed]))
        run(Ctx(w, w.countries["GER"]), block("build_railway = { level = 2 path = { %d %d } }" % (listed, nxt)))
        self.assertEqual(local.rails[listed][nxt], min(5, shared.rails[listed][nxt] + 2))

    def test_military_industrial_organisation(self):
        w = self.w
        c = w.countries["GER"]
        run(self.ctx("GER"), block("mio:GER_porsche_organization = { add_mio_size = 2 add_mio_funds = 1100 add_mio_research_bonus = 0.1 set_mio_flag = seen }"))
        data = c.mios["GER_porsche_organization"]
        self.assertEqual(data["size"], 3)
        self.assertAlmostEqual(data["funds"], 1100 - 1048.0, delta=2)
        self.assertTrue(check(self.ctx("GER"), block("mio:GER_porsche_organization = { has_mio_size > 2 has_mio_flag = seen NOT = { has_mio_size > 3 } }")))
        run(self.ctx("GER"), block("mio:GER_porsche_organization = { complete_mio_trait = generic_mio_trait_wide_tracks }"))
        self.assertEqual(data["size"], 4)
        categories = eco._mio_field(w.c, "GER_porsche_organization", "research_categories")
        self.assertIsNotNone(categories)
        wanted = [x for x in categories if x[0] == "research_categories"][0][2]
        body = [("categories", "=", wanted)]
        self.assertGreaterEqual(eco.mio_bonus(w, c, body), 0.15)
        self.assertEqual(eco.mio_bonus(w, w.countries["FRA"], body), 0.0)

    def test_special_project_unlocks_its_equipment_and_effects(self):
        w = self.w
        c = w.countries["USA"]
        self.assertFalse(check(self.ctx("USA"), block("is_special_project_completed = sp:sp_air_radar")))
        before = sum(1 for t in c.techs if not t.startswith("sp:"))
        run(self.ctx("USA"), block("complete_special_project = { project = sp:sp_air_radar }"))
        self.assertTrue(check(self.ctx("USA"), block("is_special_project_completed = sp:sp_air_radar")))
        self.assertIn("sp:sp_air_radar", c.techs)
        self.assertTrue(check(self.ctx("USA"), block("num_researched_technologies = %d" % before)))

    def test_conditions(self):
        w = self.w
        ger = self.ctx("GER")
        self.assertTrue(check(ger, block("num_of_owned_factories > 20 num_of_controlled_factories > 20")))
        self.assertTrue(check(ger, block("political_power_growth > 0")))
        self.assertTrue(check(ger, block("has_design_based_on = infantry_equipment")))
        self.assertFalse(check(ger, block("has_doctrine = peoples_war")))
        c = w.countries["GER"]
        c.doctrine["grand"]["land"] = "mobile_warfare"
        c.doctrine["subs"]["infantry"] = "mobile_infantry"
        self.assertTrue(check(ger, block("has_doctrine = mobile_warfare has_doctrine = mobile_infantry has_subdoctrine_in_track = infantry")))
        self.assertFalse(check(ger, block("has_mastery_level = { amount = 1 sub_doctrine = mobile_infantry }")))
        c.doctrine["mastery"]["mobile_infantry"] = 1e6
        self.assertTrue(check(ger, block("has_mastery_level = { amount = 2 sub_doctrine = mobile_infantry }")))
        c.equipment["infantry_equipment"] = 0.0
        self.assertTrue(check(ger, block("stockpile_ratio = { archetype = infantry_equipment ratio < 0.5 }")))
        c.equipment["infantry_equipment"] = 1e7
        self.assertTrue(check(ger, block("stockpile_ratio = { archetype = infantry_equipment ratio > 2 }")))
        c.equipment["infantry_equipment"] = 0.0
        self.assertTrue(check(ger, block("has_resources_in_collection = { collection = { input = game:scope operators = { faction_members } name = FACTION } resource = steel amount > -100000 }")))
        state = next(s for s in w.states.values() if s.owner == "GER" and s.resources and s.free_slots() > 0 and not s.demilitarized)
        scoped = ger.into(state)
        self.assertTrue(check(scoped, block("can_construct_building = arms_factory")))
        self.assertFalse(check(scoped, block("has_resources_rights = { receiver = FRA }")))
        resource = next(iter(state.resources))
        state.rights[resource] = "FRA"
        self.assertTrue(check(scoped, block("has_resources_rights = { receiver = FRA resources = { %s } }" % resource)))

    def test_random_variables(self):
        ctx = self.ctx("GER")
        run(ctx, block("set_variable_to_random = { var = dice min = 5 max = 10 integer = yes } set_temp_variable_to_random = roll randomize_variable = unit"))
        self.assertIn(ctx.w.countries["GER"].variables["dice"], (5.0, 6.0, 7.0, 8.0, 9.0))
        self.assertTrue(0 <= ctx.temps["roll"] < 1)
        self.assertTrue(0 <= ctx.w.countries["GER"].variables["unit"] < 1)


if __name__ == "__main__":
    unittest.main()
