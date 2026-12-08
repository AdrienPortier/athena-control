import numpy as np

from hoi import experiment_db as D
from hoi import loop as L
from hoi import progress as P
from hoi import racing as R


def make(bs):
    b = R.PlantedBench(dim=4, n_decoys=4, seed=bs)
    b.widths[0] = 0.25
    return b


def test_incumbent_only_improves_and_run_is_deterministic():
    b = make(0)
    a = L.Loop(L.PlantedProblem(b), L.LoopConfig(seed=0)); a.run(8)
    c = L.Loop(L.PlantedProblem(b), L.LoopConfig(seed=0)); c.run(8)
    js = [x.incumbent_J_sel for x in a.logs]
    assert all(js[i] <= js[i + 1] + 1e-12 for i in range(len(js) - 1))   # monotone : promotion démontrée seulement
    assert js == [x.incumbent_J_sel for x in c.logs]


def test_loop_finds_planted_peak_cheaply(tmp_path):
    """Mesuré le 2026-12-08 : 5 paysages sur 6 en 25 cycles (≈ 5 800 évaluations) ; un CEM seul réussit 1 fois sur 3
    avec ≈ 3 800 évaluations, huit redémarrages ≈ 30 000."""
    ok, evals = [], []
    for bs in range(6):
        b = make(bs)
        lp = L.Loop(L.PlantedProblem(b), L.LoopConfig(seed=bs)); lp.run(25)
        rep = lp.final_report()
        ok.append(b.J(lp.incumbent) > 0.75)
        evals.append(lp.n_evals)
        assert 0.0 <= rep["J_test_ci"][0] <= rep["J_test"] <= rep["J_test_ci"][1] <= 1.0
    assert np.mean(ok) >= 4 / 6
    assert max(evals) < 8000


def test_ledger_limits_final_reports():
    lp = L.Loop(L.PlantedProblem(make(2)), L.LoopConfig(seed=2)); lp.run(2)
    for _ in range(3):
        lp.final_report()
    try:
        lp.final_report()
        assert False
    except RuntimeError:
        pass


def test_logs_to_db_and_progress(tmp_path):
    db = D.connect(":memory:")
    p = P.Progress("loop_t", "boucle", state_dir=str(tmp_path))
    p.stage("cycles", 3)
    lp = L.Loop(L.PlantedProblem(make(3)), L.LoopConfig(seed=3), progress=p, db=db); lp.run(3)
    p.finish()
    assert db.execute("SELECT COUNT(*) FROM runs WHERE kind='loop_incumbent_sel'").fetchone()[0] == 3
    import json
    assert json.load(open(p.path, encoding="utf-8"))["stage_done"] == 3
