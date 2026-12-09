import numpy as np
from hoi.psi_update import rank_discrepancy


def _brute(h, a, grid=200):
    """borne par force brute : plus petit eps tel qu'une g croissante existe (programmation par balayage de eps)."""
    order = np.argsort(a, kind="stable"); h = np.asarray(h)[order]
    lo, hi = 0.0, float(np.ptp(h))
    for _ in range(60):
        e = (lo + hi) / 2; cur = -np.inf; ok = True
        for y in h:
            cur = max(cur, y - e)          # g(x_i) >= y_i - e et croissante
            if cur > y + e + 1e-12: ok = False; break
        lo, hi = (lo, e) if ok else (e, hi)
    return hi


def test_invariances_and_bounds():
    r = np.random.default_rng(0)
    for _ in range(20):
        a = r.uniform(size=12); h = a + 0.05 * r.normal(size=12)
        d = rank_discrepancy(h, a)
        assert abs(d - _brute(h, a)) < 1e-6
        assert d <= (np.ptp(h - a) / 2) + 1e-12 <= np.abs(h - a).max() + 1e-12
        assert abs(rank_discrepancy(h, a + 0.3) - d) < 1e-12              # décalage constant
        assert abs(rank_discrepancy(h, np.exp(2 * a)) - d) < 1e-12        # déformation croissante
    assert rank_discrepancy([0.1, 0.2, 0.3], [0.5, 0.6, 0.7]) == 0.0      # même classement
    assert abs(rank_discrepancy([0.3, 0.1], [0.5, 0.6]) - 0.1) < 1e-12    # classement inversé
