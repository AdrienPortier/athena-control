"""Intelligence agency: state, weekly growth, estimate and script effects/conditions (fast unit tests)."""
import datetime as dt
import unittest

from clausewitz import parse_text
from hoi import intel
from hoi.script import Ctx, run, check
from hoi.setup import new_world


def block(text):
    return parse_text(text)


class IntelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.w = new_world()

    def setUp(self):
        for c in self.w.countries.values():
            c.intel = None

    def ctx(self, tag):
        return Ctx(self.w, self.w.countries[tag])

    def test_agency_and_upgrades_through_script(self):
        w, c = self.w, self.w.countries["GER"]
        self.assertIs(check(self.ctx("GER"), block("has_intelligence_agency = no")), True)
        run(self.ctx("GER"), block('create_intelligence_agency = { name = "X" icon = GFX_a }'))
        run(self.ctx("GER"), block("upgrade_intelligence_agency = upgrade_army_department"))
        self.assertIs(check(self.ctx("GER"), block("has_intelligence_agency = yes has_done_agency_upgrade = upgrade_army_department")), True)
        self.assertIs(check(self.ctx("GER"), block("has_done_agency_upgrade = upgrade_naval_department")), False)
        self.assertIs(check(self.ctx("GER"), block("agency_upgrade_number > 0")), True)
        self.assertAlmostEqual(intel.modifier(c, "army_intel_factor"), 0.25)

    def test_operatives_scopes_capture_free_turn(self):
        w = self.w
        run(self.ctx("GER"), block("create_intelligence_agency = yes create_operative_leader = { name = \"A\" } create_operative_leader = {}"))
        self.assertIs(check(self.ctx("GER"), block("num_of_operatives = 2 has_operative = yes")), True)
        run(self.ctx("GER"), block("random_operative = { limit = { is_operative_captured = no } capture_operative = { captured_by = FRA } }"))
        run(self.ctx("GER"), block("every_operative = { limit = { is_operative_captured = yes } harm_operative_leader = 40 }"))
        ops = intel.operatives(w.countries["GER"])
        self.assertEqual(sorted(o.status for o in ops), ["captured", "free"])
        self.assertTrue(any(o.harm == 40 for o in ops))
        run(self.ctx("GER"), block("free_random_operative = { captured_by = FRA all = yes }"))
        self.assertTrue(all(o.status == "free" for o in intel.operatives(w.countries["GER"])))
        run(self.ctx("GER"), block("random_operative = { turn_operative = { turned_by = FRA } kill_operative = { killed_by = FRA } }"))
        self.assertIs(check(self.ctx("GER"), block("num_of_operatives = 1")), True)

    def test_weekly_builds_network_and_levels_then_estimate_sharpens(self):
        w = self.w
        c = w.countries["GER"]
        intel.create_agency(w, c)
        c.intel["agency"]["since"] = w.date - dt.timedelta(days=60)
        intel.create_operative(w, c).target = "FRA"
        before = intel.estimate(w, "GER", "FRA")
        for _ in range(30):
            intel.weekly(w)
        self.assertGreater(intel.network_strength(c, "FRA"), 20)
        self.assertLessEqual(intel.network_strength(c, "FRA"), 90.0)
        lv = intel.level(w, "GER", "FRA")
        self.assertGreater(lv["civilian"], 0.1)
        self.assertLessEqual(lv["civilian"], 1.0)
        self.assertIs(check(self.ctx("GER"), block("network_strength = { target = FRA value > 20 } intel_level_over = { target = FRA civilian_intel > 0.1 }")), True)
        self.assertIs(check(self.ctx("GER"), block("network_national_coverage = { target = FRA value > 0.2 }")), True)
        after = intel.estimate(w, "GER", "FRA")
        true_f = w.factories("FRA")
        self.assertIsNotNone(after["factories"])
        lo, hi = after["factories"][1:]
        self.assertLessEqual(lo, true_f)
        self.assertGreaterEqual(hi, true_f)
        self.assertLessEqual(hi - lo, 0.5 * true_f + 1e-6)                # range at the lowest intel is 0.5
        if before["factories"] is not None:                              # national modifiers may already show something
            self.assertLess(hi - lo, before["factories"][2] - before["factories"][1])
        self.assertEqual(after, intel.estimate(w, "GER", "FRA"))         # stable within the week

    def test_no_network_without_agency_and_decay(self):
        w = self.w
        c = w.countries["ITA"]
        intel.add_network(c, "FRA", 50)
        intel.weekly(w)
        self.assertLess(intel.network_strength(c, "FRA"), 50)

    def test_add_intel_decryption_and_event_pool(self):
        w = self.w
        run(self.ctx("GER"), block("add_intel = { target = FRA civilian_intel = 30 } add_decryption = { target = FRA ratio = 0.5 }"))
        intel.weekly(w)
        lv = intel.level(w, "GER", "FRA")
        self.assertGreater(lv["civilian"], 0.3)
        self.assertGreater(lv["army"], 0.25)                              # cypher only
        run(self.ctx("GER"), block("network_strength_add = { target = FRA value = 40 }"))
        self.assertEqual(intel.network_strength(w.countries["GER"], "FRA"), 40.0)

    def test_exile_legitimacy_and_collaboration(self):
        w = self.w
        run(self.ctx("POL"), block("become_exiled_in = { target = ENG legitimacy = 60 } add_legitimacy = 10"))
        self.assertIs(check(self.ctx("POL"), block("is_exiled_in = ENG has_legitimacy > 65 is_government_in_exile = yes")), True)
        self.assertIs(check(self.ctx("ENG"), block("is_hosting_exile = POL")), True)
        self.assertIs(check(self.ctx("FRA"), block("is_hosting_exile = POL")), False)
        run(self.ctx("GER"), block("add_collaboration = { target = FRA value = 0.45 }"))
        self.assertIs(check(self.ctx("GER"), block("has_collaboration = { target = FRA value > 0.4 } has_collaboration = { target = FRA value < 1.0 }")), True)


if __name__ == "__main__":
    unittest.main()
