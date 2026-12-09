"""Mini-jeu de guerre « potable » (lot E de PLAN_V10) : deux phases comme HOI4, une partie en microsecondes.

Politique u = (m_1..m_T) dans [0,1]^T : part des usines mise sur le militaire à chaque période (le reste investit dans la croissance).
Phase 1 (économie)   F_{t+1} = F_t (1 + R (1 - m_t))        stock S_{t+1} = (1 - delta) S_t + (m_t F_t)^a     (rendement décroissant si a < 1)
Phase 2 (bataille)   force finale S_T contre un ennemi de force E : score = 0.9 S^2 / (S^2 + E^2)     (loi de type Lanchester, seuil lisse)
Constantes cachées du jeu, entrant de façon non affine : a = 0.6 psi1, delta = 0.2 psi2, E = 2.0 psi3. Le simulateur démarre à psi = (1, 1, 1).
Erreur structurelle (champ nu) : le jeu a un coût de ravitaillement que le simulateur n'a pas, S_eff = S / (1 + kappa S / F_T), kappa = 4 nu.
Même interface que hoi.synthetic_game.Synthetic : la boucle et les bancs existants s'appliquent sans changement."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .synthetic_game import Synthetic

R_GROWTH = 0.5


def _run(u, a, delta, E, kappa=0.0, R=R_GROWTH):
    u = np.asarray(u, float)
    F = np.ones(u.shape[:-1]); S = np.zeros(u.shape[:-1])
    for t in range(u.shape[-1]):
        m = u[..., t]
        S = (1.0 - delta) * S + (m * F) ** a
        F = F * (1.0 + R * (1.0 - m))
    S = S / (1.0 + kappa * S / F)
    return 0.9 * S ** 2 / (S ** 2 + E ** 2)


@dataclass
class MiniWar(Synthetic):
    D: int = 5
    star: tuple = (1.8, 2.0, 1.8)
    sd: float = 0.05

    def j_family(self, u, psi):
        return _run(u, 0.6 * psi[0], 0.2 * psi[1], 2.0 * psi[2])

    def jh_u(self, u):
        return np.clip(_run(u, 0.6 * self.star[0], 0.2 * self.star[1], 2.0 * self.star[2], kappa=4.0 * self.nu), 0.0, 1.0)

    def play(self, p, seeds):
        q = self.jh(p)
        return [float(np.clip(q + self.sd * np.random.default_rng(int(s)).normal(), 0.0, 1.0)) for s in seeds]
