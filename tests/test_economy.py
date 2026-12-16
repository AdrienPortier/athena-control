"""Coherence of the economy and armies: counts equal the files, nothing appears or disappears."""
import datetime as dt
import os
import re
import sys
import unittest
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import gamedata as g
from hoi import forces, industry, research
from hoi.engine import Engine
from hoi.setup import new_world
from hoi.world import Settings


def holdings(country):
    """Pieces in stock, in divisions and in training."""
    out = Counter(country.equipment)
    for d in country.divisions + country.training:
        for item, n in d["held"].items():
            out[item] += n
    out.pop("convoy", None)
    return out


class Start(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.w = new_world(Settings(seed=3))

    def test_divisions_equal_the_order_of_battle(self):
        for tag, oob in (("GER", "GER_1936_nsb"), ("FRA", "FRA_1936_nsb"), ("POL", "POL_1936")):
            with open(g.files("history", "units", oob + ".txt")[0], encoding="utf-8-sig") as f:
                text = re.sub(r"#.*", "", f.read())
            units = text[re.search(r"\bunits\s*=\s*\{", text).start():]
            self.assertEqual(len(self.w.countries[tag].divisions), len(re.findall(r"\bdivision\s*=\s*\{", units)), tag)

    def test_lines_fit_the_factories(self):
        for tag in ("GER", "FRA", "ENG", "SOV", "ITA", "JAP", "USA"):
            c = self.w.countries[tag]
            self.assertTrue(c.lines, tag)
            self.assertFalse([x for x in c.lines if x["item"].startswith("ship")], tag)
            self.assertGreaterEqual(industry.free_civs(self.w, c), 0, tag)

    def test_manpower_adds_up(self):
        c = self.w.countries["GER"]
        total = forces.in_army(self.w, c) + forces.in_training(self.w, c) + forces.manpower_free(self.w, c)
        called = min(forces.recruitable(self.w, c), c.mobilized if c.mobilized is not None else float("inf"))
        self.assertAlmostEqual(total + forces.crews(self.w, c), called + c.manpower_added, delta=1)

    def test_research_duration(self):
        w = new_world(Settings(seed=3))
        c = w.countries["GER"]
        w.date = dt.date(1938, 1, 1)                  # no year-ahead penalty
        c.research, c.tech_bonuses, c.ideas, c.dynamic = [], [], set(), {}
        c.tech_mods = {}
        c.research_slots = 1
        research.start(w, c, "construction2" if "construction1" in c.techs else "construction1")
        need = c.research[0]["need"]
        days = 0
        while c.research and days < 2000:
            research.daily(w, c, type("None_", (), {"choose_research": lambda *a: None})())
            days += 1
        self.assertAlmostEqual(days, need, delta=need * 0.02 + 2)


class Decisions(unittest.TestCase):
    def test_austrian_mines_need_everything_the_game_asks(self):
        w = new_world(Settings(seed=3))
        e = Engine(w)
        w.annex("GER", "AUS")
        industry.refresh(w)
        c = w.countries["GER"]
        category, body = w.c.decisions["AUS_develop_bleiberger_mines"]
        head = w.c.categories.get(category, [])
        can = lambda: e.takable(c, "AUS_develop_bleiberger_mines", head, body, None)
        c.political_power = 100
        c.techs.discard("excavation2")
        self.assertFalse(can(), "needs the technology")
        c.techs.add("excavation2")
        self.assertTrue(can())
        c.political_power = 10
        self.assertFalse(can(), "needs 25 political power")
        c.political_power = 100
        free = c.eco["free"]
        c.eco["free"], c.eco["consumer"] = 0, c.eco["civ"] + c.eco["export_civs"] - c.eco["import_civs"]
        self.assertFalse(can(), "needs three free civilian factories")
        industry.refresh(w)
        self.assertEqual(industry.free_civs(w, c), free)
        steel = w.states[976].resources.get("steel", 0)
        e.take_decision(c, "AUS_develop_bleiberger_mines", body)
        self.assertEqual(c.political_power, 75)
        self.assertEqual(industry.free_civs(w, c), free - 3, "three factories are occupied")
        for _ in range(59):
            w.date += dt.timedelta(days=1)
            e._running_decisions(c)
        self.assertEqual(w.states[976].resources.get("steel", 0), steel, "nothing before 60 days")
        w.date += dt.timedelta(days=1)
        e._running_decisions(c)
        self.assertEqual(w.states[976].resources.get("steel", 0), steel + 8)
        self.assertEqual(industry.free_civs(w, c), free, "factories are released")


class OneYear(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.w = new_world(Settings(seed=3))
        cls.before = {t: holdings(cls.w.countries[t]) for t in ("GER", "FRA", "SOV", "ENG")}
        e = Engine(cls.w)
        e.start()
        cls.before = {t: holdings(cls.w.countries[t]) for t in ("GER", "FRA", "SOV", "ENG")}
        e.run_until(dt.date(1937, 1, 1))

    def test_equipment_is_conserved(self):
        """No combat and no lend-lease yet: what is held is what was there plus what was built,
        plus what scripts give or take."""
        for tag, before in self.before.items():
            c = self.w.countries[tag]
            after = holdings(c)
            for item in c.produced:
                if industry.PLANE in item:
                    continue
                gained = after[item] - before[item] - c.script_gain[item]
                self.assertAlmostEqual(gained, c.produced[item], delta=0.02 * c.produced[item] + 600, msg=(tag, item))

    def test_factories_and_slots(self):
        for tag in ("GER", "FRA", "SOV", "ENG", "ITA"):
            c = self.w.countries[tag]
            self.assertLessEqual(sum(x["factories"] for x in c.lines), c.eco["mil"] + 3, tag)
            for i in self.w.owned[tag]:
                s = self.w.states[i]
                self.assertTrue(all(s.buildings[k] <= industry.level_cap(self.w, k)
                                    for k in ("industrial_complex", "arms_factory")), (tag, i))

    def test_mobilisation_never_steps_back_by_law_choice(self):
        self.assertNotIn(("law", "mobilization_laws", "volunteer_only"),
                         [(r[2], r[3], r[4]) for r in self.w.journal.rows if r[1] == "GER"])


if __name__ == "__main__":
    unittest.main()
