import json
import os
import time

from hoi import progress as P


def test_eta_converges_and_states(tmp_path):
    with P.Progress("t1", "faux travail", state_dir=str(tmp_path)) as p:
        p.plan_stages([("suite", 5)])
        p.stage("A", total=10, unit="runs")
        for _ in range(4):
            time.sleep(0.02)
            p.step()
        s = json.load(open(p.path, encoding="utf-8"))
        assert s["stage_done"] == 4 and s["status"] == "running"
        assert 0.0 < s["global_fraction"] < 1.0
        # 6 restants + 5 futurs = 11 éléments à ≈ 0,02 s
        assert 0.1 < s["eta"]["mean_s"] < 1.0
        assert s["eta"]["low_s"] <= s["eta"]["mean_s"] <= s["eta"]["high_s"]
        p.stage("suite", total=5)
        for _ in range(5):
            p.step()
    s = json.load(open(os.path.join(str(tmp_path), "t1.json"), encoding="utf-8"))
    assert s["status"] == "done" and s["eta"]["mean_s"] == 0.0


def test_failure_alerts(tmp_path):
    try:
        with P.Progress("t2", "panne", state_dir=str(tmp_path)) as p:
            p.stage("A", total=3)
            raise RuntimeError("boom")
    except RuntimeError:
        pass
    s = json.load(open(os.path.join(str(tmp_path), "t2.json"), encoding="utf-8"))
    assert s["status"] == "failed" and "boom" in s["alerts"][-1]["message"]
    assert "boom" in open(os.path.join(str(tmp_path), "events.log"), encoding="utf-8").read()


def test_game_date_eta(tmp_path):
    p = P.Progress("t3", "audit", state_dir=str(tmp_path), kind="hoi4")
    p.set_game_date("1942-01-01", "1936-01-01", "1948-01-01")
    s = p.snapshot()
    assert abs(s["item_fraction"] - 0.5) < 0.01          # moitié de la période de jeu simulée
    assert "a priori" in s["eta"]["basis"]
    assert s["global_fraction"] < 0.01                    # barre = temps écoulé / (écoulé + restant) : tout juste démarré
    # a priori : 6 années restantes × 9 min
    assert abs(s["eta"]["mean_s"] - 6 * 9 * 60) < 120
    p.finish()


def test_stale_detection():
    assert P.stale({"status": "running", "updated_ts": time.time() - 1000})
    assert not P.stale({"status": "done", "updated_ts": time.time() - 1000})


def test_eta_formula_range():
    e = P.eta_from_durations([1.0, 1.0, 1.0, 1.0], 10)
    assert e["mean_s"] == 10.0 and e["low_s"] == e["high_s"] == 10.0
    e = P.eta_from_durations([1.0, 3.0], 4)
    assert e["low_s"] < e["mean_s"] < e["high_s"]


def test_kind_is_recorded_and_validated(tmp_path):
    import pytest
    p = P.Progress("k1", "audit", state_dir=str(tmp_path), kind="hoi4", detail="1936->1948, politique lhd_021")
    s = p.snapshot()
    assert s["kind"] == "hoi4" and "HOI4" in s["kind_label"] and s["detail"].startswith("1936")
    assert P.Progress("k2", "x", state_dir=str(tmp_path)).snapshot()["kind"] == "athena"   # défaut : moteur
    with pytest.raises(ValueError):
        P.Progress("k3", "x", state_dir=str(tmp_path), kind="inconnu")


def test_engine_eta_has_no_hoi4_prior(tmp_path):
    p = P.Progress("t4", "sim", state_dir=str(tmp_path), kind="athena")
    p.set_game_date("1939-01-01", "1936-01-01", "1944-06-01")
    s = p.snapshot()
    assert s["eta"]["mean_s"] is None and "pas encore" in s["eta"]["basis"]


def test_bar_follows_elapsed_time(tmp_path):
    import time as _t
    p = P.Progress("t5", "barre", state_dir=str(tmp_path))
    p.stage("A", total=4)
    _t.sleep(0.05); p.step()
    s = p.snapshot()
    e = s["eta"]["mean_s"]
    assert abs(s["global_fraction"] - s["elapsed_s"] / (s["elapsed_s"] + e)) < 1e-9
    assert "temps" in s["bar_basis"]
    for _ in range(3):
        p.step()
    p.finish()
    assert p.snapshot()["global_fraction"] == 1.0
