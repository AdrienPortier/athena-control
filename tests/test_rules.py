import datetime as dt
import types

import pytest

from hoi import rules as R


def snap(date="1940-05-01", fra_cap=False, tension=0.4, wars=()):
    return types.MappingProxyType(dict(
        date=dt.date.fromisoformat(date), tension=tension, wars=frozenset(frozenset(p) for p in wars),
        countries={"FRA": {"capitulated": fra_cap}}, me={"tag": "GER", "factories": 80}))


def test_conditions():
    s = snap(fra_cap=True, wars=[("GER", "FRA")])
    assert R.holds(R.Cond("countries.FRA.capitulated", "==", True), s)
    assert R.holds(R.Cond("date", ">=", "1940-01-01"), s)
    assert not R.holds(R.Cond("date", "<", "1940-01-01"), s)
    assert R.holds(R.Cond("at_war_with.FRA", "==", True), s)
    assert not R.holds(R.Cond("at_war_with.ENG", "==", True), s)
    assert R.holds(R.Cond("me.factories", ">", 50), s)
    assert not R.holds(R.Cond("countries.POL.capitulated", "==", True), s)  # pays inconnu = information absente
    with pytest.raises(ValueError):
        R.holds(R.Cond("tension", "~", 1), s)


def test_json_roundtrip_and_validation():
    rules = [R.Rule("r1", (R.Cond("tension", ">", 0.5),), {"civ_until": "1938-01-01"}),
             R.Rule("r2", (R.Cond("date", ">=", "1941-01-01"),), {"ussr_date": "1941-06-22"}, once=False, cooldown_days=30)]
    assert R.loads(R.dumps(rules)) == rules
    assert R.validate_rules(rules) == []
    bad = [R.Rule("x", (), {"air_share": 5}), R.Rule("x", (R.Cond("a", "~", 1),), {"zzz": 1})]
    msgs = " | ".join(R.validate_rules(bad))
    assert "sans condition" in msgs and "en double" in msgs and "air_share" in msgs and "zzz" in msgs


def test_patch_rebinds_methods():
    p = R.RuleDrivenPlayer(None, {}, [])
    assert not hasattr(p, "choose_research") or p.choose_research.__func__ is not type(p)._parametric_research
    p.apply_patch({"research_priorities": {"industry": 2.0}})
    assert p.choose_research.__self__ is p and p.choose_research.__func__ is type(p)._parametric_research
    p.apply_patch({"research_priorities": None})
    assert "choose_research" not in vars(p)
    p.apply_patch({"law_priorities": {"war_economy": 1.0}})
    assert p.has_law_priorities is True
    with pytest.raises(ValueError):
        p.apply_patch({"air_share": 9.9})


def test_rule_fires_once_and_logs():
    class W:  # monde minimal : seul la date est lue par observe()
        pass
    rule = R.Rule("r", (R.Cond("tension", ">", 0.1),), {"civ_until": "1938-01-01"})
    p = R.RuleDrivenPlayer(None, {}, [rule])
    s = snap()
    p._apply_rules(types.SimpleNamespace(date=dt.date(1940, 5, 1)), s)
    p._apply_rules(types.SimpleNamespace(date=dt.date(1940, 5, 2)), s)
    assert p.strategy["civ_until"] == "1938-01-01" and p.fired == [("1940-05-01", "r")]


def test_cooldown():
    rule = R.Rule("c", (R.Cond("tension", ">", 0.1),), {"air_share": 0.3}, once=False, cooldown_days=10)
    p = R.RuleDrivenPlayer(None, {}, [rule])
    for d in (1, 5, 12):
        p._apply_rules(types.SimpleNamespace(date=dt.date(1940, 5, d)), snap())
    assert [d for d, _ in p.fired] == ["1940-05-01", "1940-05-12"]


@pytest.mark.slow
def test_engine_noop_rule_is_transparent_and_real_rule_acts():
    import hashlib

    from hoi.ai import AI
    from hoi.engine import Engine
    from hoi.setup import new_world
    from hoi.world import Settings

    base = {"economy": "ai", "civ_until": "1937-07-01"}

    def run(rules):
        w = new_world(Settings(seed=104729, historical=True), journal=False)
        ai = AI(w)
        pl = R.RuleDrivenPlayer(ai, dict(base), rules)
        e = Engine(w, ai, {"GER": pl})
        e.start()
        while w.date < dt.date(1936, 5, 1):
            e.day()
        g = w.countries["GER"]
        sig = repr((w.date.isoformat(), w.factories("GER"), sorted((k, round(float(v), 3)) for k, v in g.equipment.items()),
                    str(w.rng.getstate() if hasattr(w.rng, "getstate") else w.rng.bit_generator.state)))
        return hashlib.md5(sig.encode()).hexdigest(), pl.fired

    ref, _ = run([])
    noop, fired = run([R.Rule("noop", (R.Cond("date", ">=", "1936-02-01"),), {"civ_until": "1937-07-01"})])
    assert fired and noop == ref                       # même patch qu'au départ : trajectoire inchangée
    real, fired2 = run([R.Rule("go_mil", (R.Cond("date", ">=", "1936-02-01"),), {"production_weights": {"small_plane_airframe": 5.0, "infantry_equipment": 0.1}})])
    assert fired2 and real != ref                      # un vrai changement modifie l'état
