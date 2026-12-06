"""Submarine convoy war without warship fleet, subject resource conservation, and naval trade blockade."""
import unittest
from unittest import mock

from hoi import industry, navy, subjects
from hoi.setup import new_world


class TradeBlockadeAndNavy(unittest.TestCase):
    def test_submarine_war_hits_enemy_with_convoys_and_no_warships(self):
        w = new_world()
        ger, pol = w.countries["GER"], w.countries["POL"]
        pol.fleet.clear()
        pol.equipment["convoy"] = 100.0
        ger.fleet = {"submarine_2": 40.0}
        w.add_war("GER", "POL")
        navy.sea_war(w)
        st = navy.state(w)
        self.assertGreater(st["raid"].get("POL", 0.0), 0.0)
        self.assertLess(pol.equipment["convoy"], 100.0)
        self.assertGreater(st["sunk_convoys"]["POL"], 0.0)

    def test_subject_resources_are_conserved_between_subject_and_overlord(self):
        w = new_world()
        industry.refresh(w)
        bel = w.countries["BEL"]
        ger = w.countries["GER"]
        bel_free_total = sum(bel.eco["kept"].values()) + sum(bel.eco["offered"].values())
        ger_free_total = sum(ger.eco["kept"].values()) + sum(ger.eco["offered"].values())

        w.set_overlord("BEL", "GER", "autonomy_reichskommissariat")
        sent = subjects.resources_from(w, "BEL")
        self.assertGreater(sum(sent.values()), 0.0)

        industry.refresh(w)
        bel_sub_total = sum(bel.eco["kept"].values()) + sum(bel.eco["offered"].values())
        ger_sub_total = sum(ger.eco["kept"].values()) + sum(ger.eco["offered"].values())
        # Overlord receives the exact sent resources (floored into kept), and subject loses its share from mined
        self.assertLess(bel_sub_total, bel_free_total)
        self.assertGreater(ger_sub_total, ger_free_total)
        # Conservation: combined total must not exceed the pre-subject extracted total (allowing floor rounding <= 1/resource)
        self.assertLessEqual(bel_sub_total + ger_sub_total, bel_free_total + ger_free_total + 1e-6)

    def test_overseas_imports_require_convoys_and_shrink_under_blockade(self):
        w = new_world()
        navy.load(w)
        ger = w.countries["GER"]
        ger.eco = None
        for r in list(w.rights):
            w.states[r].rights.clear()
        w.rights.clear()
        # Give GER large demand for rubber (not reachable by land in 1936 from BRA/MAL/ENG)
        ger.lines = [{"item": "motorized_equipment", "factories": 30, "efficiency": 1.0, "progress": 0.0}]

        # Restrict GER's land reach to itself (overseas-only trade)
        with mock.patch("hoi.industry.by_land", return_value={"GER"}):
            # 1. With ample convoys at peace, overseas rubber arrives
            ger.equipment["convoy"] = 200.0
            industry.refresh(w)
            peace_rubber = ger.eco["imports"]["rubber"]
            peace_civs = ger.eco["import_civs"]
            self.assertGreater(peace_rubber, 0.0)
            self.assertGreater(peace_civs, 0)
            self.assertEqual(ger.equipment["convoy"], 200.0)

            # 2. With zero convoys, overseas rubber cannot be imported
            ger.equipment["convoy"] = 0.0
            industry.refresh(w)
            self.assertEqual(ger.eco["imports"]["rubber"], 0.0)

            # 3. With war blockade (ENG vs GER): lower yield per import factory and more civs needed
            ger.equipment["convoy"] = 200.0
            w.add_war("GER", "ENG")
            safety = navy.safety(w, ["GER"], {"ENG"})
            self.assertLess(safety, 1.0)
            industry.refresh(w)
            war_rubber = ger.eco["imports"]["rubber"]
            war_civs = ger.eco["import_civs"]
            self.assertGreater(war_rubber, 0.0)
            self.assertGreater(war_civs, peace_civs)
            self.assertLess(war_rubber / war_civs, peace_rubber / peace_civs)
            self.assertEqual(ger.equipment["convoy"], 200.0)

            # 4. At equal convoy cap (32 convoys), total delivered rubber shrinks under blockade
            ger.equipment["convoy"] = 32.0
            industry.refresh(w)
            self.assertLess(ger.eco["imports"]["rubber"], peace_rubber)
            self.assertEqual(ger.equipment["convoy"], 32.0)


if __name__ == "__main__":
    unittest.main()
