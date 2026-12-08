import numpy as np

from hoi import behavior as B
from hoi import rules as R

PATCHES = {"early": {"civ_until": "1936-06-01"}, "late": {"civ_until": "1938-01-01"}, "air": {"air_share": 0.4}}


def make(n=600, seed=0):
    rng = np.random.default_rng(seed)
    X = rng.uniform(0, 1, size=(n, 2))                         # tension, rapport_armees
    lab = np.where(X[:, 0] > 0.6, "early", np.where(X[:, 1] > 0.7, "air", "late"))
    return X, list(lab)


def test_extracts_readable_rules_with_high_fidelity():
    X, lab = make()
    r = B.extract_rules(X, lab, ["tension", "army_ratio"], PATCHES, default_label="late", max_depth=3)
    assert r["fidelity"] > 0.97 and r["tree_depth"] <= 3
    assert R.validate_rules(r["rules"]) == []
    early = [x for x in r["rules"] if x.then == PATCHES["early"]]
    assert early and any(c.path == "tension" and c.op == ">" and abs(c.value - 0.6) < 0.05 for x in early for c in x.when)


def test_no_rules_when_everything_is_default():
    X, _ = make()
    r = B.extract_rules(X, ["late"] * len(X), ["tension", "army_ratio"], PATCHES, default_label="late")
    assert r["rules"] == [] and r["fidelity"] == 1.0


def test_noise_lowers_fidelity_honestly():
    rng = np.random.default_rng(3)
    X = rng.uniform(0, 1, size=(600, 2))
    lab = list(rng.choice(["early", "late", "air"], size=600))          # aucune structure
    r = B.extract_rules(X, lab, ["tension", "army_ratio"], PATCHES, default_label="late", max_depth=2)
    assert r["fidelity"] < 0.6
