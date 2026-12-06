"""Short end-to-end smoke benchmark of CEMOptimizer on the real HOI4 Engine via checkpoint (1936-01-01 -> 1936-03-01).

This script is strictly a diagnostic integration & speed benchmark (not a 1948 campaign policy).
Run from sim/:
    python tools/benchmark_optimizer_smoke.py
"""
import datetime as dt
import json
import multiprocessing
import os
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from hoi.ai import AI
from hoi.engine import Engine
from hoi.optimizer import CEMOptimizer, compact_german_space, load_checkpoint, save_checkpoint
from hoi.player import Player
from hoi.repro import pin
from hoi.setup import new_world
from hoi.world import Settings


def _short_diagnostic_run(args):
    strategy, seed, end, historical = args[:4]
    checkpoint_path = args[4] if len(args) > 4 else None
    if checkpoint_path is not None:
        engine = load_checkpoint(checkpoint_path, strategy=strategy)
        w = engine.w
    else:
        w = new_world(Settings(seed=seed, historical=historical, player="GER"), journal=False)
        ai = AI(w)
        engine = Engine(w, ai, {"GER": Player(ai, strategy)})
        engine.start()
    engine.run_until(end)
    ger = w.countries["GER"]
    eco = ger.eco or {}
    return dict(
        seed=seed,
        end=str(end),
        civ=eco.get("civ", 0),
        mil=eco.get("mil", 0),
        consumer=eco.get("consumer", 0),
        free=eco.get("free", 0),
        equipment_total=sum(ger.equipment.values()),
        focuses=len([d for d in ger.done.values() if d.year > 1935]),
    )


def _diagnostic_score(results):
    n = len(results)
    return (
        sum(r["civ"] + r["mil"] for r in results) / n,
        sum(r["free"] for r in results) / n,
        sum(r["equipment_total"] for r in results) / n,
    )


def main():
    pin()
    t0 = time.perf_counter()
    end = dt.date(1936, 3, 1)
    space = compact_german_space()
    cem = CEMOptimizer(space, pop_size=3, generations=2, elite_frac=0.5, seed=3)
    with tempfile.TemporaryDirectory() as tmp:
        ckpt = os.path.join(tmp, "start_1936.ckpt")
        w0 = new_world(Settings(seed=1, historical=True, player="GER"), journal=False)
        ai0 = AI(w0)
        e0 = Engine(w0, ai0, {"GER": Player(ai0)})
        e0.start()
        save_checkpoint(e0, ckpt)
        with multiprocessing.Pool(2) as pool:
            res = cem.optimize(
                seeds=(1,),
                end=end,
                historical=True,
                runner=_short_diagnostic_run,
                score_fn=_diagnostic_score,
                pool=pool,
                checkpoint=ckpt,
            )
    elapsed = time.perf_counter() - t0
    out_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "output")
    os.makedirs(out_dir, exist_ok=True)
    out_path = os.path.join(out_dir, "benchmark_cem_smoke.json")
    payload = dict(
        status="short_diagnostic_smoke_only_not_1948_policy",
        horizon=str(end),
        used_checkpoint=True,
        elapsed_seconds=round(elapsed, 3),
        evaluations=res["evaluations"],
        best_score=list(res["score"]),
        best_strategy=res["best"],
        convergence_history=res["convergence_history"],
    )
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, ensure_ascii=False, indent=2)
    print(f"Smoke CEM finished in {elapsed:.2f}s ({res['evaluations']} sims): score={res['score']}", flush=True)


if __name__ == "__main__":
    main()
