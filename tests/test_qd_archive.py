"""Fast unit tests for `hoi.qd_archive` (MAP-Elites + two-head surrogate + omega rerank)."""
from __future__ import annotations

from hoi import grammar, objective as obj_mod
from hoi.qd_archive import EpisodeRecord, QDArchive, TwoHeadSurrogate


def _rec(name, score, survived, para=False, early=False, cap_year=1940.5):
    prog = grammar.default_program()
    prog.name = name
    prog.base["use_paradrops"] = para
    if early:
        prog.base["early_justify_target"] = "HOL"
    return EpisodeRecord(
        program=prog.to_dict(),
        score=score,
        survived=survived,
        facts={
            "tension_1938": 0.35 if early else 0.12,
            "first_major_cap_year": cap_year if survived else None,
            "survived": survived,
            "capitulations": [{"loser": "FRA", "date": "1940-06-01", "credited": True}] if survived else [],
        },
        diagnostics=f"score={score}",
    )


def test_qd_archive_keeps_diverse_stepping_stones_and_persists(tmp_path):
    arch = QDArchive()
    assert arch.add(_rec("base", 0.55, True))
    assert arch.add(_rec("para_rush", 0.62, True, para=True, cap_year=1939.2))
    assert arch.add(_rec("early_fail", 0.10, False, early=True))
    assert len(arch.cells) == 3

    path = tmp_path / "archive.json"
    arch.save(str(path))
    loaded = QDArchive.load(str(path))
    assert len(loaded.cells) == 3
    assert len(loaded.history) == 3


def test_two_head_surrogate_and_omega_rerank():
    records = [
        _rec("s1", 0.0, False),
        _rec("s2", 0.0, False, early=True),
        _rec("s3", 0.45, True),
        _rec("s4", 0.65, True, para=True),
        _rec("s5", 0.72, True, para=True, early=True),
    ]
    surr = TwoHeadSurrogate().fit(records)
    assert surr.fitted
    p_surv, r_score = surr.predict([r.program for r in records])
    assert len(p_surv) == 5 and len(r_score) == 5
    top2 = surr.select_top([r.program for r in records], k=2)
    assert len(top2) == 2

    arch = QDArchive()
    for r in records:
        arch.add(r)
    omega = obj_mod.Omega(goals=(obj_mod.Goal.of("France", "FRA"),))
    ranked = arch.rerank_for_omega(omega)
    assert ranked[0][0] >= ranked[-1][0]
