"""Unit tests for civil wars, elections, and major diplomatic/military chains."""
import datetime as dt
import unittest
from collections import Counter

from clausewitz import parse_text

from hoi import civil_war, majors
from hoi.script import Ctx, run
from hoi.setup import new_world


class CivilWarTests(unittest.TestCase):
    def setUp(self):
        self.w = new_world()
        self.fra = self.w.countries["FRA"]

    def test_start_civil_war_conserves_states_forces_and_declares_war(self):
        w = self.w
        fra = self.fra
        fra.equipment["infantry_equipment"] += 1000.0
        fra.fleet["ship_hull_light_1"] += 20.0

        states_before = len(w.owned["FRA"])
        ctrl_before = len(w.controlled["FRA"])
        divs_before = len(fra.divisions)
        eq_before = Counter(fra.equipment)
        air_before = Counter(fra.air)
        fleet_before = Counter(fra.fleet)

        block = parse_text("ideology = fascism size = 0.4")
        rebel_tag = civil_war.start_civil_war(Ctx(w, fra), fra, block)

        self.assertIsNotNone(rebel_tag)
        self.assertTrue(rebel_tag.startswith("D"))
        rebel = w.countries[rebel_tag]

        # Dynamic rebel setup
        self.assertEqual(rebel.original_tag, fra.original_tag)
        self.assertEqual(rebel.government, "fascism")
        self.assertGreater(rebel.popularity["fascism"], 0.5)
        self.assertEqual(rebel.techs, fra.techs)
        self.assertEqual(set(rebel.templates), set(fra.templates))
        self.assertEqual(rebel.variants, fra.variants)
        self.assertEqual(rebel.tree, fra.tree)
        self.assertIsInstance(rebel.dynamic, dict)

        # State conservation
        self.assertEqual(len(w.owned["FRA"]) + len(w.owned[rebel_tag]), states_before)
        self.assertEqual(len(w.controlled["FRA"]) + len(w.controlled[rebel_tag]), ctrl_before)
        self.assertIn(fra.capital, w.owned["FRA"])
        self.assertIn(rebel.capital, w.owned[rebel_tag])

        # Division conservation and valid province ownership
        self.assertEqual(len(fra.divisions) + len(rebel.divisions), divs_before)
        self.assertGreater(len(rebel.divisions), 0)
        fra_provs = {p for sid in w.controlled["FRA"] for p in w.states[sid].provinces}
        reb_provs = {p for sid in w.controlled[rebel_tag] for p in w.states[sid].provinces}
        for d in fra.divisions:
            self.assertNotIn(d["province"], reb_provs)
        for d in rebel.divisions:
            self.assertIn(d["province"], reb_provs)
        self.assertTrue(any(d["province"] in fra_provs for d in fra.divisions))

        # Equipment, air, fleet conservation
        for k, v in eq_before.items():
            self.assertAlmostEqual(fra.equipment[k] + rebel.equipment[k], v, places=6)
        for k, v in air_before.items():
            self.assertAlmostEqual(fra.air[k] + rebel.air[k], v, places=6)
        for k, v in fleet_before.items():
            self.assertAlmostEqual(fra.fleet[k] + rebel.fleet[k], v, places=6)

        # Active war and logging
        self.assertTrue(w.at_war("FRA", rebel_tag))
        self.assertIn(rebel_tag, w.aggressors)
        logs = w.journal.select(tag="FRA", domain="politics", action="civil_war")
        self.assertTrue(any(r[4] == rebel_tag for r in logs))

    def test_start_civil_war_via_script_and_explicit_states(self):
        w = self.w
        spr = w.countries["SPR"]
        owned = sorted(w.owned["SPR"])
        non_cap = [sid for sid in owned if sid != spr.capital][:2]
        self.assertEqual(len(non_cap), 2)
        states_before = len(owned)
        run(Ctx(w, spr), parse_text(
            f"start_civil_war = {{ ideology = communism size = 0.01 states = {{ {non_cap[0]} {non_cap[1]} }} }}"
        ))
        rebels = [t for t, c in w.countries.items() if t.startswith("D") and c.original_tag == "SPR" and w.exists(t)]
        self.assertEqual(len(rebels), 1)
        rebel_tag = rebels[0]
        self.assertEqual(w.owned[rebel_tag], set(non_cap))
        self.assertEqual(len(w.owned["SPR"]) + len(w.owned[rebel_tag]), states_before)
        self.assertTrue(w.at_war("SPR", rebel_tag))

    def test_elections_monthly_every_4_years_and_flips_above_50_percent(self):
        w = self.w
        fra = self.fra
        fra.elections_allowed = True
        fra.government = "democratic"
        fra.popularity = {"democratic": 0.45, "communism": 0.50, "fascism": 0.05}

        w.__dict__.get("elections_state", {}).pop("FRA", None)          # the date of the files, tested in test_on_actions
        w.__dict__.get("elections_every", {}).pop("FRA", None)
        # Initial call schedules 4 years ahead
        held0 = civil_war.elections_monthly(w)
        self.assertNotIn("FRA", [t for t, _ in held0])
        self.assertEqual(w.elections_state["FRA"], dt.date(1940, 1, 1))

        # Before 4 years: no election
        w.date = dt.date(1939, 12, 1)
        self.assertNotIn("FRA", [t for t, _ in civil_war.elections_monthly(w)])
        self.assertEqual(fra.government, "democratic")

        # At 4 years with 50% exact: election occurs, government does NOT flip (must strictly exceed 0.5)
        w.date = dt.date(1940, 1, 1)
        held1 = civil_war.elections_monthly(w)
        self.assertIn(("FRA", "democratic"), held1)
        self.assertEqual(fra.government, "democratic")
        self.assertEqual(w.elections_state["FRA"], dt.date(1944, 1, 1))

        # Next cycle with >50% popularity: government flips
        fra.popularity = {"democratic": 0.30, "communism": 0.60, "fascism": 0.10}
        w.date = dt.date(1944, 1, 1)
        held2 = civil_war.elections_monthly(w)
        self.assertIn(("FRA", "communism"), held2)
        self.assertEqual(fra.government, "communism")
        self.assertEqual(w.elections_state["FRA"], dt.date(1948, 1, 1))
        election_logs = w.journal.select(tag="FRA", domain="politics", action="election")
        self.assertEqual(len(election_logs), 2)


class MajorsTests(unittest.TestCase):
    def setUp(self):
        self.w = new_world()

    def test_volunteers_division_threshold_and_transfer(self):
        w = self.w
        usa = w.countries["USA"]
        fra = w.countries["FRA"]
        ger = w.countries["GER"]
        w.add_war("GER", "FRA")
        w.tension = 100.0                     # the US government wants world tension before sending volunteers

        # Below 30 divisions: blocked
        usa.divisions = usa.divisions[:29]
        self.assertFalse(majors.can_send_volunteers(w, "USA", "FRA"))
        self.assertEqual(majors.send_volunteers(w, "USA", "FRA"), 0)

        # At exactly 30 divisions: allowed
        while len(usa.divisions) < 30:
            usa.divisions.append(dict(usa.divisions[0]))
        self.assertTrue(majors.can_send_volunteers(w, "USA", "FRA"))

        usa_before = len(usa.divisions)
        fra_before = len(fra.divisions)
        sent = majors.send_volunteers(w, "USA", "FRA", max_divs=2)
        self.assertEqual(sent, 2)
        self.assertEqual(len(usa.divisions), usa_before - 2)
        self.assertEqual(len(fra.divisions), fra_before + 2)
        self.assertIn("FRA", usa.volunteers)
        vol_divs = [d for d in fra.divisions if d.get("volunteer_from") == "USA"]
        self.assertEqual(len(vol_divs), 2)

        # Cannot send a second time while already receiving
        self.assertFalse(majors.can_send_volunteers(w, "USA", "FRA"))
        # Cannot send to a country not at war
        self.assertFalse(majors.can_send_volunteers(w, "USA", "ENG"))
        # Cannot send to an enemy
        w.add_war("USA", "JAP")
        self.assertFalse(majors.can_send_volunteers(w, "USA", "JAP"))
        self.assertTrue(w.journal.select(tag="USA", domain="diplomacy", action="volunteers"))

    def test_send_lend_lease_exact_conservation(self):
        w = self.w
        usa = w.countries["USA"]
        eng = w.countries["ENG"]
        usa.equipment["infantry_equipment"] = 2500.0
        eng.equipment["infantry_equipment"] = 100.0

        self.assertTrue(majors.send_lend_lease(w, "USA", "ENG", "infantry_equipment", 750.0))
        self.assertEqual(usa.equipment["infantry_equipment"], 1750.0)
        self.assertEqual(eng.equipment["infantry_equipment"], 850.0)
        self.assertIn("ENG", usa.lend_lease)
        logs = w.journal.select(tag="USA", domain="diplomacy", action="lend_lease")
        self.assertEqual(len(logs), 1)

        # Insufficient equipment or negative/zero amount or enemy blocked
        self.assertFalse(majors.send_lend_lease(w, "USA", "ENG", "infantry_equipment", 5000.0))
        self.assertFalse(majors.send_lend_lease(w, "USA", "ENG", "infantry_equipment", 0.0))
        w.add_war("USA", "JAP")
        self.assertFalse(majors.send_lend_lease(w, "USA", "JAP", "infantry_equipment", 100.0))

    def test_send_attache_pp_cost_and_xp_gain(self):
        w = self.w
        ger = w.countries["GER"]
        ita = w.countries["ITA"]
        # Insufficient PP
        ger.political_power = 40.0
        self.assertFalse(majors.send_attache(w, "GER", "ITA"))

        # Receiver at war: deducts 50 PP, records attache, grants XP
        w.add_war("ITA", "ETH")
        ger.political_power = 80.0
        army_before = ger.xp["army"]
        air_before = ger.xp["air"]
        self.assertTrue(majors.send_attache(w, "GER", "ITA"))
        self.assertEqual(ger.political_power, 30.0)
        self.assertIn(("GER", "ITA"), w.attaches)
        self.assertGreater(ger.xp["army"], army_before)
        self.assertGreater(ger.xp["air"], air_before)
        # Duplicate attache blocked
        self.assertFalse(majors.send_attache(w, "GER", "ITA"))

    def test_weekly_majors_lend_lease_and_attache_xp(self):
        w = self.w
        eng = w.countries["ENG"]
        fra = w.countries["FRA"]
        w.create_faction("ENG", "Allies")
        w.join_faction("FRA", "ENG")
        w.add_war("FRA", "GER")

        eng.equipment["infantry_equipment"] = 2600.0
        fra.equipment["infantry_equipment"] = 50.0
        total_before = eng.equipment["infantry_equipment"] + fra.equipment["infantry_equipment"]

        # Attache from USA to FRA while FRA is at war
        usa = w.countries["USA"]
        usa.political_power = 100.0
        self.assertTrue(majors.send_attache(w, "USA", "FRA"))
        usa_army_before = usa.xp["army"]
        usa_air_before = usa.xp["air"]

        majors.weekly_majors(w)

        # Allied lend-lease moved to hoi/lendlease.py (monthly, convoys and delays): weekly_majors no longer
        # transfers instantly, and nothing is created or lost here.
        self.assertEqual(eng.equipment["infantry_equipment"] + fra.equipment["infantry_equipment"], total_before)

        # Attache XP sharing
        self.assertGreater(usa.xp["army"], usa_army_before)
        self.assertGreater(usa.xp["air"], usa_air_before)


if __name__ == "__main__":
    unittest.main()
