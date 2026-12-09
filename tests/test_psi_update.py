"""Procédure de calcul de ψ̂_{k+1} (papier, § psiupdate) : programme linéaire du pire cas, région de confiance, vérification."""
import numpy as np

from hoi.psi_update import affine_minimax, audited_residual
from hoi.synthetic_game import Synthetic, KEYS


def setup(D=4, nu=0.0):
    g = Synthetic(D=D, nu=nu, seed=1)
    r = np.random.default_rng(0)
    audits = [g.pol(r.uniform(size=D)) for _ in range(12)]
    return g, audits, [g.jh(a) for a in audits]                      # jh exact (pas de bruit)


def test_exact_data_recovers_the_hidden_parameters_in_a_few_steps():
    g, audits, jh = setup()
    many = lambda ps, psi: [g.ja(p, psi) for p in ps]
    psi = {k: 1.0 for k in KEYS}
    res = []
    for _ in range(8):
        psi, info = affine_minimax(audits, jh, psi, many, KEYS, bounds=(0.4, 2.2))
        res.append(info["residual_after"])
    assert res[-1] < res[0] * 0.2 and res[-1] < 0.02


def test_step_never_increases_the_audited_residual_and_respects_the_trust_region():
    g, audits, jh = setup(nu=0.05)
    many = lambda ps, psi: [g.ja(p, psi) for p in ps]
    psi = {k: 1.0 for k in KEYS}
    new, info = affine_minimax(audits, jh, psi, many, KEYS, bounds=(0.4, 2.2), rho=0.3)
    assert info["residual_after"] <= info["residual_before"] + 1e-12
    assert all(abs(new[k] - psi[k]) <= 0.3 + 1e-9 for k in KEYS)
    assert abs(audited_residual(jh, many(audits, new)) - info["residual_after"]) < 1e-12
