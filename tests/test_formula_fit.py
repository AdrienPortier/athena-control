import numpy as np

from hoi import formula_fit as F


def data(n=300, noise=0.02, seed=0):
    rng = np.random.default_rng(seed)
    X = rng.uniform(0.5, 4.0, size=(n, 2))
    y = 3.0 * X[:, 0] + 0.5 * X[:, 0] * X[:, 1] + noise * rng.normal(size=n)
    return X, y


def test_recovers_planted_formula():
    X, y = data()
    r = F.fit(X, y, ["a", "b"])
    assert r.accepted and set(r.terms) == {"a", "a*b"}, r.terms
    assert abs(r.terms["a"] - 3.0) < 0.1 and abs(r.terms["a*b"] - 0.5) < 0.05


def test_recovers_log_law():
    rng = np.random.default_rng(1)
    X = rng.uniform(1.0, 20.0, size=(300, 1))
    y = 2.0 + 1.5 * np.log(X[:, 0]) + 0.01 * rng.normal(size=300)
    r = F.fit(X, y, ["x"])
    assert r.accepted and "log(x)" in r.terms and abs(r.terms["log(x)"] - 1.5) < 0.05


def test_refuses_when_nothing_fits():
    rng = np.random.default_rng(2)
    X = rng.uniform(0.5, 4.0, size=(200, 2))
    y = np.sin(7 * X[:, 0]) * np.cos(5 * X[:, 1]) + 0.3 * rng.normal(size=200)    # hors bibliothèque
    r = F.fit(X, y, ["a", "b"])
    assert not r.accepted and "refus" in r.note


def test_sparser_than_full_library():
    X, y = data(noise=0.05)
    A, labels = F.library(X, ["a", "b"])
    r = F.fit(X, y, ["a", "b"])
    assert len(r.terms) <= 3 < len(labels)
