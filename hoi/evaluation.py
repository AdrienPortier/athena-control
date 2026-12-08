"""Protocole d'évaluation (PLAN_V3 §12.1, §13) : graines disjointes, intervalles, comparaisons appariées.

Aucune dépendance au moteur : opère sur des scores déjà calculés (0/1 pour « but atteint » ou réels).
Statistique utilisée : intervalle de Wilson pour une proportion ; différence appariée (même graine)
avec intervalle normal sur les différences ; promotion si la borne basse de la différence est > 0
au niveau α/m (Bonferroni, m = nombre de comparaisons prévues).
"""
from __future__ import annotations

import json
import math
import os
from dataclasses import dataclass, field

import numpy as np

# -- graines ----------------------------------------------------------------------------


def _next_primes(start: int, count: int, forbidden: set[int]) -> list[int]:
    out, n = [], max(start, 2)
    while len(out) < count:
        n += 1
        if n in forbidden:
            continue
        if all(n % p for p in range(2, int(math.isqrt(n)) + 1)):
            out.append(n)
    return out


@dataclass(frozen=True)
class SeedSets:
    search: tuple[int, ...]
    sel: tuple[int, ...]
    test: tuple[int, ...]

    def check_disjoint(self) -> None:
        a, b, c = set(self.search), set(self.sel), set(self.test)
        if a & b or a & c or b & c:
            raise ValueError("jeux de graines non disjoints")


def make_seed_sets(master: int = 104729, n_search: int = 64, n_sel: int = 16, n_test: int = 24,
                   reserved: tuple[int, ...] = (104729, 224737, 350377, 479909)) -> SeedSets:
    """Trois jeux disjoints de graines premières, déterministes à partir de `master`.
    Les graines déjà utilisées pour la calibration (`reserved`) sont exclues des trois jeux."""
    forb = set(reserved)
    s = _next_primes(master * 7, n_search, forb)
    forb |= set(s)
    v = _next_primes(master * 11, n_sel, forb)
    forb |= set(v)
    t = _next_primes(master * 13, n_test, forb)
    ss = SeedSets(tuple(s), tuple(v), tuple(t))
    ss.check_disjoint()
    return ss


def renew_search(sets: SeedSets, generation: int, fraction: float = 0.25) -> SeedSets:
    """O2 : une fraction des graines de recherche est tirée à neuf à chaque génération."""
    k = max(1, int(round(fraction * len(sets.search))))
    forb = set(sets.search) | set(sets.sel) | set(sets.test)
    fresh = _next_primes(900_000 + 1_000 * generation, k, forb)
    keep = list(sets.search)[k:]
    return SeedSets(tuple(keep + fresh), sets.sel, sets.test)


class TestLedger:
    """O5 : chaque consultation du jeu de test est journalisée ; au-delà de `limit`, le jeu doit être renouvelé."""
    __test__ = False  # pas une classe de test pytest

    def __init__(self, path: str | None = None, limit: int = 5):
        self.path, self.limit, self.entries = path, limit, []
        if path and os.path.exists(path):
            self.entries = json.load(open(path, encoding="utf-8"))

    def consult(self, who: str) -> int:
        n = len(self.entries) + 1
        if n > self.limit:
            raise RuntimeError(f"jeu de test consulté {self.limit} fois : à renouveler avant toute nouvelle lecture")
        self.entries.append(who)
        if self.path:
            json.dump(self.entries, open(self.path, "w", encoding="utf-8"))
        return n


# -- intervalles -------------------------------------------------------------------------


def z_two_sided(alpha: float) -> float:
    """Quantile normal bilatéral (approximation d'Acklam, erreur < 1e-8)."""
    return _norm_ppf(1.0 - alpha / 2.0)


def _norm_ppf(p: float) -> float:
    a = [-3.969683028665376e+01, 2.209460984245205e+02, -2.759285104469687e+02, 1.383577518672690e+02,
         -3.066479806614716e+01, 2.506628277459239e+00]
    b = [-5.447609879822406e+01, 1.615858368580409e+02, -1.556989798598866e+02, 6.680131188771972e+01,
         -1.328068155288572e+01]
    c = [-7.784894002430293e-03, -3.223964580411365e-01, -2.400758277161838e+00, -2.549732539343734e+00,
         4.374664141464968e+00, 2.938163982698783e+00]
    d = [7.784695709041462e-03, 3.224671290700398e-01, 2.445134137142996e+00, 3.754408661907416e+00]
    pl = 0.02425
    if p < pl:
        q = math.sqrt(-2 * math.log(p))
        return (((((c[0]*q+c[1])*q+c[2])*q+c[3])*q+c[4])*q+c[5]) / ((((d[0]*q+d[1])*q+d[2])*q+d[3])*q+1)
    if p > 1 - pl:
        q = math.sqrt(-2 * math.log(1 - p))
        return -(((((c[0]*q+c[1])*q+c[2])*q+c[3])*q+c[4])*q+c[5]) / ((((d[0]*q+d[1])*q+d[2])*q+d[3])*q+1)
    q = p - 0.5
    r = q * q
    return (((((a[0]*r+a[1])*r+a[2])*r+a[3])*r+a[4])*r+a[5]) * q / (((((b[0]*r+b[1])*r+b[2])*r+b[3])*r+b[4])*r+1)


def wilson(k: int, n: int, alpha: float = 0.05) -> tuple[float, float, float]:
    """(p̂, borne basse, borne haute) de l'intervalle de Wilson à 1−α."""
    if n <= 0:
        return (float("nan"), 0.0, 1.0)
    z = z_two_sided(alpha)
    p = k / n
    den = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / den
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return p, max(0.0, centre - half), min(1.0, centre + half)


@dataclass
class PairedResult:
    n: int
    mean_diff: float
    low: float
    high: float
    alpha: float
    sd_diff: float
    sd_unpaired: float = float("nan")

    @property
    def variance_reduction(self) -> float:
        """Rapport Var(différence appariée) / Var(non appariée) ; < 1 : gain des graines communes."""
        return (self.sd_diff ** 2) / (self.sd_unpaired ** 2) if self.sd_unpaired > 0 else float("nan")


def paired_diff(a, b, alpha: float = 0.05) -> PairedResult:
    """Différence moyenne a − b sur les MÊMES graines, intervalle normal sur les différences."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    if a.shape != b.shape or a.size < 2:
        raise ValueError("séries appariées de même longueur ≥ 2 requises")
    d = a - b
    n = d.size
    sd = float(d.std(ddof=1))
    z = z_two_sided(alpha)
    se = sd / math.sqrt(n)
    sd_un = math.sqrt(float(a.var(ddof=1)) + float(b.var(ddof=1)))
    return PairedResult(n, float(d.mean()), float(d.mean() - z * se), float(d.mean() + z * se), alpha, sd, sd_un)


def promote(candidate, incumbent, alpha: float = 0.05, n_comparisons: int = 1, min_gain: float = 0.0) -> dict:
    """O3 + O4 : promotion si la borne basse de la différence appariée dépasse `min_gain`,
    au niveau Bonferroni α / n_comparisons. Retourne la décision et ses chiffres."""
    r = paired_diff(candidate, incumbent, alpha=alpha / max(n_comparisons, 1))
    return {"promote": r.low > min_gain, "mean_diff": r.mean_diff, "low": r.low, "high": r.high,
            "alpha_eff": r.alpha, "n": r.n, "variance_reduction": r.variance_reduction}


def winners_curse(p_true: np.ndarray, n: int, trials: int = 2000, seed: int = 0) -> dict:
    """Simulation du biais de sélection : E[max p̂_i] − max E[p̂_i] pour K bras de vraies probabilités p_true."""
    rng = np.random.default_rng(seed)
    K = len(p_true)
    est = rng.binomial(n, p_true, size=(trials, K)) / n
    picked = est.argmax(axis=1)
    return {"estimated_best": float(est.max(axis=1).mean()), "true_best_arm_value": float(p_true.max()),
            "true_value_of_picked": float(p_true[picked].mean()),
            "bias": float(est.max(axis=1).mean() - p_true[picked].mean())}


def wilson_coverage(p: float, n: int, alpha: float = 0.05, trials: int = 20000, seed: int = 0) -> float:
    """Couverture empirique de l'intervalle de Wilson pour une vraie probabilité p (vérification numérique)."""
    rng = np.random.default_rng(seed)
    ks = rng.binomial(n, p, size=trials)
    ok = 0
    for k in np.unique(ks):
        _, lo, hi = wilson(int(k), n, alpha)
        if lo <= p <= hi:
            ok += int((ks == k).sum())
    return ok / trials
