"""Lot C1 : le schéma de créneaux colle au décodeur des 42 paramètres. Aucune simulation du moteur (le décodeur est pur Python)."""
import os

import numpy as np
import pytest

from hoi import athena_v2 as a
from hoi import schema as S

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


@pytest.fixture(scope="module")
def slots():
    return S.build_slots()


def test_every_field_of_the_strategy_dict_has_a_slot(slots):
    names = {s.name for s in slots}
    produced = set(S.slot_values(a._make_strat("GER")))
    assert produced <= names, produced - names
    assert names <= produced | {"collab_heavy"}, names - produced           # pas de créneau fantôme
    assert len(names) == len(slots)                                         # noms uniques


def test_defaults_lie_in_domains(slots):
    for s in slots:
        assert s.contains(s.default), (s.name, s.default, s.domain)


def test_decoder_outputs_always_lie_in_the_slot_domains(slots):
    by = {s.name: s for s in slots}
    rng = np.random.default_rng(0)
    for u in list(rng.uniform(size=(400, S.N_COORDS))) + [np.zeros(S.N_COORDS), np.ones(S.N_COORDS)]:
        for k, v in S._decode(u).items():
            assert by[k].contains(v), (k, v, by[k].domain)


def test_every_coordinate_drives_at_least_one_slot(slots):
    used = {i for s in slots for i in s.coords}
    assert used == set(range(S.N_COORDS))


def test_known_couplings_are_found(slots):
    by = {s.name: s for s in slots}
    assert 7 in by["pw.anti_air_equipment"].coords and 7 in by["pw.anti_tank_equipment"].coords      # u[7] : anti-aérien et anti-char
    assert 5 in by["pw.artillery_equipment"].coords and 5 in by["pw.rocket_artillery_equipment"].coords
    assert 14 in by["pw.small_plane_naval_bomber_airframe"].coords and 14 in by["pw.transport_plane_equipment"].coords


def test_modules_exist_and_groups_are_named(slots):
    for s in slots:
        assert s.group and s.modules
        for m in s.modules:
            assert os.path.exists(os.path.join(ROOT, "hoi", m + ".py")), (s.name, m)


def test_json_roundtrip(slots):
    import json
    d = S.to_json(slots)
    assert d["n_coordinates"] == 42 and len(d["slots"]) == len(slots)
    json.dumps(d, default=str)


def test_baseline_defaults_outside_the_decoder_menus_are_known(slots):
    """Deux défauts de la stratégie de base (garnison côtière 0,10 ; plancher de menace neutre 0,25) ne sont pas dans les menus du
    décodeur : la stratégie de base n'est donc pas dans l'image du décodeur ; le domaine du créneau les contient quand même."""
    outside = {s.name for s in slots if s.default_outside_menu}
    assert outside == {"coastal_garrison_share", "neutral_threat_floor"}
    assert all(s.contains(s.default) for s in slots)
