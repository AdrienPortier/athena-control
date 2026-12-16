"""The measurement mod is well formed and its readings are read back."""
import glob
import os
import re

from clausewitz import parse_text
from tools.probe_read import read
from tools.sandbox_mod import BITS, build


def test_mod_files_parse(tmp_path):
    build(str(tmp_path), no_dice=True)
    for path in glob.glob(os.path.join(str(tmp_path), "**", "*.txt"), recursive=True):
        text = open(path, encoding="utf-8-sig").read()
        assert text.count("{") == text.count("}"), path
        assert parse_text(text)
    assert "BASE_CHANCE_TO_AVOID_HIT = 0" in open(tmp_path / "common" / "defines" / "zz_athena_probe.lua").read()


def test_the_bisection_has_every_value_once(tmp_path):
    build(str(tmp_path))
    text = open(tmp_path / "common" / "scripted_effects" / "athena_probe_effects.txt").read()
    org = text.split("athena_probe_read_str")[0]
    values = sorted(float(x) for x in re.findall(r"set_temp_variable = \{ athena_org = ([\d.]+) \}", org))
    assert len(values) == 2 ** BITS and len(set(values)) == len(values) and 0 < values[0] < values[-1] <= 1


def test_log_lines_are_read_back():
    lines = ["[10:00:00][1936.01.02.05]: events/x: PROBE|BRA|org=0.7500|str=1.0000",
             "[10:00:00][1936.01.02.05]: PROBE|BRA|org=0.5000|str=0.9000", "other"]
    assert read(lines) == [("1936.01.02.05", "BRA", 1, 0.75, 1.0), ("1936.01.02.05", "BRA", 2, 0.5, 0.9)]
