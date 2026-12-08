import json
import os

from hoi import experiment_db as D

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def test_policy_dedup_and_runs():
    db = D.connect(":memory:")
    a = D.add_policy(db, {"x": 1, "y": 2}, "p")
    assert a == D.add_policy(db, {"y": 2, "x": 1}, "p")
    D.add_run(db, a, 1, 0.5, True); D.add_run(db, a, 2, 0.3, False)
    r = D.best_runs(db)[0]
    assert r["n_runs"] == 2 and abs(r["mean_z"] - 0.4) < 1e-9 and abs(r["min_z"] - 0.3) < 1e-9


def test_change_log_records_version():
    db = D.connect(":memory:")
    D.stamp_version(db, "test")
    cid = D.log_change(db, "engine", "ajout d'un choix", ["hoi/x.py"], before={"J": 0.5}, after={"J": 0.6})
    row = db.execute("SELECT * FROM changes WHERE id=?", (cid,)).fetchone()
    assert json.loads(row["after"])["J"] == 0.6 and len(row["engine_version"]) == 12


def test_import_existing_outputs():
    res = os.path.join(ROOT, "output", "athena_v2_ger_results.json")
    nodes = os.path.join(ROOT, "docs", "engine_evolution", "continuous_tree_v1_nodes.json")
    rep = os.path.join(ROOT, "docs", "engine_evolution", "continuous_tree_v1_replay.json")
    db = D.connect(":memory:")
    n = 0
    if os.path.exists(res):
        n += D.import_athena_v2_results(db, res)
    if os.path.exists(nodes):
        n += D.import_tree_nodes(db, nodes, rep)
    if n:
        assert db.execute("SELECT COUNT(*) FROM runs").fetchone()[0] == n
        assert "runs par type" in D.report(db)


def test_markdown_report():
    db = D.connect(":memory:")
    D.stamp_version(db)
    p = D.add_policy(db, {"a": 1}, "pol")
    D.add_run(db, p, 1, 0.5, kind="sim"); D.add_run(db, p, 2, 0.7, kind="sim")
    D.log_change(db, "engine", "essai")
    md = D.report_markdown(db)
    assert "## Runs par type" in md and "| sim | 2 | 0.600 |" in md and "pol : z moyen 0.600" in md and "essai" in md
