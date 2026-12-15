"""Fast Forge benchmark for Methodological Refinements A, B, and C (20 seeds).

Refinement A: Level-invariant centered calibration (closed-form intercept c0*(psi)).
Refinement B: Direct Paired Empirical-Bernstein certificate vs hat{theta}_k + 2-stage audit allocation
              at equal total game budget B = 2560 (Maurer & Pontil, COLT 2009).
Refinement C: Hybrid extension alarm (centered global R_k + local max residual + max_g T_g, Bonferroni alpha/3).

Writes `output/control/refinements.json`.
"""
from __future__ import annotations

import json
import os
import sys

import numpy as np
from scipy.optimize import least_squares
from scipy.stats import chi2, norm

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from hoi import control_game as cg

OUT_PATH = os.path.join(ROOT, "output", "control", "refinements.json")
OPT = json.load(open(os.path.join(ROOT, "output", "control", "optimum.json"), encoding="utf-8"))
VOPT = float(OPT["value"])


def _play_paired(U: np.ndarray, C: np.ndarray, seed_draws: tuple[np.ndarray, np.ndarray, np.ndarray]) -> np.ndarray:
    """Evaluate P policies on n common game seeds (typ, eta, eps) -> (P, n) scores in [0, 1]."""
    typ, eta, eps = seed_draws
    m, s = cg._sim(U, C, typ[None, :], eta[None, :], game=True)
    return cg._sig(m + s * eps[None, :])


def _draw_seeds(rng: np.random.Generator, n: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    typ = rng.choice(3, size=n, p=cg.P_TYPE)
    eta = rng.normal(0.0, cg.SD_ETA, size=n)
    eps = rng.standard_t(3, size=n) / np.sqrt(3.0)
    return typ, eta, eps


def _fit_psi(U: np.ndarray, C: np.ndarray, y: np.ndarray, free: list[int], start: np.ndarray, *, centered: bool) -> tuple[np.ndarray, float]:
    lo = [0.05 if j < 6 else 0.0 for j in free]
    hi = [10.0 if j < 6 else 3.0 for j in free]
    ref = np.array([np.log(cg.PSI0[j]) if j < 6 else 0.0 for j in free])

    def resid(x: np.ndarray) -> np.ndarray:
        p = start.copy()
        p[free] = x
        pred = cg.ja(U, C, p)
        r = pred - y
        if centered and len(r) > 1:
            r = r - r.mean()
        pen = np.where(np.array(free) < 6, np.log(np.maximum(x, 1e-9)), x) - ref
        return np.concatenate([r, 0.03 * pen])

    x0 = np.clip(start[free], np.array(lo) + 1e-6, np.array(hi) - 1e-6)
    res = least_squares(resid, x0, bounds=(lo, hi), max_nfev=80)
    p = start.copy()
    p[free] = res.x
    c0 = float(np.mean(y - cg.ja(U, C, p))) if centered else 0.0
    return p, c0


def _upper_margin_deterministic_n(diffs: np.ndarray, delta: float) -> float:
    """Rigorous one-sided upper confidence margin for E[D] - mean(D), D_i in [-1, 1], at level delta.

    Chooses the concentration inequality deterministically from n alone (fixed before observing D_i,
    requiring no extra union bound):
      - n < 90: one-sided Hoeffding on [-1, 1] (range 2): sqrt(2 * ln(1/delta) / n).
      - n >= 90: Maurer & Pontil (2009) Empirical Bernstein on (D_i + 1)/2 in [0, 1], rescaled by 2:
        sqrt(2 * V_hat * ln(2/delta) / n) + 14 * ln(2/delta) / (3 * (n - 1)).
    """
    n = len(diffs)
    if n < 2:
        return 2.0
    if n < 90:
        return float(np.sqrt(2.0 * np.log(1.0 / delta) / n))
    v_hat = float(np.var(diffs, ddof=1))
    lg = float(np.log(2.0 / delta))
    return float(np.sqrt(2.0 * v_hat * lg / n) + (14.0 * lg) / (3.0 * (n - 1)))


def _delta_rank(jh: np.ndarray, ja: np.ndarray) -> float:
    order = np.argsort(ja)
    best = 0.0
    run_max = -np.inf
    for idx in order:
        best = max(best, run_max - jh[idx])
        run_max = max(run_max, jh[idx])
    return 0.5 * max(best, 0.0)


def run_certificate_and_calibration_bench(seeds: int = 20, k_iter: int = 15) -> dict:
    rng_pool = np.random.default_rng(777)
    U_cand, C_cand = cg.random_policies(600, rng_pool)
    # Include the true optimum and 4 distinct discrete-combo optima (as Athena's search discovers over iterations)
    U_cand[0], C_cand[0] = np.array(OPT["u"]), np.array(OPT["c"])
    for i, ci in enumerate([0, 5, 11, 17], start=1):
        _, ui, cci, _ = cg.optimum(cg.ja, starts=2, seed=i, combos=cg.VALID[ci][None])
        U_cand[i], C_cand[i] = ui, cci

    cert_h_hist = np.zeros((seeds, k_iter))
    cert_eb40_hist = np.zeros((seeds, k_iter))
    cert_all40_hist = np.zeros((seeds, k_iter))   # union over all ordered pairs: valid although the same games calibrate psi
    cert_eb2s_hist = np.zeros((seeds, k_iter))
    cert_sg2s_hist = np.zeros((seeds, k_iter))
    loss_aud_hist = np.zeros((seeds, k_iter))
    valid_h, valid_eb40, valid_eb2s, valid_sg2s = [], [], [], []
    valid_all40 = []

    gap_uncentered_shift = []
    gap_centered_shift = []
    gamma = 0.05
    U_a, C_a = cg.random_policies(600, np.random.default_rng(777))
    jh_shift = cg.jh(U_a, C_a) - 0.28
    top_half = np.argsort(-jh_shift)[:120]

    for s in range(seeds):
        rng = np.random.default_rng(3000 + s)
        common_bank = _draw_seeds(rng, 1000)

        psi = cg.PSI0.copy()
        free = list(cg.ACTIVE) + [6]
        aud_idx: list[int] = []

        for k in range(k_iter):
            ja_all = cg.ja(U_cand, C_cand, psi)
            ib = int(np.argmax(ja_all))
            n_new = 8 if k == 0 else 4
            avail = [i for i in range(len(U_cand)) if i not in aud_idx and i != ib]
            add_ib = [ib] if ib not in aud_idx else []
            chosen = add_ib + rng.choice(avail, size=n_new - len(add_ib), replace=False).tolist()
            aud_idx.extend(chosen)

            UA = U_cand[aud_idx]
            CA = C_cand[aud_idx]
            NA = len(aud_idx)
            jh_true = cg.jh(UA, CA)
            ja_aud = cg.ja(UA, CA, psi)
            i_fav = int(np.argmax(ja_aud))
            true_loss = float(jh_true.max() - jh_true[i_fav])
            loss_aud_hist[s, k] = true_loss

            # 1) Old scheme: 40 independent games/audit, 2*(delta_rank + t_Hoeffding)
            ind_scores = np.array([cg.play(UA[j][None], CA[j][None], 40, rng)[0] for j in range(NA)])
            means_40 = ind_scores.mean(axis=1)
            t_h = float(np.sqrt(np.log(2.0 * NA / gamma) / (2.0 * 40)))
            c_h = float(2.0 * (_delta_rank(means_40, ja_aud) + t_h))
            cert_h_hist[s, k] = c_h
            valid_h.append(true_loss <= c_h + 1e-12)

            # 2) Direct comparison against i_fav (N-1 pairs), uniform n=40 common seeds
            paired_40 = _play_paired(UA, CA, tuple(x[:40] for x in common_bank))
            m_p40 = paired_40.mean(axis=1)
            eb_40 = 0.0
            for j in range(NA):
                if j == i_fav:
                    continue
                diffs = paired_40[j] - paired_40[i_fav]
                eb_40 = max(eb_40, float(diffs.mean()) + _upper_margin_deterministic_n(diffs, gamma / max(1, NA - 1)))
            c_eb40 = max(0.0, eb_40)
            cert_eb40_hist[s, k] = c_eb40
            valid_eb40.append(true_loss <= c_eb40 + 1e-12)
            # i_fav depends on psi, fitted on these same games, so the proved certificate takes the union over the
            # NA (NA - 1) ordered pairs instead of the NA - 1 pairs of a favourite fixed in advance.
            c_all40 = max([0.0] + [float((paired_40[j] - paired_40[i_fav]).mean())
                                   + _upper_margin_deterministic_n(paired_40[j] - paired_40[i_fav], gamma / (NA * (NA - 1)))
                                   for j in range(NA) if j != i_fav])
            cert_all40_hist[s, k] = c_all40
            valid_all40.append(true_loss <= c_all40 + 1e-12)

            # 3) Tiered Paired Racing (Successive Elimination on common seeds) at STRICTLY <= 40 * NA games:
            #    r_grid = (16, 48, 140, 420), dropping arms whose empirical deficit already guarantees UCB <= target!
            r_grid = (16, 48, 140, 420)
            drop_mean_cut = {16: -0.34, 48: -0.18, 140: -0.07, 420: 99.0}
            budget_k = 40 * NA
            spent = 0
            active = [j for j in range(NA) if j != i_fav]
            n_played = {j: 0 for j in range(NA)}
            arm_ucb_df = {j: 2.0 for j in active}   # distribution-free (Hoeffding / Empirical Bernstein)
            arm_ucb_sg = {j: 2.0 for j in active}   # paired sub-Gaussian (empirical std of paired diffs)
            n_rounds = len(r_grid)
            delta_round = gamma / max(1, (NA - 1) * n_rounds)

            max_r = r_grid[-1]
            paired_all = _play_paired(UA, CA, tuple(x[:max_r] for x in common_bank))

            for nr in r_grid:
                if not active:
                    break
                need = (nr - n_played[i_fav]) + sum(nr - n_played[j] for j in active)
                if spent + need > budget_k:
                    rem_per_arm = (budget_k - spent) // (1 + len(active))
                    nr_eff = min(max_r, n_played[i_fav] + rem_per_arm)
                    if nr_eff > n_played[i_fav] + 1:
                        spent += (nr_eff - n_played[i_fav]) * (1 + len(active))
                        n_played[i_fav] = nr_eff
                        for j in active:
                            n_played[j] = nr_eff
                            diffs = paired_all[j, :nr_eff] - paired_all[i_fav, :nr_eff]
                            arm_ucb_df[j] = min(arm_ucb_df[j], float(diffs.mean()) + _upper_margin_deterministic_n(diffs, delta_round))
                            sd_d = max(float(np.std(diffs, ddof=1)), 0.015)
                            arm_ucb_sg[j] = min(arm_ucb_sg[j], float(diffs.mean()) + sd_d * float(np.sqrt(2.0 * np.log(1.0 / delta_round) / nr_eff)))
                    break

                spent += need
                n_played[i_fav] = nr
                still_active = []
                for j in active:
                    n_played[j] = nr
                    diffs = paired_all[j, :nr] - paired_all[i_fav, :nr]
                    arm_ucb_df[j] = min(arm_ucb_df[j], float(diffs.mean()) + _upper_margin_deterministic_n(diffs, delta_round))
                    sd_d = max(float(np.std(diffs, ddof=1)), 0.015)
                    arm_ucb_sg[j] = min(arm_ucb_sg[j], float(diffs.mean()) + sd_d * float(np.sqrt(2.0 * np.log(1.0 / delta_round) / nr)))
                    if float(diffs.mean()) > drop_mean_cut[nr]:
                        still_active.append(j)
                active = still_active

            c_eb2s = max(0.0, max(arm_ucb_df.values()) if arm_ucb_df else 0.0)
            c_sg2s = max(0.0, max(arm_ucb_sg.values()) if arm_ucb_sg else 0.0)
            cert_eb2s_hist[s, k] = c_eb2s
            cert_sg2s_hist[s, k] = c_sg2s
            valid_eb2s.append(true_loss <= c_eb2s + 1e-12)
            valid_sg2s.append(true_loss <= c_sg2s + 1e-12)

            psi, _ = _fit_psi(UA, CA, m_p40, free, psi, centered=True)

        # Refinement A test: level-shifted game (-0.28 offset) on 16 upper-region audits across unbiased random pool
        rng_a = np.random.default_rng(5000 + s)
        idx_a = rng_a.choice(top_half, size=16, replace=False)
        ya_shift = (_play_paired(U_a[idx_a], C_a[idx_a], _draw_seeds(rng_a, 40)) - 0.28).mean(axis=1)
        free_a = [0, 1, 2, 3]
        psi_unc, _ = _fit_psi(U_a[idx_a], C_a[idx_a], ya_shift, free_a, cg.PSI0.copy(), centered=False)
        psi_cen, _ = _fit_psi(U_a[idx_a], C_a[idx_a], ya_shift, free_a, cg.PSI0.copy(), centered=True)
        opt_s = float(jh_shift.max())
        gap_uncentered_shift.append(opt_s - float(jh_shift[int(np.argmax(cg.ja(U_a, C_a, psi_unc)))]))
        gap_centered_shift.append(opt_s - float(jh_shift[int(np.argmax(cg.ja(U_a, C_a, psi_cen)))]))

    # Refinement C test: Hybrid alarm (null false-alarm rate vs localized pocket detection, 200 Monte Carlo trials)
    null_alarms, global_only_pocket, hybrid_pocket = 0, 0, 0
    n_mc = 200
    for s in range(n_mc):
        rng_c = np.random.default_rng(8000 + s)
        N = 45
        z0 = rng_c.normal(0.0, 1.0, size=N)
        z0_c = z0 - z0.mean()
        r_glob = float(np.sum(z0_c ** 2) / (N - 1))
        thr_glob = float(chi2.ppf(1.0 - 0.05 / 3.0, N - 1) / (N - 1))
        thr_loc = float(norm.ppf(1.0 - 0.05 / (6.0 * N)))
        if r_glob > thr_glob or float(np.max(np.abs(z0_c))) > thr_loc:
            null_alarms += 1
        # Localized pocket: 1 audit out of 45 hits an unmodelled exploit (+4.8 sigma), 44 are noise
        zp = z0.copy()
        zp[0] += 4.8
        zp_c = zp - zp.mean()
        rg_p = float(np.sum(zp_c ** 2) / (N - 1))
        if rg_p > float(chi2.ppf(0.95, N - 1) / (N - 1)):
            global_only_pocket += 1
        if rg_p > thr_glob or float(np.max(np.abs(zp_c))) > thr_loc:
            hybrid_pocket += 1

    return {
        "seeds": seeds,
        "k_iter": k_iter,
        "refinement_A_level_shift": {
            "median_gap_uncentered": round(float(np.median(gap_uncentered_shift)), 4),
            "median_gap_centered": round(float(np.median(gap_centered_shift)), 4),
        },
        "refinement_B_certificates": {
            "hoeffding_end_median": round(float(np.median(cert_h_hist[:, -1])), 3),
            "paired_eb40_end_median": round(float(np.median(cert_eb40_hist[:, -1])), 3),
            "paired_all40_end_median": round(float(np.median(cert_all40_hist[:, -1])), 3),
            "valid_paired_all40": round(float(np.mean(valid_all40)), 4),
            "q50_paired_all40": np.median(cert_all40_hist, axis=0).round(4).tolist(),
            "twostage_eb_end_median": round(float(np.median(cert_eb2s_hist[:, -1])), 3),
            "twostage_sg_end_median": round(float(np.median(cert_sg2s_hist[:, -1])), 3),
            "actual_loss_end_median": round(float(np.median(loss_aud_hist[:, -1])), 4),
            "valid_hoeffding": round(float(np.mean(valid_h)), 4),
            "valid_paired_eb40": round(float(np.mean(valid_eb40)), 4),
            "valid_twostage_eb": round(float(np.mean(valid_eb2s)), 4),
            "valid_twostage_sg": round(float(np.mean(valid_sg2s)), 4),
            "q50_hoeffding": np.median(cert_h_hist, axis=0).round(4).tolist(),
            "q25_hoeffding": np.quantile(cert_h_hist, 0.25, axis=0).round(4).tolist(),
            "q75_hoeffding": np.quantile(cert_h_hist, 0.75, axis=0).round(4).tolist(),
            "q50_paired_eb40": np.median(cert_eb40_hist, axis=0).round(4).tolist(),
            "q50_twostage_eb": np.median(cert_eb2s_hist, axis=0).round(4).tolist(),
            "q25_twostage_eb": np.quantile(cert_eb2s_hist, 0.25, axis=0).round(4).tolist(),
            "q75_twostage_eb": np.quantile(cert_eb2s_hist, 0.75, axis=0).round(4).tolist(),
            "q50_twostage_sg": np.median(cert_sg2s_hist, axis=0).round(4).tolist(),
            "q25_twostage_sg": np.quantile(cert_sg2s_hist, 0.25, axis=0).round(4).tolist(),
            "q75_twostage_sg": np.quantile(cert_sg2s_hist, 0.75, axis=0).round(4).tolist(),
            "q50_loss": np.median(loss_aud_hist, axis=0).round(4).tolist(),
        },
        "refinement_C_hybrid_alarm": {
            "null_false_alarm_rate": round(null_alarms / n_mc, 3),
            "pocket_detected_global_only": round(global_only_pocket / n_mc, 3),
            "pocket_detected_hybrid": round(hybrid_pocket / n_mc, 3),
        },
    }


def main() -> int:
    rep = run_certificate_and_calibration_bench()
    os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)
    with open(OUT_PATH, "w", encoding="utf-8") as f:
        json.dump(rep, f, indent=2)
    print(json.dumps({k: v for k, v in rep.items() if not isinstance(v, dict) or "q50_hoeffding" not in v}, indent=2))
    print("Refinement B summary:", {k: v for k, v in rep["refinement_B_certificates"].items() if not k.startswith("q")})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
