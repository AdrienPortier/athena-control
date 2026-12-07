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
import multiprocessing
import os
import random
import time

from .checkpoints import CheckpointTree, load_checkpoint, save_checkpoint
from .plots import OUTPUT
from .value_learner import (
    ValueModel,
    extract_state_features,
    is_domination_victory,
    terminal_outcome,
)

CACHE_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "cache", "tree_checkpoints")

TRUNKS_1936 = [
    ("trunk_4yp_mil36", dict(economy="ai", civ_until="1936-01-01", refineries=8)),
    ("trunk_4yp_civ36", dict(economy="ai", civ_until="1937-07-01", refineries=12)),
    ("trunk_growth_mil36", dict(economy="growth", civ_until="1936-01-01", refineries=8)),
    ("trunk_growth_civ36", dict(economy="growth", civ_until="1937-07-01", refineries=12)),
]


def sample_free_strategy(trunk_strat, rng):
    """Sample a free, unconstrained German strategy branching from `trunk_strat` after 1937-01."""
    # Free Dirichlet-like production mix (zero medium bombers and light tanks by default, or small chance)
    def exp_w(scale=1.0):
        return round(scale * rng.gammavariate(1.5, 1.0), 2)

    pw = {
        "infantry_equipment": exp_w(2.2),
        "artillery_equipment": exp_w(1.0),
        "support_equipment": exp_w(0.5),
        "motorized_equipment": exp_w(0.6),
        "medium_tank_chassis": exp_w(2.0),
        "light_tank_chassis": 0.0,
        "small_plane_airframe": exp_w(2.8),
        "small_plane_cas_airframe": exp_w(1.6),
        "small_plane_naval_bomber_airframe": round(rng.choice([0.0, 0.3, 0.6, 1.2]), 2),
        "medium_plane_airframe": 0.0,
    }
    civ_choices = ["1936-01-01"] if trunk_strat["civ_until"] == "1936-01-01" else [
        "1937-01-01", "1937-07-01", "1938-01-01", "1938-07-01"
    ]
    create_ag = rng.choice([True, False])
    intel_w = dict(base=1.0, war=1.5, front=1.0, occupied=3.0, resistance=1.0, counter=1.0, operations=3.0) if create_ag else None
    strat = dict(
        economy=trunk_strat["economy"],
        civ_until=rng.choice(civ_choices),
        refineries=rng.choice([0, 6, 12, 16]),
        dockyards_build=rng.choice([0, 6, 12, 18]),
        production_weights=pw,
        nav_bomber_cap=rng.choice([None, 0, 250, 500]),
        upgrade_panzer_to_medium=True,
        create_agency=create_ag,
        intel_priorities=intel_w,
        occupation_law=rng.choice(["civilian_oversight", "local_police_force", "military_governor_occupation"]),
        coastal_garrison_share=rng.choice([0.0, 0.08, 0.14, 0.20]),
        neutral_threat_floor=rng.choice([0.0, 0.25, 0.40]),
        ussr_date=rng.choice([None, "1940-09-01", "1941-06-22", "1942-05-01", "1943-05-01"]),
        research_priorities=dict(industry=2.5, armor=2.5, air_equipment=2.0),
        law_priorities=dict(war_economy=10.0, extensive_conscription=5.0),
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


def _run_branch_from_ckpt(args):
    branch_id, trunk_id, ckpt_path, strat, end_iso, historical, seed = args
    t0 = time.perf_counter()
    end = dt.date.fromisoformat(end_iso)
    engine = load_checkpoint(ckpt_path, policies_override={"GER": strat})
    w = engine.w
    ger = w.countries["GER"]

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


def run_tree_search(workers=4, branches_per_trunk=2, refine_branches=4, full_end="1945-06-01",
                    historical=True, seed=1, search_seed=42):
    """Two-stage checkpoint-tree search:
      1. Build 4 exact 1937-01 trunks (incl. day-1 military factories).
      2. Sample free branches from each trunk -> prune weak trunks -> expand top 2 trunks.
      3. Fit calibrated ValueModel V_phi(x_t, t) on all completed trajectories.
    """
    t_start = time.perf_counter()
    tree = CheckpointTree(CACHE_DIR)
    rng = random.Random(search_seed)

    # Stage 0: build/reuse 1937-01 trunks
    trunk_jobs = []
    trunk_paths = {}
    for tid, tstrat in TRUNKS_1936:
        tag_id = f"{tid}_s{seed}_{'h' if historical else 'nh'}"
        p = tree.path_for(tag_id, "1937-01-01")
        trunk_paths[tid] = (p, tstrat)
        if not os.path.exists(p):
            trunk_jobs.append((tid, tstrat, seed, "1937-01-01", historical, p))
    if trunk_jobs:
        print(f"[Stage 0] Building {len(trunk_jobs)} exact 1937-01 checkpoints...", flush=True)
        with multiprocessing.Pool(processes=min(workers, len(trunk_jobs))) as pool:
            for tid, _, dt_s in pool.map(_build_trunk, trunk_jobs):
                print(f"  checkpoint {tid} @ 1937-01-01 ready ({dt_s}s)", flush=True)

    # Stage 1: sample free branches from every 1937-01 trunk
    s1_jobs = []
    for tid, (p, tstrat) in trunk_paths.items():
        for k in range(branches_per_trunk):
            b_strat = sample_free_strategy(tstrat, rng)
            s1_jobs.append((f"{tid}_b{k+1}", tid, p, b_strat, full_end, historical, seed))

    print(f"[Stage 1] Running {len(s1_jobs)} free branches from 1937-01 -> {full_end} on {workers} workers...", flush=True)
    with multiprocessing.Pool(processes=min(workers, len(s1_jobs))) as pool:
        s1_eps = pool.map(_run_branch_from_ckpt, s1_jobs)

    # Rank trunks and prune weak ones
    trunk_scores = {}
    for ep in s1_eps:
        trunk_scores.setdefault(ep["trunk_id"], []).append(ep["z"])
        print(f"  {ep['name']:24s} Z={ep['z']:.3f} caps={ep['capitulations']} ({ep['elapsed_s']:.0f}s)", flush=True)

    ranked_trunks = sorted(trunk_scores.items(), key=lambda kv: -(sum(kv[1]) / len(kv[1])))
    kept = [tid for tid, _ in ranked_trunks[:2]]
    pruned = [tid for tid, _ in ranked_trunks[2:]]
    print(f"[Pruning] Kept top 2 trunks: {kept} | Pruned weak trunks: {pruned}", flush=True)

    # Stage 2: expand only the surviving top 2 trunks with fresh free samples
    s2_eps = []
    if refine_branches > 0:
        s2_jobs = []
        for idx in range(refine_branches):
            tid = kept[idx % len(kept)]
            p, tstrat = trunk_paths[tid]
            b_strat = sample_free_strategy(tstrat, rng)
            s2_jobs.append((f"{tid}_r{idx+1}", tid, p, b_strat, full_end, historical, seed))
        print(f"[Stage 2] Expanding {len(s2_jobs)} branches on surviving trunks {kept}...", flush=True)
        with multiprocessing.Pool(processes=min(workers, len(s2_jobs))) as pool:
            s2_eps = pool.map(_run_branch_from_ckpt, s2_jobs)
        for ep in s2_eps:
            print(f"  {ep['name']:24s} Z={ep['z']:.3f} caps={ep['capitulations']} ({ep['elapsed_s']:.0f}s)", flush=True)

    all_eps = sorted(s1_eps + s2_eps, key=lambda e: -e["z"])
    vm = ValueModel(n_boot=12, seed=42).fit(all_eps)
    best = all_eps[0]

    os.makedirs(OUTPUT, exist_ok=True)
    out_path = os.path.join(OUTPUT, "tree_search_results.json")
    artifact = {
        "mode": "historical" if historical else "non_historical",
        "full_end": full_end,
        "seed": seed,
        "kept_trunks": kept,
        "pruned_trunks": pruned,
        "total_elapsed_s": round(time.perf_counter() - t_start, 1),
        "cv_metrics": vm.cv_metrics,
        "top_features": vm.importances[:15],
        "episodes": [{k: v for k, v in ep.items() if k != "states"} for ep in all_eps],
        "best_name": best["name"],
        "best_z": best["z"],
        "best_strategy": best["strategy"],
    }
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(artifact, f, ensure_ascii=False, indent=2)
    print(f"Saved {out_path} in {artifact['total_elapsed_s']}s. Best: {best['name']} (Z={best['z']:.3f})", flush=True)
    return artifact


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--branches-per-trunk", type=int, default=2)
    ap.add_argument("--refine-branches", type=int, default=4)
    ap.add_argument("--full-end", default="1945-06-01")
    ap.add_argument("--non-historical", action="store_true")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--search-seed", type=int, default=42)
    ns = ap.parse_args()
    run_tree_search(
        workers=ns.workers,
        branches_per_trunk=ns.branches_per_trunk,
        refine_branches=ns.refine_branches,
        full_end=ns.full_end,
        historical=not ns.non_historical,
        seed=ns.seed,
        search_seed=ns.search_seed,
    )
