"""Synthetic refineries, resource rights and who sells to whom."""
import datetime as dt
import unittest

from hoi import ai, industry
from hoi.engine import Engine
from hoi.setup import new_world


class Synthetic(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.w = new_world()

    def test_germany_can_build_refineries_from_the_start(self):
        w, germany = self.w, self.w.countries["GER"]
        self.assertTrue(industry.unlocked(w, germany, "synthetic_refinery"))
        self.assertGreater(industry.building_resources(w, germany)[("synthetic_refinery", "rubber")], 0)

    def test_the_ai_files_ask_germany_for_refineries(self):
        w = self.w
        engine = Engine(w, ai.AI(w))
        engine.start()
        w.date = dt.date(1938, 3, 1)
        self.assertEqual(engine.ai.strategy_values(w.countries["GER"], "building_target")["synthetic_refinery"], 8)

    def test_a_refinery_gives_rubber(self):
        w, germany = self.w, self.w.countries["GER"]
        industry.refresh(w)
        before = germany.eco["kept"]["rubber"] + germany.eco["offered"]["rubber"]
        state = w.states[min(w.owned["GER"] & w.controlled["GER"])]
        state.buildings["synthetic_refinery"] += 3
        industry.refresh(w)
        after = germany.eco["kept"]["rubber"] + germany.eco["offered"]["rubber"]
        state.buildings["synthetic_refinery"] -= 3
        self.assertGreater(after, before)

    def test_resource_rights_move_the_oil(self):
        w, germany, romania = self.w, self.w.countries["GER"], self.w.countries["ROM"]
        industry.refresh(w)
        mine, theirs = germany.eco["kept"]["oil"], romania.eco["kept"]["oil"]
        ploiesti = w.states[46]
        ploiesti.rights["oil"] = "GER"
        w.rights.add(46)
        industry.refresh(w)
        got, left = germany.eco["kept"]["oil"], romania.eco["kept"]["oil"]
        ploiesti.rights.clear()
        w.rights.discard(46)
        self.assertGreater(got, mine)
        self.assertLess(left, theirs)

    def test_overseas_countries_are_not_reached_by_land(self):
        reach = industry.by_land(self.w, self.w.countries["GER"])
        self.assertIn("ROM", reach)
        self.assertNotIn("VEN", reach)


if __name__ == "__main__":
    unittest.main()
