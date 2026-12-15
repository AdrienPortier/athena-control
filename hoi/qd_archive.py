"""Behavioral Quality-Diversity (MAP-Elites) archive and two-head surrogate.

Designed for exploit discovery under bimodal terminal rewards (capitulation vs victory):
- Archive cells are indexed by measured behavioral descriptors extracted from simulation facts `y`,
  preserving stepping stones even before their late-game policy is tuned.
- Two-head surrogate separates survival classification P(survived) from pairwise ranking among
  survivors (aligned with the paper's rank discrepancy delta_rank).
- Decoupling facts `y` from objective `omega` (`hoi.objective`) allows instant re-ranking of the
  archive when a player changes or modulates their goal.
"""
from __future__ import annotations

import json
import math
import os
from dataclasses import dataclass, field
from typing import Any, Callable, Mapping, Sequence

import numpy as np

from . import objective as obj_mod


@dataclass
class EpisodeRecord:
    program: dict[str, Any]
    score: float
    survived: bool
    facts: dict[str, Any] = field(default_factory=dict)
    diagnostics: str = ""
    seed: int = 0
    iteration: int = 0

    def to_dict(self) -> dict[str, Any]:
        return {
            "program": self.program,
            "score": float(self.score),
            "survived": bool(self.survived),
            "facts": self.facts,
            "diagnostics": self.diagnostics,
            "seed": int(self.seed),
            "iteration": int(self.iteration),
        }

    @classmethod
    def from_dict(cls, d: Mapping[str, Any]) -> "EpisodeRecord":
        return cls(
            program=dict(d["program"]),
            score=float(d["score"]),
            survived=bool(d["survived"]),
            facts=dict(d.get("facts") or {}),
            diagnostics=str(d.get("diagnostics", "")),
            seed=int(d.get("seed", 0)),
            iteration=int(d.get("iteration", 0)),
        )


def behavioral_descriptor(record: EpisodeRecord) -> tuple[str, ...]:
    """Map measured simulation facts `y` to discrete MAP-Elites niche coordinates."""
    f = record.facts
    base = record.program.get("base", {})
    # 1. Early-war aggression / tension bin
    t38 = float(f.get("tension_1938", 0.0))
    b_tension = "t_low" if t38 < 0.25 else ("t_mid" if t38 < 0.55 else "t_high")
    # 2. First major capitulation tempo
    cap_yr = f.get("first_major_cap_year")
    if cap_yr is None:
        b_tempo = "cap_none"
    elif float(cap_yr) <= 1939.5:
        b_tempo = "cap_rush"
    elif float(cap_yr) <= 1941.5:
        b_tempo = "cap_mid"
    else:
        b_tempo = "cap_late"
    # 3. Structural exploit signature (paradrops / early justify / reactive rules)
    has_para = bool(base.get("use_paradrops") or float(base.get("paradrop_share") or 0.0) > 0.02)
    has_just = bool(base.get("early_justify_target") or base.get("manual_justifications"))
    has_rules = bool(record.program.get("rules"))
    if has_para and has_just:
        b_style = "para_just"
    elif has_para:
        b_style = "para"
    elif has_just:
        b_style = "early_just"
    elif has_rules:
        b_style = "reactive"
    else:
        b_style = "standard"
    # 4. Survival flag (keeps strong early-game stepping stones even if late game failed)
    b_surv = "surv" if record.survived else "cap"
    return (b_tension, b_tempo, b_style, b_surv)


class QDArchive:
    """MAP-Elites archive storing elite records per behavioral cell plus full episode history."""

    def __init__(self, descriptor_fn: Callable[[EpisodeRecord], tuple[str, ...]] = behavioral_descriptor):
        self.descriptor_fn = descriptor_fn
        self.cells: dict[tuple[str, ...], EpisodeRecord] = {}
        self.history: list[EpisodeRecord] = []

    def add(self, record: EpisodeRecord) -> bool:
        """Insert a record; returns True if it became the new elite of its behavioral cell."""
        self.history.append(record)
        cell = self.descriptor_fn(record)
        prev = self.cells.get(cell)
        if prev is None or record.score > prev.score:
            self.cells[cell] = record
            return True
        return False

    def elites(self) -> list[EpisodeRecord]:
        return sorted(self.cells.values(), key=lambda r: -r.score)

    def sample_parents(self, k: int = 4, rng: np.random.Generator | None = None) -> list[EpisodeRecord]:
        """Select a mix of top elites and diverse stepping stones for the LLM operator."""
        all_elites = self.elites()
        if len(all_elites) <= k:
            return all_elites
        rng = rng or np.random.default_rng(0)
        n_top = max(1, k // 2)
        chosen = list(all_elites[:n_top])
        rest = all_elites[n_top:]
        idx = rng.choice(len(rest), size=min(k - n_top, len(rest)), replace=False)
        for i in idx:
            chosen.append(rest[int(i)])
        return chosen

    def rerank_for_omega(self, omega: obj_mod.Omega) -> list[tuple[float, EpisodeRecord]]:
        """Re-score all stored episodes under a new player objective `omega` without re-simulating."""
        scored = []
        for rec in self.history:
            vec = obj_mod.outcome_vector(rec.facts, omega)
            # Lexicographic scalarization: goal completion fraction + survival + speed bonus
            n_goals = max(1, len(omega.goals))
            done = sum(1 for t in vec.get("times", ()) if t is not None)
            surv = 1.0 if vec.get("survived", rec.survived) else 0.0
            val = 0.5 * surv + 0.5 * (done / n_goals)
            scored.append((val, rec))
        scored.sort(key=lambda pair: (-pair[0], -pair[1].score))
        return scored

    def save(self, path: str) -> None:
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        payload = {
            "cells": {"|".join(k): v.to_dict() for k, v in self.cells.items()},
            "history": [r.to_dict() for r in self.history],
        }
        with open(path, "w", encoding="utf-8") as f:
            json.dump(payload, f, indent=2, ensure_ascii=False)

    @classmethod
    def load(cls, path: str) -> "QDArchive":
        with open(path, "r", encoding="utf-8") as f:
            payload = json.load(f)
        arch = cls()
        for r in payload.get("history", ()):
            arch.add(EpisodeRecord.from_dict(r))
        return arch


def _program_features(program: Mapping[str, Any]) -> np.ndarray:
    """Numerical feature vector encoding both `base` choices and reactive `rules` content."""
    base = program.get("base", {})
    rules = program.get("rules", ())
    civ = str(base.get("civ_until") or "1937-07-01")
    civ_yr = int(civ[:4]) + (int(civ[5:7]) - 1) / 12.0 if len(civ) >= 7 else 1937.5

    # Extract content of reactive `when` triggers and `then` patches so the surrogate is never blind to rules
    trig_cap = 0.0
    trig_date_or_tension = 0.0
    patch_prod_or_air = 0.0
    patch_laws = 0.0
    patch_war_or_para = 0.0
    for r in rules:
        for w in r.get("when", ()):
            fld = str(w.get("field", ""))
            if "capitulated" in fld:
                trig_cap = 1.0
            if fld in ("date", "tension") or "factories" in fld:
                trig_date_or_tension = 1.0
        th = r.get("then", {})
        if any(k in th for k in ("air_share", "armor_share", "production", "production_weights")):
            patch_prod_or_air = 1.0
        if any(k in th for k in ("trade_law_war", "economy_law_target", "conscription_law_cap")):
            patch_laws = 1.0
        if any(k in th for k in ("ussr_date", "use_paradrops", "paradrop_share", "manual_justifications", "tactical_doctrine")):
            patch_war_or_para = 1.0

    return np.array([
        1.0 if base.get("economy", "growth") == "growth" else 0.0,
        (civ_yr - 1936.0) / 4.0,
        float(base.get("air_share") or 0.25),
        float(base.get("armor_share") or 0.20),
        1.0 if base.get("use_paradrops") else 0.0,
        float(base.get("paradrop_share") or 0.0),
        1.0 if (base.get("early_justify_target") or base.get("manual_justifications")) else 0.0,
        min(1.0, len(base.get("focus_priorities") or ()) / 10.0),
        min(1.0, len(rules) / 5.0),
        1.0 if base.get("create_agency") else 0.0,
        float(base.get("spearhead_concentration") or 0.0),
        float(base.get("adaptive_production_gain") or 0.0) / 2.5,
        trig_cap,
        trig_date_or_tension,
        patch_prod_or_air,
        patch_laws,
        patch_war_or_para,
    ], dtype=float)


class TwoHeadSurrogate:
    """Lightweight two-head surrogate: (1) logistic survival head, (2) ridge rank head on survivors,
    plus feature-space novelty/UCB bonus so novel reactive rules are explored rather than filtered out.

    Pure numpy implementation (zero external ML overhead, deterministic, < 10 ms to fit).
    """

    def __init__(self, reg: float = 1.0, ucb_bonus: float = 0.18):
        self.reg = float(reg)
        self.ucb_bonus = float(ucb_bonus)
        self.w_surv: np.ndarray | None = None
        self.w_rank: np.ndarray | None = None
        self.X_obs: np.ndarray | None = None
        self.fitted = False

    @staticmethod
    def _sigmoid(z: np.ndarray) -> np.ndarray:
        return 1.0 / (1.0 + np.exp(-np.clip(z, -25.0, 25.0)))

    def fit(self, records: Sequence[EpisodeRecord]) -> "TwoHeadSurrogate":
        if len(records) < 4:
            self.fitted = False
            return self
        X = np.vstack([_program_features(r.program) for r in records])
        self.X_obs = X
        Xb = np.hstack([X, np.ones((len(X), 1))])
        y_surv = np.array([1.0 if r.survived else 0.0 for r in records])
        d = Xb.shape[1]

        # Head 1: L2-regularized logistic regression via IRLS (10 Newton steps)
        w = np.zeros(d)
        for _ in range(10):
            p = self._sigmoid(Xb @ w)
            W = np.clip(p * (1.0 - p), 1e-4, 0.25)
            H = (Xb.T * W) @ Xb + self.reg * np.eye(d)
            g = Xb.T @ (p - y_surv) + self.reg * w
            w = w - np.linalg.solve(H, g)
        self.w_surv = w

        # Head 2: Pairwise-rank-aligned ridge on normalized ranks among survivors
        surv_idx = [i for i, r in enumerate(records) if r.survived]
        if len(surv_idx) >= 3:
            Xs = Xb[surv_idx]
            scores = np.array([records[i].score for i in surv_idx])
            order = np.argsort(np.argsort(scores)).astype(float)
            ranks = order / max(1.0, len(order) - 1.0)
            self.w_rank = np.linalg.solve(Xs.T @ Xs + self.reg * np.eye(d), Xs.T @ ranks)
        else:
            self.w_rank = np.zeros(d)
        self.fitted = True
        return self

    def predict(self, programs: Sequence[Mapping[str, Any]]) -> tuple[np.ndarray, np.ndarray]:
        """Return (p_survival, rank_score) arrays for candidate programs."""
        n = len(programs)
        if not self.fitted or n == 0:
            return np.full(n, 0.5), np.full(n, 0.5)
        X = np.vstack([_program_features(p) for p in programs])
        Xb = np.hstack([X, np.ones((n, 1))])
        p_surv = self._sigmoid(Xb @ self.w_surv)
        r_score = Xb @ self.w_rank
        return p_surv, r_score

    def select_top(self, programs: Sequence[Mapping[str, Any]], k: int, min_surv: float = 0.25) -> list[int]:
        """Rank candidates by survival + rank + UCB novelty distance while keeping k indices."""
        if len(programs) <= k:
            return list(range(len(programs)))
        p_surv, r_score = self.predict(programs)
        r_min, r_max = float(r_score.min()), float(r_score.max())
        r_norm = (r_score - r_min) / (r_max - r_min + 1e-9)
        nov = np.zeros(len(programs))
        if self.fitted and self.X_obs is not None and len(self.X_obs) > 0:
            X = np.vstack([_program_features(p) for p in programs])
            d2 = ((X[:, None, :] - self.X_obs[None, :, :]) ** 2).sum(axis=2)
            min_d = np.sqrt(d2.min(axis=1))
            nov = min_d / (float(min_d.max()) + 1e-9)
        combined = np.where(p_surv >= min_surv, 0.35 * p_surv + 0.47 * r_norm + self.ucb_bonus * nov, 0.2 * p_surv + self.ucb_bonus * nov)
        return [int(i) for i in np.argsort(-combined)[:k]]
