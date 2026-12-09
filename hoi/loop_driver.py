"""Pilote des deux boucles (lot G1 de PLAN_V8) : Procédure « Two loops » du papier, avec test d'arrêt C1–C5 et journal.

Itération k :  B3 recherche dans Athena avec ψ̂_k  →  B2 audit dans le jeu (portefeuille choisi par la règle maximin)  →  B1 calibration
de ψ̂_{k+1} sur les audits, quantités δ_k, h_k, L_H, L_A (conv_quantities)  →  tests d'arrêt C1–C5.
Le pilote ne connaît ni le moteur ni le jeu : tout passe par des fonctions injectées, donc il tourne sur le jeu planté (tests, H2) comme
sur Athena et sur le jeu réel.

    search(psi, k)                 -> (candidats, θ̂)                  candidats : liste de politiques (dictionnaires de créneaux)
    j_a(policy, psi)               -> J_A (estimation dans Athena)
    play(policy, seeds)            -> scores Z des parties dans le jeu (liste, une par graine)
    calibrate(audits, jh, psi)     -> ψ̂ (ré-estimation)
    explorers(k, rng)              -> réservoir de politiques d'exploration
Graines : calibration (audits) au rôle « search », tests d'arrêt au rôle « select » ; l'estimation finale est faite hors pilote au
rôle « test » (funnel.search).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, Sequence

import numpy as np

from . import audit_rule, conv_quantities as Q, growth, stats_tools as st
from .objective_ger import Objective
from .seed_roles import SeedBook


@dataclass
class Config:
    n_audit_games: int = 30          # parties de jeu par audit (n_k)
    portfolio: int = 6               # audits ajoutés par itération (dont θ̂)
    delta: float = 0.05              # niveau de confiance de Hoeffding
    t_target: float = 0.12           # C1 : précision visée des estimations d'audit
    eps_eq: float = 0.05             # C2/C3 : équivalence (ε_eq)
    plateau_r: int = 3               # C2 : nombre d'itérations de plateau
    delta_max: float = 0.12          # C5 : écart audité maximal
    zeta: float = 0.3                # exploration de la règle d'audit
    max_iter: int = 12
    n_stop_games: int = 30           # parties par test d'arrêt (C2, C3)
    eps_opt: float = 0.0             # ε_k : tolérance d'optimisation dans Athena


@dataclass
class Loop:
    search: Callable
    j_a: Callable
    play: Callable
    calibrate: Callable
    explorers: Callable
    objective: Objective
    book: SeedBook
    psi0: dict
    cfg: Config = field(default_factory=Config)
    play_many: Callable | None = None                     # optionnel : liste de (politique, graines) -> liste de listes de scores (parallèle)
    j_a_many: Callable | None = None                      # optionnel : (politiques, psi) -> liste de J_A (parallèle, avec cache)
    on_iteration: Callable[[dict], None] | None = None    # appelé après chaque itération avec l'entrée de journal (sortie intermédiaire lisible)
    slots: list | None = None                             # métrique des politiques (None = schéma d'Athena ; sinon créneaux synthétiques)
    planted_ok: Callable[[], bool] | None = None          # C4 : résultat du contrôle sur jeu planté (H2) ; None = non vérifié (C4 faux)
    journal: list = field(default_factory=list)
    audits: list = field(default_factory=list)
    jh: list = field(default_factory=list)
    best_hist: list = field(default_factory=list)

    def run(self, rng_seed: int = 0) -> dict:
        psi, rng, cfg = dict(self.psi0), np.random.default_rng(rng_seed), self.cfg
        stop = None
        for k in range(cfg.max_iter):
            cands, theta = self.search(psi, k)                                                              # B3
            pool = list(cands) + list(self.explorers(k, rng))
            ja_pool = self.j_a_many(pool, psi) if self.j_a_many else [self.j_a(p, psi) for p in pool]
            dist = lambda a, b: Q.policy_distance(a, b, self.slots)
            pick = audit_rule.select_audits(pool, self.audits, min(cfg.portfolio - 1, len(pool)), dist, ja=ja_pool, zeta=cfg.zeta)
            portfolio = [theta] + [pool[i] for i in pick]
            plays = [(pol, self.book.draw("search", cfg.n_audit_games, f"audit k={k}")) for pol in portfolio]   # B2
            outs = self.play_many(plays) if self.play_many else [self.play(pol, sd) for pol, sd in plays]
            for (pol, _), o in zip(plays, outs):
                self.audits.append(pol)
                self.jh.append(float(np.mean(o)))
            psi = self.calibrate(self.audits, self.jh, psi)                                                 # B1
            ja = self.j_a_many(self.audits, psi) if self.j_a_many else [self.j_a(a, psi) for a in self.audits]
            probes = list(self.explorers(k + 1000, rng))[:60] or pool[:60]
            rep = Q.report(self.audits, self.jh, ja, cfg.n_audit_games, probes, cfg.eps_opt, cfg.delta, self.slots)
            tests = self._stop_tests(theta, psi, rep, k)
            self.journal.append(dict(k=k, psi=dict(psi), n_audits=len(self.audits), report=rep, tests=tests,
                                     theta_value=self.jh[-len(portfolio)], alpha_spent=0.0))
            if self.on_iteration:
                self.on_iteration(self.journal[-1])
            if all(tests.values()):
                stop = k
                break
        return dict(stopped_at=stop, psi=psi, journal=self.journal, theta=theta, converged=stop is not None)

    # ------------------------------------------------------------------ tests d'arrêt
    def _stop_tests(self, theta: dict, psi: dict, rep: dict, k: int) -> dict:
        cfg = self.cfg
        seeds = self.book.draw("select", cfg.n_stop_games, f"tests d'arrêt k={k}")
        other, _ = self.search(psi, 10_000 + k)                                                             # redémarrage indépendant
        alt_theta = self._best_of(other, psi)
        if self.play_many:
            best, alt = (list(map(float, v)) for v in self.play_many([(theta, seeds), (alt_theta, seeds)]))
        else:
            best, alt = [float(x) for x in self.play(theta, seeds)], [float(x) for x in self.play(alt_theta, seeds)]
        self.best_hist.append(best)
        c1 = rep["t_k"] <= cfg.t_target                                                                     # précision des estimations
        c2 = growth.stagnates(self.best_hist, cfg.plateau_r, cfg.eps_eq, cfg.delta)                         # plateau
        c3 = bool(st.tost_equivalent(best, alt, cfg.eps_eq, cfg.delta, paired=True)["equivalent"])
        c4 = bool(self.planted_ok()) if self.planted_ok else False
        c5 = rep["discrepancy"] <= cfg.delta_max
        return dict(C1=bool(c1), C2=bool(c2), C3=bool(c3), C4=c4, C5=bool(c5))

    def _best_of(self, cands: Sequence[dict], psi: dict) -> dict:
        vals = self.j_a_many(list(cands), psi) if self.j_a_many else [self.j_a(p, psi) for p in cands]
        return cands[int(np.argmax(vals))]
