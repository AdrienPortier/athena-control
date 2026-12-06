"""Search the best tested German policy for the joint ENG/SOV victory event.

Historical and non-historical searches use separate paired seeds. Short runs are diagnostics:
they cannot be ranked against the pre-1948 objective. No global optimum is certified.
python -m hoi.optimise [end] --mode historical --seeds 1 2 3
python -m hoi.optimise --evaluate output/optimisation_historical.json --seed 1
"""
import argparse
import datetime as dt
import json
import math
import multiprocessing
import os

from .plots import OUTPUT
from .player import CHOICES, DEFAULT

DEADLINE = dt.date(1948, 1, 1)
TARGETS = ("ENG", "SOV")
SEEDS = (1, 2, 3)
STAGES = (("economy", "growth_after"), ("civ_until",), ("refineries",), ("ussr_date",), ("production",))
LIMITATIONS = [
    "Best policy found among tested candidates; no global optimality guarantee.",
    "A defensible position after victory is not implemented or evaluated.",
    "The operational victory proxy accumulates two credited capitulation events; it does not prove simultaneous durable occupation or account for later liberation of a target.",
    "Allied credit uses the union of Germany's allies before and after the event day, not a fully timestamped coalition history.",
    "Opponents use the simulator AI aiming at vanilla behaviour, not the actual game engine.",
    "Industrial cost is a factory-day proxy, not a financial or complete resource accounting cost.",
    "The simulator and reconstructed mechanics are not validated in the running game.",
]
OBJECTIVE = dict(
    targets=list(TARGETS), deadline_exclusive=str(DEADLINE),
    victory="Two credited ENG/SOV capitulation events occur before the deadline; Germany retains states and never capitulates before it.",
    operational_proxy="First credited capitulation of each target, cumulatively; not simultaneous durable occupation. Allied credit uses allies before/after the event day; liberation and exact coalition transitions are not reconstructed.",
    ranking=["joint victory frequency", "German survival frequency", "earlier mean victory date among wins",
             "fewer mean German casualties", "fewer mean industrial factory-days"],
    industrial_cost_proxy="Daily assigned military factories plus available dockyards, integrated until victory (or defeat/end for failures).",
    uncertainty="Empirical frequencies and Wilson 95% interval; selection and evaluation use the same seeds, not held-out validation.")


def mode_of(mode):
    if mode is True or mode == "historical":
        return True
    if mode is False or mode == "non_historical":
        return False
    raise ValueError("mode must be historical or non_historical")


def campaign_objective(events, survived, end=DEADLINE, *, friendly_victors=("GER",), observed_until=None,
                       early_victory=False):
    """Pure event evaluation. Dict events carry credit at the event date; tuples are date/loser/victor."""
    end = dt.date.fromisoformat(end) if isinstance(end, str) else end
    observed = observed_until or end
    observed = dt.date.fromisoformat(observed) if isinstance(observed, str) else observed
    dates = {}
    for event in events:
        if isinstance(event, dict):
            date, loser, victor = event["date"], event["loser"], event["victor"]
            credited = event.get("credited", victor in friendly_victors)
        else:
            date, loser, victor = event
            credited = victor in friendly_victors
        date = dt.date.fromisoformat(date) if isinstance(date, str) else date
        if date >= DEADLINE or date > observed:
            continue
        if loser == "GER":
            survived = False
        if loser in TARGETS and credited:
            dates[loser] = min(date, dates.get(loser, date))
    joint = max(dates.values()) if all(t in dates for t in TARGETS) else None
    won = bool(survived and joint is not None)
    complete = end >= DEADLINE and (observed >= DEADLINE or not survived or (early_victory and won))
    return dict(complete=complete, won=won,
                survived=bool(survived), target_capitulations={t: str(d) for t, d in dates.items()},
                joint_capitulation_date=str(joint) if joint else None,
                victory_date=str(joint) if won else None,
                ended_early_on_majors_defeated=bool(early_victory and won))


def _majors_defeated(w, objective):
    """True once ENG & SOV fell and no undefeated major remains at war with GER."""
    if not objective.get("won") or not hasattr(w, "enemies") or not hasattr(w, "is_major"):
        return False
    return all(w.countries[e].capitulated or not w.is_major(e) for e in w.enemies("GER"))


def run(args):
    strategy, seed, end = args[:3]
    historical = mode_of(args[3]) if len(args) > 3 else True
    checkpoint_path = args[4] if len(args) > 4 else None
    human_profile = args[5] if len(args) > 5 else None
    end = dt.date.fromisoformat(end) if isinstance(end, str) else end
    from .ai import AI
    from .defensibility import HumanPolicy, evaluate_defensibility
    from .engine import Engine
    from .player import Player
    from .setup import new_world
    from .world import Settings
    events = []
    if checkpoint_path is not None:
        from .optimizer import load_checkpoint
        engine = load_checkpoint(checkpoint_path, strategy=strategy)
        w = engine.w
        w.settings.historical = historical
        if human_profile is not None:
            engine.policies["GER"] = HumanPolicy(engine.policies["GER"], profile=human_profile, seed=seed)
        friends = {"GER"} | set(w.allies("GER"))
        for date, loser, victor in engine.capitulations:
            events.append(dict(date=str(date), loser=loser, victor=victor, credited=victor in friends))
    else:
        w = new_world(Settings(seed=seed, historical=historical, player="GER"), journal=False)
        ai = AI(w)
        policy_ger = Player(ai, strategy)
        if human_profile is not None:
            policy_ger = HumanPolicy(policy_ger, profile=human_profile, seed=seed)
        engine = Engine(w, ai, {"GER": policy_ger})
        engine.start()
    germany = w.countries["GER"]
    seen_techs = set(getattr(germany, "techs", ()))
    techs = []
    series = []
    military_days = dockyard_days = 0.0
    last_costs = dict(german_casualties=germany.casualties, military_factory_days=0.0,
                      dockyard_days=0.0, industrial_factory_days=0.0)
    victory_costs = None
    ended_on_majors = False
    survived = not germany.capitulated and bool(w.owned.get("GER")) and all(e["loser"] != "GER" for e in events)
    stop = min(end, DEADLINE)              # exclusive; never execute the deadline day's mechanics
    while w.date + dt.timedelta(days=1) < stop:
        friends = {"GER"} | set(w.allies("GER"))
        before = len(engine.capitulations)
        engine.day()
        for tech in sorted(getattr(germany, "techs", seen_techs) - seen_techs):
            techs.append((str(w.date), tech))
            seen_techs.add(tech)
        friends |= set(w.allies("GER"))
        for date, loser, victor in engine.capitulations[before:]:
            events.append(dict(date=str(date), loser=loser, victor=victor, credited=victor in friends))
        survived = (survived and not germany.capitulated and bool(w.owned.get("GER"))
                    and all(e["loser"] != "GER" for e in events))
        eco = germany.eco or {}
        military_days += min(eco.get("mil", 0), sum(line["factories"] for line in germany.lines))
        dockyard_days += eco.get("dock", 0)
        measured = dict(german_casualties=germany.casualties, military_factory_days=military_days,
                        dockyard_days=dockyard_days, industrial_factory_days=military_days + dockyard_days)
        last_costs = measured
        objective = campaign_objective(events, survived, end, observed_until=w.date)
        if objective["won"] and victory_costs is None:
            victory_costs = dict(measured)
        if w.date.day == 1:
            series.append(dict(date=str(w.date), civ=eco.get("civ", 0), mil=eco.get("mil", 0),
                               consumer=eco.get("consumer", 0), fuel=germany.fuel or 0.0,
                               divisions=len(germany.divisions), **measured))
        if not survived:
            break
        if _majors_defeated(w, objective):
            ended_on_majors = True
            break
    observed_until = min(stop, w.date + dt.timedelta(days=1))
    objective = campaign_objective(events, survived, end, observed_until=observed_until, early_victory=ended_on_majors)
    if survived and hasattr(w, "countries") and hasattr(w, "allies") and hasattr(w, "subjects") and hasattr(w, "is_major"):
        objective["defensibility"] = evaluate_defensibility(w, "GER")
    costs = victory_costs if objective["won"] else last_costs
    return dict(seed=seed, historical=historical, mode="historical" if historical else "non_historical",
                end=str(end), observed_until=str(observed_until), objective=objective, costs=costs,
                survived=objective["survived"], capitulations=events, series=series,
                focuses=[(str(d), n) for n, d in germany.done.items() if d.year > 1935], techs=techs)


def score(results):
    """Lexicographic objectives, without a weighted proxy for the victory event."""
    if not results:
        raise ValueError("No campaign results to rank")
    if any(not r.get("objective", {}).get("complete", False)
           or dt.date.fromisoformat(r["end"]) < DEADLINE for r in results):
        raise ValueError("Incomplete campaign objective: ranking requires observation through 1948-01-01 (or terminal German defeat), not a short horizon")
    if len({r["mode"] for r in results}) != 1:
        raise ValueError("Historical and non-historical campaigns must be ranked separately")
    n = len(results)
    wins = [r for r in results if r["objective"]["won"]]
    date = (sum(dt.date.fromisoformat(r["objective"]["victory_date"]).toordinal() for r in wins) / len(wins)
            if wins else DEADLINE.toordinal())
    return (len(wins) / n, sum(r["objective"]["survived"] for r in results) / n, -date,
            -sum(r["costs"]["german_casualties"] for r in results) / n,
            -sum(r["costs"]["industrial_factory_days"] for r in results) / n)


def key(strategy):
    return json.dumps(strategy, sort_keys=True)


def candidates(best, names):
    out = [dict(best)]
    for name in names:
        out = [dict(s, **{name: value}) for s in out for value in CHOICES[name]]
    out = [dict(s, growth_after=None) if s["economy"] != "growth" else s for s in out]
    return list({key(s): s for s in out}.values())


def select_incumbent(incumbent, tried, done):
    """Keep the incumbent on ties; comparisons must use exactly the same distinct seeds and mode."""
    retained = incumbent
    expected = {(r["seed"], r["mode"]) for r in done[key(incumbent)]}
    if len(expected) != len(done[key(incumbent)]):
        raise ValueError("Duplicate seeds in incumbent evaluation")
    for strategy in tried:
        results = done[key(strategy)]
        actual = {(r["seed"], r["mode"]) for r in results}
        if actual != expected or len(actual) != len(results):
            raise ValueError("Candidates must use exactly the same distinct seeds and mode")
        if score(results) > score(done[key(retained)]):
            retained = strategy
    return retained


def summary(results):
    ranking = score(results)
    n, p, z = len(results), ranking[0], 1.959963984540054
    centre = (p + z * z / (2 * n)) / (1 + z * z / n)
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return dict(wins=sum(r["objective"]["won"] for r in results), trials=n,
                victory_frequency=p, wilson_95=[max(0.0, centre - half), min(1.0, centre + half)], score=ranking)


def _export_artifact(mode, historical, end, seeds, best, done, stages, explicit, code_version, input_version, *,
                     method="coordinate", convergence_history=None, held_out=None, human_profile=None, fast=False):
    rows = done.get(key(best), [])
    def_evaluated = bool(rows) and all("defensibility" in r.get("objective", {}) for r in rows)
    schema = "hoi4_fast_surrogate_search" if fast else "hoi4_campaign_search"
    status = "fast_surrogate_search_not_detailed_1948" if fast else "exploratory_search_incumbent"
    artifact = dict(schema=schema, version=1, mode=mode, historical=historical,
                    end=str(end), deadline=str(DEADLINE), seeds=list(seeds), best=best,
                    objective=OBJECTIVE, limitations=LIMITATIONS, status=status,
                    method=method,
                    fast_surrogate=bool(fast),
                    human_profile=human_profile,
                    mechanics_fingerprint=code_version,
                    game_inputs_fingerprint=input_version,
                    held_out_validated=bool(held_out), defensibility_evaluated=def_evaluated,
                    best_summary=summary(done[key(best)]), stages=stages, results=done,
                    explicit_candidates=explicit,
                    replay_commands=[f"python -m hoi.optimise --evaluate output/optimisation_{mode}.json --mode {mode} --seed {seed}" for seed in seeds])
    if convergence_history is not None:
        artifact["convergence_history"] = convergence_history
    if held_out is not None:
        artifact["held_out_seeds"] = held_out["seeds"]
        artifact["held_out_summary"] = held_out["summary"]
    names = (f"optimisation_{mode}_fast.json",) if fast else (f"optimisation_{mode}.json", "optimisation.json")
    for name in names:
        path = os.path.join(OUTPUT, name)
        with open(path + ".tmp", "w", encoding="utf-8") as f:
            json.dump(artifact, f, ensure_ascii=False, indent=2)
        os.replace(path + ".tmp", path)
    return artifact


class _HumanRunner:
    def __init__(self, base, human_profile):
        self.base = base
        self.human_profile = human_profile

    def __call__(self, job):
        s, seed, end = job[:3]
        hist = job[3] if len(job) > 3 else True
        ckpt = job[4] if len(job) > 4 else None
        return self.base((s, seed, end, hist, ckpt, self.human_profile))


def main(end=DEADLINE, historical=True, seeds=SEEDS, workers=None, max_passes=3, extra_candidates=None, *,
         method="coordinate", pop_size=12, generations=5, elite_frac=0.3, val_seeds=None,
         racing=False, space="compact", checkpoint=None, search_seed=0, runner=None,
         human_profile=None, fast=False):
    from .policy import mechanics_fingerprint, game_inputs_fingerprint
    from .player import Player
    historical = mode_of(historical)
    if end < DEADLINE:
        raise ValueError("Search requires end >= 1948-01-01; short runs are diagnostics, not the victory objective")
    if not seeds or len(set(seeds)) != len(seeds):
        raise ValueError("Supply distinct, nonempty seeds")
    if val_seeds is not None and (not val_seeds or len(set(val_seeds)) != len(val_seeds)):
        raise ValueError("Supply distinct, nonempty validation seeds")
    if max_passes < 1:
        raise ValueError("max_passes must be positive")
    if method not in ("coordinate", "cem", "evo"):
        raise ValueError("method must be coordinate, cem, or evo")
    if extra_candidates is not None and not isinstance(extra_candidates, (list, tuple)):
        raise ValueError("extra_candidates must be a list of strategy overrides")
    explicit = []
    for candidate in extra_candidates or ():
        if not isinstance(candidate, dict):
            raise ValueError("Each explicit candidate must be a strategy dict")
        explicit.append(dict(Player(None, candidate).strategy))
    mode = "historical" if historical else "non_historical"
    done, stages = {}, []
    best = dict(DEFAULT)
    os.makedirs(OUTPUT, exist_ok=True)
    code_version = mechanics_fingerprint()
    input_version = game_inputs_fingerprint()
    base_runner = runner
    if base_runner is None:
        if fast:
            from .fast_sim import run_fast
            base_runner = run_fast
        else:
            base_runner = run
    active_runner = _HumanRunner(base_runner, human_profile) if human_profile is not None else base_runner
    worker_count = workers if workers is not None else max(1, min(3, (os.cpu_count() or 2) - 2))

    if method in ("cem", "evo"):
        from .optimizer import (CEMOptimizer, EvaluationCache, EvolutionaryOptimizer,
                                compact_german_space, default_german_space, evaluate_held_out)
        search_space = compact_german_space() if space == "compact" else default_german_space(allow_manual_justify=not historical)
        opt_cls = CEMOptimizer if method == "cem" else EvolutionaryOptimizer
        opt = opt_cls(search_space, pop_size=pop_size, generations=generations,
                      elite_frac=elite_frac, seed=search_seed)

        def _execute(pool):
            nonlocal best
            opt_res = opt.optimize(
                seeds, end, historical=historical, runner=active_runner, score_fn=score,
                pool=pool, racing=racing, incumbent=best, checkpoint=checkpoint,
            )
            best = opt_res["best"]
            expected = {(s, mode) for s in seeds}
            full_done = {
                k: v for k, v in opt_res["results"].items()
                if len(v) == len(seeds) and {(r["seed"], r["mode"]) for r in v} == expected
            }
            if explicit:
                cache = EvaluationCache()
                for sk, rows in full_done.items():
                    for r in rows:
                        cache.put(sk, r["seed"], r)
                exp_done = cache.batch([best] + explicit, seeds, end, historical, active_runner,
                                       pool=pool, checkpoint=checkpoint)
                full_done.update(exp_done)
                best = select_incumbent(best, [best] + explicit, full_done)
            held_out = (evaluate_held_out(best, val_seeds, end, historical=historical,
                                          runner=active_runner, pool=pool, checkpoint=checkpoint)
                        if val_seeds else None)
            if mechanics_fingerprint() != code_version or game_inputs_fingerprint() != input_version:
                raise RuntimeError("Code or game inputs changed during the search; do not export mixed evaluations")
            _export_artifact(mode, historical, end, seeds, best, full_done, opt_res["convergence_history"],
                             explicit, code_version, input_version, method=method,
                             convergence_history=opt_res["convergence_history"], held_out=held_out,
                             human_profile=human_profile, fast=fast)
            print(method, "retained:", key(best), summary(full_done[key(best)]), flush=True)

        if workers == 1:
            _execute(None)
        else:
            with multiprocessing.Pool(worker_count) as pool:
                _execute(pool)
        return best

    search_stages = (("explicit_candidates",),) + STAGES if explicit else STAGES
    with multiprocessing.Pool(worker_count) as pool:
        for iteration in range(max_passes):
            prior = key(best)
            for names in search_stages:
                if names == ("explicit_candidates",):
                    tried = list({key(s): s for s in [best] + explicit}.values())
                else:
                    if any(name not in CHOICES for name in names):
                        continue
                    tried = candidates(best, names)
                if best not in tried:
                    tried.append(best)
                new = [s for s in tried if key(s) not in done]
                jobs = [(s, seed, end, historical, checkpoint) if checkpoint else (s, seed, end, historical)
                        for s in new for seed in seeds]
                results = pool.map(active_runner, jobs, chunksize=1)
                for i, strategy in enumerate(new):
                    done[key(strategy)] = results[i * len(seeds):(i + 1) * len(seeds)]
                best = select_incumbent(best, tried, done)
                stages.append(dict(iteration=iteration + 1, choices=names, tried=tried, best=dict(best)))
                print(names, "retained:", key(best), summary(done[key(best)]), flush=True)
                if mechanics_fingerprint() != code_version or game_inputs_fingerprint() != input_version:
                    raise RuntimeError("Code or game inputs changed during the search; do not export mixed evaluations")
                _export_artifact(mode, historical, end, seeds, best, done, stages,
                                 explicit, code_version, input_version, method="coordinate", fast=fast)
            if key(best) == prior:
                break
        if val_seeds:
            from .optimizer import evaluate_held_out
            held_out = evaluate_held_out(best, val_seeds, end, historical=historical,
                                         runner=active_runner, pool=pool, checkpoint=checkpoint)
            _export_artifact(mode, historical, end, seeds, best, done, stages,
                             explicit, code_version, input_version, method="coordinate", held_out=held_out, fast=fast)
    return best


def cli():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("end", nargs="?", type=dt.date.fromisoformat, default=DEADLINE)
    parser.add_argument("--mode", choices=("historical", "non_historical"), default="historical")
    parser.add_argument("--seeds", nargs="+", type=int, default=SEEDS)
    parser.add_argument("--val-seeds", nargs="+", type=int)
    parser.add_argument("--workers", type=int)
    parser.add_argument("--max-passes", type=int, default=3)
    parser.add_argument("--method", choices=("coordinate", "cem", "evo"), default="coordinate")
    parser.add_argument("--pop-size", type=int, default=12)
    parser.add_argument("--generations", type=int, default=5)
    parser.add_argument("--elite-frac", type=float, default=0.3)
    parser.add_argument("--racing", action="store_true")
    parser.add_argument("--space", choices=("compact", "full"), default="compact")
    parser.add_argument("--checkpoint")
    parser.add_argument("--search-seed", type=int, default=0)
    parser.add_argument("--human-profile", choices=("expert", "confirmed", "distracted"))
    parser.add_argument("--fast", action="store_true", help="Use fast sector surrogate (writes *_fast.json, rejected by load_search)")
    parser.add_argument("--evaluate", help="Replay the best policy of an exported campaign-search artifact")
    parser.add_argument("--candidates", help="JSON list of explicit strategy overrides, including dated production schedules")
    parser.add_argument("--seed", type=int, default=1)
    args = parser.parse_args()
    if args.evaluate:
        from .policy import load_search
        strategy = load_search(args.evaluate, historical=mode_of(args.mode))["strategy"]
        result = run((strategy, args.seed, args.end, mode_of(args.mode)))
        path = os.path.join(OUTPUT, f"campaign_evaluation_{args.mode}_{args.seed}.json")
        with open(path, "w", encoding="utf-8") as f:
            json.dump(dict(result=result, objective=OBJECTIVE, limitations=LIMITATIONS), f, ensure_ascii=False, indent=2)
        print(path, result["objective"], flush=True)
    else:
        extra = None
        if args.candidates:
            with open(args.candidates, encoding="utf-8") as source:
                extra = json.load(source)
        main(args.end, args.mode, args.seeds, args.workers, args.max_passes, extra_candidates=extra,
             method=args.method, pop_size=args.pop_size, generations=args.generations,
             elite_frac=args.elite_frac, val_seeds=args.val_seeds, racing=args.racing,
             space=args.space, checkpoint=args.checkpoint, search_seed=args.search_seed,
             human_profile=args.human_profile, fast=args.fast)


if __name__ == "__main__":
    from .repro import pin
    pin()
    cli()
