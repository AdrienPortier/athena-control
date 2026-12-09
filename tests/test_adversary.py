import datetime as dt

import pytest

from hoi import adversary as A


def test_interface_and_policies():
    assert A.NativeAdversary().policies(None, None, ["FRA"]) == {}
    pol = A.PassiveAdversary(["FRA"]).policies(None, object(), ["FRA", "ENG"])
    assert set(pol) == {"FRA"} and pol["FRA"].ai_wars is False and pol["FRA"].choose_focus(None) is None


def test_player_policy_not_overridden():
    class W:
        countries = {"GER": 1, "FRA": 1}
    seen = {}

    class FakeEngine:
        def __init__(self, w, ai, pol):
            seen.update(pol)
    import hoi.engine as eng
    orig = eng.Engine
    eng.Engine = FakeEngine
    try:
        import hoi.ai as aimod
        orig_ai = aimod.AI
        aimod.AI = lambda w: object()
        marker = object()
        A.build_engine(W(), {"GER": marker}, A.PassiveAdversary())
        assert seen["GER"] is marker and "FRA" in seen
    finally:
        eng.Engine = orig
        aimod.AI = orig_ai


@pytest.mark.slow
def test_passive_adversary_runs_in_nonhistorical_world():
    from hoi.player import Player
    from hoi.setup import new_world
    from hoi.world import Settings
    for adv in (A.NativeAdversary(), A.PassiveAdversary()):
        w = new_world(Settings(seed=1, historical=False, player="GER"), journal=False)
        from hoi.ai import AI
        ai = AI(w)
        e = A.build_engine(w, {"GER": Player(ai, {"economy": "ai"})}, adv, ai=ai)
        e.start()
        while w.date < dt.date(1936, 2, 15):
            e.day()
        assert w.date >= dt.date(1936, 2, 15)


def test_parametric_adversary_limits_and_determinism():
    import datetime as dt

    class W:
        date = dt.date(1936, 3, 1)

    class Ai:
        w = W()

        def choose_focus(self, c):
            return "f"
    ai = Ai()
    p0 = A.ParametricAdversary(0.0).policies(None, ai, ["FRA"])["FRA"]
    p1 = A.ParametricAdversary(1.0).policies(None, ai, ["FRA"])["FRA"]
    assert p0.ai_wars is False and p0.choose_focus(None) is None
    assert p1.ai_wars is True and p1.choose_focus(None) == "f"
    q = A.ParametricAdversary(0.5, seed=3).policies(None, ai, ["FRA"])["FRA"]
    assert q.ai_wars == q.ai_wars                      # déterministe pour une date donnée
    n = 0
    for m in range(1, 13):
        for y in range(1936, 1946):
            W.date = dt.date(y, m, 1)
            n += q.ai_wars
    assert 40 <= n <= 80                                 # ≈ 50 % de 120 mois
