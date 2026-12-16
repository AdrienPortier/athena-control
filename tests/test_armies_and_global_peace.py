"""Army command structure, command power abilities, equipped garrisons, and global peace conferences."""
import datetime as dt
import pickle
import unittest

from hoi import armies, generals, peace
from hoi.setup import new_world


def _occupy(w, loser, who, ids=None):
    for i in (sorted(w.owned[loser]) if ids is None else ids):
        w.set_controller(w.states[i], who)
    w.add_war(who, loser)


class ArmiesTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.w = new_world()

    def test_assign_armies_caps_at_24_and_uses_distinct_generals(self):
        w = self.w
        # Ensure GER has > 48 divisions and an army with a unique province
        base_div = dict(w.countries["GER"].divisions[0])
        while len(w.countries["GER"].divisions) < 55:
            d = dict(base_div)
            d["province"] = 990000 + len(w.countries["GER"].divisions)
            w.countries["GER"].divisions.append(d)

        assigned = armies.assign_armies(w, "GER", max_per_army=24)
        self.assertEqual(len(assigned), 3)
        self.assertEqual([len(a["divisions"]) for a in assigned], [24, 24, 7])
        self.assertEqual([a["id"] for a in assigned], [1, 2, 3])
        names = [a["general"] for a in assigned if a["general"] is not None]
        self.assertEqual(len(names), 3)
        self.assertEqual(len(set(names)), 3)

        # army_bonus returns the specific army holding a province, or average / fallback
        prov_army_3 = assigned[2]["divisions"][0]["province"]
        self.assertEqual(armies.army_bonus(w, "GER", province=prov_army_3), assigned[2]["stats"])
        avg = armies.army_bonus(w, "GER")
        for key in ("attack", "defense", "planning", "logistics", "skill"):
            self.assertAlmostEqual(avg[key], sum(a["stats"][key] for a in assigned) / len(assigned))

        # Unassigned country falls back to generals.team
        self.assertEqual(armies.army_bonus(w, "ITA"), {k: float(v) for k, v in generals.team(w, w.countries["ITA"]).items()})

        # State stored on w.army_command in w.__dict__ survives pickle round-trip
        self.assertIn("army_command", w.__dict__)
        restored = pickle.loads(pickle.dumps(w))
        self.assertEqual(restored.army_command["armies"]["GER"][0]["general"], assigned[0]["general"])

    def test_daily_command_power_and_activate_ability(self):
        w = self.w
        fra = w.countries["FRA"]
        fra.command_power = 0.0
        armies.daily_command_power(w)
        self.assertGreater(fra.command_power, 0.05)       # the recorded games give about 0.1 a day at the start
        self.assertLess(fra.command_power, 0.2)

        # Non-existing country does not gain command power
        non_existent = next(t for t in w.countries if not w.exists(t))
        w.countries[non_existent].command_power = 0.0
        armies.daily_command_power(w)
        self.assertEqual(w.countries[non_existent].command_power, 0.0)

        # Cap at 80.0
        fra.command_power = 79.95
        armies.daily_command_power(w)
        self.assertAlmostEqual(fra.command_power, 80.0)
        armies.daily_command_power(w)
        self.assertAlmostEqual(fra.command_power, 80.0)

        # Unknown ability or insufficient command power is rejected
        self.assertFalse(armies.activate_ability(w, "FRA", "unknown_ability"))
        fra.command_power = 15.0
        self.assertFalse(armies.activate_ability(w, "FRA", "force_attack", cost=20.0))
        self.assertAlmostEqual(fra.command_power, 15.0)

        # Valid activation deducts cost, sets 7-day timed buff, and logs event
        fra.command_power = 35.0
        before_logs = len(w.journal.select(tag="FRA", domain="war", action="command_ability"))
        self.assertTrue(armies.activate_ability(w, "FRA", "force_attack", cost=20.0))
        self.assertAlmostEqual(fra.command_power, 15.0)
        self.assertIn("force_attack", armies.active_abilities(w, "FRA"))
        self.assertEqual(w.army_command["abilities"]["FRA"]["force_attack"], w.date + dt.timedelta(days=7))
        after_logs = len(w.journal.select(tag="FRA", domain="war", action="command_ability"))
        self.assertEqual(after_logs, before_logs + 1)

        # Supports last_stand and preferred_tactic, and expires after 7 days
        fra.command_power = 45.0
        self.assertTrue(armies.activate_ability(w, "FRA", "last_stand"))
        self.assertTrue(armies.activate_ability(w, "FRA", "preferred_tactic"))
        saved_date = w.date
        try:
            w.date = saved_date + dt.timedelta(days=7)
            armies.daily_command_power(w)
            self.assertEqual(armies.active_abilities(w, "FRA"), {})
        finally:
            w.date = saved_date

    def test_garrison_equipment_ratio_and_loss_conservation(self):
        w = self.w
        bel = w.countries["BEL"]
        self.assertEqual(armies.garrison_equipment_ratio(w, bel, 0), 1.0)

        bel.equipment["infantry_equipment"] = 500.0
        self.assertAlmostEqual(armies.garrison_equipment_ratio(w, bel, 10), 0.5)

        bel.equipment["infantry_equipment"] = 50.0
        self.assertAlmostEqual(armies.garrison_equipment_ratio(w, bel, 10), 0.2)

        bel.equipment["infantry_equipment"] = 5000.0
        self.assertAlmostEqual(armies.garrison_equipment_ratio(w, bel, 10), 1.0)

        # Equipment loss conservation & non-negativity
        bel.equipment["infantry_equipment"] = 120.0
        lost = armies.garrison_equipment_loss(w, bel, 2000.0)
        self.assertAlmostEqual(lost, 20.0)
        self.assertAlmostEqual(bel.equipment["infantry_equipment"], 100.0)

        lost_capped = armies.garrison_equipment_loss(w, bel, 50000.0)
        self.assertAlmostEqual(lost_capped, 100.0)
        self.assertEqual(bel.equipment["infantry_equipment"], 0.0)


class GlobalPeaceTest(unittest.TestCase):
    def test_faction_defeated_requires_all_majors(self):
        w = new_world()
        w.tension = 100.0
        w.create_faction("GER", name="Axis")
        w.join_faction("ITA", "GER")
        w.join_faction("HUN", "GER")

        self.assertFalse(peace.faction_defeated(w, "GER"))
        self.assertFalse(peace.faction_defeated(w, "HUN"))

        # Only GER capitulates, ITA still stands -> faction not defeated
        w.countries["GER"].capitulated = True
        self.assertFalse(peace.faction_defeated(w, "GER"))
        self.assertFalse(peace.faction_defeated(w, "ITA"))

        # Even if GER and ITA are fully occupied (controlled factories == 0), both majors capitulated -> defeated
        _occupy(w, "GER", "ENG")
        _occupy(w, "ITA", "ENG")
        w.countries["ITA"].capitulated = True
        self.assertTrue(peace.faction_defeated(w, "GER"))
        self.assertTrue(peace.faction_defeated(w, "HUN"))

        # Solo country not in a faction
        self.assertFalse(peace.faction_defeated(w, "BRA"))
        w.countries["BRA"].capitulated = True
        self.assertTrue(peace.faction_defeated(w, "BRA"))

    def test_global_peace_conference_settles_defeated_coalition(self):
        w = new_world()
        w.create_faction("GER", name="Axis")
        w.join_faction("ITA", "GER")
        w.join_faction("HUN", "GER")

        ger_states = sorted(w.owned["GER"])
        ita_states = sorted(w.owned["ITA"])
        hun_states = sorted(w.owned["HUN"])

        _occupy(w, "GER", "ENG", ger_states[:len(ger_states) // 2])
        _occupy(w, "GER", "SOV", ger_states[len(ger_states) // 2:])
        _occupy(w, "ITA", "ENG", ita_states)
        _occupy(w, "HUN", "SOV", hun_states)
        w.add_war("ENG", "HUN")
        w.add_war("SOV", "ITA")
        for loser in ("GER", "ITA", "HUN"):
            w.countries[loser].capitulated = True

        self.assertTrue(peace.faction_defeated(w, "GER"))

        results = peace.global_peace_conference(w, ["GER", "ITA", "HUN"], ["ENG", "SOV"])
        self.assertEqual(set(results), {"GER", "ITA", "HUN"})

        # All coalition states settled cleanly, wars ended
        for loser in ("GER", "ITA", "HUN"):
            for winner in ("ENG", "SOV"):
                self.assertFalse(w.at_war(loser, winner))
            res = results[loser]
            self.assertEqual(res["loser"], loser)
            for i, taker in res["taken"].items():
                self.assertEqual(w.states[i].owner, taker)
                self.assertEqual(w.states[i].controller, taker)
            for i, tag in res["liberated"].items():
                self.assertEqual(w.states[i].owner, tag)
                self.assertEqual(w.states[i].controller, tag)

        # Winners each received and spent from the unified coalition pool
        eng_taken = sum(1 for r in results.values() for v in r["taken"].values() if v == "ENG")
        sov_taken = sum(1 for r in results.values() for v in r["taken"].values() if v == "SOV")
        self.assertGreater(eng_taken, 0)
        self.assertGreater(sov_taken, 0)
        self.assertIn("LBA", set(results["ITA"]["liberated"].values()))
        self.assertEqual(results["GER"]["score"], results["ITA"]["score"])


if __name__ == "__main__":
    unittest.main()
