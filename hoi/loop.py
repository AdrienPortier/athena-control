"""Boucle améliorante autonome (PLAN_BOUCLE_AUTONOME §D, PLAN_V3 §12, lot V3-5).

Un cycle : proposer (mélange fixé 40/30/20/10) → évaluer (élimination successive, graines communes, graines de
recherche renouvelées) → promouvoir seulement si le gain est démontré sur S_sel (bornes appariées + Bonferroni) →
archiver (cases de comportement, MAP-Elites) → détecter la stagnation et réagir (bruit, saut de structure).
La boucle ne connaît qu'une interface `Problem` : ici le banc d'optima plantés ; plus tard Athena et le jeu.
"""
from __future__ import annotations

import random
from dataclasses import dataclass, field
from typing import Callable, Protocol

import numpy as np

from . import evaluation as E
from . import racing as R


class Problem(Protocol):
    dim: int

    def evaluate(self, arm, seed: int) -> float: ...
    def descriptor(self, arm) -> tuple: ...       # case de comportement (pour la diversité)


@dataclass
class PlantedProblem:
    bench: R.PlantedBench
    bins: int = 4
    dim: int = field(init=False)

    def __post_init__(self):
        self.dim = self.bench.dim

    def evaluate(self, arm, seed):
        return self.bench.evaluate(arm, seed)

    def descriptor(self, arm):
        return tuple(int(min(self.bins - 1, max(0, v * self.bins))) for v in arm[:2])


@dataclass
class LoopConfig:
    pop: int = 24
    schedule: tuple = ((0.5, 4), (0.5, 10), (1.0, 16))
    mix: tuple = (0.4, 0.3, 0.2, 0.1)      # autour du meilleur / nouvelle structure / niche rare / uniforme
    sd0: float = 0.25
    stagnation_k: int = 3                   # cycles sans promotion avant réaction (L8)
    alpha: float = 0.10
    renew_fraction: float = 0.25
    min_gain: float = 0.0
    seed: int = 0


@dataclass
class CycleLog:
    cycle: int
    promoted: bool
    incumbent_J_sel: float
    sd: float
    n_evals: int
    archive_cells: int
    note: str = ""


class Loop:
    def __init__(self, problem, cfg: LoopConfig = LoopConfig(), seeds: E.SeedSets | None = None,
                 progress=None, db=None):
        self.p, self.cfg = problem, cfg
        self.seeds = seeds or E.make_seed_sets(n_search=64, n_sel=24, n_test=24)
        self.rng = np.random.default_rng(cfg.seed)
        self.progress, self.db = progress, db
        self.incumbent = np.full(problem.dim, 0.5)
        self.inc_scores = np.array([problem.evaluate(self.incumbent, s) for s in self.seeds.sel], float)
        self.sd = cfg.sd0
        self.archive: dict[tuple, tuple[float, np.ndarray]] = {}   # case -> (meilleur J estimé, bras)
        self.visits: dict[tuple, int] = {}
        self.logs: list[CycleLog] = []
        self.n_evals = 0
        self.since_promo = 0
        self.test_ledger = E.TestLedger(limit=3)
        self.stag_level = 0

    # -- proposition ----------------------------------------------------------------
    def _propose(self):
        c, d = self.cfg, self.p.dim
        n = [int(round(f * c.pop)) for f in c.mix]
        n[0] += c.pop - sum(n)
        out = []
        for _ in range(n[0]):                                   # autour du meilleur
            out.append(np.clip(self.incumbent + self.rng.normal(0, self.sd, d), 0, 1))
        for _ in range(n[1]):                                   # nouvelle structure : recombiner avec une élite d'archive
            other = self._archive_pick()
            mask = self.rng.random(d) < 0.5
            out.append(np.clip(np.where(mask, other, self.incumbent) + self.rng.normal(0, self.sd / 2, d), 0, 1))
        for _ in range(n[2]):                                   # niche rarement visitée
            cell = min(self.visits, key=self.visits.get) if self.visits else None
            base = self.archive[cell][1] if cell in self.archive else self.rng.random(d)
            out.append(np.clip(base + self.rng.normal(0, self.sd, d), 0, 1))
        for _ in range(n[3]):                                   # uniforme
            out.append(self.rng.random(d))
        return out

    def _archive_pick(self):
        if not self.archive:
            return self.rng.random(self.p.dim)
        keys = list(self.archive)
        return self.archive[keys[self.rng.integers(len(keys))]][1]

    # -- un cycle ---------------------------------------------------------------------
    def cycle(self, k: int) -> CycleLog:
        c = self.cfg
        if k > 0:
            self.seeds = E.renew_search(self.seeds, k, c.renew_fraction)
        arms = self._propose()
        res = R.successive_halving(arms, self.p.evaluate, self.seeds.search, c.schedule)
        self.n_evals += res.n_evals
        # archive : meilleur J estimé par case de comportement
        for i, arm in enumerate(arms):
            cell = self.p.descriptor(arm)
            self.visits[cell] = self.visits.get(cell, 0) + 1
            m = res.mean(i)
            if cell not in self.archive or m > self.archive[cell][0]:
                self.archive[cell] = (m, arm)
        # promotion : le meilleur survivant doit battre l'incumbent sur S_sel (O3, O4)
        best = max(res.alive, key=res.mean)
        cand = np.array([self.p.evaluate(arms[best], s) for s in self.seeds.sel], float)
        self.n_evals += len(self.seeds.sel)
        dec = E.promote(cand, self.inc_scores, alpha=c.alpha, n_comparisons=1, min_gain=c.min_gain)
        note = ""
        if dec["promote"]:
            self.incumbent, self.inc_scores, self.since_promo, self.stag_level = arms[best], cand, 0, 0
            self.sd = max(0.05, self.sd * 0.8)
            note = f"promu (+{dec['mean_diff']:.3f}, borne basse {dec['low']:.3f})"
        else:
            self.since_promo += 1
            if self.since_promo >= c.stagnation_k:                  # L4 / L8 : réchauffer puis sauter
                self.stag_level += 1
                self.sd = min(0.4, self.sd * 1.5)
                if self.stag_level >= 2:
                    self.incumbent_backup = (self.incumbent.copy(), self.inc_scores.copy())
                    cell_best = max(self.archive.values(), key=lambda t: t[0])
                    other = cell_best[1]
                    cand2 = np.array([self.p.evaluate(other, s) for s in self.seeds.sel], float)
                    self.n_evals += len(self.seeds.sel)
                    d2 = E.promote(cand2, self.inc_scores, alpha=c.alpha, min_gain=c.min_gain)
                    if d2["promote"]:
                        self.incumbent, self.inc_scores = other, cand2
                        note = "reprise depuis l'archive"
                    self.stag_level, self.since_promo = 0, 0
                note = note or f"stagnation : bruit {self.sd:.2f}"
        log = CycleLog(k, dec["promote"], float(self.inc_scores.mean()), self.sd, self.n_evals, len(self.archive), note)
        self.logs.append(log)
        if self.db is not None:
            from . import experiment_db as D
            pid = D.add_policy(self.db, {"loop_arm": [round(float(x), 6) for x in self.incumbent]}, f"loop_c{k}", "loop")
            D.add_run(self.db, pid, None, float(self.inc_scores.mean()), kind="loop_incumbent_sel", horizon=f"cycle {k}")
        if self.progress is not None:
            self.progress.step(note=f"cycle {k + 1} : {note or 'sans promotion'}")
            self.progress.result(J_sel=round(log.incumbent_J_sel, 3), archive=log.archive_cells)
        return log

    def run(self, cycles: int):
        for k in range(cycles):
            self.cycle(k)
        return self.logs

    # -- bilan ------------------------------------------------------------------------
    def final_report(self) -> dict:
        """Confirmation sur S_test (consultation journalisée) + ensemble quasi-optimal parmi les élites d'archive."""
        self.test_ledger.consult("final_report")
        test = [self.p.evaluate(self.incumbent, s) for s in self.seeds.test]
        k = int(sum(test))
        p, lo, hi = E.wilson(k, len(test))
        elites = [a for (_, a) in self.archive.values()]
        sc = {i: [self.p.evaluate(a, s) for s in self.seeds.sel] for i, a in enumerate(elites)}
        near = R.near_optimal_set(sc, eps=0.05, alpha=0.05)
        return {"J_test": p, "J_test_ci": (lo, hi), "n_evals": self.n_evals,
                "near_optimal": [elites[i] for i in near["set"]], "incumbent": self.incumbent}
