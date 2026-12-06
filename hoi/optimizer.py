"""Stochastic black-box optimization for the German player policy.

Provides a typed mixed-variable SearchSpace, Cross-Entropy Method (CEMOptimizer),
an Evolutionary Algorithm (EvolutionaryOptimizer), multi-fidelity seed racing
(SuccessiveHalvingEvaluator), Engine checkpoints, held-out validation, and
paired-seed marginal ablation studies.
"""
import copy
import datetime as dt
import json
import math
import os
import pickle
import random
from dataclasses import dataclass

from .player import DEFAULT, Player


def _strategy_key(strategy):
    return json.dumps(strategy, sort_keys=True)


# ------------------------------------------------------------------ parameter space
class Param:
    """Base descriptor for a single decision parameter."""

    def __init__(self, name, path=None):
        self.name = name
        self.path = path

    def get(self, strategy):
        if self.path is None:
            return strategy.get(self.name)
        group, key = self.path
        return (strategy.get(group) or {}).get(key)

    def put(self, strategy, value):
        if self.path is None:
            strategy[self.name] = value
        else:
            group, key = self.path
            bucket = strategy.get(group)
            if bucket is None:
                bucket = {}
                strategy[group] = bucket
            bucket[key] = value


class CategoricalParam(Param):
    def __init__(self, name, choices, path=None):
        super().__init__(name, path)
        if not choices:
            raise ValueError(f"{name}: choices must be nonempty")
        self.choices = tuple(choices)

    def sample(self, rng, probs):
        x = rng.random() * sum(probs)
        for choice, p in zip(self.choices, probs):
            x -= p
            if x <= 0:
                return choice
        return self.choices[-1]

    def encode(self, val):
        return self.choices.index(val) if val in self.choices else 0

    def decode(self, val):
        if isinstance(val, int) and val not in self.choices and 0 <= val < len(self.choices):
            return self.choices[val]
        return val if val in self.choices else self.choices[0]


class NumericParam(Param):
    is_numeric = True

    def __init__(self, name, low, high, path=None):
        super().__init__(name, path)
        if low > high:
            raise ValueError(f"{name}: low ({low}) > high ({high})")
        self.low = float(low)
        self.high = float(high)

    def clamp(self, x):
        return min(self.high, max(self.low, float(x)))

    def midpoint(self):
        return 0.5 * (self.low + self.high)

    def sample(self, rng, mu, sigma):
        return self.clamp(rng.gauss(mu, max(1e-9, sigma)))


class FloatParam(NumericParam):
    def encode(self, val):
        return self.clamp(val) if val is not None else self.midpoint()

    def decode(self, val):
        return self.clamp(val)


class IntParam(NumericParam):
    def encode(self, val):
        return float(self.clamp(val)) if val is not None else self.midpoint()

    def decode(self, val):
        return int(round(self.clamp(val)))


class DateParam(NumericParam):
    def __init__(self, name, start_iso, end_iso, allow_none=False, path=None):
        self.start = dt.date.fromisoformat(start_iso)
        self.end = dt.date.fromisoformat(end_iso)
        self.span = (self.end - self.start).days
        if self.span < 0:
            raise ValueError(f"{name}: start > end")
        self.allow_none = bool(allow_none)
        low = -0.35 * max(1, self.span) if self.allow_none else 0.0
        super().__init__(name, low, float(self.span), path)

    def encode(self, val):
        if val is None:
            return 0.5 * self.low if self.allow_none else 0.0
        day = dt.date.fromisoformat(val) if isinstance(val, str) else val
        return max(0.0, min(float(self.span), float((day - self.start).days)))

    def decode(self, val):
        x = self.clamp(val)
        if self.allow_none and x < 0.0:
            return None
        days = int(round(min(float(self.span), max(0.0, x))))
        return (self.start + dt.timedelta(days=days)).isoformat()


class SearchSpace:
    """Mixed continuous/integer/date/categorical parameter space mapped onto Player strategies."""

    def __init__(self, params, base=None):
        self.params = list(params)
        self.by_name = {p.name: p for p in self.params}
        if len(self.by_name) != len(self.params):
            raise ValueError("Duplicate parameter names in SearchSpace")
        self.base = dict(DEFAULT, **(base or {}))
        Player(None, self.base)

    def decode(self, raw):
        strategy = copy.deepcopy(self.base)
        for p in self.params:
            if p.name in raw:
                p.put(strategy, p.decode(raw[p.name]))
        if strategy.get("economy") != "growth":
            strategy["growth_after"] = None
        return dict(Player(None, strategy).strategy)

    def encode(self, strategy):
        vec = {}
        for p in self.params:
            val = p.get(strategy)
            if isinstance(p, CategoricalParam):
                vec[p.name] = val if val in p.choices else p.choices[0]
            else:
                vec[p.name] = p.encode(val)
        return vec

    def sample_uniform(self, rng):
        vec = {}
        for p in self.params:
            if isinstance(p, CategoricalParam):
                vec[p.name] = rng.choice(p.choices)
            else:
                vec[p.name] = p.low + rng.random() * (p.high - p.low)
        return vec


def compact_german_space(base=None):
    """7-parameter core German strategy space (fast search & smoke tests)."""
    return SearchSpace([
        CategoricalParam("economy", ("ai", "growth")),
        CategoricalParam("growth_after", (None, "GER_remilitarize_the_rhineland")),
        DateParam("civ_until", "1936-06-01", "1939-09-01"),
        IntParam("refineries", 0, 16),
        FloatParam("air_share", 0.05, 0.55),
        FloatParam("armor_share", 0.0, 0.45),
        DateParam("ussr_date", "1940-04-01", "1942-09-01", allow_none=True),
    ], base=base)


def default_german_space(base=None, allow_manual_justify=False):
    """Granular German policy space: one decision variable per production/construction/research/diplomatic choice."""
    params = [
        # Economy, construction & division templates
        CategoricalParam("economy", ("ai", "growth")),
        CategoricalParam("growth_after", (None, "GER_remilitarize_the_rhineland")),
        DateParam("civ_until", "1936-06-01", "1939-09-01"),
        IntParam("refineries", 0, 20),
        IntParam("silos", 0, 8),
        IntParam("dockyards_build", 0, 8),
        CategoricalParam("upgrade_panzer_to_medium", (False, True)),
        # Per-equipment military factory allocation (allows zeroing medium bombers & light tanks)
        FloatParam("prod_fighter", 0.05, 0.45, path=("production_weights", "small_plane_airframe")),
        FloatParam("prod_cas", 0.0, 0.30, path=("production_weights", "small_plane_cas_airframe")),
        FloatParam("prod_tac", 0.0, 0.20, path=("production_weights", "medium_plane_airframe")),
        FloatParam("prod_infantry", 0.05, 0.40, path=("production_weights", "infantry_equipment")),
        FloatParam("prod_artillery", 0.0, 0.20, path=("production_weights", "artillery_equipment")),
        FloatParam("prod_support", 0.0, 0.15, path=("production_weights", "support_equipment")),
        FloatParam("prod_motorized", 0.0, 0.15, path=("production_weights", "motorized_equipment")),
        FloatParam("prod_light_tank", 0.0, 0.20, path=("production_weights", "light_tank_chassis")),
        FloatParam("prod_medium_tank", 0.0, 0.40, path=("production_weights", "medium_tank_chassis")),
        # Production retention, training, laws, research
        CategoricalParam("production", ("ai", "retain")),
        FloatParam("training_cap_factor", 0.5, 2.5),
        FloatParam("armor_training_weight", 0.2, 4.0),
        FloatParam("law_war_eco", 0.5, 4.0, path=("law_priorities", "war_economy")),
        FloatParam("research_industry", 0.5, 4.0, path=("research_priorities", "industry")),
        FloatParam("research_armor", 0.5, 4.0, path=("research_priorities", "armor")),
        FloatParam("research_air", 0.5, 4.0, path=("research_priorities", "air")),
        FloatParam("research_infantry", 0.5, 4.0, path=("research_priorities", "infantry")),
        # Diplomacy & reactive thresholds
        DateParam("ussr_date", "1940-04-01", "1942-09-01", allow_none=True),
        FloatParam("civ_switch_tension", 0.15, 0.90, path=("reactive_rules", "civ_switch_tension")),
        IntParam("ussr_after_france_days", 30, 540, path=("reactive_rules", "ussr_after_france_days")),
        FloatParam("ussr_min_army_ratio", 0.4, 1.8, path=("reactive_rules", "ussr_min_army_ratio")),
    ]
    if allow_manual_justify:
        params.extend([
            CategoricalParam("early_justify_target", (None, "HOL", "POL", "BEL", "FRA", "CZE", "YUG", "DEN", "SWE", "ENG")),
            DateParam("early_justify_date", "1936-02-01", "1938-06-01", allow_none=True),
        ])
    return SearchSpace(params, base=base)


# ------------------------------------------------------------------ evaluation & racing
class EvaluationCache:
    """Memoizes individual (strategy_key, seed) simulation outcomes."""

    def __init__(self):
        self._by_pair = {}
        self.simulations = 0

    def get(self, s_key, seed):
        return self._by_pair.get((s_key, seed))

    def put(self, s_key, seed, result):
        self._by_pair[(s_key, seed)] = result

    def batch(self, candidates, seeds, end, historical, runner, pool=None, checkpoint=None):
        unique = list({_strategy_key(s): s for s in candidates}.items())
        missing = []
        for s_key, strategy in unique:
            for seed in seeds:
                if (s_key, seed) not in self._by_pair:
                    missing.append((s_key, strategy, seed))
        if missing:
            jobs = [(s, seed, end, historical, checkpoint) if checkpoint else (s, seed, end, historical)
                    for _, s, seed in missing]
            results = pool.map(runner, jobs, chunksize=1) if pool is not None else [runner(job) for job in jobs]
            for (s_key, _, seed), res in zip(missing, results):
                self._by_pair[(s_key, seed)] = res
                self.simulations += 1
        return {s_key: [self._by_pair[(s_key, seed)] for seed in seeds] for s_key, _ in unique}


class SuccessiveHalvingEvaluator:
    """Multi-fidelity seed racing with Common Random Numbers (CRN)."""

    def __init__(self, rungs=None, halving_factor=2):
        self.rungs = [list(r) for r in rungs] if rungs else None
        self.halving_factor = max(2, int(halving_factor))

    def build_rungs(self, seeds):
        if self.rungs is not None:
            return self.rungs
        n = len(seeds)
        if n <= 1:
            return [list(seeds)]
        rungs, k = [], 1
        while k < n:
            rungs.append(list(seeds[:k]))
            k *= self.halving_factor
        if not rungs or rungs[-1] != list(seeds):
            rungs.append(list(seeds))
        return rungs

    def evaluate(self, candidates, seeds, end, historical, runner, score_fn, *,
                 pool=None, cache=None, incumbent=None, checkpoint=None):
        cache = cache if cache is not None else EvaluationCache()
        rungs = self.build_rungs(seeds)
        survivors = list({_strategy_key(s): s for s in candidates}.values())
        inc_key = _strategy_key(incumbent) if incumbent is not None else None
        last_ranked = []
        full_results = {}
        for idx, r_seeds in enumerate(rungs):
            is_last = idx == len(rungs) - 1
            eval_pool = list(survivors)
            if is_last and incumbent is not None and all(_strategy_key(s) != inc_key for s in eval_pool):
                eval_pool.append(incumbent)
            by_key = cache.batch(eval_pool, r_seeds, end, historical, runner, pool=pool, checkpoint=checkpoint)
            ranked = []
            for s in eval_pool:
                sk = _strategy_key(s)
                res_list = by_key[sk]
                ranked.append((score_fn(res_list), sk, s, res_list))
            ranked.sort(key=lambda row: row[0], reverse=True)
            last_ranked = ranked
            if is_last:
                full_results = by_key
                break
            keep_n = max(1, math.ceil(len(ranked) / self.halving_factor))
            kept = [row[2] for row in ranked[:keep_n]]
            if incumbent is not None and all(_strategy_key(s) != inc_key for s in kept):
                kept.append(incumbent)
            survivors = kept
        return last_ranked, full_results


# ------------------------------------------------------------------ optimizers
def _default_score_fn():
    from .optimise import score
    return score


def _default_runner():
    from .optimise import run
    return run


class _BaseOptimizer:
    def __init__(self, space, *, pop_size=12, generations=5, elite_frac=0.3, seed=0):
        if pop_size < 2:
            raise ValueError("pop_size must be >= 2")
        if generations < 1:
            raise ValueError("generations must be >= 1")
        if not (0.0 < elite_frac <= 1.0):
            raise ValueError("elite_frac must be in (0, 1]")
        self.space = space
        self.pop_size = int(pop_size)
        self.generations = int(generations)
        self.elite_frac = float(elite_frac)
        self.rng = random.Random(seed)

    def _resolve(self, runner, score_fn):
        return runner or _default_runner(), score_fn or _default_score_fn()


class CEMOptimizer(_BaseOptimizer):
    """Cross-Entropy Method over mixed categorical + truncated-Gaussian parameters."""

    def __init__(self, space, *, pop_size=12, generations=5, elite_frac=0.3,
                 alpha=0.7, sigma_floor=0.05, prob_floor=0.05, seed=0):
        super().__init__(space, pop_size=pop_size, generations=generations, elite_frac=elite_frac, seed=seed)
        self.alpha = float(alpha)
        self.sigma_floor = float(sigma_floor)
        self.prob_floor = float(prob_floor)

    def _init_dist(self, base_vec):
        dist = {}
        for p in self.space.params:
            if isinstance(p, CategoricalParam):
                k = len(p.choices)
                dist[p.name] = [1.0 / k] * k
            else:
                span = max(1e-6, p.high - p.low)
                dist[p.name] = (float(base_vec[p.name]), 0.4 * span)
        return dist

    def _sample_vec(self, dist):
        vec = {}
        for p in self.space.params:
            if isinstance(p, CategoricalParam):
                vec[p.name] = p.sample(self.rng, dist[p.name])
            else:
                mu, sigma = dist[p.name]
                vec[p.name] = p.sample(self.rng, mu, sigma)
        return vec

    def _update_dist(self, dist, elite_vecs):
        updated = {}
        for p in self.space.params:
            if isinstance(p, CategoricalParam):
                k = len(p.choices)
                counts = [0.0] * k
                for v in elite_vecs:
                    counts[p.encode(v[p.name])] += 1.0
                n = max(1.0, float(len(elite_vecs)))
                emp = [c / n for c in counts]
                floor = min(self.prob_floor, 1.0 / (2 * k))
                smoothed = [max(floor, x) for x in emp]
                tot = sum(smoothed)
                smoothed = [x / tot for x in smoothed]
                old = dist[p.name]
                blended = [self.alpha * nw + (1.0 - self.alpha) * od for nw, od in zip(smoothed, old)]
                btot = sum(blended)
                updated[p.name] = [x / btot for x in blended]
            else:
                vals = [float(v[p.name]) for v in elite_vecs]
                mean = sum(vals) / len(vals)
                var = sum((x - mean) ** 2 for x in vals) / len(vals)
                span = max(1e-6, p.high - p.low)
                floor = max(1e-4, self.sigma_floor * span)
                std = max(floor, math.sqrt(var))
                old_mu, old_sig = dist[p.name]
                new_mu = p.clamp(self.alpha * mean + (1.0 - self.alpha) * old_mu)
                new_sig = max(floor, self.alpha * std + (1.0 - self.alpha) * old_sig)
                updated[p.name] = (new_mu, new_sig)
        return updated

    def optimize(self, seeds, end, *, historical=True, runner=None, score_fn=None, pool=None,
                 racing=False, halving_factor=2, incumbent=None, checkpoint=None, progress_cb=None):
        runner, score_fn = self._resolve(runner, score_fn)
        seeds = list(seeds)
        cache = EvaluationCache()
        incumbent = dict(Player(None, incumbent or self.space.base).strategy)
        inc_key = _strategy_key(incumbent)
        done = cache.batch([incumbent], seeds, end, historical, runner, pool=pool, checkpoint=checkpoint)
        best_score = score_fn(done[inc_key])

        dist = self._init_dist(self.space.encode(incumbent))
        racer = SuccessiveHalvingEvaluator(halving_factor=halving_factor) if racing and len(seeds) > 1 else None
        history = []

        for gen in range(1, self.generations + 1):
            samples, seen_keys = [], set()
            attempts = 0
            while len(samples) < self.pop_size and attempts < 4 * self.pop_size:
                attempts += 1
                vec = self._sample_vec(dist)
                strat = self.space.decode(vec)
                sk = _strategy_key(strat)
                if sk not in seen_keys:
                    seen_keys.add(sk)
                    samples.append((strat, vec))
            if not samples:
                strat = dict(incumbent)
                samples.append((strat, self.space.encode(strat)))

            candidates = [s for s, _ in samples]
            vec_by_key = {_strategy_key(s): v for s, v in samples}
            vec_by_key[inc_key] = self.space.encode(incumbent)

            if racer is not None:
                ranked, full_by_key = racer.evaluate(
                    candidates, seeds, end, historical, runner, score_fn,
                    pool=pool, cache=cache, incumbent=incumbent, checkpoint=checkpoint,
                )
            else:
                eval_list = candidates + ([incumbent] if inc_key not in vec_by_key or all(_strategy_key(s) != inc_key for s in candidates) else [])
                full_by_key = cache.batch(eval_list, seeds, end, historical, runner, pool=pool, checkpoint=checkpoint)
                ranked = sorted(
                    ((score_fn(full_by_key[_strategy_key(s)]), _strategy_key(s), s, full_by_key[_strategy_key(s)])
                     for s in list({_strategy_key(x): x for x in eval_list}.values())),
                    key=lambda row: row[0],
                    reverse=True,
                )

            done.update(full_by_key)
            for sc, sk, strat, res_list in ranked:
                if len(res_list) == len(seeds) and sc > best_score:
                    incumbent = strat
                    inc_key = sk
                    best_score = sc

            elite_k = max(2, min(len(ranked), math.ceil(self.elite_frac * len(ranked))))
            elite_vecs = [vec_by_key[row[1]] for row in ranked[:elite_k] if row[1] in vec_by_key]
            if elite_vecs:
                dist = self._update_dist(dist, elite_vecs)

            row = dict(
                generation=gen,
                best_score=list(best_score),
                gen_best_score=list(ranked[0][0]),
                simulations=cache.simulations,
                unique_evaluated=len(done),
                incumbent=incumbent,
            )
            history.append(row)
            if progress_cb is not None:
                progress_cb(row)

        return dict(
            method="cem",
            best=incumbent,
            best_results=done[inc_key],
            score=best_score,
            results=done,
            convergence_history=history,
            evaluations=cache.simulations,
        )


class EvolutionaryOptimizer(_BaseOptimizer):
    """Tournament + BLX-alpha crossover + annealed mutation over mixed SearchSpace."""

    def __init__(self, space, *, pop_size=12, generations=5, elite_frac=0.25,
                 cx_alpha=0.3, mut_rate=0.25, seed=0):
        super().__init__(space, pop_size=pop_size, generations=generations, elite_frac=elite_frac, seed=seed)
        self.cx_alpha = float(cx_alpha)
        self.mut_rate = float(mut_rate)

    def _crossover(self, v1, v2):
        child = {}
        for p in self.space.params:
            if isinstance(p, CategoricalParam):
                child[p.name] = v1[p.name] if self.rng.random() < 0.5 else v2[p.name]
            else:
                a, b = float(v1[p.name]), float(v2[p.name])
                lo, hi = min(a, b), max(a, b)
                d = hi - lo
                u = (lo - self.cx_alpha * d) + self.rng.random() * ((1.0 + 2.0 * self.cx_alpha) * d)
                child[p.name] = p.clamp(u)
        return child

    def _mutate(self, vec, scale):
        out = dict(vec)
        for p in self.space.params:
            if self.rng.random() >= self.mut_rate:
                continue
            if isinstance(p, CategoricalParam):
                out[p.name] = self.rng.choice(p.choices)
            else:
                span = max(1e-6, p.high - p.low)
                out[p.name] = p.sample(self.rng, float(out[p.name]), scale * span)
        return out

    def _tournament(self, scored_pop, k=2):
        picks = [self.rng.choice(scored_pop) for _ in range(min(k, len(scored_pop)))]
        return max(picks, key=lambda row: row[0])

    def optimize(self, seeds, end, *, historical=True, runner=None, score_fn=None, pool=None,
                 racing=False, halving_factor=2, incumbent=None, checkpoint=None, progress_cb=None):
        runner, score_fn = self._resolve(runner, score_fn)
        seeds = list(seeds)
        cache = EvaluationCache()
        incumbent = dict(Player(None, incumbent or self.space.base).strategy)
        inc_key = _strategy_key(incumbent)
        done = cache.batch([incumbent], seeds, end, historical, runner, pool=pool, checkpoint=checkpoint)
        best_score = score_fn(done[inc_key])

        pop_vecs = [self.space.encode(incumbent)] + [self.space.sample_uniform(self.rng) for _ in range(self.pop_size - 1)]
        racer = SuccessiveHalvingEvaluator(halving_factor=halving_factor) if racing and len(seeds) > 1 else None
        history = []

        for gen in range(1, self.generations + 1):
            decoded = [(self.space.decode(v), v) for v in pop_vecs]
            candidates = list({_strategy_key(s): s for s, _ in decoded}.values())
            vec_by_key = {_strategy_key(s): v for s, v in decoded}
            vec_by_key[inc_key] = self.space.encode(incumbent)

            if racer is not None:
                ranked, full_by_key = racer.evaluate(
                    candidates, seeds, end, historical, runner, score_fn,
                    pool=pool, cache=cache, incumbent=incumbent, checkpoint=checkpoint,
                )
            else:
                eval_list = list({_strategy_key(s): s for s in candidates + [incumbent]}.values())
                full_by_key = cache.batch(eval_list, seeds, end, historical, runner, pool=pool, checkpoint=checkpoint)
                ranked = sorted(
                    ((score_fn(full_by_key[_strategy_key(s)]), _strategy_key(s), s, full_by_key[_strategy_key(s)])
                     for s in eval_list),
                    key=lambda row: row[0],
                    reverse=True,
                )

            done.update(full_by_key)
            for sc, sk, strat, res_list in ranked:
                if len(res_list) == len(seeds) and sc > best_score:
                    incumbent = strat
                    inc_key = sk
                    best_score = sc

            row = dict(
                generation=gen,
                best_score=list(best_score),
                gen_best_score=list(ranked[0][0]),
                simulations=cache.simulations,
                unique_evaluated=len(done),
                incumbent=incumbent,
            )
            history.append(row)
            if progress_cb is not None:
                progress_cb(row)

            if gen == self.generations:
                break

            elite_k = max(1, min(len(ranked), math.ceil(self.elite_frac * self.pop_size)))
            next_vecs = [vec_by_key[r[1]] for r in ranked[:elite_k] if r[1] in vec_by_key]
            decay = 0.25 * (1.0 - 0.8 * (gen - 1) / max(1, self.generations - 1))
            scored_pool = [(r[0], vec_by_key[r[1]]) for r in ranked if r[1] in vec_by_key]
            while len(next_vecs) < self.pop_size:
                p1 = self._tournament(scored_pool)[1]
                p2 = self._tournament(scored_pool)[1]
                child = self._mutate(self._crossover(p1, p2), decay)
                next_vecs.append(child)
            pop_vecs = next_vecs

        return dict(
            method="evo",
            best=incumbent,
            best_results=done[inc_key],
            score=best_score,
            results=done,
            convergence_history=history,
            evaluations=cache.simulations,
        )


# ------------------------------------------------------------------ checkpoints, held-out, ablation
def save_checkpoint(engine, path):
    """Persist an Engine mid-campaign state atomically via pickle."""
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    tmp = str(path) + ".tmp"
    with open(tmp, "wb") as fh:
        pickle.dump(engine, fh, protocol=pickle.HIGHEST_PROTOCOL)
    os.replace(tmp, path)
    return path


def load_checkpoint(path, strategy=None, policy=None):
    """Reload an Engine checkpoint and optionally swap GER's Player policy."""
    with open(path, "rb") as fh:
        engine = pickle.load(fh)
    if policy is not None:
        engine.policies["GER"] = policy
        engine.w.settings.player = "GER"
    elif strategy is not None:
        engine.policies["GER"] = Player(engine.ai, strategy)
        engine.w.settings.player = "GER"
    return engine


def evaluate_held_out(strategy, val_seeds, end, *, historical=True, runner=None, pool=None, checkpoint=None):
    """Evaluate a frozen candidate strategy on held-out seeds not seen during search."""
    from .optimise import summary
    val_seeds = list(val_seeds)
    if not val_seeds or len(set(val_seeds)) != len(val_seeds):
        raise ValueError("Supply distinct, nonempty validation seeds")
    runner = runner or _default_runner()
    cache = EvaluationCache()
    done = cache.batch([strategy], val_seeds, end, historical, runner, pool=pool, checkpoint=checkpoint)
    results = done[_strategy_key(strategy)]
    return dict(summary=summary(results), seeds=val_seeds, results=results)


def ablation_study(best_strategy, baseline_strategy, param_names, seeds, end, *,
                   historical=True, runner=None, score_fn=None, pool=None, checkpoint=None):
    """Paired-seed marginal profitability (V(with X) vs V(without X)) per choice."""
    runner = runner or _default_runner()
    score_fn = score_fn or _default_score_fn()
    seeds = list(seeds)
    best = dict(Player(None, best_strategy).strategy)
    base = dict(Player(None, baseline_strategy).strategy)
    cache = EvaluationCache()
    variants = [best]
    ablate_map = {}
    for name in param_names:
        if name not in best:
            raise ValueError(f"Unknown strategy parameter for ablation: {name}")
        without = copy.deepcopy(best)
        without[name] = copy.deepcopy(base[name])
        if without.get("economy") != "growth":
            without["growth_after"] = None
        without = dict(Player(None, without).strategy)
        variants.append(without)
        ablate_map[name] = without

    done = cache.batch(variants, seeds, end, historical, runner, pool=pool, checkpoint=checkpoint)
    res_with = done[_strategy_key(best)]
    score_with = score_fn(res_with)
    rows = []
    for name in param_names:
        without = ablate_map[name]
        res_without = done[_strategy_key(without)]
        score_without = score_fn(res_without)
        if score_with > score_without:
            verdict = "rentable"
        elif score_with < score_without:
            verdict = "coûteux"
        else:
            verdict = "indécis"
        rows.append(dict(
            param=name,
            with_value=best[name],
            without_value=without[name],
            verdict=verdict,
            score_with=list(score_with),
            score_without=list(score_without),
            victory_freq_with=score_with[0],
            victory_freq_without=score_without[0],
        ))
    return rows
