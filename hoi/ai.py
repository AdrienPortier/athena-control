"""Reconstructed opponent policy: focuses, decisions, event options, laws.

The weights (ai_will_do, ai_chance, ai_strategy_plans) are read from the files. How the engine turns
weights into a choice is not in the files: ASSUMED a draw proportional to the weight.
This Python policy reads vanilla priorities but does not execute the game's native AI.
"""
import datetime as dt
from collections import Counter

from clausewitz import items, get, values

from .script import Ctx, alias, aliases, check, value, weight
from .world import Country
from . import focus as focuses
from . import characters, forces, industry, logistics, psi, research


OTHER_EVERY = 6        # ASSUMED: one project in six is not a factory; the weights of the game's AI (CONSTRUCTION_PRIO_*) are not all in the files
FORT_LEVEL = 3         # ASSUMED: level at which the AI stops fortifying a province
CIVILIAN_MODE_END = dt.date(1938, 1, 1)      # ASSUMED: the recorded games show next to no military factory built before 1938
NAVY = 100             # ASSUMED: ships from which a country keeps building dockyards
# "Normalized threat" of the wanted army, fitted to the divisions of every country in the twelve saves of the recorded games (tools/compare_truth.py):
# the great powers aim at three times the need from factories and men, a small country at peace hardly recruits
THREAT_MAJOR, THREAT_WAR, THREAT_NEAR, THREAT_QUIET = 3.0, 1.5, 1.2, 0.35
ARMY_APPETITE = {"ITA": 2.2, "JAP": 1.9, "USA": 1.6, "CHI": 1.2}          # great powers that aim lower than THREAT_MAJOR, same fit
RESEARCH_NEED = 0.1    # ASSUMED: weight of one point of a plan's `research` block (fitted on the techs of eight countries in the saves)
QUEUE = 0.17           # divisions in training per division in the field, same saves
WAR_ECONOMY = 1.6      # ASSUMED: military factories wanted per civilian one, at war against at peace
ASSUMPTIONS = [
    "IA, usines : la cible industrial_complex passe d'abord, un chantier sur deux va aux autres cibles (building_target), le reste suit "
    "un rapport militaires / civiles (paramètre ai.mil_per_civ, plus added_military_to_civilian_factory_ratio) et chantiers navals / militaires (ai.dock_per_mil)",
    "IA, armée : le nombre de divisions voulu vaut le besoin tiré des usines et des hommes (WANTED_UNITS_*) fois une menace : 3 pour une grande "
    "puissance (1,2 à 2,2 pour CHI, USA, JAP, ITA), 1,5 pour un petit pays en guerre, 1,2 si un voisin est en guerre, 0,35 sinon (paramètre ai.wanted_units)",
]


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
                if target in aliases():                       # SPA, SPD...: the country it names today
                    found = alias(ctx, target)
                    target = found.tag if isinstance(found, Country) else target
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
        """candidates: (name, body, target) that can be taken now. They go by `ai_will_do`, shaken by
        NAI.DECISION_PRIORITY_RANDOMIZER. ASSUMED: at most three at a time."""
        w = self.w
        scored = []
        shake = w.c.defines.get("NAI", {}).get("DECISION_PRIORITY_RANDOMIZER", 0.1)
        for name, body, target in candidates:
            ctx = Ctx(w, country, froms=(target,) if target else ())
            x = weight(ctx, get(body, "ai_will_do", []), 1.0)
            if x > 0:
                scored.append((x * (1 + shake * w.rng.random()), name, body, target))
        scored.sort(key=lambda s: -s[0])
        return [(n, b, t) for _, n, b, t in scored[:3]]

    # ---------------- industry, army, research ----------------
    def choose_research(self, w, country, options):
        """Score of each technology after the NAI.RESEARCH_* defines, then a draw among those close to the best one."""
        ctx = Ctx(w, country)
        techs = research.tree(w.c).techs
        d = w.c.defines.get("NAI", {})
        wishes = Counter()                       # `research` blocks of the active plans, by category
        for _, body in self.active.get(country.tag, []):
            for k, v in items(get(body, "research", [])):
                wishes[k] += value(ctx, v, 0.0)
        asked = self.strategy_values(country, "research_weight_factor")
        year = w.date.year + w.date.timetuple().tm_yday / 365
        base_days = d.get("RESEARCH_BASE_DAYS", 60)
        scores = []
        for name in options:
            body = techs[name]
            ahead = research.years_ahead(w, body)
            x = weight(ctx, get(body, "ai_will_do", []), 1.0) if ahead <= 1 else 0.0
            if x > 0:
                categories = {k for _, block in items(body, "categories") for k in values(block)}
                x *= 1 + RESEARCH_NEED * sum(wishes[k] for k in categories)
                x *= max(0.0, 1 + asked.get(name, 0.0) / 100)
                behind = max(0.0, year - value(ctx, get(body, "start_year", "1936"), 1936))
                x *= 1 + d.get("RESEARCH_YEARS_BEHIND_FACTOR", 0.2) * behind
                x /= 1 + d.get("RESEARCH_AHEAD_OF_TIME_FACTOR", 4.0) * ahead
                days = 100 * value(ctx, get(body, "research_cost", "1"), 1.0)
                x *= 1 + d.get("RESEARCH_LENGTH_FACTOR", 3) * (base_days + 100) / (base_days + days)
            scores.append(x)
        best = max(scores, default=0.0)
        if best <= 0:
            return None
        close = d.get("RESEARCH_WEIGHT_TRUNCATION_THRESHOLD", 0.75) * best
        return w.rng.choice([n for n, x in zip(options, scores) if x >= close])

    def choose_supply(self, w, country, queued):
        """Railways and hubs of a hungry front come before everything else (CONSTRUCTION_PRIO_RAILWAY)."""
        return logistics.wanted(w, country, queued) if w.enemies(country.tag) else None

    def factory_order(self, w, country, queued, wanted):
        """Factory kinds in order of need, from the targets and ratios of common/ai_strategy (see ASSUMPTIONS)."""
        have = {kind: sum(w.states[i].buildings[kind] for i in w.owned[country.tag]) + sum(1 for p in queued if p["kind"] == kind)
                for kind in ("industrial_complex", "arms_factory", "dockyard")}
        civ, mil, dock = have["industrial_complex"], have["arms_factory"], have["dockyard"]
        rest = ("industrial_complex", "arms_factory", "dockyard")
        if wanted.get("industrial_complex", 0) > civ:              # BUILDING_TARGETS_BUILDING_PRIORITIES
            return rest
        missing = {k: 1 - have[k] / wanted[k] for k in ("arms_factory", "dockyard") if wanted.get(k, 0) > have[k]}
        if missing and country.projects_started % 2 == 0:          # one project in two goes to the other targets
            first = max(missing, key=lambda k: (missing[k], k))
            return (first,) + tuple(k for k in rest if k != first)
        # "first year civilian factory mode" of NAI.MAX_THREAT_FOR_FIRST_YEAR_CIVILIAN_MODE
        added = sum(self.strategy_values(country, "added_military_to_civilian_factory_ratio").values()) / 100
        early = w.date < CIVILIAN_MODE_END and w.tension < 60 and not w.enemies(country.tag) and added <= 0
        share = (psi.literal(w, "ai.mil_per_civ", 0.35) + added) * (WAR_ECONOMY if w.enemies(country.tag) else 1.0)
        docks = sum(self.strategy_values(country, "dockyard_to_military_factory_ratio").values()) / 100
        if sum(n for n in country.fleet.values() if n > 0) >= NAVY and not early:
            docks = max(docks, psi.literal(w, "ai.dock_per_mil", 0.5))
        if not early and dock < docks * mil:
            return ("dockyard", "arms_factory", "industrial_complex")
        if not early and mil < share * civ:
            return ("arms_factory", "industrial_complex", "dockyard")
        return rest

    def wanted_divisions(self, w, country):
        """Size of the army the AI aims at (NAI.WANTED_UNITS_*: weights of factories, manpower and fronts)."""
        d = w.c.defines["NAI"]
        want = (d.get("WANTED_UNITS_WEIGHT_FACTORIES", 0.45) * d.get("WANTED_UNITS_INDUSTRY_FACTOR", 1.6) * country.eco["mil"]
                + d.get("WANTED_UNITS_WEIGHT_MANPOWER", 0.3) * forces.recruitable(w, country) / d.get("WANTED_UNITS_MANPOWER_DIVISOR", 21000))
        if w.is_major(country.tag):
            want *= ARMY_APPETITE.get(country.original_tag, THREAT_MAJOR)
        elif w.enemies(country.tag):
            want *= THREAT_WAR
        else:
            want *= THREAT_NEAR if any(w.enemies(t) for t in self._neighbours(country.tag)) else THREAT_QUIET
        for v in self.strategy_values(country, "ai_wanted_divisions_factor").values():
            want *= max(0.1, 1 + (v if abs(v) < 1 else v / 100))
        return min(d.get("WANTED_UNITS_MAX_WANTED_CAP", 500), want * psi.literal(w, "ai.wanted_units", 1.0))

    def _neighbours(self, tag):
        """Countries whose land touches this one's, read once a month on the map."""
        w = self.w
        month = (w.date.year, w.date.month)
        if getattr(self, "_near_month", None) != month:
            self._near_month, self._near = month, {}
            ctrl, geo = getattr(getattr(w, "theatre", None), "ctrl", None), getattr(getattr(w, "theatre", None), "geo", None)
            for p, t in (ctrl or {}).items():
                for q in geo.near.get(p, ()):
                    other = ctrl.get(q)
                    if t is not None and other is not None and other != t:
                        self._near.setdefault(t, set()).add(other)
        return self._near.get(tag, ())

    # ---------------- advisors ----------------
    def choose_advisors(self, w, country):
        """The AI spends its political power on advisors and companies. ASSUMED: drawn by `ai_will_do`, at most two a month; the
        engine does not call it while a conscription law is urgent."""
        for _ in range(2):
            if country.political_power < characters.MILITARY_ADVISOR_COST:
                return
            found, weights = [], []
            ctx = Ctx(w, country)
            full = {}
            for ch in characters.members(w, country):
                for token, role in ch.advisor_roles.items():
                    slot = role["slot"]
                    if token in country.ideas or role["cost"] > country.political_power:
                        continue
                    if slot not in full:
                        full[slot] = len(characters.hired_in_slot(w, country, slot)) >= characters.SLOT_CAPACITY.get(slot, 1)
                    if full[slot]:
                        continue
                    x = weight(ctx, get(characters.advisor_block(ch.name, token), "ai_will_do", []), 1.0)
                    if x > 0:
                        found.append(token)
                        weights.append(x)
            picked = draw(w.rng, found, weights)
            if picked is None:
                return
            if characters.hire_advisor(w, country, picked) is None:
                w.log(country.tag, "advisor", "hire", picked)

    def choose_construction(self, w, country, queued, civ_until=None, targets=None):
        """(state id, building[, province]) or None. `civ_until` and `targets` are the player's choices."""
        wanted = self.strategy_values(country, "building_target") if targets is None else targets
        if civ_until is None:
            kinds = self.factory_order(w, country, queued, wanted)
        else:                                                     # a player's switch date
            late = w.date >= civ_until or w.enemies(country.tag)
            kinds = ("arms_factory", "industrial_complex") if late else ("industrial_complex", "arms_factory")
        first = tuple(kind for kind in ("synthetic_refinery", "fuel_silo")       # ASSUMED: before factories
                      if wanted.get(kind, 0) > sum(w.states[i].buildings[kind] for i in w.owned[country.tag])
                      + sum(1 for p in queued if p["kind"] == kind))
        every = OTHER_EVERY
        if every and country.projects_started % every == every - 1:
            other = self.other_building(w, country, queued)
            if other:
                return other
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

    def other_building(self, w, country, queued):
        """Infrastructure, anti-air, air bases, radars and forts, which the game's AI builds between factories (see OTHER_EVERY)."""
        mine = [w.states[i] for i in w.owned[country.tag] & w.controlled[country.tag]]
        fight = bool(w.enemies(country.tag))
        turn = country.projects_started // OTHER_EVERY

        def industry_of(s):
            return s.buildings["industrial_complex"] + s.buildings["arms_factory"] + s.buildings["dockyard"]

        def most(kind, limit, key):
            rows = [s for s in mine if s.buildings[kind] < limit and industry.room(w, country, s, kind, queued)]
            s = max(rows, key=lambda s: (key(s), -s.id), default=None)
            return (s.id, kind) if s is not None and key(s) > 0 else None
        if fight or country.justifying or w.tension > 30:
            order = ("bunker", "anti_air_building", "infrastructure", "air_base", "radar_station")
        else:
            order = ("infrastructure", "infrastructure", "air_base", "anti_air_building", "bunker")
        kind = order[turn % len(order)]
        if kind == "bunker":
            return self.fort(w, country, mine, queued)
        if kind == "radar_station" and not industry.unlocked(w, country, kind):
            kind = "anti_air_building"
        return most(kind, 5 if kind != "air_base" else 10, industry_of if kind != "infrastructure" else
                    lambda s: industry_of(s) + 0.1 * sum(s.resources.values()))

    def fort(self, w, country, mine, queued):
        """One more level of land fort on the border with an enemy or with a country that claims or justifies against us."""
        from .geography import geography
        geo = geography(w.c)
        threats = set(w.enemies(country.tag)) | {t for t, c in w.countries.items() if country.tag in c.justifying or country.tag in c.wargoals}
        if not threats:
            return None
        busy = {p.get("province") for p in queued}
        rows = []
        for s in mine:
            for p in s.provinces:
                if p in geo.near and p not in busy:
                    level = s.province_buildings.get(p, {}).get("bunker", 0)
                    if level < FORT_LEVEL and any(q in geo.state_of and w.states[geo.state_of[q]].controller in threats for q in geo.near[p]):
                        rows.append((level, -s.victory_points.get(p, 0), p, s.id))
        if not rows:
            return None
        _, _, p, i = min(rows)
        return i, "bunker", p

    def choose_training(self, w, country):
        mix = forces.training_mix(country)
        if not mix or len(country.training) >= max(2, round(QUEUE * len(country.divisions))):
            return None
        if len(country.divisions) + len(country.training) >= self.wanted_divisions(w, country):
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
        need["motorized_equipment"] += country.truck_need      # lorries of the supply hubs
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
