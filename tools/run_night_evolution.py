"""Autonomous night evolution launcher (QD archive + local Ollama LLM + Athena).

Run directly by the user overnight without any chat/agent interface:
  python tools/run_night_evolution.py --max-hours 8 --workers 10
  python tools/run_night_evolution.py --dry-run          # fast smoke test (< 5s, no Athena sim)
  python tools/run_night_evolution.py --replay <trace>   # deterministic replay from llm_trace.jsonl
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from hoi import grammar
from hoi.llm_operator import DEFAULT_MODEL, LLMOperator, OllamaClient, ReplayClient, TraceLogger
from hoi.qd_archive import EpisodeRecord, QDArchive, TwoHeadSurrogate


def _build_diagnostic_report(res: dict, end_date: str, program_dict: dict | None = None, parent_dict: dict | None = None) -> str:
    """Build a 3-milestone causal diagnostic report (1939 entry, bottleneck/turning point, terminal verdict + parent diff)."""
    score = float(res.get("score", res.get("z", 0.0)))
    survived = bool(res.get("survived", score > 0.0))

    # Milestone 1: 1939 war-entry readiness
    m1 = [f"1939_tension={float(res.get('tension_1938', 0.0)):.2f}"]
    if res.get("factories_1939") is not None:
        m1.append(f"fac39={int(res['factories_1939'])}")
    if res.get("divisions_1939") is not None:
        m1.append(f"div39={int(res['divisions_1939'])}")

    # Milestone 2: First bottleneck or major capitulation turning point
    m2 = []
    if res.get("first_major_cap_year") is not None:
        m2.append(f"first_cap_yr={float(res['first_major_cap_year']):.1f}")
    if res.get("equipment_deficit") is not None:
        m2.append(f"eq_deficit={float(res['equipment_deficit']):.2f}")
    if res.get("fuel_ratio") is not None:
        m2.append(f"fuel={float(res['fuel_ratio']):.2f}")
    if res.get("failure_reason"):
        m2.append(f"bottleneck={res['failure_reason']}")

    # Milestone 3: Terminal verdict + diff vs parent program
    m3 = [f"end={end_date}", f"score={score:.3f}", f"survived={survived}"]
    if not survived and res.get("capitulation_date"):
        m3.append(f"ger_cap={res['capitulation_date']}")
    if res.get("peace_date"):
        m3.append(f"peace={res['peace_date']}")
    caps = res.get("capitulations") or ()
    if caps:
        m3.append("defeated=" + ",".join(str(x) for x in caps[:6]))
    if res.get("factories_ger") is not None:
        m3.append(f"fac_ger={int(res['factories_ger'])}")
    if res.get("casualties") is not None:
        m3.append(f"casualties={int(res['casualties'])}")

    diff_str = ""
    if program_dict is not None and parent_dict is not None:
        try:
            diffs = grammar.diff_programs(
                grammar.PolicyProgram.from_dict(parent_dict),
                grammar.PolicyProgram.from_dict(program_dict),
            )
            if diffs:
                short_keys = ",".join(list(diffs.keys())[:4])
                diff_str = f" | diff_vs_parent=[{short_keys}]"
        except Exception:
            pass

    s1 = "M1_entry(" + ", ".join(m1) + ")"
    s2 = " | M2_turn(" + ", ".join(m2) + ")" if m2 else ""
    s3 = " | M3_end(" + ", ".join(m3) + ")"
    return s1 + s2 + s3 + diff_str


def _evaluate_program_athena(program_dict: dict, seed: int, end_date: str, parent_dict: dict | None = None) -> dict:
    """Worker function: evaluate one PolicyProgram in Athena up to `end_date`."""
    from hoi import optimise
    strat = grammar.to_player_strategy(program_dict)
    res = optimise.run(strat, seed=seed, end=end_date)
    score = float(res.get("score", res.get("z", 0.0)))
    survived = bool(res.get("survived", score > 0.0))
    facts = {
        "tension_1938": float(res.get("tension_1938", 0.0)),
        "first_major_cap_year": res.get("first_major_cap_year"),
        "capitulations": res.get("capitulations", []),
        "survived": survived,
    }
    diag = _build_diagnostic_report(res, end_date, program_dict=program_dict, parent_dict=parent_dict)
    return {"score": score, "survived": survived, "facts": facts, "diagnostics": diag}


def _evaluate_program_dry_run(program_dict: dict, seed: int, end_date: str, parent_dict: dict | None = None) -> dict:
    """Fast synthetic evaluator for --dry-run verification (< 1 ms, zero Athena sim)."""
    base = program_dict.get("base", {})
    rules = program_dict.get("rules", ())
    rng = np.random.default_rng(seed + abs(hash(json.dumps(program_dict, sort_keys=True))) % 10000)
    bonus = 0.08 * bool(base.get("use_paradrops")) + 0.07 * bool(rules) + 0.05 * bool(base.get("early_justify_target"))
    score = float(np.clip(0.35 + bonus + rng.normal(0.0, 0.05), 0.0, 1.0))
    survived = score >= 0.25
    facts = {
        "tension_1938": 0.30 if base.get("early_justify_target") else 0.15,
        "first_major_cap_year": 1940.2 if survived else None,
        "capitulations": [],
        "survived": survived,
    }
    return {"score": score, "survived": survived, "facts": facts, "diagnostics": f"dry_run end={end_date} score={score:.3f}"}


def _write_summary(out_dir: str, archive: QDArchive, stop_reason: str, elapsed_s: float) -> str:
    elites = archive.elites()
    lines = [
        "# Compte rendu nocturne — Évolution QD + LLM",
        "",
        f"- Date : {dt.datetime.now().isoformat(timespec='seconds')}",
        f"- Durée : {elapsed_s / 60.0:.1f} min",
        f"- Motif d'arrêt : {stop_reason}",
        f"- Épisodes évalués : {len(archive.history)}",
        f"- Niches QD occupées : {len(archive.cells)}",
        "",
        "## Top 5 stratégies de l'archive",
        "",
    ]
    for idx, ep in enumerate(elites[:5], 1):
        lines.append(
            f"{idx}. **{ep.program.get('name', 'unnamed')}** — score={ep.score:.4f}, "
            f"survived={ep.survived}, rules={len(ep.program.get('rules', ()))}, diag=`{ep.diagnostics}`"
        )
    path = os.path.join(out_dir, "summary.md")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    return path


def run_evolution(args: argparse.Namespace) -> str:
    out_dir = os.path.abspath(args.out_dir)
    os.makedirs(out_dir, exist_ok=True)
    archive_path = os.path.join(out_dir, "qd_archive.json")
    trace_path = os.path.join(out_dir, "llm_trace.jsonl")

    archive = QDArchive.load(archive_path) if (args.resume and os.path.exists(archive_path)) else QDArchive()
    surrogate = TwoHeadSurrogate()
    rng = np.random.default_rng(args.seed)

    if args.replay:
        client = ReplayClient(args.replay)
        logger = None
    elif args.dry_run:
        # Offline deterministic mock client for --dry-run when Ollama may be stopped
        class _DryClient:
            model = args.model
            def model_digest(self): return "dry-run"
            def generate(self, prompt, *, seed=0, temperature=0.2):
                p1 = grammar.default_program()
                p1.name = f"dry_para_s{seed}"
                p1.base["use_paradrops"] = True
                p1.base["paradrop_share"] = 0.12
                p1.rules = [grammar.ReactiveRule(
                    name="shift_after_fra",
                    when=(grammar.Predicate("country.FRA.capitulated", "==", True),),
                    then={"air_share": 0.45, "tactical_doctrine": "armored_pincers"},
                )]
                return json.dumps([p1.to_dict()])
        client = _DryClient()
        logger = TraceLogger(trace_path)
    else:
        client = OllamaClient(model=args.model, base_url=args.ollama_url)
        logger = TraceLogger(trace_path)

    operator = LLMOperator(
        client=client,
        trace_logger=logger,
        temperature=args.temperature,
        include_reports=not args.no_reports,
    )
    eval_fn = _evaluate_program_dry_run if args.dry_run else _evaluate_program_athena

    t_start = time.time()
    deadline = t_start + args.max_hours * 3600.0
    stop_reason = "max_iterations"

    # Seed archive with baseline if empty
    if not archive.history:
        base_prog = grammar.default_program().to_dict()
        res = eval_fn(base_prog, args.seed, "1946-01-01")
        archive.add(EpisodeRecord(
            program=base_prog, score=res["score"], survived=res["survived"],
            facts=res["facts"], diagnostics=res["diagnostics"], seed=args.seed, iteration=0,
        ))
        archive.save(archive_path)

    for it in range(1, args.iterations + 1):
        if time.time() >= deadline:
            stop_reason = "max_hours_reached"
            break
        parents = archive.sample_parents(k=4, rng=rng)
        candidates = operator.propose(parents, n_candidates=args.batch_size, seed=args.seed + 100 * it, iteration=it)
        if not candidates:
            stop_reason = f"no_valid_candidates_iter_{it}"
            break

        cand_dicts = [c.to_dict() for c in candidates]
        surrogate.fit(archive.history)
        keep_idx = surrogate.select_top(cand_dicts, k=min(len(cand_dicts), args.eval_per_iter))
        selected = [cand_dicts[i] for i in keep_idx]

        ref_parent = parents[0].program if parents else None
        # Stage 1: short intra-Athena probe (1936-1939)
        survivors = []
        for idx, prog in enumerate(selected):
            probe = eval_fn(prog, args.seed + it * 31 + idx, "1939-09-01", ref_parent)
            if probe["survived"]:
                survivors.append(prog)
            else:
                archive.add(EpisodeRecord(
                    program=prog, score=0.0, survived=False,
                    facts=probe["facts"], diagnostics="failed_probe_1939: " + probe["diagnostics"],
                    seed=args.seed + it * 31 + idx, iteration=it,
                ))

        # Stage 2: full campaign on probe survivors
        batch_scores = []
        if args.dry_run or args.workers <= 1:
            for idx, prog in enumerate(survivors):
                res = eval_fn(prog, args.seed + it * 100 + idx, "1946-01-01", ref_parent)
                batch_scores.append(res["score"])
                archive.add(EpisodeRecord(
                    program=prog, score=res["score"], survived=res["survived"],
                    facts=res["facts"], diagnostics=res["diagnostics"],
                    seed=args.seed + it * 100 + idx, iteration=it,
                ))
        else:
            with ProcessPoolExecutor(max_workers=args.workers) as pool:
                futs = {
                    pool.submit(eval_fn, prog, args.seed + it * 100 + idx, "1946-01-01", ref_parent): (idx, prog)
                    for idx, prog in enumerate(survivors)
                }
                for fut in as_completed(futs):
                    idx, prog = futs[fut]
                    res = fut.result()
                    batch_scores.append(res["score"])
                    archive.add(EpisodeRecord(
                        program=prog, score=res["score"], survived=res["survived"],
                        facts=res["facts"], diagnostics=res["diagnostics"],
                        seed=args.seed + it * 100 + idx, iteration=it,
                    ))

        archive.save(archive_path)

        # Safeguards: stop if an entire batch capitulated or produced identical scores (bug indicator)
        if batch_scores and all(s <= 0.0 for s in batch_scores):
            stop_reason = f"safeguard_all_capitulated_iter_{it}"
            break
        if len(batch_scores) >= 4 and (max(batch_scores) - min(batch_scores)) < 1e-12:
            stop_reason = f"safeguard_flat_scores_iter_{it}"
            break

    summary_path = _write_summary(out_dir, archive, stop_reason, time.time() - t_start)
    print(f"DONE ({stop_reason}) -> {summary_path}")
    return summary_path


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Autonomous night QD + local Ollama LLM evolution for Athena")
    p.add_argument("--out-dir", default=os.path.join(ROOT, "output", "night_evolution"))
    p.add_argument("--model", default=DEFAULT_MODEL)
    p.add_argument("--ollama-url", default="http://127.0.0.1:11434")
    p.add_argument("--iterations", type=int, default=12)
    p.add_argument("--batch-size", type=int, default=8)
    p.add_argument("--eval-per-iter", type=int, default=6)
    p.add_argument("--workers", type=int, default=10)
    p.add_argument("--max-hours", type=float, default=8.0)
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--temperature", type=float, default=0.25)
    p.add_argument("--resume", action="store_true")
    p.add_argument("--replay", default="", help="Path to llm_trace.jsonl for deterministic replay")
    p.add_argument("--no-reports", action="store_true", help="Ablation: omit diagnostic reports from LLM prompts")
    p.add_argument("--dry-run", action="store_true", help="Fast synthetic test without running Athena or Ollama")
    args = p.parse_args(argv)
    run_evolution(args)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
