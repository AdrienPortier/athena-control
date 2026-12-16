"""The laboratory world: identical cells, isolated from each other, every province in exactly one state."""
import glob
import json
import os
import re

import pytest

import gamedata as g
from clausewitz import parse_text
from tools import lab_mod

pytestmark = pytest.mark.skipif(not os.path.exists(os.path.join(g.path(), "map", "provinces.bmp")),
                                reason="game files not installed")


@pytest.fixture(scope="module")
def world(tmp_path_factory):
    folder = str(tmp_path_factory.mktemp("lab"))
    lab_mod.build(folder)
    with open(os.path.join(folder, "cells.json")) as f:
        return folder, json.load(f)["cells"]


def test_cells_are_isolated_pairs(world):
    _, cells = world
    used = {c["province"] for c in cells}
    pairs, rivers = lab_mod.adjacency(lab_mod.definition_rows())
    induced = {tuple(sorted((p, q))) for p, q in pairs if p in used and q in used}
    wanted = {tuple(sorted((a["province"], d["province"]))) for a, d in zip(cells[::2], cells[1::2])}
    assert induced == wanted and not used & rivers


def test_every_province_keeps_one_state(world):
    folder, cells = world
    numbers, provinces = [], []
    for path in glob.glob(os.path.join(folder, "history", "states", "*.txt")):
        text = open(path).read()
        numbers.append(int(re.search(r"id=(\d+)", text).group(1)))
        inside = re.search(r"provinces=\{([^}]*)\}", text).group(1).split()
        assert inside, path
        provinces += inside
    before = [p for ps in lab_mod.read_states().values() for p in ps]
    assert sorted(numbers) == list(range(1, len(numbers) + 1))
    assert sorted(map(int, provinces)) == sorted(before)


def test_reference_cells_are_identical_and_files_parse(world):
    folder, cells = world
    keys = ("battalions", "divisions", "experience", "bonus", "terrain", "role")
    assert [[c[k] for k in keys] for c in cells[0:2]] == [[c[k] for k in keys] for c in cells[2:4]]
    for path in glob.glob(os.path.join(folder, "**", "*.txt"), recursive=True):
        text = open(path, encoding="utf-8-sig").read()
        assert text.count("{") == text.count("}"), path
        if "map" not in path and text.strip():
            assert parse_text(text), path
