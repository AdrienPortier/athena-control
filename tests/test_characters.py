"""Characters: leaders, unit leaders, advisors as scopes, effects and conditions (quick checks on the 1936 world)."""
import unittest

from clausewitz import parse_text
from hoi import characters as C
from hoi import effects_characters as E
from hoi import generals
from hoi.modifiers import total
from hoi.script import Ctx, run, check, TRIGGERS, EFFECTS, COLLECTIONS
from hoi.setup import new_world


def block(text):
    return parse_text(text)


class Characters(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.w = new_world()

    def ctx(self, tag):
        return Ctx(self.w, self.w.countries[tag])

    def test_scope_names_are_the_characters_of_the_files(self):
        self.assertEqual(E.CHARACTER_NAMES, set(self.w.c.characters))

    def test_every_branched_name_is_registered(self):
        effects = ("add_country_leader_role create_country_leader retire_country_leader kill_country_leader "
                   "remove_country_leader_role add_country_leader_trait remove_country_leader_trait "
                   "swap_country_leader_traits swap_ruler_traits set_nationality set_character_flag clr_character_flag "
                   "add_trait remove_trait add_corps_commander_role add_field_marshal_role create_corps_commander "
                   "create_field_marshal promote_leader add_skill_level add_unit_leader_trait add_advisor_role "
                   "activate_advisor deactivate_advisor remove_advisor_role promote_character").split()
        conditions = ("has_trait has_character_flag has_country_leader_with_trait is_country_leader "
                      "has_country_leader_ideology can_be_country_leader is_hired_as_advisor is_field_marshal "
                      "is_unit_leader has_ideology skill").split()
        collections = "character unit_leader army_leader navy_leader country_leader".split()
        self.assertEqual([n for n in effects if n not in EFFECTS], [])
        self.assertEqual([n for n in conditions if n not in TRIGGERS], [])
        self.assertEqual([n for n in collections if n not in COLLECTIONS], [])

    def test_the_ruling_leader_is_read_from_the_files_and_kept_in_step(self):
        ger = self.w.countries["GER"]
        ch, role, ideology = C.ruling(self.w, ger)
        self.assertEqual((ch.name, ideology), ("GER_adolf_hitler", "nazism"))
        self.assertEqual(ger.leader, "GER_adolf_hitler")
        ctx = self.ctx("GER")
        self.assertTrue(check(ctx, block("has_country_leader_with_trait = GER_der_fuhrer")))
        self.assertTrue(check(ctx, block("has_country_leader_ideology = nazism")))
        self.assertTrue(check(ctx, block("has_country_leader_ideology = fascism")))
        self.assertFalse(check(ctx, block("has_country_leader_ideology = marxism")))
        self.assertTrue(check(ctx, block("has_country_leader = { character = GER_adolf_hitler ruling_only = yes }")))

    def test_a_character_is_a_scope(self):
        ctx = self.ctx("GER")
        self.assertTrue(check(ctx, block("GER_adolf_hitler = { is_country_leader = yes has_trait = GER_der_fuhrer "
                                         "has_ideology = nazism can_be_country_leader = yes }")))
        self.assertFalse(check(ctx, block("GER_adolf_hitler = { is_field_marshal = yes }")))
        self.assertTrue(check(ctx, block("any_character = { is_character = GER_erich_von_manstein skill > 3 }")))
        self.assertTrue(check(ctx, block("any_army_leader = { has_trait = brilliant_strategist }")))
        self.assertTrue(check(ctx, block("any_unit_leader = { is_navy_leader = yes }")))
        self.assertFalse(check(self.ctx("LUX"), block("any_army_leader = { skill > 8 }")))

    def test_swapping_the_ruler_traits_changes_the_modifiers_of_the_country(self):
        ctx = self.ctx("ITA")
        ita = ctx.country
        before = total(self.w, ita, "political_power_factor")["political_power_factor"]
        run(ctx, block("swap_ruler_traits = { remove = il_duce add = dictator }"))
        self.assertTrue(check(ctx, block("has_country_leader_with_trait = dictator")))
        self.assertFalse(check(ctx, block("has_country_leader_with_trait = il_duce")))
        self.assertAlmostEqual(total(self.w, ita, "political_power_factor")["political_power_factor"] - before, 0.25 - 0.0,
                               delta=0.5)
        run(ctx, block("add_country_leader_trait = { trait = dictator2 } remove_country_leader_trait = dictator"))
        self.assertTrue(check(ctx, block("has_country_leader_with_trait = dictator2")))

    def test_creating_a_leader_promotes_him_and_retiring_him_falls_back(self):
        ctx = self.ctx("FRA")
        fra = ctx.country
        old = fra.leader
        run(ctx, block('create_country_leader = { name = "Test Leader" ideology = conservatism traits = { dictator } '
                       'expire = "1965.1.1" }'))
        self.assertEqual(fra.leader, "Test Leader")
        self.assertTrue(check(ctx, block('has_country_leader = { name = "Test Leader" ruling_only = yes }')))
        self.assertTrue(check(ctx, block("has_country_leader_with_trait = dictator")))
        run(ctx, block("retire_country_leader = yes"))
        self.assertNotEqual(fra.leader, "Test Leader")
        self.assertNotEqual(fra.leader, None)
        self.assertNotIn("Test Leader", [x.name for x in C.members(self.w, fra) if C.is_party_leader(self.w, x)])
        self.assertIsNotNone(old)

    def test_a_government_change_gives_the_party_leader(self):
        ctx = self.ctx("SPR") if "SPR" in self.w.countries else self.ctx("POL")
        c = ctx.country
        run(ctx, block("set_politics = { ruling_party = communism }"))
        ch, _, ideology = C.ruling(self.w, c)
        self.assertEqual(c.leader, ch.name if ch else None)
        if ch:
            self.assertEqual(C.defs().group_of(ideology), "communism")

    def test_killing_the_leader_marks_him_dead(self):
        ctx = self.ctx("BEL")
        bel = ctx.country
        name = bel.leader
        run(ctx, block("kill_country_leader = yes"))
        self.assertIn(name, bel.dead_characters)
        self.assertNotEqual(bel.leader, name)

    def test_leader_roles_are_added_removed_and_promoted_from_the_character_scope(self):
        ctx = self.ctx("AUS")
        aus = ctx.country
        name = next(n for n in aus.characters if n not in aus.dead_characters)
        run(ctx, block(f"{name} = {{ add_country_leader_role = {{ promote_leader = yes country_leader = "
                       f"{{ ideology = despotism expire = \"1965.1.1.1\" traits = {{ dictator }} }} }} }}"))
        self.assertEqual(C.party_leader(self.w, aus, "neutrality")[0].name, name)
        self.assertTrue(check(ctx, block(f"{name} = {{ can_be_country_leader = yes has_ideology = despotism }}")))
        run(ctx, block(f"{name} = {{ remove_country_leader_role = {{ ideology = despotism }} }}"))
        self.assertFalse(check(ctx, block(f"{name} = {{ has_ideology = despotism }}")))

    def test_flags_traits_and_levels_of_a_unit_leader(self):
        ctx = self.ctx("HUN")
        hun = ctx.country
        run(ctx, block('create_corps_commander = { name = "Test General" traits = { infantry_officer } skill = 2 '
                       "attack_skill = 2 defense_skill = 2 planning_skill = 2 logistics_skill = 2 }"))
        self.assertTrue(check(ctx, block('any_army_leader = { is_character = "Test General" is_corps_commander = yes }')))
        run(ctx, block("every_army_leader = { limit = { is_character = \"Test General\" } "
                       "set_character_flag = marked add_unit_leader_trait = trickster add_skill_level = 2 add_attack = 1 }"))
        self.assertTrue(check(ctx, block('any_army_leader = { has_character_flag = marked has_trait = trickster '
                                         'skill = 4 attack_skill_level = 3 }')))
        run(ctx, block("random_unit_leader = { limit = { has_character_flag = marked } clr_character_flag = marked "
                       "remove_unit_leader_trait = trickster promote_leader = yes }"))
        self.assertFalse(check(ctx, block("any_unit_leader = { has_character_flag = marked }")))
        self.assertTrue(check(ctx, block('any_army_leader = { is_character = "Test General" is_field_marshal = yes }')))
        self.assertFalse(check(ctx, block('any_army_leader = { is_character = "Test General" has_trait = trickster }')))

    def test_changing_the_staff_changes_what_the_war_reads(self):
        ctx = self.ctx("GER")
        ger = ctx.country
        before = generals.team(self.w, ger)
        run(ctx, block("every_army_leader = { add_skill_level = 1 add_attack = 1 add_planning = 1 }"))
        after = generals.team(self.w, ger)
        self.assertGreater(after["attack"], before["attack"])
        self.assertGreater(after["planning"], before["planning"])
        self.assertEqual(before["logistics"], after["logistics"])

    def test_nationality_moves_the_character(self):
        ctx = self.ctx("GER")
        src = self.w.countries["NOR"]
        name = next(n for n in src.characters if n not in src.dead_characters)
        run(Ctx(self.w, src), block(f"{name} = {{ set_nationality = GER }}"))
        self.assertIn(name, self.w.countries["GER"].characters)
        self.assertNotIn(name, src.characters)
        self.assertEqual(C.char(self.w, name).nat, "GER")
        self.assertTrue(check(ctx, block(f"has_character = {name}")))

    def test_advisors_hired_give_their_modifiers(self):
        ger = self.w.countries["GER"]
        key = "production_speed_arms_factory_factor"
        before = total(self.w, ger, key)[key]
        ger.political_power = 500.0
        self.assertIsNone(C.hire_advisor(self.w, ger, "hjalmar_schacht"))
        self.assertIn("hjalmar_schacht", ger.ideas)
        self.assertAlmostEqual(total(self.w, ger, key)[key] - before, 0.1)
        self.assertEqual(ger.political_power, 425.0)
        ctx = Ctx(self.w, ger)
        self.assertTrue(check(ctx, block("GER_hjalmar_schacht = { is_hired_as_advisor = yes is_political_advisor = yes }")))
        run(ctx, block("deactivate_advisor = hjalmar_schacht"))
        self.assertAlmostEqual(total(self.w, ger, key)[key], before)
        self.assertFalse(check(ctx, block("GER_hjalmar_schacht = { is_hired_as_advisor = yes }")))
        run(ctx, block("activate_advisor = GER_hjalmar_schacht"))
        self.assertIn("hjalmar_schacht", ger.ideas)
        self.assertEqual(C.hire_advisor(self.w, ger, "hjalmar_schacht"), "already hired")

    def test_an_advisor_role_is_added_and_removed_by_script(self):
        ctx = self.ctx("AFG")
        afg = ctx.country
        name = next(n for n in afg.characters if n not in afg.dead_characters)
        run(ctx, block(f"add_advisor_role = {{ character = {name} advisor = {{ slot = political_advisor cost = 100 "
                       f"idea_token = test_token_afg traits = {{ dictator }} }} }}"))
        self.assertTrue(check(ctx, block(f"{name} = {{ is_advisor = yes has_advisor_role = political_advisor }}")))
        run(ctx, block("activate_advisor = test_token_afg"))
        self.assertIn("test_token_afg", afg.ideas)
        run(ctx, block(f"remove_advisor_role = {{ character = {name} slot = political_advisor }}"))
        self.assertNotIn("test_token_afg", afg.ideas)


if __name__ == "__main__":
    unittest.main()
