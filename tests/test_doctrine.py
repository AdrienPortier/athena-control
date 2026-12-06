"""Land doctrines and combat tactics."""
import unittest

from hoi import doctrine, tactics
from hoi.setup import new_world


class Doctrines(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.w = new_world()

    def test_the_history_gives_each_country_its_grand_doctrine(self):
        w = self.w
        self.assertEqual(w.countries["GER"].doctrine["grand"]["land"], "new_mobile_warfare")
        self.assertEqual(w.countries["FRA"].doctrine["grand"]["land"], "grand_battleplan")
        self.assertEqual(w.countries["SOV"].doctrine["grand"]["land"], "mass_assault")

    def test_mobile_warfare_gives_planning_and_speed(self):
        e = doctrine.effects(self.w, self.w.countries["GER"])
        self.assertAlmostEqual(e.plain["planning_speed"], 0.20)
        self.assertAlmostEqual(e.plain["army_speed_factor"], 0.10)
        self.assertIn("tactic_unexpected_thrust", e.tactics)

    def test_rewards_come_with_mastery_in_order(self):
        w = self.w
        c = w.countries["POL"]
        doctrine.set_sub(w, c, "armored_spearhead")
        none = doctrine.effects(w, c)
        self.assertIn("tactic_breakthrough", none.tactics)           # activation effect
        self.assertNotIn("category_all_armor", none.unit)
        doctrine.add_mastery(w, c, "armored_spearhead", 200)         # two rewards
        two = doctrine.effects(w, c)
        self.assertAlmostEqual(two.unit["category_all_armor"]["breakthrough"], 0.1)
        doctrine.add_mastery(w, c, "armored_spearhead", 300)         # all five
        five = doctrine.effects(w, c)
        self.assertGreater(five.unit["category_tanks"]["breakthrough"], 0.15)

    def test_a_battalion_gets_the_bonus_of_its_category(self):
        w = self.w
        c = w.countries["ITA"]
        doctrine.set_sub(w, c, "armored_spearhead")
        doctrine.add_mastery(w, c, "armored_spearhead", 200)
        e = doctrine.effects(w, c)
        tank = [(n, u) for n, u in __import__("hoi.arsenal", fromlist=["arsenal"]).arsenal(w.c).units.items()
                if "category_all_armor" in __import__("clausewitz").values(__import__("clausewitz").get(u, "categories", []))]
        self.assertTrue(tank)
        self.assertGreater(e.for_unit(*tank[0]).get("breakthrough", 0.0), 0.0)

    def test_the_purchase_costs_experience_and_the_land_doctrine_factor(self):
        w = self.w
        c = w.countries["FRA"]
        self.assertAlmostEqual(doctrine.cost(w, c, 100.0), 150.0)    # FRA_victors_of_wwi: +50 %


class Tactics(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.w = new_world()

    def facts(self, attacker, hardness=0.1):
        return dict(attacker=attacker, hardness=hardness, skill=2.0, advantage=0.0, artillery=0.3,
                    frontage_full=True, has_reserves=True, terrain="plains")

    def test_without_doctrine_only_the_basic_tactics_are_drawn(self):
        names = {t.name for _, t in tactics.draw(self.w.c, self.facts(True), set())}
        self.assertIn("tactic_basic_attack", names)
        self.assertNotIn("tactic_blitz", names)

    def test_a_tactic_needs_its_doctrine_and_its_trigger(self):
        c = self.w.c
        with_doctrine = {t.name for _, t in tactics.draw(c, self.facts(True), {"tactic_unexpected_thrust"})}
        self.assertIn("tactic_unexpected_thrust", with_doctrine)
        armour = {t.name for _, t in tactics.draw(c, self.facts(True, 0.7), {"tactic_breakthrough"})}
        self.assertIn("tactic_breakthrough", armour)
        infantry = {t.name for _, t in tactics.draw(c, self.facts(True, 0.1), {"tactic_breakthrough"})}
        self.assertNotIn("tactic_breakthrough", infantry)

    def test_probabilities_add_up_to_one(self):
        draw = tactics.draw(self.w.c, self.facts(True), {"tactic_unexpected_thrust"})
        self.assertAlmostEqual(sum(p for p, _ in draw), 1.0)

    def test_an_attacker_tactic_helps_the_attacker(self):
        c = self.w.c
        base = tactics.expected(c, self.facts(True), self.facts(False), set(), set())
        thrust = tactics.expected(c, self.facts(True), self.facts(False), {"tactic_unexpected_thrust"}, set())
        self.assertGreater(thrust[0], base[0])


if __name__ == "__main__":
    unittest.main()


class Generals(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.w = new_world()

    def test_commanders_are_read_and_levels_bounded(self):
        from hoi import generals
        g = generals.generals(self.w.c).leaders
        self.assertGreater(len(g), 500)
        for x in g.values():
            for s in generals.STATS:
                self.assertTrue(1 <= x[s] <= 10)

    def test_a_country_with_more_commanders_has_a_better_staff(self):
        from hoi import generals
        w = self.w
        for tag in ("GER", "ITA"):
            w.countries[tag].divisions = [None] * 24
        ger, ita = generals.team(w, w.countries["GER"]), generals.team(w, w.countries["ITA"])
        self.assertGreater(ger["attack"], ita["attack"])
