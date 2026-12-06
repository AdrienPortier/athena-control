"""Defensible position criterion S(s_t), human limits wrapper, and fast surrogate ranking.

Covers Lots 6, 8, and 9 from PLAN.md:
- `evaluate_defensibility(w, tag="GER", threshold=0.90)` evaluates coalition defensive strength
  against all remaining non-allied, non-capitulated belligerent or major external threats.
- `HumanPolicy` wraps a Player/chooser with profile-based stochastic slip/delay using an
  isolated RNG so world/opponent RNG (`w.rng`) is untouched and `pickle` works seamlessly.
- `FastSurrogate`, `spearman_rank_correlation`, and `compare_rankings` provide millisecond
  analytical scoring and rank-concordance checks.
"""
import datetime as dt
import math
import random

from . import forces, fuel, navy
from .player import DEFAULT

HUMAN_PROFILES = {
    "expert": 0.0,
    "confirmed": 0.05,
    "distracted": 0.15,
}

# Logistic slope calibrated so parity (ratio=1.0) -> 0.50 and 1.6x advantage -> ~0.913 >= 0.90.
HOLD_STEEPNESS = 5.0
MAJOR_FACTORY_FLOOR = 20


def _coalition_metrics(w, tags):
    """Aggregate defensive metrics across existing, non-capitulated countries in `tags`."""
    default_fuel_ratio = float(w.c.defines.get("NCountry", {}).get("STARTING_FUEL_RATIO", 0.5))
    factories = 0
    divisions = 0
    manpower = 0.0
    aircraft = 0.0
    surface = 0.0
    subs = 0.0
    fuel_stock = 0.0
    fuel_cap = 0.0

    for tag in tags:
        if not w.exists(tag):
            continue
        country = w.countries[tag]
        if country.capitulated:
            continue
        factories += w.factories(tag)
        divisions += len(country.divisions)
        manpower += max(0.0, float(forces.manpower_free(w, country)))
        aircraft += float(sum(country.air.values()))
        surf_p, sub_p = navy.power(country.fleet)
        surface += float(surf_p)
        subs += float(sub_p)
        cap = max(0.0, float(fuel.capacity(w, country)))
        if cap > 0.0:
            stk = (default_fuel_ratio * cap) if country.fuel is None else max(0.0, min(cap, float(country.fuel)))
            fuel_stock += stk
            fuel_cap += cap

    fuel_ratio = (fuel_stock / fuel_cap) if fuel_cap > 0.0 else 1.0
    fuel_ratio = max(0.0, min(1.0, fuel_ratio))
    base = (
        1.0 * factories
        + 1.5 * divisions
        + manpower / 15000.0
        + aircraft / 25.0
        + surface / 250.0
        + 0.5 * subs
    )
    strength = base * (0.7 + 0.3 * fuel_ratio)
    return dict(
        factories=factories,
        divisions=divisions,
        manpower=manpower,
        aircraft=aircraft,
        surface_naval=surface,
        submarines=subs,
        fuel_ratio=fuel_ratio,
        strength=strength,
    )


def _logistic_hold_prob(our_strength, their_strength):
    """Smooth probability in (0, 1) that our coalition holds against a threat."""
    ratio = max(1e-6, our_strength) / max(1e-6, their_strength)
    z = max(-20.0, min(20.0, HOLD_STEEPNESS * math.log(ratio)))
    return 1.0 / (1.0 + math.exp(-z)), ratio


def evaluate_defensibility(w, tag="GER", threshold=0.90):
    """Evaluate defensible-position criterion S(s_t) for `tag`'s coalition.

    Identifies all existing, non-capitulated countries outside `tag`'s coalition
    (not `tag`, not in `w.allies(tag)`, not in `w.subjects(tag)`) that are either
    at war with `tag` or major powers (`w.is_major(other)` or `w.factories(other) >= 20`).
    """
    if not 0.0 < float(threshold) < 1.0:
        raise ValueError(f"threshold must lie in (0, 1), got {threshold!r}")

    allies = set(w.allies(tag)) if tag in w.countries else set()
    subjects = set(w.subjects(tag)) if tag in w.countries else set()
    excluded = allies | subjects | {tag}

    tag_alive = w.exists(tag) and not w.countries[tag].capitulated
    coalition_tags = (
        {t for t in excluded if w.exists(t) and not w.countries[t].capitulated}
        if tag_alive
        else set()
    )
    our_metrics = _coalition_metrics(w, coalition_tags)

    threats = {}
    for other, country in sorted(w.countries.items()):
        if other in excluded or not w.exists(other) or country.capitulated:
            continue
        at_war = w.at_war(tag, other)
        factories = w.factories(other)
        major = w.is_major(other)
        if not (at_war or major or factories >= MAJOR_FACTORY_FLOOR):
            continue
        their_metrics = _coalition_metrics(w, {other})
        if not tag_alive:
            hold_prob, ratio = 0.0, 0.0
        else:
            hold_prob, ratio = _logistic_hold_prob(our_metrics["strength"], their_metrics["strength"])
        threats[other] = dict(
            hold_prob=hold_prob,
            ratio=ratio,
            at_war=bool(at_war),
            major=bool(major),
            factories=factories,
            strength=their_metrics["strength"],
            coalition_strength=our_metrics["strength"],
            metrics=their_metrics,
        )

    if not tag_alive:
        min_hold_prob = 0.0
        defensible = False
    elif not threats:
        min_hold_prob = 1.0
        defensible = True
    else:
        min_hold_prob = min(info["hold_prob"] for info in threats.values())
        defensible = min_hold_prob >= threshold

    return dict(
        defensible=defensible,
        min_hold_prob=min_hold_prob,
        threshold=threshold,
        margin=min_hold_prob - threshold,
        threats=threats,
    )


class HumanPolicy:
    """Chooser wrapper modeling human reaction limits (forgetfulness / routine delays).

    Uses an isolated `random.Random(seed)` so world/opponent RNG (`w.rng`) is never
    perturbed, and guards `__getattr__` for seamless `pickle` round-tripping.
    """

    def __init__(self, policy, profile="confirmed", seed=0, max_delay_days=14):
        if profile not in HUMAN_PROFILES:
            raise ValueError(f"unknown human profile {profile!r}; expected one of {sorted(HUMAN_PROFILES)}")
        if isinstance(max_delay_days, bool) or int(max_delay_days) < 0:
            raise ValueError(f"max_delay_days must be a nonnegative integer, got {max_delay_days!r}")
        self.policy = policy
        self.profile = profile
        self.forget_rate = HUMAN_PROFILES[profile]
        self.seed = seed
        self.max_delay_days = int(max_delay_days)
        self._rng = random.Random(seed)
        self.stats = {"actions": 0, "delayed": 0}
        self._last_production = None
        self.last_delay_days = 0

    def __getattr__(self, name):
        if name.startswith("__") and name.endswith("__"):
            raise AttributeError(name)
        policy = self.__dict__.get("policy")
        if policy is None:
            raise AttributeError(name)
        return getattr(policy, name)

    def _should_delay(self):
        self.stats["actions"] += 1
        if self.forget_rate > 0.0 and self._rng.random() < self.forget_rate:
            self.stats["delayed"] += 1
            self.last_delay_days = self._rng.randint(1, self.max_delay_days) if self.max_delay_days > 0 else 0
            return True
        return False

    def _previous_production(self, country):
        current = {}
        for line in getattr(country, "lines", ()) or ():
            fac = line.get("factories", 0)
            if fac > 0:
                item = line["item"]
                current[item] = current.get(item, 0) + fac
        if current:
            return current
        return dict(self._last_production) if self._last_production is not None else {}

    def choose_construction(self, w, country, queued, *args, **kwargs):
        if self._should_delay():
            return None
        return self.policy.choose_construction(w, country, queued, *args, **kwargs)

    def choose_production(self, w, country):
        if self._should_delay():
            return self._previous_production(country)
        allocation = self.policy.choose_production(w, country)
        if isinstance(allocation, dict):
            self._last_production = dict(allocation)
        return allocation

    def choose_research(self, w, country, options):
        if self._should_delay():
            return None
        return self.policy.choose_research(w, country, options)

    def choose_training(self, w, country):
        if self._should_delay():
            return None
        return self.policy.choose_training(w, country)

    def choose_law(self, country, candidates):
        if self._should_delay():
            return None
        return self.policy.choose_law(country, candidates)

    def choose_advisors(self, w, country):
        fn = getattr(self.policy, "choose_advisors", None)
        if fn is None:
            return []
        if self._should_delay():
            return []
        return fn(w, country)


def _add_months(day, months):
    year = day.year + (day.month - 1 + months) // 12
    month = (day.month - 1 + months) % 12 + 1
    return dt.date(year, month, 1)


class FastSurrogate:
    """Millisecond analytical surrogate scoring German strategy parameters."""

    @staticmethod
    def score(strategy):
        """Estimate industrial/military campaign strength from strategy parameters."""
        s = dict(DEFAULT, **(strategy or {}))
        economy = s.get("economy", "growth")
        growth_after = s.get("growth_after")
        civ_until_str = s.get("civ_until") or "1937-07-01"
        civ_until = dt.date.fromisoformat(civ_until_str) if isinstance(civ_until_str, str) else civ_until_str
        refineries = 8 if s.get("refineries") is None else float(s["refineries"])
        air_share = 0.15 if s.get("air_share") is None else float(s["air_share"])
        armor_share = 0.05 if s.get("armor_share") is None else float(s["armor_share"])
        train_cap = 1.0 if s.get("training_cap_factor") is None else float(s["training_cap_factor"])
        raw_ussr = s.get("ussr_date")
        ussr_date = (
            dt.date(1941, 6, 22)
            if raw_ussr is None
            else (dt.date.fromisoformat(raw_ussr) if isinstance(raw_ussr, str) else raw_ussr)
        )

        # Analytical 1936-1942 monthly factory accumulation model
        civ = 32.0
        mil = 28.0
        built_ref = 1.0
        war_start = dt.date(1939, 9, 1)
        switch_date = min(civ_until, war_start)
        start = dt.date(1936, 1, 1)

        if economy == "growth":
            cg_free = 0.72 if growth_after is None else 0.67
            eco_mult = 1.08 if growth_after is None else 1.02
        else:
            cg_free = 0.56
            eco_mult = 0.88

        mil_ic_months = 0.0
        for m in range(72):
            day = _add_months(start, m)
            free_civ = max(4.0, civ * cg_free)
            if built_ref < refineries and day >= dt.date(1937, 1, 1):
                built_ref = min(refineries, built_ref + free_civ * 0.042)
            elif day < switch_date:
                civ += free_civ * 0.055
            else:
                mil += free_civ * 0.082
            months_since_switch = max(0, (day.year - switch_date.year) * 12 + (day.month - switch_date.month))
            eff = 0.55 + 0.35 * (1.0 - math.exp(-months_since_switch / 14.0))
            mil_ic_months += mil * eff

        # Fuel & rubber sufficiency relative to air + armor intensity
        needed_ref = 3.5 + 10.0 * (air_share + 0.85 * armor_share)
        ref_shortfall = max(0.0, needed_ref - refineries)
        ref_excess = max(0.0, refineries - 10.0)
        ref_mult = max(0.55, 1.0 - 0.032 * ref_shortfall - 0.012 * ref_excess)

        # Combined-arms allocation curves
        air_mult = max(0.50, 1.0 + 0.30 * (1.0 - ((air_share - 0.26) / 0.28) ** 2))
        armor_mult = max(0.50, 1.0 + 0.28 * (1.0 - ((armor_share - 0.20) / 0.24) ** 2))
        train_mult = max(0.65, 1.0 + 0.12 * (1.0 - ((train_cap - 1.35) / 1.40) ** 2))

        # USSR war timing relative to France (~1940-06) and 1948 deadline
        france_fall = dt.date(1940, 6, 15)
        barbarossa_ideal = dt.date(1941, 6, 22)
        if ussr_date < france_fall:
            early_years = (france_fall - ussr_date).days / 365.0
            ussr_mult = max(0.35, 0.72 - 0.35 * early_years)
        else:
            diff_years = (ussr_date - barbarossa_ideal).days / 365.0
            if diff_years <= 0.0:
                ussr_mult = 1.02 - 0.06 * abs(diff_years)
            else:
                ussr_mult = max(0.45, 1.02 - 0.09 * diff_years - 0.03 * (diff_years ** 2))
        if raw_ussr is None:
            ussr_mult *= 0.98

        return float(mil_ic_months * eco_mult * ref_mult * air_mult * armor_mult * train_mult * ussr_mult)


def _average_ranks(values):
    """1-based average ranks handling ties in O(n log n) pure Python."""
    n = len(values)
    order = sorted(range(n), key=values.__getitem__)
    ranks = [0.0] * n
    i = 0
    while i < n:
        j = i + 1
        while j < n and values[order[j]] == values[order[i]]:
            j += 1
        avg_rank = (i + 1 + j) / 2.0
        for k in range(i, j):
            ranks[order[k]] = avg_rank
        i = j
    return ranks


def spearman_rank_correlation(xs, ys):
    """Spearman rank correlation with average-rank tie handling (no scipy dependency)."""
    if len(xs) != len(ys) or not xs:
        raise ValueError("xs and ys must be nonempty sequences of equal length")
    n = len(xs)
    if n < 2:
        return 0.0
    rx = _average_ranks(list(xs))
    ry = _average_ranks(list(ys))
    mean = (n + 1) / 2.0
    num = sum((a - mean) * (b - mean) for a, b in zip(rx, ry))
    den_x = sum((a - mean) ** 2 for a in rx)
    den_y = sum((b - mean) ** 2 for b in ry)
    if den_x <= 0.0 or den_y <= 0.0:
        return 0.0
    return max(-1.0, min(1.0, num / math.sqrt(den_x * den_y)))


def compare_rankings(strategies, fast_scores, detailed_scores, min_rho=0.6):
    """Compare surrogate vs detailed rankings per PLAN.md Lot 6 checkpoint rule."""
    if not (len(strategies) == len(fast_scores) == len(detailed_scores)):
        raise ValueError("strategies, fast_scores, and detailed_scores must have equal length")
    rho = spearman_rank_correlation(fast_scores, detailed_scores)
    return dict(
        rho=rho,
        concordant=rho >= min_rho,
        n=len(strategies),
    )
