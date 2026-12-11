"""Centralized calibratable engine constants psi and Sim-to-Real domain randomization.

Default values are strictly 1.0 (neutral identity multipliers) so uncalibrated runs
preserve exact vanilla behavior. During black-box calibration (tools/calibrate_sim.py),
psi is fitted against native HOI4 trajectories (.hoi4 saves / game.log telemetry), and
during Sim-to-Real robust optimization (athena_v2.py Pass 4), perturbations psi ~ P_psi
are sampled around psi_hat to evaluate domain-randomized CVaR.
"""
import json
import os
import random

# Four multipliers, each read by the engine (calibration.get). Two former ones were never read and were removed on 2026-12-12:
# supply attrition is now the game constant NMilitary.OUT_OF_SUPPLY_ATTRITION (hoi.psi, "supply.out_of_supply_attrition"), and
# construction speed is NProduction.BASE/POWERED_FACTORY_SPEED ("industry.speed_civ"). tests/test_psi.py checks every entry is read.
DEFAULT_PSI = {
    "land_casualty_scale": 1.0,    # multiplier on ground combat strength/manpower losses
    "pocket_loss_scale": 1.0,      # multiplier on encircled division surrender losses
    "air_loss_scale": 1.0,         # multiplier on air-to-air / AA aircraft losses
    "sub_raid_scale": 1.0,         # multiplier on submarine convoy raiding rate
}

PSI_BOUNDS = {
    "land_casualty_scale": (0.50, 4.00),
    "pocket_loss_scale": (0.50, 2.50),
    "air_loss_scale": (0.50, 2.00),
    "sub_raid_scale": (0.40, 2.50),
}

DEFAULT_SIGMA = {
    "land_casualty_scale": 0.12,
    "pocket_loss_scale": 0.10,
    "air_loss_scale": 0.15,
    "sub_raid_scale": 0.15,
}


def get(w, key, default=1.0):
    """Fast O(1) lookup of a calibrated multiplier on `w.calibration`."""
    cal = getattr(w, "calibration", None)
    if not cal:
        return default
    return float(cal.get(key, default))


def apply(w, psi=None):
    """Attach a calibration parameter dict `psi` to a World instance."""
    if not psi:
        w.calibration = None
        return
    clean = dict(DEFAULT_PSI)
    for k, v in psi.items():
        if k in PSI_BOUNDS:
            lo, hi = PSI_BOUNDS[k]
            clean[k] = max(lo, min(hi, float(v)))
    w.calibration = clean


def sample_psi(center=None, sigma=None, seed=0):
    """Sample a domain-randomized parameter vector psi ~ N(center, diag(sigma^2)) clipped to bounds."""
    rng = random.Random(seed)
    c = dict(DEFAULT_PSI, **(center or {}))
    s = dict(DEFAULT_SIGMA, **(sigma or {}))
    out = {}
    for k, (lo, hi) in PSI_BOUNDS.items():
        val = rng.gauss(float(c[k]), float(s.get(k, 0.0)))
        out[k] = round(max(lo, min(hi, val)), 4)
    return out


def load_calibrated(path):
    """Load calibrated (psi_hat, sigma_hat) from a JSON file produced by tools/calibrate_sim.py."""
    if not path or not os.path.exists(path):
        return dict(DEFAULT_PSI), dict(DEFAULT_SIGMA)
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    psi = dict(DEFAULT_PSI, **(data.get("psi_hat") or {}))
    sig = dict(DEFAULT_SIGMA, **(data.get("sigma_hat") or {}))
    return psi, sig
