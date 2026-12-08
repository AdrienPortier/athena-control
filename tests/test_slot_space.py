"""Lots C3 et C4 : échantillonneur, nouveauté, espaces emboîtés. Aucun moteur."""
import numpy as np
import pytest

from hoi import athena_v2 as a
from hoi import schema as S
from hoi import slot_space as SS


@pytest.fixture(scope="module")
def slots():
    return S.build_slots(with_coords=False)


@pytest.fixture(scope="module")
def ref():
    return SS.reference_values()


def test_samples_are_valid_by_construction(slots):
    rng = np.random.default_rng(0)
    by = {s.name: s for s in slots}
    for _ in range(200):
        v = SS.sample(rng, slots)
        assert set(v) == set(by)
        assert all(by[k].contains(x) for k, x in v.items())
        S.strategy_from_slots(v)                              # le moteur accepte la politique (dictionnaire de stratégie construit)


def test_pi0_sample_is_in_pi0(slots):
    v = SS.sample_pi0(np.random.default_rng(1))
    assert S.in_pi0(v, slots=S.build_slots())[0] is True


def test_novelty_zero_at_reference_and_grows_with_distance(slots, ref):
    assert SS.novelty(ref, ref, slots) == 0.0
    rng = np.random.default_rng(2)
    few = SS.sample(rng, slots, free={"economy", "silos"}, base=ref)
    many = SS.sample(rng, slots, base=ref)
    assert 0.0 < SS.novelty(few, ref, slots) < SS.novelty(many, ref, slots) <= 1.0
    g = SS.novelty_by_group(few, ref, slots)
    assert set(g) == {s.group for s in slots} and g["doctrine"] == 0.0 and all(0.0 <= x <= 1.0 for x in g.values())


def test_novelty_is_a_metric_on_samples(slots, ref):
    rng = np.random.default_rng(3)
    a_, b_, c_ = (SS.sample(rng, slots) for _ in range(3))
    d = lambda x, y: SS.novelty(x, y, slots)
    assert d(a_, a_) == 0.0 and d(a_, b_) == pytest.approx(d(b_, a_))
    assert d(a_, c_) <= d(a_, b_) + d(b_, c_) + 1e-12


def test_chain_is_strictly_nested_and_projection_is_exact(slots, ref):
    groups = ["economy", "production", "army", "operations", "doctrine", "research", "intel"]
    sp = SS.chain(groups, slots)
    assert all(sp[i].subset_of(sp[i + 1]) and sp[i].free < sp[i + 1].free for i in range(len(sp) - 1))
    adm = {s.name for s in SS.admissible(slots)}
    assert sp[-1].free == frozenset(adm) and len(adm) == len(slots)
    rng = np.random.default_rng(4)
    for i in range(len(sp) - 1):
        v = SS.sample(rng, slots, free=sp[i].free, base=ref)
        assert sp[i].contains(v, ref) and sp[i + 1].contains(v, ref)          # Π_i ⊆ Π_{i+1}, identité sur les valeurs
        full = SS.sample(rng, slots, base=ref)
        pr = sp[i].project(full, ref)
        assert sp[i].contains(pr, ref) and sp[i].project(pr, ref) == pr         # projection idempotente
        assert S.strategy_from_slots(v) == S.strategy_from_slots(sp[i + 1].project(v, ref))   # même stratégie donc même partie


def test_default_policy_belongs_to_every_space(slots, ref):
    for sp in SS.chain(["economy", "army"], slots):
        assert sp.contains(ref, ref)
