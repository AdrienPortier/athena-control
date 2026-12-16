"""Mechanics added on 16 December 2026: each test checks a rule against the game files or the recorded game."""
import datetime as dt
from collections import Counter

import pytest

from hoi import balance_of_power, forces, industry, intel, majors, modifiers, morale, navy
from hoi.script import Ctx, check, run
from hoi.setup import new_world
from hoi.world import Settings
from clausewitz import parse_text


@pytest.fixture()
def w():
    return new_world(Settings(seed=1, historical=True), journal=False)


def effects(w, tag, text):
    run(Ctx(w, w.countries[tag]), parse_text(text))


def holds(w, tag, text):
    return check(Ctx(w, w.countries[tag]), parse_text(text))


def test_stability_at_war_follows_war_support(w):
    ita = w.countries["ITA"]
    assert w.enemies("ITA") == {"ETH"}
    at_war = modifiers.stability(w, ita)
    ws = modifiers.war_support(w, ita)
    w.wars.clear()
    assert modifiers.stability(w, ita) - at_war == pytest.approx(0.2 + 0.3 * (1 - ws))


def test_ideas_carry_the_traits_of_a_leader(w):
    assert modifiers.stability(w, w.countries["ENG"]) == pytest.approx(0.8955, abs=1e-3)      # recorded game, George V


def test_power_balance_range_and_drift(w):
    effects(w, "ITA", "set_power_balance = { id = ITA_power_balance set_default = yes }")
    ita = w.countries["ITA"]
    assert ita.balances["ITA_power_balance"] == pytest.approx(0.35)
    assert holds(w, "ITA", "is_power_balance_in_range = { id = ITA_power_balance range = ITA_mussolini_medium_control_range }") is True
    assert balance_of_power.modifiers(w, ita)["political_power_factor"] == pytest.approx(0.07)
    balance_of_power.move(w, ita, "ITA_power_balance", -0.2)
    assert balance_of_power.modifiers(w, ita)["political_power_factor"] == pytest.approx(0.05)


def test_recruits_are_called_up_gradually(w):
    fra = w.countries["FRA"]
    forces.mobilize(w, fra)
    before = fra.mobilized
    fra.ideas = [i if i != "limited_conscription" else "extensive_conscription" for i in fra.ideas] if isinstance(fra.ideas, list) else \
        type(fra.ideas)(i if i != "limited_conscription" else "extensive_conscription" for i in fra.ideas)
    assert forces.recruitable(w, fra) > 1.3 * before
    forces.mobilize(w, fra)
    assert before < fra.mobilized < before * 1.05


def test_crews_come_out_of_the_manpower_pool(w):
    eng = w.countries["ENG"]
    full = forces.manpower_free(w, eng)
    eng.fleet = Counter()
    assert forces.manpower_free(w, eng) - full > 100000


def test_casualties_cost_war_support_and_heal(w):
    ger = w.countries["GER"]
    start = modifiers.war_support(w, ger)
    ger.casualties += 300000
    morale.weekly(w)
    hurt = modifiers.war_support(w, ger)
    assert start - 0.0061 <= hurt < start
    for _ in range(10):
        morale.weekly(w)
    assert modifiers.war_support(w, ger) == pytest.approx(start)


def test_truce_and_embargo(w):
    effects(w, "USA", "send_embargo = JAP set_truce = { target = JAP days = 30 }")
    assert holds(w, "JAP", "is_embargoed_by = USA has_truce_with = USA") is True
    industry.refresh(w)
    w.date += dt.timedelta(days=31)
    assert holds(w, "JAP", "has_truce_with = USA") is False


def test_ships_and_equipment_change_hands(w):
    usa, eng = w.countries["USA"], w.countries["ENG"]
    ships, rifles = sum(eng.fleet.values()), eng.equipment["infantry_equipment"]
    usa.equipment["infantry_equipment"] = 500
    effects(w, "USA", "transfer_ship = { type = destroyer target = ENG } send_equipment = { type = infantry_equipment amount = 900 target = ENG }")
    assert sum(eng.fleet.values()) == ships + 1
    assert eng.equipment["infantry_equipment"] == rifles + 500 and usa.equipment["infantry_equipment"] == 0


def test_autonomy_score(w):
    from hoi import subjects
    man = w.countries["MAN"]
    f = subjects.freedom(man)
    effects(w, "MAN", "add_autonomy_score = { value = 100 }")
    assert man.freedom == pytest.approx(f + 100 / 5000)


def test_volunteers_leave_and_come_home(w):
    ger, ita = w.countries["GER"], w.countries["ITA"]
    for _ in range(40):
        ger.divisions.append(dict(ger.divisions[0], held=dict(ger.divisions[0]["held"])))
    total = len(ger.divisions)

    class Wants:
        def strategy_values(self, c, kind):
            return {"ITA": 100} if c.tag == "GER" else {}
    w.tension = 100
    majors.weekly_volunteers(w, Wants())
    sent = total - len(ger.divisions)
    assert 0 < sent <= 0.05 * total + 3 and sum(1 for d in ita.divisions if d.get("volunteer_from") == "GER") == sent
    w.wars.clear()
    majors.weekly_volunteers(w, Wants())
    assert len(ger.divisions) == total


def test_the_ai_founds_and_upgrades_its_agency(w):
    ger = w.countries["GER"]
    intel.ai_agency(w, ger)
    assert intel.agency_civs(ger) == 5 and industry.decision_civs(w, ger) >= 5
    w.date += dt.timedelta(days=31)
    intel.ai_agency(w, ger)
    assert intel.has_agency(ger)


def test_forts_are_built_in_a_province(w):
    ger = w.countries["GER"]
    w.add_war("GER", "FRA")

    class Picks:
        def __init__(self, ai):
            self.ai = ai

        def choose_construction(self, w, c, queue):
            mine = [w.states[i] for i in w.owned["GER"] & w.controlled["GER"]]
            return self.ai.fort(w, c, mine, queue)
    from hoi.ai import AI
    before = sum(b.get("bunker", 0) for i in w.owned["GER"] for b in w.states[i].province_buildings.values())
    ger.construction.clear()
    for _ in range(40):
        industry.construction(w, ger, Picks(AI(w)))
    assert sum(b.get("bunker", 0) for i in w.owned["GER"] for b in w.states[i].province_buildings.values()) > before


def test_dockyard_bonuses_speed_up_the_yards(w):
    eng = w.countries["ENG"]
    navy.plan(w, eng)
    line = eng.dock_lines[0]
    line["progress"] = 0.0
    eng.tech_mods = dict(eng.tech_mods or {}, industrial_capacity_dockyard=0.0)
    navy.produce(w, eng)
    slow, line["progress"] = line["progress"], 0.0
    eng.tech_mods["industrial_capacity_dockyard"] = 0.5
    navy.produce(w, eng)
    assert line["progress"] > slow


def test_numpy_numbers_give_plain_answers_to_conditions():
    """A numpy False is not `False`: `check` used to take every such condition as true."""
    import numpy as np
    from hoi.script import compare
    assert compare(np.float64(0.77), "<", 0.1) is False
    assert compare(np.float64(0.05), "<", 0.1) is True


def test_else_belongs_to_the_nearest_if():
    """The conscription laws nest `IF {IF ELSE}` and put `if else` chains inside an OR."""
    from hoi.script import Ctx, check
    from hoi.setup import new_world
    from hoi.world import Settings
    w = new_world(Settings(seed=1, historical=True), journal=False)
    ctx = Ctx(w, w.countries["FRA"])
    yes, no = ("always", "=", "yes"), ("always", "=", "no")
    inner = [("limit", "=", [no]), ("IF", "=", [("limit", "=", [yes]), yes]), ("ELSE", "=", [no])]
    assert check(ctx, [("if", "=", inner)]) is True                              # the outer if is not taken: nothing is asked
    assert check(ctx, [("if", "=", [("limit", "=", [no]), yes, ("else", "=", [no])])]) is False      # old style
    assert check(ctx, [("OR", "=", [("if", "=", [("limit", "=", [no]), yes]), ("else", "=", [no])])]) is False
    law = dict((k, v) for k, _, v in w.c.ideas["extensive_conscription"][1] if k)["available"]
    assert check(Ctx(w, w.countries["ITA"]), law) is True                        # fascism
    assert check(ctx, law) is False                                              # a democracy at peace
