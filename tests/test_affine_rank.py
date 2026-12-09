import numpy as np
from hoi.psi_update import affine_rank, rank_loss, rank_discrepancy


def test_rank_calibration_fixes_a_ranking_without_matching_values():
    keys = ["a", "b"]
    rng = np.random.default_rng(0)
    pols = [dict(x=float(v)) for v in rng.uniform(size=12)]
    star = dict(a=1.4, b=0.7)
    jh = [0.5 + 0.3 * p["x"] * star["a"] - 0.2 * p["x"] ** 2 * star["b"] for p in pols]       # le "jeu"
    ja_many = lambda ps, psi: [5.0 + 0.3 * p["x"] * psi["a"] - 0.2 * p["x"] ** 2 * psi["b"] for p in ps]  # décalé d'une constante

    psi = dict(a=1.0, b=1.0)
    before = rank_loss(jh, ja_many(pols, psi))
    for _ in range(4):
        psi, info = affine_rank(pols, jh, psi, ja_many, keys, bounds=(0.4, 2.2))
    after = rank_loss(jh, ja_many(pols, psi))
    assert after <= before
    assert rank_discrepancy(jh, ja_many(pols, psi)) <= rank_discrepancy(jh, ja_many(pols, dict(a=1.0, b=1.0))) + 1e-12
