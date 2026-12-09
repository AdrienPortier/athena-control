import numpy as np
from hoi.psi_update import affine_ridge

def test_ridge_recovers_and_penalty_pulls_to_one():
    keys = ["a", "b"]; star = np.array([1.3, 0.8])
    pols = [np.array([x, y]) for x in (0.2, 0.5, 0.9) for y in (0.1, 0.6)]
    f = lambda p, psi: float(p[0] * psi["a"] + p[1] * psi["b"])
    ja_many = lambda ps, psi: [f(p, psi) for p in ps]
    jh = [f(p, dict(zip(keys, star))) for p in pols]
    free, _ = affine_ridge(pols, jh, {"a": 1.0, "b": 1.0}, ja_many, keys, bounds=(0.4, 2.2), rho=0.6, lam=0.0)
    assert abs(free["a"] - 1.3) < 1e-6 and abs(free["b"] - 0.8) < 1e-6
    pen, _ = affine_ridge(pols, jh, {"a": 1.0, "b": 1.0}, ja_many, keys, bounds=(0.4, 2.2), rho=0.6, lam=50.0)
    assert abs(pen["a"] - 1) < abs(free["a"] - 1) and abs(pen["b"] - 1) < abs(free["b"] - 1)
