import datetime as dt
import hashlib
import pickle

import pytest

from hoi import replay_identity as R


def test_key_depends_on_every_input():
    base = dict(tag="GER", seed=1, psi=[1.0] * 6, chain=[{"a": 1}], end_iso="1938-01-01", version="v")
    k = R.ckpt_key(**base)
    assert k == R.ckpt_key(**base)
    for field, val in [("seed", 2), ("psi", [1.0] * 5 + [1.01]), ("chain", [{"a": 2}]),
                       ("end_iso", "1939-09-01"), ("version", "w"), ("tag", "FRA")]:
        assert R.ckpt_key(**{**base, field: val}) != k, field
    assert R.ckpt_key(**{**base, "chain": [{"a": 1}, {"b": 1}]}) != k  # la chaîne compte


def test_key_accepts_dict_psi():
    a = R.ckpt_key('GER', 1, {'a': 1.0, 'b': 2.0}, [], '1938-01-01', version='v')
    assert a == R.ckpt_key('GER', 1, {'b': 2.0, 'a': 1.0}, [], '1938-01-01', version='v')
    assert a != R.ckpt_key('GER', 1, {'a': 1.0, 'b': 2.1}, [], '1938-01-01', version='v')
    assert a != R.ckpt_key('GER', 1, None, [], '1938-01-01', version='v')


def test_engine_version_ignores_tooling_modules():
    import os
    names = {os.path.basename(f) for f in R.engine_files()}
    assert "war.py" in names and "player.py" in names and "engine.py" in names
    assert not names & R.NON_ENGINE and "loop.py" not in names and "progress.py" not in names


def test_key_ignores_dict_order():
    a = R.ckpt_key("GER", 1, None, [{"x": 1, "y": 2}], "1938-01-01", version="v")
    b = R.ckpt_key("GER", 1, None, [{"y": 2, "x": 1}], "1938-01-01", version="v")
    assert a == b


@pytest.mark.slow
def test_resume_equals_continuous_run():
    """Reprise (pickle + update_strategy) == exécution continue, empreinte de l'état à 2 mois."""
    from hoi.ai import AI
    from hoi.engine import Engine
    from hoi.player import Player
    from hoi.setup import new_world
    from hoi.world import Settings

    strat = {"economy": "ai", "civ_until": "1937-07-01"}

    def build():
        w = new_world(Settings(seed=104729, historical=True), journal=False)
        ai = AI(w)
        e = Engine(w, ai, {"GER": Player(ai, dict(strat))})
        e.start()
        return e

    def run_to(e, d):
        end = dt.date.fromisoformat(d)
        while e.w.date < end:
            e.day()

    def fp(e):
        w = e.w
        return hashlib.md5(repr((w.date.isoformat(), w.rng.getstate() if hasattr(w.rng, "getstate")
                                 else str(w.rng.bit_generator.state))).encode()).hexdigest()

    a = build(); run_to(a, "1936-02-01"); a.policies["GER"].update_strategy(strat); run_to(a, "1936-04-01")
    b = build(); run_to(b, "1936-02-01"); b = pickle.loads(pickle.dumps(b, protocol=pickle.HIGHEST_PROTOCOL))
    b.policies["GER"].update_strategy(strat); run_to(b, "1936-04-01")
    assert fp(a) == fp(b)


@pytest.mark.slow
def test_wartime_replay_is_deterministic_and_resumable():
    """En guerre (114 guerres, 1941-06-01) : deux copies identiques, une reprise et ψ0 donnent la même empreinte.

    Régression : le générateur aléatoire de numba (combat) n'était pas dans le monde sauvegardé."""
    import glob, os, sys
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
    ck = "cache/continuous_tree/ger_p1_01_HOL_p2_03_p3_00.pkl"
    if not os.path.exists(ck):
        pytest.skip("checkpoint de guerre absent")
    from tools.check_wartime_replay import main
    out = main(ck, 5)
    assert out["deterministe"] and out["reprise_ok"] and out["psi0_ok"]
