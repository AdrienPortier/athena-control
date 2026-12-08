import datetime as dt
import os

import pytest

from hoi import pilot as P

DOC = os.path.join(os.environ.get("HOI4_DIR", r"E:\SteamLibrary\steamapps\common\Hearts of Iron IV"), "documentation")
STRAT = {"economy_law_target": "war_economy", "trade_law_peace": "export_focus", "ussr_date": "1941-06-22",
         "refineries": 3, "refineries_from": "1938-01-01", "focus_priorities": ["GER_rhineland", "GER_anschluss"],
         "production_weights": {"small_plane_airframe": 5.0}, "research_priorities": {"armor": 2.0}}


def test_compile_counts_and_skips():
    acts, skipped = P.compile_strategy(STRAT)
    kinds = [a.kind for a in acts]
    assert kinds.count("law") == 2 and kinds.count("focus") == 2 and kinds.count("war") == 1 and kinds.count("refinery") == 3
    keys = " ".join(s["key"] for s in skipped)
    assert "production_weights" in keys and "research_priorities" in keys   # non compilé, déclaré
    assert [a.date for a in acts if a.kind == "focus"] == ["1936-01-02", "1936-03-12"]
    assert all(a.fidelity in ("exact", "approx") and a.why for a in acts)


def test_empty_strategy_compiles_to_nothing():
    assert P.compile_strategy({}) == ([], [])


def test_generated_script_shape(tmp_path):
    acts, skipped = P.compile_strategy(STRAT)
    m = P.write_package(acts, skipped, str(tmp_path))
    txt = (tmp_path / "common" / "on_actions" / "athena_pilot.txt").read_text(encoding="utf-8")
    assert txt.count("{") == txt.count("}")
    assert "declare_war_on = { target = SOV type = annex_everything }" in txt
    assert "date > 1941.6.21" in txt and "ATHENAPILOT|[GetDateText]|war_SOV|executed" in txt
    assert txt.count("set_global_flag") == len(acts)
    assert (tmp_path / "descriptor.mod").exists() and len(m["actions"]) == len(acts)


@pytest.mark.skipif(not os.path.isdir(DOC), reason="installation HOI4 absente")
def test_effects_and_triggers_exist_in_game_documentation():
    acts, _ = P.compile_strategy(STRAT)
    assert P.check_against_docs(acts, DOC) == []


def test_check_against_docs_flags_unknown(tmp_path):
    (tmp_path / "effects_documentation.md").write_text("## add_ideas\n\n## log\n", encoding="utf-8")
    (tmp_path / "triggers_documentation.md").write_text("## date\n", encoding="utf-8")
    bad = P.PilotAction("x", "1936-01-02", "law", "nope = 1", ("nope_effect",), ("nope_trigger",))
    errs = P.check_against_docs([bad], str(tmp_path))
    assert len(errs) == 2


def test_parse_game_date_and_log():
    assert P.parse_game_date("12:00, 3 January, 1936") == dt.date(1936, 1, 3)
    assert P.parse_game_date("1941-06-22") == dt.date(1941, 6, 22)
    lines = ["[10:00:01][effect.cpp:1] ATHENAPILOT|12:00, 2 January, 1936|law_economy_law_target|executed",
             "bruit", "ATHENAPILOT|12:00, 25 June, 1941|war_SOV|executed"]
    seen = P.parse_log(lines)
    assert seen == {"law_economy_law_target": dt.date(1936, 1, 2), "war_SOV": dt.date(1941, 6, 25)}


def test_fidelity_measure():
    acts, _ = P.compile_strategy(STRAT)
    observed = {"law_economy_law_target": dt.date(1936, 1, 2), "law_trade_law_peace": dt.date(1936, 1, 3),
                "war_SOV": dt.date(1941, 8, 1)}               # en retard de 40 jours
    f = P.fidelity(acts, observed, tolerance_days=7, up_to="1941-12-31")
    assert f["n_planned"] == len(acts) and f["n_on_time"] == 2 and f["n_off_time"] == 1
    assert "war_SOV" in f["off_time"] and "refinery_00" in f["missing"]
    assert abs(f["fidelity"] - 2 / len(acts)) < 1e-12
    assert f["by_kind"]["war"] == {"planned": 1, "on_time": 0}
