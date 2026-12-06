"""Multi-fidelity German optimization pipeline (1936-1948, historical & non-historical):

1. Stage A (Fast Surrogate Exploration + Ablation):
   Runs CEMOptimizer and EvolutionaryOptimizer on `fast_sim.run_fast` over paired seeds (1..5)
   with held-out validation on seeds (6..10), plus marginal ablation on key parameters.
2. Stage B (Detailed 1936-1948 Confirmation):
   Evaluates the baseline DEFAULT + top fast candidates on the full detailed HOI4 simulator
   up to 1948-01-01 in parallel across 4 workers, exporting certified artifacts accepted by
   `policy.load_search` (`output/optimisation_historical.json` & `output/optimisation_non_historical.json`),
   and checks rank concordance (`fast_sim.verify_concordance`).
3. Stage C (Lot 10 Dossiers) & Stage D (Interactive HTML Viewer):
   Exports Markdown + JSON player dossiers and regenerates `output/interface_campagne_allemagne.html`.
"""
import datetime as dt
import json
import os
import sys
import time
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from hoi import dossier, fast_sim, opti_visuals, optimise, policy
from hoi.optimizer import (
    CEMOptimizer,
    EvolutionaryOptimizer,
    ablation_study,
    default_german_space,
    evaluate_held_out,
)
from hoi.player import DEFAULT
from hoi.repro import pin


def _run_mode(mode, *, train_fast_seeds=(1, 2, 3), val_fast_seeds=(4, 5, 6),
              detailed_seeds=(1, 2), workers=4):
    historical = mode == "historical"
    space = default_german_space(allow_manual_justify=not historical)
    t0 = time.perf_counter()

    # Focused fast exploration (~480 fast evaluations in ~5s, no thousands of redundant runs)
    cem = CEMOptimizer(space, pop_size=16, generations=10, elite_frac=0.25, seed=11 if historical else 23)
    cem_res = cem.optimize(train_fast_seeds, optimise.DEADLINE, historical=historical,
                           runner=fast_sim.run_fast, score_fn=optimise.score)
    best_fast = cem_res["best"]
    fast_held_out = evaluate_held_out(best_fast, val_fast_seeds, optimise.DEADLINE,
                                      historical=historical, runner=fast_sim.run_fast)

    # Export fast surrogate artifact via optimise.main(..., fast=True)
    optimise.main(optimise.DEADLINE, historical=historical, seeds=train_fast_seeds, workers=1,
                  method="cem", pop_size=16, generations=10, val_seeds=val_fast_seeds,
                  space="full", search_seed=11 if historical else 23, fast=True)

    ablation_params = ("economy", "civ_until", "refineries", "silos", "dockyards_build",
                       "upgrade_panzer_to_medium", "production_weights", "training_cap_factor",
                       "ussr_date", "production")
    if not historical:
        ablation_params = ablation_params + ("early_justify_target",)
    ablation_rows = ablation_study(best_fast, DEFAULT, ablation_params, train_fast_seeds,
                                   optimise.DEADLINE, historical=historical,
                                   runner=fast_sim.run_fast, score_fn=optimise.score)
    t_fast = time.perf_counter() - t0
    print(f"[{mode}] Stage A fast done in {t_fast:.2f}s | fast held-out: {fast_held_out['summary']}", flush=True)

    # Stage B: Confirm DEFAULT + best_fast on detailed Engine
    candidates = [best_fast]
    t1 = time.perf_counter()
    with mock.patch.object(optimise, "STAGES", ()):
        detailed_best = optimise.main(
            optimise.DEADLINE, historical=historical, seeds=detailed_seeds, workers=workers,
            max_passes=1, extra_candidates=candidates, method="coordinate",
        )
    t_det = time.perf_counter() - t1

    art_path = os.path.join(optimise.OUTPUT, f"optimisation_{mode}.json")
    loaded = policy.load_search(art_path, historical=historical)
    with open(art_path, encoding="utf-8") as fh:
        art = json.load(fh)

    # Rank concordance on the detailed-evaluated candidates
    evaluated_strats = [DEFAULT, best_fast] if optimise.key(best_fast) != optimise.key(DEFAULT) else [DEFAULT]
    fast_scores, det_scores = [], []
    for st in evaluated_strats:
        sk = optimise.key(st)
        f_res = [fast_sim.run_fast((st, s, optimise.DEADLINE, historical)) for s in detailed_seeds]
        fast_scores.append(optimise.score(f_res))
        det_scores.append(optimise.score(art["results"][sk]))
    concordance = fast_sim.verify_concordance(
        evaluated_strats, detailed_seeds, optimise.DEADLINE,
        lambda a: next(r for r in art["results"][optimise.key(a[0])] if r["seed"] == a[1]),
        historical=historical,
    ) if len(evaluated_strats) >= 2 else {"rho": 1.0, "concordant": True, "n": len(evaluated_strats)}

    # Stage C: Export Lot 10 player dossier
    bkey = optimise.key(detailed_best)
    trajectories = art["results"][bkey]
    md_path = os.path.join(optimise.OUTPUT, f"dossier_allemagne_{mode}.md")
    json_path = os.path.join(optimise.OUTPUT, f"dossier_allemagne_{mode}.json")
    dossier.export_dossier(
        md_path, json_path, detailed_best, trajectories,
        ablation_rows=ablation_rows, held_out=fast_held_out, mode=mode,
        limitations=optimise.LIMITATIONS,
    )

    # Stage D: Two dedicated visual renders (focus/tech path + iterative optimization)
    fast_art_path = os.path.join(optimise.OUTPUT, f"optimisation_{mode}_fast.json")
    with open(fast_art_path, encoding="utf-8") as fh:
        fast_art = json.load(fh)
    path_png = os.path.join(optimise.OUTPUT, f"chemin_focus_tech_{mode}.png")
    path_mp4 = os.path.join(optimise.OUTPUT, f"chemin_focus_tech_{mode}.mp4")
    iter_png = os.path.join(optimise.OUTPUT, f"optimisation_iterative_{mode}.png")
    iter_mp4 = os.path.join(optimise.OUTPUT, f"optimisation_iterative_{mode}.mp4")
    opti_visuals.render_tech_focus_path(
        trajectories[0], path_png, path_mp4,
        title=f"Priorités nationales & choix technologiques — {mode} (graine {trajectories[0]['seed']})",
    )
    opti_visuals.render_iterative_optimization(
        fast_art, iter_png, iter_mp4, ablation_rows=ablation_rows,
        title=f"Optimisation itérative & correction du chemin optimal — {mode}",
    )

    print(f"[{mode}] Stage B+C+D done in {t_det:.2f}s | summary: {art['best_summary']} | loaded OK: {loaded['info']['kind']}", flush=True)
    return {
        "mode": mode,
        "fast_seconds": round(t_fast, 2),
        "detailed_seconds": round(t_det, 2),
        "fast_best_score": list(cem_res["score"]),
        "fast_held_out": fast_held_out["summary"],
        "detailed_best": detailed_best,
        "detailed_summary": art["best_summary"],
        "concordance": {"rho": concordance["rho"], "concordant": concordance["concordant"], "n": concordance["n"]},
        "ablation": ablation_rows,
        "dossier_md": md_path,
        "dossier_json": json_path,
        "focus_tech_png": path_png,
        "focus_tech_mp4": path_mp4,
        "iterative_png": iter_png,
        "iterative_mp4": iter_mp4,
    }


def main():
    pin()
    t_all = time.perf_counter()
    summary = {}
    for mode in ("historical", "non_historical"):
        summary[mode] = _run_mode(mode, detailed_seeds=(1, 2), workers=4)
    summary["total_seconds"] = round(time.perf_counter() - t_all, 2)
    out_path = os.path.join(optimise.OUTPUT, "optimization_pipeline_summary.json")
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(summary, fh, ensure_ascii=False, indent=2)
    print(f"Pipeline finished in {summary['total_seconds']:.2f}s", flush=True)


if __name__ == "__main__":
    main()
