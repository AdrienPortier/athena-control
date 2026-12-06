"""Effects and conditions added after the audit: units, ships, occupation, doctrine bonuses."""
import unittest

from clausewitz import parse_text
from hoi import occupation
from hoi.script import Ctx, run, check
from hoi.setup import new_world
from hoi import navy


def block(text):
    return parse_text(text)


class EffectsMore(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.w = new_world()
        navy.load(cls.w)

    def test_create_unit_adds_a_division_in_the_capital_scope(self):
        w = self.w
        c = w.countries["FRA"]
        name = next(iter(c.templates))
        before = len(c.divisions)
        ctx = Ctx(w, c)
        run(ctx.into(w.states[c.capital]), block('create_unit = { division = "name = \\"X\\" division_template = \\"%s\\" start_experience_factor = 0.5" owner = FRA }' % name))
        self.assertEqual(len(c.divisions), before + 1)

    def test_delete_template_removes_its_divisions(self):
        w = self.w
        c = w.countries["FRA"]
        name = next(d["template"] for d in c.divisions)
        run(Ctx(w, c), block('delete_unit_template_and_units = { division_template = "%s" }' % name))
        self.assertNotIn(name, c.templates)
        self.assertFalse(any(d["template"] == name for d in c.divisions))

    def test_ships_are_added_and_destroyed(self):
        w = self.w
        c = w.countries["ITA"]
        c.fleet["ship_hull_cruiser_1"] += 0
        n = sum(c.fleet.values())
        run(Ctx(w, c), block("create_ship = { type = ship_hull_cruiser_1 }"))
        self.assertEqual(sum(c.fleet.values()), n + 1)
        run(Ctx(w, c), block("destroy_ships = { count = 2 }"))
        self.assertEqual(sum(c.fleet.values()), n - 1)

    def test_compliance_and_resistance_act_on_an_occupied_state(self):
        w = new_world()
        state = next(s for s in w.states.values() if s.owner == "POL" and s.victory_points)
        w.owned["POL"].discard(state.id)
        state.controller = "GER"
        w.controlled["GER"].add(state.id)
        w.countries["POL"].capitulated = True
        occupation.weekly(w)
        ctx = Ctx(w, w.countries["GER"]).into(state)
        run(ctx, block("add_compliance = 25 add_resistance = 20"))
        self.assertGreaterEqual(w.occupied[state.id]["com"], 25.0)
        self.assertTrue(check(ctx, block("compliance > 20 resistance > 15")))

    def test_conditions_on_templates_and_navy(self):
        w = self.w
        c = w.countries["GER"]
        name = next(iter(c.templates))
        ctx = Ctx(w, c)
        self.assertTrue(check(ctx, block('has_template = "%s"' % name)))
        self.assertTrue(check(ctx, block("has_navy_size = { size > 5 }")))
        self.assertTrue(check(ctx, block("naval_strength_comparison = { other = ENG ratio < 1 }")))

    def test_victory_points_and_damage(self):
        w = new_world()
        state = next(s for s in w.states.values() if s.owner == "FRA" and s.victory_points)
        p = next(iter(state.victory_points))
        before, infra = state.victory_points[p], state.buildings["infrastructure"]
        ctx = Ctx(w, w.countries["FRA"]).into(state)
        run(ctx, block("add_victory_points = { province = %d value = 4 } damage_building = { type = infrastructure damage = 1 }" % p))
        self.assertEqual(state.victory_points[p], before + 4)
        self.assertEqual(state.buildings["infrastructure"], max(0, infra - 1))


if __name__ == "__main__":
    unittest.main()
