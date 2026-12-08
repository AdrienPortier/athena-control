import os

from hoi import patchdiff as PD

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def make_tree(root, files):
    for rel, text in files.items():
        p = os.path.join(root, *rel.split("/"))
        os.makedirs(os.path.dirname(p), exist_ok=True)
        open(p, "w", encoding="utf-8").write(text)


def test_snapshot_and_diff(tmp_path):
    a, b = tmp_path / "v1", tmp_path / "v2"
    make_tree(str(a), {"common/units/inf.txt": "a", "common/ideas/x.txt": "b", "events/e.txt": "c", "readme.md": "z"})
    make_tree(str(b), {"common/units/inf.txt": "A", "common/ideas/x.txt": "b", "events/new.txt": "n", "map/m.csv": "1"})
    s1, s2 = PD.snapshot(str(a)), PD.snapshot(str(b))
    assert "readme.md" not in s1                      # hors dossiers suivis
    d = PD.diff(s1, s2)
    assert d.changed == ["common/units/inf.txt"] and d.removed == ["events/e.txt"]
    assert d.added == ["events/new.txt", "map/m.csv"]


def test_snapshot_roundtrip(tmp_path):
    make_tree(str(tmp_path / "g"), {"common/a.txt": "1"})
    s = PD.snapshot(str(tmp_path / "g"))
    PD.save(s, str(tmp_path / "s.json"), {"version": "1.14"})
    assert PD.load(str(tmp_path / "s.json")) == s


def test_index_extracted_from_code(tmp_path):
    src = tmp_path / "hoi"; src.mkdir()
    (src / "foo.py").write_text('import gamedata as g\nx = g.path("common", "units", "equipment", "00.txt")\n'
                                'y = g.files("common", "ideologies", "*.txt")\nz = g.path("map", name)\n', encoding="utf-8")
    idx = PD.code_dependency_index(str(src))
    assert idx == {"foo": ["common/ideologies", "common/units/equipment/00.txt", "map"]}


def test_impact(tmp_path):
    idx = {"war": ["common/units"], "focus": ["common/national_focus"]}
    d = PD.Diff(changed=["common/units/x.txt", "common/other/y.txt"], added=["common/national_focus/g.txt"])
    r = PD.impact(d, idx)
    assert r["modules"] == {"focus": ["common/national_focus/g.txt"], "war": ["common/units/x.txt"]}
    assert r["unread"] == ["common/other/y.txt"] and r["n_touched"] == 3


def test_real_code_index_is_nonempty_and_sane():
    idx = PD.code_dependency_index(os.path.join(ROOT, "hoi"))
    assert len(idx) >= 5
    flat = {p for v in idx.values() for p in v}
    assert any(p.startswith("common/units") for p in flat) and any(p.startswith("map") for p in flat)
