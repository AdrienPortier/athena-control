"""Lot B1 : le registre ψ ne contient que des constantes dont la valeur nominale est retrouvée à sa source. Pas de simulation, pas de jeu
(lit seulement common/defines/00_defines.lua et le code d'Athena)."""
import importlib.util
import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
spec = importlib.util.spec_from_file_location("build_registry", os.path.join(ROOT, "tools", "build_registry.py"))
br = importlib.util.module_from_spec(spec)
sys.modules["build_registry"] = br
spec.loader.exec_module(br)


@pytest.fixture(scope="module")
def reg():
    try:
        return br.build()
    except FileNotFoundError:
        pytest.skip("fichiers du jeu absents")


def test_ids_unique_and_sources_present(reg):
    ids = [e["id"] for e in reg["entries"]]
    assert len(ids) == len(set(ids)) >= 15
    assert all(e["source"] and e["description"] for e in reg["entries"])


def test_nominals_are_nonzero_and_bounds_contain_identity(reg):
    for e in reg["entries"]:
        assert e["nominal"] != 0.0
        lo, hi = e["factor_bounds"]
        assert 0 < lo < 1.0 <= hi, e["id"]               # ψ = 1 est dans les bornes
        assert e["prior_sigma"] > 0


def test_active_set_is_the_six_constants(reg):
    from hoi import calibration as cal
    assert set(reg["active"]) == {"legacy." + k for k in cal.DEFAULT_PSI} | br.ACTIVE_DEFINES
    assert len(reg["active"]) == 6


def test_define_nominals_equal_the_game_file(reg):
    dfn = br.defines()
    for e in reg["entries"]:
        if e["kind"] == "define":
            block, name = e["source"].split(".", 1)
            assert e["nominal"] == dfn[block][name], e["id"]


def test_literal_entries_point_at_the_real_line(reg):
    for e in reg["entries"]:
        if e["kind"] == "literal":
            path, line, number = e["source"].split(":")
            lines = open(os.path.join(ROOT, path), encoding="utf-8").read().splitlines()
            if not line.isdigit():                       # lot B2 : source = clé lue par psi.literal
                hits = [t for t in lines if '"' + line + '"' in t]
                assert len(hits) == 1 and number in hits[0], (e["id"], hits)
                continue
            assert number in lines[int(line) - 1], (e["id"], lines[int(line) - 1])


def test_missing_sources_fail_loudly():
    bad_define = [("x.a", "combat", "define", "NMilitary.NOT_A_CONSTANT", "d", 0.5, 2.0, 0.1)]
    with pytest.raises(ValueError):
        br.build(candidates=bad_define, legacy=[], dfn={"NMilitary": {"OTHER": 1.0}})
    with pytest.raises(ValueError):
        br.build(candidates=[("x.b", "combat", "constant", "hoi.combat:NOT_THERE", "d", 0.5, 2.0, 0.1)], legacy=[], dfn={})
    with pytest.raises(ValueError):
        br.build(candidates=[("x.c", "industry", "literal", "hoi/industry.py:465:0.0123", "d", 0.5, 2.0, 0.1)], legacy=[], dfn={})
    with pytest.raises(ValueError):                         # id en double
        c = ("x.d", "combat", "define", "NMilitary.A", "d", 0.5, 2.0, 0.1)
        br.build(candidates=[c, c], legacy=[], dfn={"NMilitary": {"A": 1.0}})
    with pytest.raises(ValueError):                         # valeur nominale nulle : ψ = v/v⁰ indéfini
        br.build(candidates=[("x.e", "combat", "define", "NMilitary.Z", "d", 0.5, 2.0, 0.1)], legacy=[], dfn={"NMilitary": {"Z": 0.0}})
