"""Lot G1 : le pilote tourne de bout en bout sur un jeu planté (aucun moteur, aucune partie)."""
import numpy as np
import pytest

from hoi import schema as S
from hoi import slot_space as SS
from hoi.funnel import Pass, search as funnel
from hoi.loop_driver import Config, Loop
from hoi.objective_ger import ObjectiveGer
from hoi.seed_roles import SeedBook

SLOTS = S.build_slots(with_coords=False)
FREE = ["training_cap_factor", "armor_training_weight", "attack_exchange_ratio", "min_attack_ready"]
BASE = SS.reference_values()
RNG_RANGE = {s.name: s.domain for s in SLOTS if s.name in FREE}
TARGET = np.array([0.7, 0.4, 0.8, 0.3])
PSI_STAR = 0.6


def vec(p):
    return np.array([(p[n] - RNG_RANGE[n][0]) / (RNG_RANGE[n][1] - RNG_RANGE[n][0]) for n in FREE])


def pol(u):
    return {**BASE, **{n: float(RNG_RANGE[n][0] + x * (RNG_RANGE[n][1] - RNG_RANGE[n][0])) for n, x in zip(FREE, np.clip(u, 0, 1))}}


def jh_mean(p):                                   # vrai J_H (jeu planté)
    return float(1.0 - 0.8 * np.mean(np.abs(vec(p) - TARGET)))


def ja_of(p, psi):                                # Athena : même J plus un biais piloté par ψ (réalisable : ν = 0)
    return jh_mean(p) + (psi["x"] - PSI_STAR) * (vec(p)[0] - 0.5)


def make_loop(seed=0, cfg=None):
    obj = ObjectiveGer()
    book = SeedBook(master=seed + 1)

    def play(p, seeds):
        return [float(np.clip(jh_mean(p) + np.random.default_rng(s).normal(0, 0.05), 0, 1)) for s in seeds]

    def calibrate(audits, jh, psi):               # B1 : ψ minimisant l'écart maximal sur les audits (grille)
        grid = np.linspace(0.0, 1.0, 201)
        err = [max(abs(j - ja_of(a, {"x": x})) for a, j in zip(audits, jh)) for x in grid]
        return {"x": float(grid[int(np.argmin(err))])}

    def search(psi, k):                           # B3 : entonnoir sur J_A(·;ψ) (bruit léger)
        rng = np.random.default_rng(1000 + k)
        cands = [rng.uniform(size=4) for _ in range(24)]
        ev = lambda u, s, lvl: float(np.clip(ja_of(pol(u), psi) + np.random.default_rng(s).normal(0, 0.03), 0, 1))
        res = funnel(ev, cands, [Pass(0, 3, 8), Pass(1, 5, 3)], book, obj, n_test=6)
        top = [pol(cands[i]) for i in res.history[-1]["kept"]]
        return top, top[0]

    def explorers(k, rng):
        return [pol(rng.uniform(size=4)) for _ in range(25)]

    return Loop(search, ja_of, play, calibrate, explorers, obj, book, {"x": 0.0}, cfg or Config(), planted_ok=lambda: True)


def test_runs_end_to_end_and_discrepancy_shrinks():
    out = make_loop(0, Config(n_audit_games=200, max_iter=5)).run()
    j = out["journal"]
    assert len(j) == 5 and all(e["report"]["discrepancy"] < 0.06 for e in j)             # écart audité au niveau du bruit de jeu
    assert j[-1]["report"]["t_k"] < j[0]["report"]["t_k"] * 1.2                           # t_k ne se dégrade pas avec n_k fixé et N_k croissant (union)
    assert abs(out["psi"]["x"] - PSI_STAR) < 0.15                       # ψ̂ se rapproche de ψ* (réalisable, ν = 0)
    assert j[-1]["report"]["certified"] is False                         # la borne reste étiquetée non certifiée


def test_stops_only_when_all_five_tests_hold_and_the_policy_is_near_optimal():
    cfg = Config(n_audit_games=300, max_iter=14, t_target=0.15, delta_max=0.10)
    out = make_loop(1, cfg).run()
    assert out["converged"], [e["tests"] for e in out["journal"]]
    last = out["journal"][out["stopped_at"]]
    assert all(last["tests"].values())
    opt = jh_mean(pol(TARGET))
    assert opt - jh_mean(out["theta"]) <= 2 * last["report"]["delta_k"] + 1e-9        # perte ≤ 2 δ_k (Théorème de convergence)


def test_c4_missing_means_no_stop_and_seed_roles_stay_disjoint():
    lp = make_loop(2, Config(max_iter=3))
    lp.planted_ok = None
    out = lp.run()
    assert not out["converged"] and all(not e["tests"]["C4"] for e in out["journal"])
    lp.book.check_disjoint()
    assert lp.book.roles["search"] and lp.book.roles["select"]
