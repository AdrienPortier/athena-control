"""What the game triggers by itself: elections, tag aliases, reserved countries, draws of events, the freedom scale."""
import datetime as dt

import pytest

from clausewitz import parse_text
from hoi import civil_war, subjects
from hoi.engine import Engine
from hoi.script import Ctx, resolve, run
from hoi.setup import new_world
from hoi.world import Settings


@pytest.fixture(scope="module")
def world():
    return new_world(Settings(seed=1, historical=True), journal=True)


def test_spain_keeps_three_sides_for_its_civil_war(world):
    w = world
    sides = [t for t, c in w.countries.items() if c.original_tag == "SPR" and t != "SPR"]
    assert len(sides) == 3 and all(w.countries[t].reserved for t in sides)
    names = {resolve(Ctx(w, w.countries["SPR"]), a).tag for a in ("SPA", "SPB", "SPC")}
    assert names == set(sides)


def test_an_alias_follows_the_flag(world):
    w = world
    spain = w.countries["SPR"]
    ctx = Ctx(w, spain)
    assert resolve(ctx, "SPD") is None
    spain.flags["SPR_republican_spain_flag"] = (1, w.date)
    try:
        assert resolve(ctx, "SPD") is spain
    finally:
        spain.flags.pop("SPR_republican_spain_flag")


def test_election_dates_come_from_the_files(world):
    Engine(world)
    civil_war.schedule_election(world, "SPR", "1933.2.16", 36)
    assert world.elections_state["SPR"] == dt.date(1936, 2, 16)


def test_freedom_is_on_the_scale_of_the_saves(world):
    # progress of the saves, out of 5000: India 3350, Canada 4400, Malaya 1500, the Philippines 3500
    for tag, points in (("RAJ", 3350), ("CAN", 4400), ("MAL", 1500), ("PHI", 3500)):
        assert subjects.freedom(world.countries[tag]) * subjects.SOURCE_OF_FREEDOM == pytest.approx(points)


def test_resources_free_nobody_in_peace(world):
    assert not world.enemies("ENG")
    assert subjects.daily_gain(world, "BRM") == 0


def test_create_unit_counts(world):
    c = world.countries["FRA"]
    name = next(iter(c.templates))
    before = len(c.divisions)
    block = parse_text('create_unit = { division = "division_template = \\"%s\\"" count = 3 }' % name)
    run(Ctx(world, c), block)
    assert len(c.divisions) == before + 3
