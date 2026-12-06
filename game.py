"""Peacetime game of one country: focuses (read and interpreted from the files) plus construction.

Focuses are choices. Conditions that cannot be evaluated are assumed true for availability
(and recorded), false inside effects and bypasses. Effects that are not interpreted are counted:
a search over this model is blind to them.
"""
import datetime as dt
from collections import Counter

import gamedata as g
import economy as e
from clausewitz import parse_file, items, get, values

KINDS = {"infrastructure": 0, "industrial_complex": 1, "arms_factory": 2, "dockyard": 3}
INFRA, CIV, MIL, DOCK, OTHER, EXTRA = range(6)
# production (the efficiency law is in the engine, not in the files: assumed)
MIL_SPEED = 4.5              # POWERED_FACTORY_SPEED_MIL
START_EFFICIENCY, MAX_EFFICIENCY = 10.0, 50.0      # BASE_FACTORY_START/MAX_EFFICIENCY_FACTOR
EFFICIENCY_GAIN = 0.001      # daily gain in points = this x maximum^2 / current (assumed)
SILENT = {"log", "custom_effect_tooltip", "effect_tooltip", "tooltip", "custom_tooltip", "name",
          "ai_chance", "unlock_decision_tooltip", "unlock_decision_category_tooltip", "add_news",
          "news_event", "set_cosmetic_tag", "play_sound", "goto_state", "custom_override_tooltip",
          "show_ideas_tooltip", "save_event_target_as", "save_global_event_target_as"}
BLOCKS = {"hidden_effect", "random_list_none"}
WAR_EFFECTS = {"start_civil_war", "declare_war_on"}


def num(x, variables=None):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None if variables is None else variables.get(x)


class Data:
    """Everything read once from the installation."""

    def __init__(self, tag="GER", assumptions=e.Assumptions(), strict=False):
        """strict: unknown conditions about other countries are false and they do not concede."""
        self.tag, self.a, self.strict = tag, assumptions, strict
        self.governments = {}
        for f in g.files("history", "countries", "*.txt"):
            politics = get(parse_file(f), "set_politics", [])
            self.governments[f.replace("\\", "/").split("/")[-1][:3]] = get(politics, "ruling_party")
        self.country = e.Country(tag)
        self.states = self.country.states
        self.dlcs = g.installed_dlcs()
        shore = {p for p, d in g.province_definitions().items() if d[2] and d[1] == "land"}
        self.coastal = {i for i, st in self.states.items() if shore & set(st.provinces)}
        self.costs = self.country.costs
        self.ideas = {}
        self.law_of = {}                      # law idea -> its category (one law per category)
        self.default_law = {}
        for f in g.files("common", "ideas", "*.txt"):
            for _, root in items(parse_file(f), "ideas"):
                for slot, category in items(root):
                    if isinstance(category, list):
                        for name, body in items(category):
                            if isinstance(body, list):
                                self.ideas[name] = e.numeric(get(body, "modifier", []))
                                if get(category, "law") == "yes":
                                    self.law_of[name] = slot
                                    prefixed = len(name) > 3 and name[:3].isupper() and name[3] == "_"
                                    if get(body, "default") == "yes" and not prefixed:
                                        self.default_law.setdefault(slot, name)
        self.dynamic = g.top_level(("common", "dynamic_modifiers", "*.txt"))
        self.scripted = g.top_level(("common", "scripted_effects", "*.txt"))
        self.events = {}
        for f in g.files("events", "*.txt"):
            for k, v in items(parse_file(f)):
                if k in ("country_event", "news_event") and isinstance(v, list):
                    self.events[get(v, "id")] = v
        self.focuses = self._focus_tree()
        history = parse_file(g.files("history", "countries", f"{tag} -*.txt")[0])
        self.start_dynamic = [get(v, "modifier") for k, _, v in history if k == "add_dynamic_modifier"]
        self.government = get(get(history, "set_politics", []), "ruling_party")

    def _focus_tree(self):
        name = {"GER": "germany"}.get(self.tag)
        if name is None:                      # no focus tree interpreted for this country
            self.constants = {}
            return {}
        out = {}

        def walk(block):
            for k, v in items(block):
                if k in ("focus", "shared_focus") and isinstance(v, list) and get(v, "id"):
                    out[get(v, "id")] = v
                elif k == "focus_tree":
                    walk(v)

        tree = parse_file(g.path("common", "national_focus", f"{name}.txt"))
        self.constants = {k: v for k, v in items(tree) if k.startswith("@")}
        walk(tree)
        return out


class Game:
    def __init__(self, data, switch="1938-01-01"):
        self.d = data
        self.switch = dt.date.fromisoformat(switch)
        self.day = e.START
        self.owner = {i: s.owner for i, s in data.states.items()}
        self.level = {}
        for i, s in data.states.items():
            if s.owner == data.tag:
                self._take(i)
        self.ideas = set(data.country.ideas)
        for slot, name in data.default_law.items():
            if slot in ("economy", "trade_laws", "mobilization_laws") and not any(
                    data.law_of.get(i) == slot for i in self.ideas):
                self.ideas.add(name)
        self.timed = {}
        self.dynamic = set(data.start_dynamic)
        self.variables = dict(data.country.variables)
        self.flags = set()
        self.done = set()
        self.government = data.government
        self.stability = data.a.stability
        self.war_support = 0.3
        self.slot_factor = 0.0
        self.tech_mods = Counter()
        self.techs = sorted((dt.date.fromisoformat(d), t) for t, d in data.a.techs)
        self.queue = []
        self.output = 0.0            # military factory-months weighted by output bonus
        self.ic = 0.0                # equipment produced, in industrial capacity
        self.efficiency, self.lines = START_EFFICIENCY, None
        self.focus, self.focus_end = None, None
        self.path = []
        self.ignored = Counter()
        self.assumed = Counter()

    def clone(self):
        other = Game.__new__(Game)
        other.__dict__.update(self.__dict__)
        for name in ("owner", "timed", "variables"):
            setattr(other, name, dict(getattr(self, name)))
        other.level = {k: v[:] for k, v in self.level.items()}
        for name in ("ideas", "dynamic", "flags", "done"):
            setattr(other, name, set(getattr(self, name)))
        other.tech_mods, other.ignored, other.assumed = Counter(self.tech_mods), Counter(self.ignored), Counter(self.assumed)
        other.techs, other.path = self.techs[:], self.path[:]
        other.queue = [p[:] for p in self.queue]
        return other

    def _take(self, i):
        if i not in self.level:
            s = self.d.states[i]
            self.level[i] = [int(s.buildings[k]) for k in KINDS] + [
                int(sum(s.buildings[k] for k in g.SHARED if k not in KINDS)), s.extra_slots]
        self.owner[i] = self.d.tag

    def mine(self):
        return [i for i in self.level if self.owner[i] == self.d.tag]

    def slots(self, i):
        s = self.d.states[i]
        return int((s.slots - s.extra_slots) * (1 + self.slot_factor)) + self.level[i][EXTRA]

    def free_slots(self, i):
        lv = self.level[i]
        return self.slots(i) - lv[CIV] - lv[MIL] - lv[DOCK] - lv[OTHER]

    def modifiers(self):
        total = Counter(self.tech_mods)
        for i in self.ideas:
            total.update(self.d.ideas.get(i, {}))       # Counter.update adds, keeps negatives
        for name in self.dynamic:
            for k, v in items(self.d.dynamic.get(name, [])):
                if k not in ("enable", "icon", "remove_trigger") and not isinstance(v, list):
                    x = num(v, self.variables)
                    if x is not None:
                        total[k] += x
        return total

    # ---------------- conditions: True, False or None (unknown) ----------------
    def check(self, block, scope):
        result = True
        for k, op, v in block:
            r = self.condition(k, op, v, scope)
            if r is False:
                return False
            if r is None:
                result = None
        return result

    def any_of(self, block, scope):
        result = False
        for k, op, v in block:
            r = self.condition(k, op, v, scope)
            if r is True:
                return True
            if r is None:
                result = None
        return result

    def compare(self, actual, op, v):
        x = num(v)
        if x is None:
            return None
        return {">": actual > x, "<": actual < x, "=": actual == x, ">=": actual >= x, "<=": actual <= x}.get(op)

    def condition(self, k, op, v, scope):
        me = self.d.tag
        state = scope if isinstance(scope, int) else None
        if k in ("AND", "hidden_trigger", "custom_trigger_tooltip"):
            return self.check([x for x in v if x[0] != "tooltip"], scope)
        if k == "OR":
            return self.any_of(v, scope)
        if k == "NOT":
            r = self.any_of(v, scope)
            return None if r is None else not r
        if k in ("if", "IF"):
            limit = self.check(get(v, "limit", []), scope)
            if limit is False:
                return True
            body = self.check([x for x in v if x[0] not in ("limit", "else", "ELSE")], scope)
            return body if limit else None
        if k in ("else", "ELSE", "tooltip"):
            return True
        if k == "always":
            return v == "yes"
        if k == "has_dlc":
            return v in self.d.dlcs
        if k in ("has_war_with", "is_in_faction", "is_in_faction_with"):
            return False if k == "has_war_with" or scope != me else None
        if k in ("has_war", "has_civil_war", "is_subject", "has_capitulated", "is_puppet"):
            return v != "yes"
        if k in ("tag", "original_tag"):
            return (scope if isinstance(scope, str) else me) == v
        if k == "has_completed_focus":
            return v in self.done if (scope == me or state is not None) else None
        if k == "has_government":
            return (self.government if scope == me else self.d.governments.get(scope)) == v
        if k == "has_idea":
            return v in self.ideas if scope == me else None
        if k == "has_country_flag" and not isinstance(v, list):
            return v in self.flags
        if k == "date":
            try:
                y, m, d = (int(x) for x in v.split(".")[:3])
            except ValueError:
                return None
            return self.day > dt.date(y, m, d) if op == ">" else self.day < dt.date(y, m, d)
        if k in ("owns_state", "has_full_control_of_state", "controls_state"):
            i = int(num(v)) if num(v) is not None else None
            owner = scope if isinstance(scope, str) else me
            return None if i is None else self.owner.get(i) == owner
        if k == "is_coastal" and state is not None:
            return (state in self.d.coastal) == (v == "yes")
        if k == "has_dynamic_modifier" and scope == me:
            return (get(v, "modifier") if isinstance(v, list) else v) in self.dynamic
        if k in ("is_controlled_by", "is_owned_by", "is_fully_controlled_by",
                 "is_owned_and_controlled_by") and state is not None:
            return self.owner.get(state) == (me if v in ("ROOT", "PREV", "THIS", me) else v)
        if k == "is_core_of" and state is not None:
            return (me if v in ("ROOT", "PREV", "THIS") else v) in self.d.states[state].cores
        if k == "infrastructure" and state is not None:
            lv = self.level.get(state)
            return self.compare(lv[INFRA] if lv else self.d.states[state].buildings["infrastructure"], op, v)
        if k == "free_building_slots" and state is not None:
            return self.free_slots(state) > 0 if state in self.level else None
        if k == "has_stability":
            return self.compare(self.stability, op, v)
        if k == "has_war_support":
            return self.compare(self.war_support, op, v)
        if k == "num_of_civilian_factories":
            return self.compare(sum(self.level[i][CIV] for i in self.mine()), op, v)
        if k in ("country_exists", "exists"):
            tag = v if k == "country_exists" else scope
            has = any(o == tag for o in self.owner.values())
            return has if k == "country_exists" else has == (v == "yes")
        if k.isdigit() and isinstance(v, list):
            return self.check(v, int(k))
        if len(k) == 3 and k.isupper() and k not in ("AND", "NOT") and isinstance(v, list):
            return self.check(v, k)
        if k == "ROOT" and isinstance(v, list):
            return self.check(v, me)
        if self.d.strict and isinstance(scope, str) and scope != me:
            return False
        self.assumed[k] += 1
        return None

    def add_idea(self, name):
        slot = self.d.law_of.get(name)
        if slot:
            self.ideas -= {i for i in self.ideas if self.d.law_of.get(i) == slot}
        self.ideas.add(name)

    # ---------------- effects ----------------
    def build(self, state, block):
        kind = get(block, "type")
        if state not in self.level or self.owner[state] != self.d.tag:
            return
        if kind not in KINDS:
            return
        n = int(num(get(block, "level", 1)) or 1)
        col = KINDS[kind]
        if col == INFRA:
            self.level[state][INFRA] = min(e.INFRA_CAP, self.level[state][INFRA] + n)
        else:
            n = min(n, max(0, self.free_slots(state)), e.CAP - self.level[state][col])
            self.level[state][col] += n

    def annex(self, target):
        for i, o in list(self.owner.items()):
            if o == target:
                self._take(i)

    def apply(self, block, scope, origin=None, depth=0, root=None):
        """scope: country tag or state id. root: recipient of the current event, origin: its sender (FROM)."""
        me = self.d.tag
        root = root or me
        mine = scope == me
        previous_if = True
        for k, _, v in block:
            if k is None or k in SILENT:
                continue
            if k in ("if", "IF", "else_if", "else", "ELSE"):
                if k not in ("if", "IF") and previous_if:
                    continue
                ok = k in ("else", "ELSE") or self.check(get(v, "limit", []), scope) is True
                previous_if = ok
                # an else written inside an if belongs to it unless it follows an inner if
                body, alternative, inner_if = [], [], False
                for x in v:
                    if x[0] in ("if", "IF"):
                        inner_if = True
                    if x[0] == "limit":
                        continue
                    (alternative if x[0] in ("else", "ELSE", "else_if") and not inner_if else body).append(x)
                if ok:
                    self.apply(body, scope, origin, depth, root)
                elif alternative:           # old style: else written inside the failed if
                    self.apply([('if', '=', [('limit', '=', [('always', '=', 'no')])])] + alternative,
                               scope, origin, depth, root)
                continue
            if k in BLOCKS:
                self.apply(v, scope, origin, depth, root)
            elif k.isdigit() and isinstance(v, list):
                self.apply(v, int(k), origin, depth, root)
            elif k in ("ROOT", "PREV") and isinstance(v, list):
                self.apply(v, root, origin, depth, root)
            elif k == "FROM" and isinstance(v, list):
                self.apply(v, origin or me, origin, depth, root)
            elif len(k) == 3 and k.isupper() and isinstance(v, list):
                self.apply(v, k, origin, depth, root)
            elif k == "capital_scope":
                self.apply(v, 64, origin, depth, root)
            elif k in ("every_core_state", "every_owned_state", "every_controlled_state", "random_core_state",
                       "random_owned_state", "random_owned_controlled_state", "random_controlled_state",
                       "every_owned_controlled_state"):
                if not mine:
                    continue
                limit = get(v, "limit", [])
                chosen = [i for i in self.mine()
                          if ("core" not in k or me in self.d.states[i].cores) and self.check(limit, i) is True]
                chosen.sort(key=lambda i: (-self.level[i][INFRA], -self.free_slots(i), i))
                count = int(num(get(v, "random_select_amount", 0)) or 0) or (1 if k.startswith("random") else len(chosen))
                body = [x for x in v if x[0] not in ("limit", "random_select_amount")]
                for i in chosen[:count]:
                    self.apply(body, i, origin, depth, root)
            elif k == "add_building_construction" and isinstance(scope, int):
                self.build(scope, v)
            elif k == "add_extra_state_shared_building_slots" and isinstance(scope, int):
                if scope in self.level:
                    self.level[scope][EXTRA] += int(num(v) or 0)
            elif k == "annex_country":
                target = get(v, "target")
                target = {"FROM": origin, "ROOT": root}.get(target, target)
                if mine and target and target != me:
                    self.annex(target)
            elif k == "transfer_state":
                i = int(num(v)) if num(v) is not None else (scope if isinstance(scope, int) else None)
                if i in self.d.states:
                    if mine:
                        self._take(i)
                    elif isinstance(scope, str):
                        self.owner[i] = scope
            elif k in ("country_event", "news_event"):
                ident = v if isinstance(v, str) else get(v, "id")
                event = self.d.events.get(ident)
                if event is None or depth > 8 or not isinstance(scope, str):
                    self.ignored["event not followed"] += 1
                    continue
                self.apply(get(event, "immediate", []), scope, root, depth + 1, scope)
                options = [o for a, o in items(event) if a == "option"
                           and self.check(get(o, "trigger", []), scope) is not False]
                if scope != me and not self.d.strict:    # other countries concede when they can
                    options.sort(key=lambda o: not ("annex_country" in str(o) or "transfer_state" in str(o)))
                    self.assumed["another country concedes"] += 1
                if options:
                    self.apply([x for x in options[0] if x[0] != "trigger"], scope, root, depth + 1, scope)
            elif not mine:
                continue
            elif k == "add_ideas":
                for name in (values(v) if isinstance(v, list) else [v]):
                    self.add_idea(name)
            elif k == "remove_ideas":
                for name in (values(v) if isinstance(v, list) else [v]):
                    self.ideas.discard(name)
            elif k == "swap_ideas":
                self.ideas.discard(get(v, "remove_idea"))
                self.add_idea(get(v, "add_idea"))
            elif k == "add_timed_idea":
                name = get(v, "idea")
                self.add_idea(name)
                self.timed[name] = self.day + dt.timedelta(days=int(num(get(v, "days", 0)) or 0))
            elif k == "add_dynamic_modifier":
                self.dynamic.add(get(v, "modifier"))
            elif k == "remove_dynamic_modifier":
                self.dynamic.discard(get(v, "modifier"))
            elif k in ("add_to_variable", "set_variable", "subtract_from_variable") and isinstance(v, list):
                if get(v, "var") is not None:
                    pairs = [(get(v, "var"), get(v, "value"))]
                else:
                    pairs = [(a, b) for a, b in items(v) if a != "tooltip"]
                for name, raw in pairs:
                    x = num(raw, self.variables)
                    if x is None:
                        continue
                    old = self.variables.get(name, 0)
                    self.variables[name] = x if k == "set_variable" else old + x if k == "add_to_variable" else old - x
            elif k == "set_country_flag":
                self.flags.add(v if isinstance(v, str) else get(v, "flag"))
            elif k == "clr_country_flag":
                self.flags.discard(v)
            elif k == "set_politics":
                self.government = get(v, "ruling_party", self.government)
            elif k == "add_stability":
                self.stability = min(1.0, max(0.0, self.stability + (num(v) or 0)))
            elif k == "add_war_support":
                self.war_support = min(1.0, max(0.0, self.war_support + (num(v) or 0)))
            elif k in self.d.scripted and v == "yes" and depth < 8:
                self.apply(self.d.scripted[k], scope, origin, depth + 1, root)
            else:
                self.ignored[k] += 1

    # ---------------- focuses ----------------
    def can_take(self, ident):
        f = self.d.focuses[ident]
        if ident in self.done or ident == self.focus:
            return False
        for k, v in items(f):
            if k == "prerequisite" and not any(x in self.done for _, x in items(v, "focus")):
                return False
            if k == "mutually_exclusive" and any(x in self.done for _, x in items(v, "focus")):
                return False
        branch = get(f, "allow_branch")
        if branch is not None and self.check(branch, self.d.tag) is False:
            return False
        reward = str(get(f, "completion_reward", []))
        if any(w in reward for w in WAR_EFFECTS):
            return False
        return self.check(get(f, "available", []), self.d.tag) is not False

    def start(self, ident):
        self.focus = ident
        cost = get(self.d.focuses[ident], "cost", "10") if ident else None
        weeks = num(self.d.constants.get(cost, cost)) if ident else None
        days = int(weeks * 7) if weeks is not None else 70 if ident else 30
        self.focus_end = self.day + dt.timedelta(days=days)

    def finish_focus(self):
        if self.focus:
            self.done.add(self.focus)
            self.path.append((self.focus_end, self.focus))
            self.apply(get(self.d.focuses[self.focus], "completion_reward", []), self.d.tag)
        self.focus, self.focus_end = None, None

    # ---------------- time ----------------
    def advance(self, until, step=1):
        d = self.d
        while self.day < until:
            days = min(step, (until - self.day).days)
            while self.techs and self.techs[0][0] <= self.day:
                name = self.techs.pop(0)[1]
                for k, v in e.numeric(d.country.tech[name]).items():
                    if k == "global_building_slots_factor":
                        self.slot_factor += v
                    elif k.startswith(("production_speed", "industrial_capacity", "production_factory")):
                        self.tech_mods[k] += v
            for name, end in list(self.timed.items()):
                if end <= self.day:
                    self.ideas.discard(name)
                    del self.timed[name]
            mods = self.modifiers()
            mine = self.mine()
            civ = sum(self.level[i][CIV] for i in mine)
            mil = sum(self.level[i][MIL] for i in mine)
            stab = max(0.0, (self.stability - 0.5) / 0.5)
            factor = mods["consumer_goods_factor"] + stab * d.country.stability_good.get("consumer_goods_factor", 0)
            ratio = max(0.1, mods["consumer_goods_expected_value"] * (1 + factor))
            free = max(0, civ - int((civ + mil) * ratio) - d.a.trade_civs)
            self.output += mil * (1 + mods["industrial_capacity_factory"]) * days / 30.4
            cap = MAX_EFFICIENCY + 100 * mods["production_factory_max_efficiency_factor"]
            first = START_EFFICIENCY + 100 * mods["production_factory_start_efficiency_factor"]
            if self.lines is not None and mil > self.lines:      # new factories dilute the average
                self.efficiency = (self.efficiency * self.lines + first * (mil - self.lines)) / mil
            self.lines = mil
            bonus_output = mods["industrial_capacity_factory"] + stab * d.country.stability_good.get(
                "industrial_capacity_factory", 0)
            self.ic += days * mil * MIL_SPEED * self.efficiency / 100 * (1 + bonus_output)
            self.efficiency = min(cap, self.efficiency + days * EFFICIENCY_GAIN * cap * cap / self.efficiency)

            capacity, index = free, 0
            kind = "industrial_complex" if self.day < self.switch else "arms_factory"
            col = KINDS[kind]
            while capacity > 0:
                if index >= len(self.queue):
                    queued = Counter(p[0] for p in self.queue)
                    room = [i for i in mine if self.free_slots(i) > queued[i] and self.level[i][col] + queued[i] < e.CAP]
                    if not room:
                        break
                    best = max(room, key=lambda i: (self.level[i][INFRA], self.free_slots(i), -i))
                    self.queue.append([best, kind, 0.0])
                p = self.queue[index]
                i, k = p[0], p[1]
                if self.free_slots(i) <= 0:           # a focus filled the slot meanwhile
                    self.queue.pop(index)
                    continue
                n = min(e.CIVS_PER_PROJECT, capacity)
                capacity -= n
                bonus = mods["production_speed_buildings_factor"] + mods[f"production_speed_{k}_factor"]
                p[2] += days * n * d.a.powered_speed * max(0.1, 1 + bonus) * (1 + d.a.infra_per_level * self.level[i][INFRA])
                if p[2] >= d.costs[k]:
                    self.level[i][KINDS[k]] += 1
                    self.queue.pop(index)
                else:
                    index += 1
            self.day += dt.timedelta(days=days)

    def totals(self):
        mine = self.mine()
        return (sum(self.level[i][CIV] for i in mine), sum(self.level[i][MIL] for i in mine),
                sum(self.level[i][DOCK] for i in mine))
