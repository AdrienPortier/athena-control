"""Croissance adaptative (lot D3 de PLAN_V8) : stagnation, classement de Morris, dégel d'un groupe, registre de niveaux α.

Papier : Définition « Stagnation », Procédure « Adaptive growth », Théorème « Properties of adaptive growth ». Ce module ne joue
aucune partie : il reçoit des scores déjà estimés (sur graines fraîches) et des fonctions d'évaluation injectées.

    stagnates / engine_stagnates   décisions de stagnation (TOST ; perte L_val)
    morris_ranking                 classement des groupes gelés par effet élémentaire moyen |ΔJ_A|
    Ledger                         dépense α/m par test d'acceptation ; refuse au-delà de m tests
    accept_expansion               borne inférieure unilatérale (différences appariées) > 0 au niveau α/m
    decide                         branche à suivre : moteur, stratégie ou budget
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, Sequence

import numpy as np

from . import stats_tools as st


def stagnates(history: Sequence[Sequence[float]], r: int, eps_eq: float, alpha: float = 0.05) -> bool:
    """Vrai si la valeur du meilleur à l'itération i et à i−r sont déclarées équivalentes (TOST) ; `history[i]` = scores du meilleur
    à l'itération i, sur des graines fraîches pour cette itération. Faux tant qu'il y a moins de r+1 itérations."""
    if len(history) <= r:
        return False
    return bool(st.tost_equivalent(history[-1], history[-1 - r], eps_eq, alpha, paired=False)["equivalent"])


def engine_stagnates(l_val: Sequence[float], r: int, sigma_h: float, residual: float) -> bool:
    """Le moteur stagne : L_val n'a pas baissé de plus de σ_H en r itérations alors que le résidu dépasse σ_H."""
    if len(l_val) <= r:
        return False
    return bool(l_val[-1 - r] - l_val[-1] <= sigma_h and residual > sigma_h)


def morris_ranking(j_a: Callable[[dict], float], base: dict, groups: dict[str, Sequence[str]], resample: Callable[[dict, Sequence[str], np.random.Generator], dict],
                   r: int = 8, seed: int = 0) -> list[tuple[str, float]]:
    """Classe les groupes par μ* = moyenne de |J_A(perturbé) − J_A(base)| sur r perturbations aléatoires du groupe (effets élémentaires)."""
    rng = np.random.default_rng(seed)
    j0 = j_a(base)
    out = []
    for g, names in groups.items():
        eff = [abs(j_a(resample(base, names, rng)) - j0) for _ in range(r)]
        out.append((g, float(np.mean(eff))))
    return sorted(out, key=lambda x: (-x[1], x[0]))


@dataclass
class Ledger:
    """Registre des niveaux α : au plus m tests d'acceptation, chacun au niveau α/m (union : erreur totale ≤ α)."""
    alpha: float
    m: int
    entries: list[dict] = field(default_factory=list)

    def level(self) -> float:
        return self.alpha / self.m

    def remaining(self) -> int:
        return self.m - len(self.entries)

    def spend(self, what: str, outcome: str, **info) -> float:
        if self.remaining() <= 0:
            raise RuntimeError("registre épuisé : plus de test d'acceptation disponible")
        self.entries.append(dict(what=what, outcome=outcome, level=self.level(), **info))
        return self.level()

    def spent(self) -> float:
        return sum(e["level"] for e in self.entries)


def accept_expansion(new_scores: Sequence[float], old_scores: Sequence[float], ledger: Ledger, what: str) -> bool:
    """Accepte si la borne inférieure unilatérale de niveau 1−α/m de J(θ′)−J(θ) est > 0 (scores appariés par graines communes)."""
    lvl = ledger.level()
    mean, lo, _ = st.paired_diff_ci(new_scores, old_scores, 2 * lvl)       # unilatéral 1−lvl = bilatéral 1−2·lvl
    ok = bool(lo > 0.0)
    ledger.spend(what, "accepted" if ok else "rejected", diff=float(mean), lower=float(lo))
    return ok


def decide(search_stagnates: bool, engine_is_stagnating: bool) -> str:
    """Priorité du papier : moteur d'abord (réparer, puis paramètres), puis stratégie, sinon plus de budget."""
    if engine_is_stagnating:
        return "engine"
    if search_stagnates:
        return "strategy"
    return "budget"
