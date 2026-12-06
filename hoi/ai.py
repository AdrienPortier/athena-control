"""Reconstructed opponent policy: focuses, decisions, event options, laws.

The weights (ai_will_do, ai_chance, ai_strategy_plans) are read from the files. How the engine turns
weights into a choice is not in the files: ASSUMED a draw proportional to the weight.
This Python policy reads vanilla priorities but does not execute the game's native AI.
"""
import datetime as dt
from collections import Counter

from clausewitz import items, get, values

from .script import Ctx, check, value, weight
from . import focus as focuses
from . import forces, industry, research


class AI:
    """Default policy. A player policy overrides the methods it wants to decide itself."""

    def __init__(self, world):
        self.w = world
        self._plans = {}
        for name, body in world.c.plans.items():
            allowed = get(body, "allowed", [])
            tag = None
            for k, v in items(allowed):
                if k in ("original_tag", "tag"):
                    tag = v
            self._plans.setdefault(tag, []).append((name, body))
        self.active = {}                      # tag -> list of active plan bodies
        self._strategies = {}
        self._reversed = {}                   # country named by the entries -> bodies marked `reversed`
        for name, body in world.c.strategies.items():
            if get(body, "reversed") == "yes":
                for target in {get(v, "id") for _, v in items(body, "ai_strategy")}:
                    self._reversed.setdefault(target, []).append(body)
                continue
            tag = next((v for k, v in items(get(body, "allowed", [])) if k in ("original_tag", "tag")), None)
            self._strategies.setdefault(tag, []).append(body)
        self._entries_cache = (None, {})

    # ---------------- strategy plans ----------------
    def refresh_plans(self, country):
        self._entries_cache = (None, {})
        ctx = Ctx(self.w, country)
        out = []
        for name, body in self._plans.get(country.original_tag, []) + self._plans.get(None, []):
            if check(ctx, get(body, "allowed", [])) is not True:
                continue
            enable = get(body, "enable", [])
            if check(ctx, enable) is not True:
                continue
            abort = get(body, "abort")
            if abort and check(ctx, abort) is True:
                continue
            out.append((name, body))
        self.active[country.tag] = out

    def _on(self, country, body):
        """Whether the conditions of a strategy hold for this country."""
        ctx = Ctx(self.w, country)
        if any(isinstance(b, list) and check(ctx, b) is not True
               for b in (get(body, "allowed"), get(body, "enable"))):
            return False
        abort = get(body, "abort")
        return not (abort and check(ctx, abort) is True)

    def _entries(self, country):
        """The ai_strategy entries this country applies now."""
        d, cache = getattr(self, "_entries_cache", (None, {}))
        if d != self.w.date:
            cache = {}
            self._entries_cache = (self.w.date, cache)
        sig = (country.tag, len(country.ai_strategy), len(country.done), country.focus, len(self.w.wars))
        cached = cache.get(country.tag)
        if cached is not None and cached[0] == sig:
            return cached[1]
        blocks = []
        for body in self._strategies.get(country.original_tag, []) + self._strategies.get(None, []):
            if self._on(country, body):
                blocks += [v for _, v in items(body, "ai_strategy")]
        for _, body in self.active.get(country.tag, []):
            blocks += [v for _, v in items(body, "ai_strategy")]
        out = blocks + country.ai_strategy
        cache[country.tag] = (sig, out)
        return out

    def strategy_values(self, country, kind):
        """target -> summed value of the active ai_strategy entries of one type.

        `kind` may be "type:action" for the diplo_action types, whose entries also name an action.
        A `reversed` strategy is the other way round: for every country whose conditions hold, the
        country named by `id` gets the entry, with that country as target (read from how the files use it).
        """
        kind, _, action = kind.partition(":")
        wanted = lambda e: get(e, "type") == kind and (not action or get(e, "target") == action)
        ctx = Ctx(self.w, country)
        out = {}
        for entry in self._entries(country):
            if wanted(entry):
                target = get(entry, "id")
                out[target] = out.get(target, 0.0) + value(ctx, get(entry, "value"), 0.0)
        for body in self._reversed.get(country.original_tag, []):
            entries = [v for _, v in items(body, "ai_strategy") if wanted(v) and get(v, "id") == country.original_tag]
            if not entries:
                continue
            for tag, other in self.w.countries.items():
                if tag != country.tag and self.w.exists(tag) and self._on(other, body):
                    for entry in entries:
                        out[tag] = out.get(tag, 0.0) + value(Ctx(self.w, other), get(entry, "value"), 0.0)
        return out

    def dont_join(self, country):
        """(ally, enemy or None) pairs of the `dont_join_wars_with` entries."""
        return {(get(e, "id"), get(e, "target_country")) for e in self._entries(country)
                if get(e, "type") == "dont_join_wars_with"}

    # ---------------- diplomacy ----------------
    def choose_guarantees(self, country):
        """ASSUMED: guarantee a country whose summed `protect` value reaches 100."""
        return [t for t, v in sorted(self.strategy_values(country, "protect").items()) if v >= 100]

    # ---------------- focuses ----------------
    def choose_focus(self, country):
        w = self.w
        available = focuses.available(w, country)
        if w.settings.historical and country.tag != w.settings.player:
            ctx = Ctx(w, country)
            tree = w.c.trees.get(country.tree, {}).get("focuses", {})
            available = [n for n in available if check(ctx, get(tree[n], "historical_ai", [])) is not False]
        if not available:
            return None
        plans = self.active.get(country.tag, [])
        tree = w.c.trees[country.tree]["focuses"]
        for _, body in plans:           # an ordered list in a plan is followed first
            for name in values(get(body, "ai_national_focuses", [])):
                if name in available:
                    return name
        ctx = Ctx(w, country)
        weights = []
        for name in available:
            x = weight(ctx, get(tree[name], "ai_will_do", []), 1.0)
            for _, body in plans:
                factor = get(get(body, "focus_factors", []), name)
                if factor is not None:
                    x *= value(ctx, factor, 1.0)
            weights.append(max(0.0, x))
        return draw(w.rng, available, weights)

    # ---------------- events ----------------
    def choose_option(self, country, ident, options, ctx):
        """options: option blocks whose trigger holds."""
        weights = [max(0.0, weight(ctx, get(o, "ai_chance", []), 1.0)) for o in options]
        picked = draw(self.w.rng, list(range(len(options))), weights)
        return 0 if picked is None else picked

    # ---------------- decisions ----------------
    def choose_decisions(self, country, candidates):
        """candidates: (name, body, target) that can be taken now. ASSUMED: each is taken with a
        probability growing with its weight, at most three at a time."""
        w = self.w
        scored = []
        for name, body, target in candidates:
            ctx = Ctx(w, country, froms=(target,) if target else ())
            x = weight(ctx, get(body, "ai_will_do", []), 1.0)
            if x > 0:
                scored.append((x * w.rng.random(), name, body, target))
        scored.sort(key=lambda s: -s[0])
        return [(n, b, t) for _, n, b, t in scored[:3]]

    # ---------------- industry, army, research ----------------
    def choose_research(self, w, country, options):
        ctx = Ctx(w, country)
        techs = research.tree(w.c).techs
        weights = []
        for name in options:
            body = techs[name]
            ahead = research.years_ahead(w, body)
            x = weight(ctx, get(body, "ai_will_do", []), 1.0) if ahead <= 1 else 0.0
            weights.append(max(0.0, x) * (0.5 if ahead > 0 else 1.0))
        return draw(w.rng, options, weights)

    def choose_construction(self, w, country, queued, civ_until=dt.date(1937, 7, 1), targets=None):
        """(state id, building) or None. `civ_until` and `targets` are the player's choices."""
        late = w.date >= civ_until or w.enemies(country.tag)
        kinds = ("arms_factory", "industrial_complex") if late else ("industrial_complex", "arms_factory")
        wanted = self.strategy_values(country, "building_target") if targets is None else targets
        first = tuple(kind for kind in ("synthetic_refinery", "fuel_silo")       # ASSUMED: before factories
                      if wanted.get(kind, 0) > sum(w.states[i].buildings[kind] for i in w.owned[country.tag])
                      + sum(1 for p in queued if p["kind"] == kind))
        for kind in first + kinds:
            best = None
            for i in w.owned[country.tag]:
                state = w.states[i]
                if industry.room(w, country, state, kind, queued):
                    key = (state.buildings["infrastructure"], state.free_slots(), -i)
                    if best is None or key > best[0]:
                        best = (key, i)
            if best:
                return best[1], kind
        return None

    def choose_training(self, w, country):
        mix = forces.training_mix(country)
        if not mix or len(country.training) >= max(2, country.eco["mil"] // 3):
            return None
        have = Counter(d["template"] for d in country.divisions + country.training)
        ready = [name for name in mix if forces.can_train(w, country, name)]
        return min(ready, key=lambda n: (have[n] / mix[n], n)) if ready else None

    def choose_production(self, w, country):
        """item -> military factories."""
        eco = country.eco
        total_mil = eco["mil"]
        planes = {}
        for line in country.lines:
            if industry.PLANE in line["item"]:
                planes[line["item"]] = planes.get(line["item"], 0) + line["factories"]
        if country.air_share is None:
            used = sum(line["factories"] for line in country.lines)
            country.air_share = (sum(planes.values()) / used if used else 0.0, dict(planes))
        share, mix = country.air_share
        air_seats = min(total_mil, round(share * total_mil))
        wanted = industry.apportion(mix, air_seats)
        need = forces.deficit(country)
        build = forces.training_mix(country)
        reserve = max(4, total_mil // 4)
        if build:
            whole = sum(build.values())
            for name, n in build.items():
                template = country.templates.get(name)
                if template:
                    for item, amount in template["need"].items():
                        need[item] += amount * reserve * n / whole
        cost = {}
        for item, pieces in need.items():
            d = forces.design(w, country, item)
            if d and d["ic"] > 0:
                cost[item] = max(0.0, pieces - country.equipment[item]) * d["ic"]
        if not any(cost.values()):
            cost = {item: 1.0 for item in cost}
        ground = total_mil - sum(wanted.values())
        target = industry.apportion(cost, ground)
        current = {}
        for line in country.lines:
            if industry.PLANE not in line["item"]:
                current[line["item"]] = current.get(line["item"], 0) + line["factories"]
        # ASSUMED: a review moves half the way to the deficits' split, and no item in deficit drops under 4 %
        # (a line left empty restarts at a low efficiency, which the files make costly)
        now = sum(current.values())
        weights = {}
        for item in set(target) | set(current):
            weights[item] = 0.5 * target.get(item, 0) / max(1, ground) + (0.5 * current.get(item, 0) / now if now else 0.0)
        for item, pieces in cost.items():
            if pieces > 0:
                weights[item] = max(weights.get(item, 0.0), 0.04)
        wanted.update(industry.apportion(weights, ground))
        return wanted

    # ---------------- laws ----------------
    def choose_law(self, country, candidates):
        ctx = Ctx(self.w, country)
        weights = [max(0.0, weight(ctx, get(body, "ai_will_do", []), 0.0)) for _, body in candidates]
        return draw(self.w.rng, [n for n, _ in candidates], weights)


def draw(rng, items_, weights):
    total = sum(weights)
    if total <= 0:
        return None
    x = rng.random() * total
    for item, w in zip(items_, weights):
        x -= w
        if x < 0:
            return item
    return items_[-1]
