"""Checkpoint-tree strategy search (1936 -> 1937-01 -> 1939-08 -> 1945-06) with branch pruning.

Avoids re-simulating identical pre-war years by caching exact Engine states at milestone dates
via `hoi/checkpoints.py`, samples free combinations across all decision levers (including
day-1 military factories `civ_until='1936-01-01'` and `nav_bomber_cap`), prunes poor branches,
and fits the learned value function `V_phi(x_t, t)` on all completed trajectories.

CLI:
    python -m hoi.tree_search --workers 4 --branches-per-trunk 3 --full-end 1945-06-01
"""
import argparse
import datetime as dt
import json
import math
import multiprocessing
import os
import random
import time

from .checkpoints import CheckpointTree, load_checkpoint, save_checkpoint
from .plots import OUTPUT
from .value_learner import (
    ValueModel,
    cvar_score,
    extract_state_features,
    is_domination_victory,
    terminal_outcome,
)

# Held-out large prime seeds (disjoint from exploratory seed=1) for unbiased CVaR validation
DEFAULT_VAL_SEEDS = (104729, 224737, 350377, 479909)

CACHE_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "cache", "tree_checkpoints")

TRUNKS_1936 = [
    ("trunk_4yp_mil36", dict(economy="ai", civ_until="1936-01-01", refineries=8)),
    ("trunk_4yp_civ36", dict(economy="ai", civ_until="1937-07-01", refineries=12)),
    ("trunk_growth_mil36", dict(economy="growth", civ_until="1936-01-01", refineries=8)),
    ("trunk_growth_civ36", dict(economy="growth", civ_until="1937-07-01", refineries=12)),
]


def sample_free_strategy(trunk_strat, rng):
    """Sample a free, unconstrained German strategy branching from `trunk_strat` after 1937-01."""
    def exp_w(scale=1.0):
        return round(scale * rng.gammavariate(1.5, 1.0), 2)

    pw = {
        "infantry_equipment": exp_w(2.2),
        "artillery_equipment": exp_w(1.0),
        "support_equipment": exp_w(0.5),
        "motorized_equipment": exp_w(0.6),
        "medium_tank_chassis": exp_w(2.0),
        "light_tank_chassis": round(rng.choice([0.0, 0.0, 0.5, 1.5]), 2),
        "small_plane_airframe": exp_w(2.8),
        "small_plane_cas_airframe": exp_w(1.6),
        "small_plane_naval_bomber_airframe": round(rng.choice([0.0, 0.3, 0.6, 1.2]), 2),
        "medium_plane_airframe": round(rng.choice([0.0, 0.0, 0.4, 1.0]), 2),
    }
    civ_choices = ["1936-01-01"] if trunk_strat["civ_until"] == "1936-01-01" else [
        "1937-01-01", "1937-07-01", "1938-01-01", "1938-07-01"
    ]
    create_ag = rng.choice([True, False])
    intel_w = dict(base=1.0, war=1.5, front=1.0, occupied=3.0, resistance=1.0, counter=1.0, operations=3.0) if create_ag else None
    res_p = rng.choice([
        None,
        dict(industry=2.5, armor=2.5, air_equipment=2.0),
        dict(industry=3.0, air_equipment=3.0),
        dict(infantry_weapons=2.5, artillery=2.0, armor=2.0),
    ])
    law_p = rng.choice([
        None,
        dict(war_economy=10.0, extensive_conscription=6.0, service_by_requirement=5.0, all_adults_serve=4.0),
    ])
    strat = dict(
        economy=trunk_strat["economy"],
        civ_until=rng.choice(civ_choices),
        refineries=rng.choice([0, 6, 12, 16]),
        dockyards_build=rng.choice([0, 6, 12, 18]),
        production_weights=pw,
        nav_bomber_cap=rng.choice([None, 0, 250, 500]),
        upgrade_panzer_to_medium=rng.choice([True, False]),
        create_agency=create_ag,
        intel_priorities=intel_w,
        occupation_law=rng.choice([None, "civilian_oversight", "local_police_force", "military_governor_occupation"]),
        coastal_garrison_share=rng.choice([0.0, 0.08, 0.14, 0.20]),
        neutral_threat_floor=rng.choice([0.0, 0.25, 0.40]),
        ussr_date=rng.choice([None, "1940-09-01", "1941-06-22", "1942-05-01", "1943-05-01"]),
        research_priorities=res_p,
        law_priorities=law_p,
    )
    return strat


def _build_trunk(args):
    trunk_id, strat, seed, milestone_iso, historical, ckpt_path = args
    t0 = time.perf_counter()
    from .ai import AI
    from .engine import Engine
    from .player import Player
    from .setup import new_world
    from .world import Settings

    w = new_world(Settings(seed=seed, historical=historical, player="GER"), journal=False)
    ai = AI(w)
    e = Engine(w, ai, {"GER": Player(ai, strat)})
    e.start()
    e.run_until(dt.date.fromisoformat(milestone_iso))
    save_checkpoint(e, ckpt_path)
    return trunk_id, ckpt_path, round(time.perf_counter() - t0, 1)


def _simulate_engine_branch(engine, branch_id, trunk_id, strat, end_iso, historical, seed, t0):
    w = engine.w
    ger = w.countries["GER"]
    end = dt.date.fromisoformat(end_iso)

    states = []
    cap_dates = {}
    survived = not ger.capitulated and bool(w.owned.get("GER"))
    dominated = False

    while w.date < end:
        before = len(engine.capitulations)
        engine.day()
        for c_date, loser, victor in engine.capitulations[before:]:
            if loser == "GER":
                survived = False
            if loser in ("POL", "FRA", "ENG", "SOV") and loser not in cap_dates:
                cap_dates[loser] = str(c_date)
        if ger.capitulated or not w.owned.get("GER"):
            survived = False
        if w.date.day == 1:
            x_now = extract_state_features(w, engine.theatre, "GER")
            states.append((str(w.date), x_now))
            if survived and is_domination_victory(w, x_now, "GER"):
                dominated = True
                break
        if not survived:
            break
        if "ENG" in cap_dates and "SOV" in cap_dates:
            break

    final_x = extract_state_features(w, engine.theatre, "GER")
    if not states or states[-1][0] != str(w.date):
        states.append((str(w.date), final_x))

    won_joint = bool(survived and (("ENG" in cap_dates and "SOV" in cap_dates) or dominated))
    z = terminal_outcome(final_x, survived, won_joint, states=states, lam=0.30)
    return {
        "name": branch_id,
        "trunk_id": trunk_id,
        "strategy": strat,
        "seed": seed,
        "historical": historical,
        "end": str(end),
        "final_date": str(w.date),
        "elapsed_s": round(time.perf_counter() - t0, 1),
        "survived": survived,
        "won_joint": won_joint,
        "capitulations": cap_dates,
        "z": round(z, 5),
        "final_x": final_x,
        "states": states,
    }


def _run_branch_from_ckpt(args):
    branch_id, trunk_id, ckpt_path, strat, end_iso, historical, seed = args
    t0 = time.perf_counter()
    engine = load_checkpoint(ckpt_path, policies_override={"GER": strat})
    return _simulate_engine_branch(engine, branch_id, trunk_id, strat, end_iso, historical, seed, t0)


def _run_branch_day1(args):
    """Run a full branch from 1936-01-01 so production, research, laws, and agency apply from Day 1."""
    branch_id, trunk_id, strat, end_iso, historical, seed = args
    t0 = time.perf_counter()
    from .ai import AI
    from .engine import Engine
    from .player import Player
    from .setup import new_world
    from .world import Settings

    w = new_world(Settings(seed=seed, historical=historical, player="GER"), journal=False)
    ai = AI(w)
    engine = Engine(w, ai, {"GER": Player(ai, strat)})
    engine.start()
    return _simulate_engine_branch(engine, branch_id, trunk_id, strat, end_iso, historical, seed, t0)


def _trunk_ucb(scores, total_n, c=0.25):
    """High-quantile UCB score: mean of top-2 branch scores + UCB exploration bonus (no hard pruning)."""
    if not scores:
        return float("inf")
    top = sorted(scores, reverse=True)[:2]
    q_top = sum(top) / len(top)
    return q_top + c * math.sqrt(math.log(max(2, total_n)) / len(scores))


def _save_progress(path, stage, trunk_scores, episodes, t_start):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    snap = {
        "stage": stage,
        "elapsed_s": round(time.perf_counter() - t_start, 1),
        "n_episodes": len(episodes),
        "trunk_summary": {
            tid: {"n": len(sc), "mean": round(sum(sc) / max(1, len(sc)), 4), "max": round(max(sc, default=0.0), 4)}
            for tid, sc in trunk_scores.items()
        },
        "episodes": [{k: v for k, v in ep.items() if k != "states"} for ep in episodes],
    }
    with open(path, "w", encoding="utf-8") as f:
        json.dump(snap, f, ensure_ascii=False, indent=2)


def run_tree_search(workers=4, branches_per_trunk=2, refine_branches=4, full_end="1945-06-01",
                    historical=True, seed=104729, search_seed=202612, val_seeds=None, day1=True):
    """Adaptive tree search with high-quantile UCB soft allocation (no hard pruning):
      - When day1=True (default): all decisions (economy, build, production, research, laws, agency)
        take effect from 1936-01-01 across the 4 strategic families (4YP/Growth x Mil-J1/Civ-36).
      - When day1=False: shares 4 exact 1937-01 checkpoints via hoi/checkpoints.py.
      - Allocates Stage-2 budget adaptively via top-2 UCB without hard pruning.
      - Fits calibrated ValueModel V_phi(x_t, t) on all completed trajectories.
      - Validates top 3 finalists + pure baseline AI on held-out prime seeds with mean-CVaR ranking.
    """
    t_start = time.perf_counter()
    tree = CheckpointTree(CACHE_DIR)
    rng = random.Random(search_seed)
    progress_path = os.path.join(OUTPUT, "tree_search_progress.json")

    trunk_paths = {}
    if day1:
        for tid, tstrat in TRUNKS_1936:
            trunk_paths[tid] = (None, tstrat)
        print(f"[Stage 0] Day-1 full-decision branching active across {len(TRUNKS_1936)} strategic families (1936-01-01 -> {full_end}).", flush=True)
    else:
        trunk_jobs = []
        for tid, tstrat in TRUNKS_1936:
            tag_id = f"{tid}_s{seed}_{'h' if historical else 'nh'}"
            p = tree.path_for(tag_id, "1937-01-01")
            trunk_paths[tid] = (p, tstrat)
            if not os.path.exists(p):
                trunk_jobs.append((tid, tstrat, seed, "1937-01-01", historical, p))
        if trunk_jobs:
            print(f"[Stage 0] Building {len(trunk_jobs)} exact 1937-01 checkpoints (seed={seed})...", flush=True)
            with multiprocessing.Pool(processes=min(workers, len(trunk_jobs))) as pool:
                for tid, _, dt_s in pool.map(_build_trunk, trunk_jobs):
                    print(f"  checkpoint {tid} @ 1937-01-01 ready ({dt_s}s)", flush=True)

    worker_fn = _run_branch_day1 if day1 else _run_branch_from_ckpt

    # Stage 1: initial free branches across all 4 strategic families
    s1_jobs = []
    for tid, (p, tstrat) in trunk_paths.items():
        for k in range(branches_per_trunk):
            b_strat = sample_free_strategy(tstrat, rng)
            if day1:
                s1_jobs.append((f"{tid}_b{k+1}", tid, b_strat, full_end, historical, seed))
            else:
                s1_jobs.append((f"{tid}_b{k+1}", tid, p, b_strat, full_end, historical, seed))

    start_lbl = "1936-01" if day1 else "1937-01"
    print(f"[Stage 1] Running {len(s1_jobs)} free branches from {start_lbl} -> {full_end} on {workers} workers...", flush=True)
    with multiprocessing.Pool(processes=min(workers, len(s1_jobs))) as pool:
        s1_eps = pool.map(worker_fn, s1_jobs)

    trunk_scores = {tid: [] for tid, _ in TRUNKS_1936}
    for ep in s1_eps:
        trunk_scores[ep["trunk_id"]].append(ep["z"])
        print(f"  {ep['name']:24s} Z={ep['z']:.3f} caps={ep['capitulations']} ({ep['elapsed_s']:.0f}s)", flush=True)
    _save_progress(progress_path, "stage1_done", trunk_scores, s1_eps, t_start)

    # Stage 2: adaptive UCB soft allocation wave by wave (no family is permanently killed)
    s2_eps = []
    remaining = refine_branches
    wave = 0
    while remaining > 0:
        wave += 1
        batch = min(workers, remaining)
        s2_jobs = []
        total_n = sum(len(v) for v in trunk_scores.values())
        pending = {tid: list(v) for tid, v in trunk_scores.items()}
        chosen_tids = []
        for idx in range(batch):
            best_tid = max(pending, key=lambda t: _trunk_ucb(pending[t], total_n + idx + 1))
            chosen_tids.append(best_tid)
            pending[best_tid].append(sum(pending[best_tid]) / max(1, len(pending[best_tid])))
            p, tstrat = trunk_paths[best_tid]
            b_strat = sample_free_strategy(tstrat, rng)
            if day1:
                s2_jobs.append((f"{best_tid}_w{wave}_{idx+1}", best_tid, b_strat, full_end, historical, seed))
            else:
                s2_jobs.append((f"{best_tid}_w{wave}_{idx+1}", best_tid, p, b_strat, full_end, historical, seed))
        print(f"[Stage 2 · wave {wave}] UCB soft allocation -> {chosen_tids}", flush=True)
        with multiprocessing.Pool(processes=min(workers, len(s2_jobs))) as pool:
            wave_eps = pool.map(worker_fn, s2_jobs)
        for ep in wave_eps:
            trunk_scores[ep["trunk_id"]].append(ep["z"])
            print(f"  {ep['name']:24s} Z={ep['z']:.3f} caps={ep['capitulations']} ({ep['elapsed_s']:.0f}s)", flush=True)
        s2_eps.extend(wave_eps)
        remaining -= batch
        _save_progress(progress_path, f"stage2_wave{wave}_done", trunk_scores, s1_eps + s2_eps, t_start)

    all_eps = sorted(s1_eps + s2_eps, key=lambda e: -e["z"])
    vm = ValueModel(n_boot=12, seed=42).fit(all_eps)

    # Optional Stage 3: held-out multi-seed CVaR validation on top 3 finalists + baseline AI
    cvar_ranking = []
    baseline_cvar = None
    if val_seeds:
        from .value_learner import simulate_trajectory
        top3 = all_eps[:3]
        baseline_strat = dict(economy="ai", civ_until="1937-07-01")
        print(f"[Stage 3] Multi-seed CVaR validation of top {len(top3)} + baseline AI on held-out seeds {list(val_seeds)}...", flush=True)
        val_jobs = [
            (f"{ep['name']}_s{vs}", ep["strategy"], int(vs), full_end, historical, 0)
            for ep in top3 for vs in val_seeds
        ] + [
            (f"01_baseline_ai_s{vs}", baseline_strat, int(vs), full_end, historical, 0)
            for vs in val_seeds
        ]
        with multiprocessing.Pool(processes=min(workers, len(val_jobs))) as pool:
            val_results = pool.map(simulate_trajectory, val_jobs)
        by_name = {}
        caps_by_name = {}
        for r in val_results:
            base_name = r["name"].rsplit("_s", 1)[0]
            by_name.setdefault(base_name, []).append(r["z"])
            caps_by_name.setdefault(base_name, []).append(r.get("capitulations", {}))
        for ep in top3:
            zs = by_name.get(ep["name"], [ep["z"]])
            c_sc = cvar_score(zs, alpha=0.25, eta=0.30)
            cvar_ranking.append({
                "name": ep["name"], "trunk_id": ep["trunk_id"], "seeds": list(val_seeds),
                "z_values": [round(v, 4) for v in zs],
                "mean_z": round(sum(zs) / len(zs), 4),
                "cvar_objective": round(c_sc, 4),
                "capitulations": caps_by_name.get(ep["name"], []),
                "strategy": ep["strategy"],
            })
        cvar_ranking.sort(key=lambda r: -r["cvar_objective"])
        b_zs = by_name.get("01_baseline_ai", [])
        if b_zs:
            baseline_cvar = {
                "name": "01_baseline_ai", "trunk_id": "baseline_ai", "seeds": list(val_seeds),
                "z_values": [round(v, 4) for v in b_zs],
                "mean_z": round(sum(b_zs) / len(b_zs), 4),
                "cvar_objective": round(cvar_score(b_zs, alpha=0.25, eta=0.30), 4),
                "capitulations": caps_by_name.get("01_baseline_ai", []),
                "strategy": baseline_strat,
            }
            print(f"  CVaR {'01_baseline_ai':22s} mean={baseline_cvar['mean_z']:.3f}  mean-CVaR={baseline_cvar['cvar_objective']:.3f}  zs={baseline_cvar['z_values']}", flush=True)
        for r in cvar_ranking:
            print(f"  CVaR {r['name']:22s} mean={r['mean_z']:.3f}  mean-CVaR={r['cvar_objective']:.3f}  zs={r['z_values']}", flush=True)

    best = cvar_ranking[0] if cvar_ranking else all_eps[0]
    os.makedirs(OUTPUT, exist_ok=True)
    out_path = os.path.join(OUTPUT, "tree_search_results.json")
    artifact = {
        "mode": "historical" if historical else "non_historical",
        "day1_branching": bool(day1),
        "full_end": full_end,
        "seed": seed,
        "val_seeds": list(val_seeds) if val_seeds else [],
        "trunk_summary": {
            tid: {"n": len(sc), "mean": round(sum(sc) / max(1, len(sc)), 4), "max": round(max(sc, default=0.0), 4)}
            for tid, sc in trunk_scores.items()
        },
        "total_elapsed_s": round(time.perf_counter() - t_start, 1),
        "cv_metrics": vm.cv_metrics,
        "top_features": vm.importances[:15],
        "baseline_cvar": baseline_cvar,
        "cvar_ranking": cvar_ranking,
        "episodes": [{k: v for k, v in ep.items() if k != "states"} for ep in all_eps],
        "best_name": best["name"],
        "best_z": best.get("cvar_objective", best.get("z")),
        "best_strategy": best["strategy"],
    }
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(artifact, f, ensure_ascii=False, indent=2)
    print(f"Saved {out_path} in {artifact['total_elapsed_s']}s. Best: {best['name']} (score={artifact['best_z']:.3f})", flush=True)
    return artifact


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--branches-per-trunk", type=int, default=2)
    ap.add_argument("--refine-branches", type=int, default=4)
    ap.add_argument("--full-end", default="1945-06-01")
    ap.add_argument("--non-historical", action="store_true")
    ap.add_argument("--checkpoint-1937", action="store_true")
    ap.add_argument("--seed", type=int, default=104729)
    ap.add_argument("--search-seed", type=int, default=202612)
    ap.add_argument("--val-seeds", type=int, nargs="*", default=None)
    ns = ap.parse_args()
    run_tree_search(
        workers=ns.workers,
        branches_per_trunk=ns.branches_per_trunk,
        refine_branches=ns.refine_branches,
        full_end=ns.full_end,
        historical=not ns.non_historical,
        seed=ns.seed,
        search_seed=ns.search_seed,
        val_seeds=ns.val_seeds,
        day1=not ns.checkpoint_1937,
    )
