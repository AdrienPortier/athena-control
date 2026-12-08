"""Affiche les tests dans le suivi d'exécutions (tools/progress_dashboard.py, tools/status.py).

Une étape par fichier de test ; chaque test terminé fait avancer la barre ; un échec lève une alerte.
Désactivable : variable d'environnement ATHENA_NO_PROGRESS=1.
"""
import os

from hoi.progress import Progress

_state = {"prog": None, "per_file": {}, "current": None, "passed": 0, "failed": 0, "skipped": 0}


def pytest_collection_finish(session):
    if os.environ.get("ATHENA_NO_PROGRESS"):
        return
    per_file: dict[str, int] = {}
    for it in session.items:
        f = os.path.basename(str(it.fspath))
        per_file[f] = per_file.get(f, 0) + 1
    if not per_file:
        return
    prog = Progress("pytest", "Tests automatiques (pytest)", kind="tests",
                    detail=f"{len(session.items)} tests dans {len(per_file)} fichiers")
    prog.plan_stages([(f, n) for f, n in per_file.items()])
    _state.update(prog=prog, per_file=per_file)


def pytest_runtest_logreport(report):
    prog = _state["prog"]
    if prog is None:
        return
    if report.when == "call" or (report.when == "setup" and report.outcome != "passed"):
        f = os.path.basename(report.fspath)
        if f != _state["current"]:
            prog.stage(f, _state["per_file"].get(f, 1), unit="tests")
            _state["current"] = f
        key = "passed" if report.passed else "failed" if report.failed else "skipped"
        _state[key] += 1
        if report.failed:
            prog.alert("error", f"ÉCHEC : {report.nodeid}")
        prog.result(passed=_state["passed"], failed=_state["failed"], skipped=_state["skipped"])
        prog.step(1, note=report.nodeid.split("::")[-1])


def pytest_sessionfinish(session, exitstatus):
    prog = _state["prog"]
    if prog is not None:
        prog.finish("done" if _state["failed"] == 0 else "failed")
