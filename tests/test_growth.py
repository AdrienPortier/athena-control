"""Lot D3, porte GE : la croissance adaptative termine sur un cas planté, sans dépasser le niveau α (aucun moteur)."""
import numpy as np
import pytest

from hoi import growth as G
from hoi.seed_roles import SeedBook

GROUPS = {"economy": ["economy"], "army": ["army"], "doctrine": ["doctrine"], "intel": ["intel"]}      # un créneau par groupe (valeur ∈ [0,1])
GAIN = {"doctrine": 0.12}                                   # seul le groupe « doctrine » améliore vraiment le vrai score


def j_true(pol, free):
    z = 0.50 + sum(GAIN.get(g, 0.0) * float(pol[g] > 0.5) for g in free)
    return z


def play(pol, free, seed):
    return float(np.clip(j_true(pol, free) + np.random.default_rng(seed).normal(0, 0.06), 0, 1))


def test_stagnation_tests():
    rng = np.random.default_rng(0)
    flat = [rng.normal(0.5, 0.03, 40) for _ in range(6)]
    assert G.stagnates(flat, 3, 0.10) and not G.stagnates(flat[:3], 3, 0.10)
    rising = [rng.normal(0.4 + 0.1 * i, 0.03, 40) for i in range(6)]
    assert not G.stagnates(rising, 3, 0.10)
    assert G.engine_stagnates([1.0, 0.9, 0.85, 0.84], 3, 0.20, 0.3) and not G.engine_stagnates([1.0, 0.9, 0.5, 0.3], 3, 0.20, 0.3)
    assert G.decide(True, True) == "engine" and G.decide(True, False) == "strategy" and G.decide(False, False) == "budget"


def test_morris_ranks_the_true_group_first():
    base = {g: 0.0 for g in GROUPS}
    rs = lambda b, names, rng: {**b, **{n: float(rng.uniform()) for n in names}}
    ja = lambda p: j_true(p, set(GROUPS))
    rank = G.morris_ranking(ja, base, GROUPS, rs, r=12, seed=1)
    assert rank[0][0] == "doctrine" and rank[0][1] > 0 and all(v == 0 for g, v in rank[1:])


def test_ledger_budget_and_level():
    L = G.Ledger(0.05, 4)
    assert L.level() == pytest.approx(0.0125)
    for _ in range(4):
        L.spend("t", "rejected")
    assert L.spent() == pytest.approx(0.05) and L.remaining() == 0
    with pytest.raises(RuntimeError):
        L.spend("t", "rejected")


def run_growth(seed, gain_present=True, alpha=0.05, n=40):
    """Boucle de croissance planté : un seul groupe utile (ou aucun) ; renvoie (groupes acceptés, registre)."""
    book = SeedBook(master=seed)
    gains = dict(GAIN) if gain_present else {}
    pol_free, accepted, tested = set(), [], set()
    ledger = G.Ledger(alpha, len(GROUPS))
    pol = {g: 0.0 for g in GROUPS}
    rs = lambda b, names, rng: {**b, **{k: float(rng.uniform()) for k in names}}
    while ledger.remaining() > 0:
        frozen = {g: v for g, v in GROUPS.items() if g not in pol_free and g not in tested}
        if not frozen:
            break
        ja = lambda p: 0.5 + sum(gains.get(g, 0.0) * float(p[g] > 0.5) for g in GROUPS if g not in pol_free)
        g = G.morris_ranking(ja, pol, frozen, rs, r=8, seed=seed)[0][0]
        seeds = book.draw("test", n, f"acceptation du groupe {g}")
        better = {**pol, g: 1.0}
        new = [float(np.clip(0.5 + sum(gains.get(h, 0.0) * float(better[h] > 0.5) for h in list(pol_free) + [g]) + np.random.default_rng(s).normal(0, 0.06), 0, 1)) for s in seeds]
        old = [float(np.clip(0.5 + sum(gains.get(h, 0.0) * float(pol[h] > 0.5) for h in pol_free) + np.random.default_rng(s).normal(0, 0.06), 0, 1)) for s in seeds]
        if G.accept_expansion(new, old, ledger, f"groupe {g}"):
            pol_free.add(g); accepted.append(g); pol = better
        else:
            tested.add(g)
    return accepted, ledger


def test_gate_ge_terminates_and_finds_the_useful_group():
    accepted, ledger = run_growth(1)
    assert accepted == ["doctrine"] and len(ledger.entries) <= len(GROUPS) and ledger.spent() <= 0.05 + 1e-12


def test_false_acceptance_rate_is_at_most_alpha_when_no_group_helps():
    wrong = sum(bool(run_growth(100 + s, gain_present=False)[0]) for s in range(150))
    assert wrong / 150 <= 0.05 + 0.04                                  # ≤ α plus la marge d'échantillonnage (150 essais)
