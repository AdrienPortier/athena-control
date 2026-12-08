from hoi import objective as O


def ev(d, loser, credited=True):
    return {"date": d, "loser": loser, "victor": "GER", "credited": credited}


def run(events, survived=True, cas=100.0, fd=1000.0):
    return {"capitulations": events, "survived": survived, "costs": {"german_casualties": cas, "industrial_factory_days": fd}}


W = O.omega_default()
FULL = [ev("1940-06-01", "FRA"), ev("1941-09-01", "ENG"), ev("1943-02-01", "SOV")]


def test_default_omega_reached_and_not():
    assert O.reached(O.outcome_vector(run(FULL), W), W)
    assert not O.reached(O.outcome_vector(run(FULL[:2]), W), W)                      # URSS manque
    assert not O.reached(O.outcome_vector(run(FULL, survived=False), W), W)         # survie exigée
    assert O.reached(O.outcome_vector(run(FULL, survived=False), W.with_(require_survival=False)), W.with_(require_survival=False))


def test_deadline_and_credit():
    late = [ev("1940-06-01", "FRA"), ev("1941-09-01", "ENG"), ev("1948-03-01", "SOV")]
    assert not O.reached(O.outcome_vector(run(late), W), W)
    assert O.reached(O.outcome_vector(run(late), W.with_(deadline="1949-01-01")), W.with_(deadline="1949-01-01"))
    unc = [ev("1940-06-01", "FRA", credited=False), ev("1941-09-01", "ENG"), ev("1943-02-01", "SOV")]
    assert not O.reached(O.outcome_vector(run(unc), W), W)                            # capitulation non créditée


def test_german_capitulation_counts_as_loss():
    r = run(FULL + [ev("1944-01-01", "GER", credited=False)])
    assert O.outcome_vector(r, W)["survived"] is False


def test_other_goal_sets_reuse_same_runs():
    runs = [run(FULL), run(FULL[:1]), run(FULL[:2])]
    w_fra = W.with_(goals=(O.Goal.of("France", "FRA"),))
    assert O.J_hat(runs, w_fra)[0] == 1.0
    assert abs(O.J_hat(runs, W)[0] - 1 / 3) < 1e-12                                   # mêmes parties, autre objectif


def test_ordered_goals():
    wrong_order = [ev("1941-09-01", "FRA"), ev("1940-06-01", "ENG"), ev("1943-02-01", "SOV")]
    assert O.reached(O.outcome_vector(run(wrong_order), W), W)                        # non ordonné : accepté
    assert not O.reached(O.outcome_vector(run(wrong_order), W.with_(ordered=True)), W.with_(ordered=True))


def test_lexicographic_key_orders_by_J_then_date():
    quick = run([ev("1940-06-01", "FRA"), ev("1941-01-01", "ENG"), ev("1942-01-01", "SOV")])
    slow = run(FULL)
    assert O.lexicographic_key([quick], W) > O.lexicographic_key([slow], W)
    assert O.lexicographic_key([slow], W) > O.lexicographic_key([run(FULL[:2])], W)   # atteindre bat ne pas atteindre
    # plus de pertes = moins bon à J égal
    assert O.lexicographic_key([run(FULL, cas=50)], W) > O.lexicographic_key([run(FULL, cas=900)], W)


def test_country_parameter_is_open():
    w = O.Omega(country="FRA", goals=(O.Goal.of("Allemagne", "GER"),))
    r = run([{"date": "1944-01-01", "loser": "GER", "victor": "FRA", "credited": True}])
    assert O.reached(O.outcome_vector(r, w), w)       # pays joué et buts ne sont pas « GER » en dur
    lost = run([{"date": "1943-01-01", "loser": "FRA", "victor": "GER", "credited": False}] + r["capitulations"])
    assert not O.reached(O.outcome_vector(lost, w), w)  # la France capitule : le joueur FRA perd


def test_omega_score_is_smooth_bounded_and_monotone():
    w = O.omega_default()
    sc = O.omega_score(w)
    ev = lambda *c: {"survived": True, "capitulations": [{"date": d, "loser": l, "victor": "GER", "credited": True} for l, d in c]}
    none, one = sc(ev()), sc(ev(("FRA", "1940-06-01")))
    allg_late = sc(ev(("FRA", "1940-06-01"), ("ENG", "1946-01-01"), ("SOV", "1947-06-01")))
    allg_early = sc(ev(("FRA", "1940-06-01"), ("ENG", "1941-01-01"), ("SOV", "1942-06-01")))
    assert 0.0 == none < one < allg_late < allg_early <= 1.0
    dead = ev(("FRA", "1940-06-01")); dead["survived"] = False
    assert sc(dead) == 0.0
