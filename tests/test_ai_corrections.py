"""Rules of the default AI checked against the saves of the recorded games: advisors, law inertia, army size, division designs."""
from collections import Counter

import pytest

from hoi import ai_templates, characters, forces
from hoi.engine import Engine
from hoi.script import Ctx, value
from hoi.setup import new_world
from hoi.world import Settings


@pytest.fixture(scope="module")
def engine():
    g = Engine(new_world(Settings(seed=1, historical=True)))
    g.start()
    return g


def test_default_ai_hires_advisors_within_the_slots(engine):
    c = engine.w.countries["FRA"]
    c.political_power = 1000.0
    before = sum(len(characters.hired_in_slot(engine.w, c, s)) for s in ("political_advisor",) + characters.MILITARY_SLOTS)
    engine.ai.choose_advisors(engine.w, c)
    after = {s: len(characters.hired_in_slot(engine.w, c, s)) for s in ("political_advisor",) + characters.MILITARY_SLOTS}
    assert sum(after.values()) > before and c.political_power < 1000.0
    assert all(n <= characters.SLOT_CAPACITY.get(s, 1) for s, n in after.items())


def test_equipment_in_the_field_is_a_game_variable(engine):
    c = engine.w.countries["GER"]
    held = sum(d["held"].get("infantry_equipment", 0.0) for d in c.divisions)
    assert value(Ctx(engine.w, c), "num_equipment_in_armies_k@infantry_equipment") == pytest.approx(held / 1000) and held > 0


def test_a_small_country_at_peace_keeps_its_army(engine):
    w = engine.w
    for tag in ("POR", "VEN", "BRA"):
        assert engine.ai.wanted_divisions(w, w.countries[tag]) < 1.5 * max(10, len(w.countries[tag].divisions))
    assert engine.ai.wanted_divisions(w, w.countries["FRA"]) > 50


def test_the_infantry_division_gets_its_artillery(engine):
    w, c = engine.w, engine.w.countries["GER"]
    c.xp["army"] = 50.0
    name = ai_templates.redesign(w, c)
    assert Counter(c.templates[name]["battalions"])["artillery_brigade"] == 1 and c.xp["army"] < 50.0
    c.equipment["artillery_equipment"] += 5000
    c.equipment["support_equipment"] += 5000
    ai_templates.convert(w, c)
    assert any(d["template"] == name for d in c.divisions)
    assert name in forces.training_mix(c)
