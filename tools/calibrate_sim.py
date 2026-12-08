"""System identification solver: calibrate Athena internal constants psi against HOI4 trajectories.

Solves the weighted nonlinear least-squares inverse problem:
    psi_hat = argmin_psi  sum_{tag, t} || x_t^Athena(psi) - x_t^HOI4 ||_W^2
and estimates empirical uncertainty sigma_hat for Sim-to-Real domain-randomized CVaR.

Usage (from sim/):
    python tools/calibrate_sim.py --log <path/to/game.log> --out output/calibrated_psi.json
"""
import argparse
import concurrent.futures
import json
import os
import sys

import numpy as np
from scipy.optimize import minimize

SIM_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, SIM_DIR)

from hoi import athena_v2, calibration
from tools.validate_hoi4 import MAJORS, collect_athena_trajectory, parse_game_log


def select_audit_portfolio(episodes, audited_strategies=(), n_explore=2, zeta_scale=0.25):
    """Multi-Fidelity UCB + Space-Filling audit selector (Kandasamy et al., 2016; Sacks et al., 1989).

    Returns a list of (role, episode) pairs to test in the native HOI4 oracle:
      - 1 exploitation policy: current white-box optimum (catches false positives / model gaming)
      - `n_explore` diverse MAP-Elites policies maximizing J_hat + zeta(theta), where zeta(theta)
        grows with Euclidean distance in strategy-vector space from previously audited HOI4 runs
        (catches false negatives underestimated by Athena).
    """
    if not episodes:
        return []
    ranked = sorted(episodes, key=lambda e: -float(e.get("z", 0.0)))
    chosen = [("exploit_top1", ranked[0])]
    chosen_vecs = [athena_v2.strategy_to_vector(ranked[0]["strategy"])]
    audited_vecs = [athena_v2.strategy_to_vector(s) for s in audited_strategies] + chosen_vecs

    archive = athena_v2.build_map_elites_archive(episodes)
    pool = list({ep["name"]: ep for ep in archive.values()}.values())
    if len(pool) < n_explore + 1:
        pool = ranked

    for k in range(n_explore):
        best_ep, best_score = None, -1e9
        for ep in pool:
            if any(ep["name"] == c["name"] for _, c in chosen):
                continue
            v = athena_v2.strategy_to_vector(ep["strategy"])
            min_dist = min(float(np.linalg.norm(v - av)) for av in audited_vecs) if audited_vecs else 1.0
            # Bias-adjusted multi-fidelity upper bound: J_Athena(theta) + zeta(theta)
            mf_ucb = float(ep.get("z", 0.0)) + zeta_scale * min_dist
            if mf_ucb > best_score:
                best_score, best_ep = mf_ucb, ep
        if best_ep is not None:
            chosen.append((f"explore_mf_ucb_{k + 1}", best_ep))
            audited_vecs.append(athena_v2.strategy_to_vector(best_ep["strategy"]))
    return chosen

CALIB_KEYS = ("land_casualty_scale", "pocket_loss_scale", "air_loss_scale", "sub_raid_scale")
FIELD_WEIGHTS = {
    "civ": 1.0, "mil": 1.5, "dock": 0.8, "free_civ": 1.0,
    "mp": 1.0, "divs": 1.2, "ships": 1.0, "casualties": 2.0,
    "steel": 0.6, "fuel_ratio": 1.0, "states": 1.5, "surrender": 1.5,
}


def trajectory_loss(psi_vec, hoi4_traj, seed=0):
    psi = dict(calibration.DEFAULT_PSI)
    for k, val in zip(CALIB_KEYS, psi_vec):
        lo, hi = calibration.PSI_BOUNDS[k]
        psi[k] = float(np.clip(val, lo, hi))
    athena_traj = collect_athena_trajectory(hoi4_traj, seed=seed, historical=True, psi=psi)
    total_err, n = 0.0, 0
    for tag in MAJORS:
        if tag not in hoi4_traj or tag not in athena_traj:
            continue
        am = {r["date"]: r for r in athena_traj[tag]}
        for hr in hoi4_traj[tag]:
            ar = am.get(hr["date"])
            if ar is None:
                continue
            for fld, wt in FIELD_WEIGHTS.items():
                if fld not in hr or fld not in ar:
                    continue
                hv, av = float(hr[fld]), float(ar[fld])
                denom = max(10.0, abs(hv))
                total_err += wt * ((av - hv) / denom) ** 2
                n += 1
    return total_err / max(1, n)


def calibrate(hoi4_traj, seed=0, maxiter=18):
    x0 = np.array([calibration.DEFAULT_PSI[k] for k in CALIB_KEYS], dtype=float)
    bounds = [calibration.PSI_BOUNDS[k] for k in CALIB_KEYS]
    loss0 = trajectory_loss(x0, hoi4_traj, seed=seed)
    res = minimize(
        trajectory_loss,
        x0,
        args=(hoi4_traj, seed),
        method="Powell",
        bounds=bounds,
        options={"maxiter": maxiter, "ftol": 1e-4},
    )
    psi_hat = dict(calibration.DEFAULT_PSI)
    for k, v in zip(CALIB_KEYS, res.x):
        psi_hat[k] = round(float(v), 4)
    # Empirical uncertainty proportional to residual RMSE (clipped to sensible Sim-to-Real bands)
    rmse = float(np.sqrt(max(0.0, res.fun)))
    sigma_hat = {
        k: round(float(np.clip(0.5 * rmse, 0.05, 0.25)), 4) if k in CALIB_KEYS else calibration.DEFAULT_SIGMA[k]
        for k in calibration.DEFAULT_PSI
    }
    return {
        "loss_before": round(loss0, 6),
        "loss_after": round(float(res.fun), 6),
        "n_evals": int(res.nfev),
        "psi_hat": psi_hat,
        "sigma_hat": sigma_hat,
    }


def _eval_candidate(args):
    idx, psi_vec, hoi4_traj, seed = args
    loss = trajectory_loss(psi_vec, hoi4_traj, seed=seed)
    return idx, [round(float(v), 4) for v in psi_vec], float(loss)


def calibrate_parallel(hoi4_traj, seed=0, n_samples=12, workers=6):
    """Parallel space-filling + targeted coordinate search over CALIB_KEYS on `workers` CPU cores."""
    rng = np.random.default_rng(seed + 1337)
    x0 = [calibration.DEFAULT_PSI[k] for k in CALIB_KEYS]
    # Structured physical probes bracketing [0.65..1.35] around default 1.0
    candidates = [
        x0,
        [0.65, 0.85, 1.0, 1.0],
        [0.80, 0.90, 0.85, 1.0],
        [0.90, 0.95, 1.0, 1.2],
        [1.15, 1.00, 0.85, 1.0],
        [1.35, 1.05, 1.15, 0.8],
    ]
    while len(candidates) < n_samples:
        vec = [float(rng.uniform(*calibration.PSI_BOUNDS[k])) for k in CALIB_KEYS]
        candidates.append(vec)
    candidates = candidates[:n_samples]

    tasks = [(i, vec, hoi4_traj, seed) for i, vec in enumerate(candidates)]
    results = []
    with concurrent.futures.ProcessPoolExecutor(max_workers=workers) as ex:
        for idx, vec, loss in ex.map(_eval_candidate, tasks):
            results.append((loss, idx, vec))
            print(f"  [calib {idx+1:2d}/{len(candidates)}] psi={vec} -> loss={loss:.6f}", flush=True)

    loss0 = next(loss for loss, idx, _ in results if idx == 0)
    results.sort(key=lambda r: r[0])
    best_loss, best_idx, best_vec = results[0]
    psi_hat = dict(calibration.DEFAULT_PSI)
    for k, v in zip(CALIB_KEYS, best_vec):
        psi_hat[k] = round(float(v), 4)
    rmse = float(np.sqrt(max(0.0, best_loss)))
    sigma_hat = {
        k: round(float(np.clip(0.5 * rmse, 0.05, 0.25)), 4) if k in CALIB_KEYS else calibration.DEFAULT_SIGMA[k]
        for k in calibration.DEFAULT_PSI
    }
    return {
        "method": f"parallel_search_{n_samples}x{workers}w",
        "loss_before": round(loss0, 6),
        "loss_after": round(float(best_loss), 6),
        "n_evals": len(candidates),
        "best_idx": int(best_idx),
        "psi_hat": psi_hat,
        "sigma_hat": sigma_hat,
        "top5": [{"loss": round(l, 6), "psi": v} for l, _, v in results[:5]],
    }


def main():
    ap = argparse.ArgumentParser(description="Calibrate Athena psi against HOI4 telemetry.")
    ap.add_argument("--log", required=True, help="Path to HOI4 logs/game.log")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--maxiter", type=int, default=18)
    ap.add_argument("--workers", type=int, default=1, help="If >1, run fast parallel search across workers")
    ap.add_argument("--n-samples", type=int, default=12)
    ap.add_argument("--out", default=os.path.join(SIM_DIR, "output", "calibrated_psi.json"))
    args = ap.parse_args()

    hoi4_traj = parse_game_log(args.log)
    if args.workers > 1:
        result = calibrate_parallel(hoi4_traj, seed=args.seed, n_samples=args.n_samples, workers=args.workers)
    else:
        result = calibrate(hoi4_traj, seed=args.seed, maxiter=args.maxiter)
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
