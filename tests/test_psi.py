"""Lot B2 : ψ branché au moteur. Aucune partie longue ; la porte GB (empreinte identique à ψ = 1) est mesurée par tools/p1_bench.py."""
import json
import os
import types

import pytest

from hoi import calibration, combat, psi
from hoi.setup import new_world
from hoi.world import Settings

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


@pytest.fixture(scope="module")
def world():
    return new_world(Settings(seed=1, historical=True, player="GER"), journal=False)


def eng(w):
    return types.SimpleNamespace(w=w, theatre=None)


def test_identity_returns_original_objects(world):
    psi.apply(eng(world), {k: 1.0 for k in psi.WIRED})
    assert world.psi is None and world.psi_defs is None
    assert psi.defines(world, "NSupply") is world.c.defines["NSupply"]
    assert list(combat.constants(world)) == list(combat.constants(world))
    assert combat.constants(world)[12] == combat.RETREAT_ORG


def test_scaling_defines_literals_and_retreat(world):
    base = world.c.defines["NSupply"]["SUPPLY_BASE_MULT"]
    psi.apply(eng(world), {"supply.base_mult": 1.5, "combat.retreat_org": 2.0, "industry.efficiency_gain": 0.5, "legacy.air_loss_scale": 1.3})
    try:
        assert psi.defines(world, "NSupply")["SUPPLY_BASE_MULT"] == pytest.approx(base * 1.5)
        assert world.c.defines["NSupply"]["SUPPLY_BASE_MULT"] == base            # contenu partagé intact
        assert psi.defines(world, "NMilitary") is world.c.defines["NMilitary"]   # bloc non touché : même objet
        assert combat.constants(world)[12] == pytest.approx(0.10)
        assert psi.literal(world, "industry.efficiency_gain", 0.001) == pytest.approx(0.0005)
        assert psi.literal(world, "industry.model_change_keep", 0.7) == 0.7
        assert calibration.get(world, "air_loss_scale") == pytest.approx(1.3)
    finally:
        psi.apply(eng(world), None)
    assert world.psi is None and calibration.get(world, "air_loss_scale") == 1.0


def test_rejects_unknown_and_nonpositive(world):
    with pytest.raises(KeyError):
        psi.apply(eng(world), {"nope": 1.0})
    with pytest.raises(ValueError):
        psi.apply(eng(world), {"supply.base_mult": 0.0})


def test_nominals_match_the_game_files_and_registry(world):
    for k, (block, names, nominal) in psi.DEFINES.items():
        name = names if isinstance(names, str) else names[0]
        assert world.c.defines[block][name] == pytest.approx(nominal), k
    path = os.path.join(ROOT, "output", "registry.json")
    if os.path.exists(path):
        reg = {e["id"]: e for e in json.load(open(path, encoding="utf-8"))["entries"]}
        assert set(reg) == set(psi.WIRED)                       # le registre ne contient que des entrées branchées
        for k, e in reg.items():
            nominal = psi.DEFINES[k][2] if k in psi.DEFINES else psi.CONSTANTS.get(k, psi.LITERALS.get(k, 1.0))
            assert e["nominal"] == pytest.approx(nominal), k


def test_scaled_combat_constants_change_the_right_entries(world):
    psi.apply(eng(world), {"combat.org_damage": 2.0, "combat.reinforce_chance": 0.5})
    try:
        c = combat.constants(world)
        assert c[3] == pytest.approx(0.106) and c[11] == pytest.approx(0.01) and c[5] == pytest.approx(0.06)
    finally:
        psi.apply(eng(world), None)


def test_factory_speed_psi_scales_both_rates(world):
    """Constat H2 : la vitesse est un mélange alimentée/non alimentée ; ψ doit porter sur les deux sinon il est sans effet."""
    from hoi import industry
    psi.apply(eng(world), {"industry.speed_civ": 1.25})
    try:
        base = industry.define(world, "NProduction", "BASE_FACTORY_SPEED", 0)
        powered = industry.define(world, "NProduction", "POWERED_FACTORY_SPEED", 0)
        assert base == pytest.approx(5.0) and powered == pytest.approx(world.c.defines["NProduction"]["POWERED_FACTORY_SPEED"] * 1.25)
    finally:
        psi.apply(eng(world), None)


def test_every_registry_entry_is_read_by_the_engine():
    """Constat H4 (12/12/2026) : deux multiplicateurs du registre n'étaient lus nulle part, d'où un ψ sans effet. Chaque entrée branchée
    doit avoir une lecture dans le code du moteur : un define par son nom, un littéral par psi.literal, un multiplicateur par calibration.get."""
    import glob
    import re
    src = "\n".join(open(p, encoding="utf-8").read() for p in glob.glob(os.path.join(ROOT, "hoi", "*.py"))
                    if os.path.basename(p) not in ("psi.py", "calibration.py"))
    for k, (block, names, _) in psi.DEFINES.items():
        for name in ((names,) if isinstance(names, str) else names):
            assert re.search(r"[\"']" + name + r"[\"']", src), f"{k} : {block}.{name} n'est lu nulle part"
    for k in psi.LITERALS:
        assert re.search(r"literal\([^)]*[\"']" + re.escape(k) + r"[\"']", src), f"{k} : jamais lu par psi.literal"
    for k in calibration.DEFAULT_PSI:
        assert re.search(r"calibration\.get\([^)]*[\"']" + k + r"[\"']", src), f"legacy.{k} : jamais lu par calibration.get"
    assert "RETREAT_ORG" in src


def test_out_of_supply_attrition_scales_the_define_read_by_war(world):
    psi.apply(eng(world), {"supply.out_of_supply_attrition": 1.5})
    try:
        assert psi.defines(world, "NMilitary")["OUT_OF_SUPPLY_ATTRITION"] == pytest.approx(0.3)
    finally:
        psi.apply(eng(world), None)
