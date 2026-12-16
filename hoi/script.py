"""Interpreter of the game scripts: scopes, conditions, effects, variables, weights.

Conditions are three-valued: True, False, or None when they cannot be evaluated. Effects whose
condition is None do not run. Nothing is silently dropped: every name that is not interpreted is
counted in world.unknown_* (not studied) or world.deferred (assigned to a later lot of PLAN.md).
Triggers are registered in triggers.py and effects in effects.py.
"""
import datetime as dt
import re

from clausewitz import items, get
from .world import Country, State, number

TRIGGERS = {}
EFFECTS = {}
DEFERRED = {}          # name -> lot of PLAN.md that will interpret it
COSMETIC = set()       # display only
MAX_DEPTH = 24
TAG = re.compile(r"^([A-Z][A-Z0-9]{2}|D\d\d)$")
KEYWORDS = {"AND", "OR", "NOT"}
CONTROL = {"if": "if", "else_if": "else_if", "else": "else"}


def trigger(*names):
    def register(f):
        for n in names:
            TRIGGERS[n] = f
        return f
    return register


def effect(*names):
    def register(f):
        for n in names:
            EFFECTS[n] = f
        return f
    return register


class Ctx:
    """Where a script runs: current scope, ROOT, FROM chain, PREV chain, temporaries."""

    __slots__ = ("w", "this", "root", "froms", "prevs", "temps", "targets", "depth")

    def __init__(self, world, root, froms=(), targets=None, this=None, prevs=(), temps=None, depth=0):
        self.w = world
        self.root = world.countries[root] if isinstance(root, str) else root
        self.this = self.root if this is None else this
        self.froms = tuple(world.countries[f] if isinstance(f, str) else f for f in froms)
        self.prevs = prevs
        self.temps = {} if temps is None else temps
        self.targets = {} if targets is None else targets
        self.depth = depth

    def into(self, obj, deeper=0):
        c = Ctx.__new__(Ctx)
        c.w, c.root, c.froms, c.temps, c.targets = self.w, self.root, self.froms, self.temps, self.targets
        c.this, c.prevs, c.depth = obj, (self.this,) + self.prevs, self.depth + deeper
        return c

    @property
    def country(self):
        """The current scope as a country (a state stands for its owner)."""
        if isinstance(self.this, Country):
            return self.this
        if isinstance(self.this, State) and self.this.owner:
            return self.w.countries[self.this.owner]
        return None

    @property
    def state(self):
        return self.this if isinstance(self.this, State) else None


# ---------------------------------------------------------------- scopes
def is_scope_key(k):
    head = k.split(".")[0]
    return (k.isdigit() or (TAG.match(head) is not None and head not in KEYWORDS) or head.startswith(("event_target:", "var:"))
            or head in ("ROOT", "THIS", "PREV", "FROM", "root", "this", "prev", "from", "owner", "OWNER", "controller",
                        "CONTROLLER", "capital_scope", "CAPITAL", "overlord", "OVERLORD", "faction_leader", "mainland"))


def resolve(ctx, token):
    """Country or State named by a token, or None."""
    if isinstance(token, (Country, State)):
        return token
    if not isinstance(token, str) or not token:
        return None
    w = ctx.w
    found = w.countries.get(token)
    if found is not None:
        return found
    if token.startswith("var:"):
        return as_scope(ctx, raw_variable(ctx, token[4:]))
    if token.startswith("event_target:"):
        name = token[13:].split(".")[0]
        found = ctx.targets.get(name, w.event_targets.get(name))
        rest = token[13:].split(".")[1:]
        for part in rest:
            found = step(ctx, found, part)
        return found
    if "." in token:
        parts = token.split(".")
        found = resolve(ctx, parts[0])
        for part in parts[1:]:
            if part.upper() == "PREV" and parts[0].upper() == "PREV":
                found = ctx.prevs[1] if len(ctx.prevs) > 1 else None
            elif part.upper() == "FROM" and parts[0].upper() == "FROM":
                found = ctx.froms[1] if len(ctx.froms) > 1 else None
            else:
                found = step(ctx, found, part)
        return found
    if token.isdigit():
        return w.states.get(int(token))
    upper = token.upper()
    if upper == "ROOT":
        return ctx.root
    if upper == "THIS":
        return ctx.this
    if upper == "PREV":
        return ctx.prevs[0] if ctx.prevs else ctx.this
    if upper == "FROM":
        return ctx.froms[0] if ctx.froms else None
    if TAG.match(token):
        return alias(ctx, token)
    return step(ctx, ctx.this, token)


_ALIASES = {}


def aliases():
    """Names the files give to a country recognised by its situation (`common/country_tag_aliases`: SPA, SPD, VIC...)."""
    if not _ALIASES:
        from .content import each
        for _, root in each("common", "country_tag_aliases", "*.txt"):
            for tag, body in items(root):
                if isinstance(body, list) and TAG.match(tag):
                    _ALIASES[tag] = body
        _ALIASES.setdefault("", [])
    return _ALIASES


def alias(ctx, tag):
    """The country an alias designates now, or None."""
    body = aliases().get(tag)
    if not body:
        return None
    w = ctx.w
    name = get(body, "variable")
    if name:
        head, _, rest = name.partition(".")
        holder = w.countries.get(head) if rest else None
        return as_scope(ctx.into(holder) if holder else ctx, raw_variable(ctx.into(holder) if holder else ctx, rest or name))
    target = get(body, "global_event_target")
    if target:
        return w.event_targets.get(target)
    original = get(body, "original_tag")
    score = get(body, "country_score")
    condition = [x for x in body if x[0] not in ("original_tag", "country_score", "fallback")]
    best = None
    for c in w.countries.values():
        if c.original_tag != original:
            continue
        inner = Ctx(w, c)
        if condition and check(inner, condition) is not True:
            continue
        if score is None:
            rank = 0.0
        else:
            rank = value(inner, get(score, "base"), 0)
            for _, m in items(score, "modifier"):
                rest = [x for x in m if x[0] not in ("add", "factor")]
                if check(inner, rest) is True:
                    rank = (rank + value(inner, get(m, "add"), 0)) * value(inner, get(m, "factor"), 1)
        if best is None or (rank, w.exists(c.tag)) > best[0]:
            best = ((rank, w.exists(c.tag)), c)
    return best[1] if best else None


def step(ctx, obj, part):
    """One relation from a scope: owner, controller, capital, overlord, faction leader."""
    w = ctx.w
    if obj is None:
        return None
    key = part.lower()
    if key == "from":
        return ctx.froms[0] if ctx.froms else None
    if key == "owner" and isinstance(obj, State):
        return w.countries.get(obj.owner)
    if key == "controller" and isinstance(obj, State):
        return w.countries.get(obj.controller)
    if key in ("capital_scope", "capital", "mainland"):
        country = obj if isinstance(obj, Country) else w.countries.get(obj.owner)
        return w.states.get(country.capital) if country else None
    country = obj if isinstance(obj, Country) else w.countries.get(obj.owner)
    if key == "overlord":
        return w.countries.get(country.overlord) if country and country.overlord else None
    if key == "faction_leader":
        faction = w.faction_of(country.tag) if country else None
        return w.countries[faction.leader] if faction else None
    if part.isdigit():
        return w.states.get(int(part))
    if TAG.match(part):
        return w.countries.get(part) or alias(ctx, part)
    return None


def as_scope(ctx, value):
    if isinstance(value, (Country, State)):
        return value
    if isinstance(value, str):
        return resolve(ctx, value)
    if isinstance(value, float):
        return ctx.w.states.get(int(value))
    return None


def tag_of(ctx, token):
    """Tag designated by a token in an argument position."""
    obj = resolve(ctx, token)
    if isinstance(obj, Country):
        return obj.tag
    if isinstance(obj, State):
        return obj.owner
    return None


def state_of(ctx, token):
    if token is None:
        return ctx.state
    obj = resolve(ctx, token)
    if isinstance(obj, State):
        return obj
    x = value(ctx, token)
    return ctx.w.states.get(int(x)) if x is not None else None


# ---------------------------------------------------------------- variables
def variable_slot(ctx, name):
    """(dictionary, key) where a variable lives."""
    w = ctx.w
    if name.startswith("var:"):
        name = name[4:]
    holder = ctx.this
    if "@" in name:
        base, _, suffix = name.partition("@")
        obj = resolve(ctx, suffix)
        name = base + "@" + (obj.tag if isinstance(obj, Country) else str(obj.id) if isinstance(obj, State) else suffix)
    if "." in name:
        parts = name.split(".")
        scope, name = ".".join(parts[:-1]), parts[-1]
        if scope == "global":
            return w.variables, name
        holder = resolve(ctx, scope)
    if name in ctx.temps:
        return ctx.temps, name
    variables = getattr(holder, "variables", None)
    if variables is None:
        return {}, name
    return variables, name


def raw_variable(ctx, name):
    container, key = variable_slot(ctx, name)
    return container.get(key)


def game_variable(ctx, name):
    """Values the engine exposes as variables."""
    w, head = ctx.w, ctx.this
    if name.startswith("var:") and ":" in name[4:]:
        scope_var, _, rest = name[4:].partition(":")
        head = resolve(ctx, "var:" + scope_var)
        name = rest
    elif name.startswith("var:"):
        name = name[4:]
    if "." in name:
        scope, _, name = name.rpartition(".")
        head = resolve(ctx, scope) if scope != "global" else None
    base, _, suffix = name.partition("@")
    _CORE_FAC = {
        "num_of_military_factories_in_cores": "arms_factory",
        "num_of_civilian_factories_in_cores": "industrial_complex",
        "num_of_naval_factories_in_cores": "dockyard",
    }
    if base in _CORE_FAC and isinstance(head, Country):
        ctrl_tag = tag_of(ctx, suffix) if suffix else head.tag
        btype = _CORE_FAC[base]
        return float(sum(s.buildings[btype] for s in w.states.values() if head.tag in s.cores and s.controller == ctrl_tag))
    if base in ("party_popularity", "party_popularity_100") and isinstance(head, Country):
        ideology = suffix or head.government
        if ideology == "ruling_party":
            ideology = head.government
        return head.popularity.get(ideology, 0.0) * (100 if base.endswith("100") else 1)
    if base == "opinion" and suffix and isinstance(head, Country):
        other = resolve(ctx, suffix)
        return w.opinion(head.tag, other.tag) if isinstance(other, Country) else 0.0
    if base == "building_level" and isinstance(head, State):
        return float(head.buildings[suffix])
    if base.endswith("_level") and isinstance(head, State) and base[:-6] in w.c.buildings:
        return float(head.buildings[base[:-6]])
    if name == "num_owned_controlled_states" and isinstance(head, Country):
        return float(len(w.owned[head.tag] & w.controlled[head.tag]))
    if name == "threat":
        return w.tension / 100
    if name == "num_days":
        return float((w.date - dt.date(1936, 1, 1)).days)
    if isinstance(head, State):
        if name in ("id",):
            return float(head.id)
        if name in head.buildings:
            return float(head.buildings[name])
        rec = w.occupied.get(head.id)
        if name == "resistance":
            return rec["res"] if rec else 0.0
        if name == "compliance":
            return rec["com"] if rec else 0.0
    if isinstance(head, Country):
        if name == "political_power":
            return head.political_power
        if name == "stability":
            return head.stability
        if name == "war_support":
            return head.war_support
        if name in ("num_of_factories", "num_of_civilian_factories", "num_of_military_factories",
                    "num_of_naval_factories"):
            return float(factory_count(w, head.tag, name))
        if name == "num_owned_states":
            return float(len(w.owned[head.tag]))
        if name == "num_controlled_states":
            return float(len(w.controlled[head.tag]))
        if name in ("capital",):
            return float(head.capital or 0)
        from . import forces
        return forces.army_variable(w, head, base, suffix)
    return None


def factory_count(w, tag, name):
    kinds = {"num_of_civilian_factories": ("industrial_complex",), "num_of_military_factories": ("arms_factory",),
             "num_of_naval_factories": ("dockyard",)}.get(name, ("industrial_complex", "arms_factory", "dockyard"))
    return w.factories(tag, kinds)


def value(ctx, token, default=None):
    """Number designated by a token: literal, variable, game value or math block."""
    if isinstance(token, list):
        return math_block(ctx, token, 0.0)
    if isinstance(token, (int, float)):
        return float(token)
    if token is None:
        return default
    if isinstance(token, State):
        return float(token.id)
    if isinstance(token, Country):
        return country_number(ctx.w, token)
    x = number(token)
    if x is not None:
        return x
    if token in ("yes", "no"):
        return 1.0 if token == "yes" else 0.0
    fallback = None
    if "?" in token:
        token, _, f = token.partition("?")
        fallback = number(f)
    if "^" in token:
        name, _, index = token.partition("^")
        container, key = variable_slot(ctx, name)
        array = array_values(ctx, name)
        if index == "num":
            return float(len(array))
        i = value(ctx, index)
        if i is not None and 0 <= int(i) < len(array):
            return value(ctx, array[int(i)], default)
        return fallback if fallback is not None else 0.0
    found = raw_variable(ctx, token)
    if found is not None:
        if isinstance(found, Country):
            return country_number(ctx.w, found)
        return float(found.id) if isinstance(found, State) else number(found, default)
    found = game_variable(ctx, token)
    if found is not None:
        return found
    obj = resolve(ctx, token) if is_scope_key(token) else None
    if isinstance(obj, State):
        return float(obj.id)
    if isinstance(obj, Country):
        return country_number(ctx.w, obj)
    if fallback is not None:
        return fallback
    ctx.w.errors["unset variable " + token.split("@")[0]] += 1
    return 0.0                      # the engine reads an unset variable as zero


MATH = {"add": lambda a, b: a + b, "subtract": lambda a, b: a - b, "multiply": lambda a, b: a * b,
        "divide": lambda a, b: a / b if b else 0.0, "modulo": lambda a, b: a % b if b else 0.0,
        "min": max, "max": min}     # `min = x` bounds the result from below


def country_number(w, country):
    """A country stored in a variable compares equal to itself and to nothing else."""
    numbers = getattr(w, "country_numbers", None)
    if numbers is None:
        numbers = w.country_numbers = {}
    return float(numbers.setdefault(country.tag, 100000 + len(numbers)))


def math_block(ctx, block, start):
    out = start
    for k, v in items(block):
        if k == "value":
            out = value(ctx, v, 0.0)
        elif k in MATH:
            out = MATH[k](out, value(ctx, v, 0.0))
        elif k == "round":
            out = float(round(out))
    return out


def array_values(ctx, name):
    w = ctx.w
    scope, _, key = name.rpartition(".")
    holder = ctx.this if not scope else (None if scope == "global" else resolve(ctx, scope))
    if key == "faction_members" and isinstance(holder, Country):
        faction = w.faction_of(holder.tag)
        return [w.countries[t] for t in faction.members] if faction else []
    if key == "subjects" and isinstance(holder, Country):
        return [w.countries[t] for t in w.subjects(holder.tag)]
    if key == "enemies" and isinstance(holder, Country):
        return [w.countries[t] for t in sorted(w.enemies(holder.tag))]
    if key == "neighbors" and isinstance(holder, Country):
        return [w.countries[t] for t in sorted(w.neighbours(holder.tag))]
    if key == "owned_states" and isinstance(holder, Country):
        return [w.states[i] for i in sorted(w.owned[holder.tag])]
    if key == "controlled_states" and isinstance(holder, Country):
        return [w.states[i] for i in sorted(w.controlled[holder.tag])]
    if key in ctx.temps and isinstance(ctx.temps[key], list):
        return ctx.temps[key]
    if scope == "global":
        return w.arrays.get(key, [])
    return holder.arrays.get(key, []) if holder is not None else []


def array_store(ctx, name):
    scope, _, key = name.rpartition(".")
    if scope == "global":
        return ctx.w.arrays.setdefault(key, [])
    holder = ctx.this if not scope else resolve(ctx, scope)
    if holder is None:
        return []
    return holder.arrays.setdefault(key, [])


def compare(actual, op, wanted):
    """Plain bool or None: a numpy bool would pass neither `is True` nor `is False` in `check`."""
    if actual is None or wanted is None:
        return None
    if op == ">":
        return bool(actual > wanted)
    if op == "<":
        return bool(actual < wanted)
    if op == ">=":
        return bool(actual >= wanted)
    if op == "<=":
        return bool(actual <= wanted)
    if op == "!=":
        return bool(abs(actual - wanted) > 1e-9)
    return bool(abs(actual - wanted) < 1e-9)


def parse_date(text):
    try:
        y, m, d = (int(x) for x in str(text).split(".")[:3])
        return dt.date(y, m, d)
    except ValueError:
        return None


# ---------------------------------------------------------------- conditions
# Pre-resolved fast path for condition blocks (bit-exact with interpreter, eliminates
# repeated `.lower()` and `TRIGGERS`/`CONTROL` dict lookups over 1M+ daily calls).
_COMPILED_BLOCKS: dict[int, tuple[list, tuple]] = {}
_COMPILED_MAX = 8192


def _compile_block(block):
    bid = id(block)
    cached = _COMPILED_BLOCKS.get(bid)
    if cached is not None and cached[0] is block:
        return cached[1]
    plan = []
    for k, op, v in block:
        if k is None:
            continue
        kl = k.lower()
        ctrl = CONTROL.get(kl)
        if ctrl and isinstance(v, list):
            plan.append((1, ctrl, k, op, v))
        else:
            f = TRIGGERS.get(k) or TRIGGERS.get(kl)
            if f is not None:
                plan.append((0, f, k, op, v))
            else:
                plan.append((2, None, k, op, v))
    compiled = tuple(plan)
    if len(_COMPILED_BLOCKS) >= _COMPILED_MAX:
        _COMPILED_BLOCKS.clear()
    _COMPILED_BLOCKS[bid] = (block, compiled)
    return compiled


def _branches(v):
    """(conditions, old-style else) of an if block. An else that follows an inner if belongs to that inner if."""
    body, other, inner_if = [], [], False
    for x in v:
        if x[0] == "limit":
            continue
        kind = CONTROL.get(str(x[0]).lower())
        inner_if |= kind == "if"
        (other if kind in ("else", "else_if") and not inner_if else body).append(x)
    return body, other


def check(ctx, block):
    """AND of a block of conditions, with if / else_if / else chains."""
    if not block:
        return True
    result = True
    taken = None
    compiled = _compile_block(block) if isinstance(block, list) else None
    if compiled is not None:
        for mode, fn_or_ctrl, k, op, v in compiled:
            if mode == 0:
                r = fn_or_ctrl(ctx, op, v)
            elif mode == 2:
                r = condition(ctx, k, op, v)
            else:
                control = fn_or_ctrl
                if control != "if" and taken is not False:
                    continue
                limit = True if control == "else" else check(ctx, get(v, "limit", []))
                taken = limit
                r = True
                if limit is not False:
                    r = check(ctx, _branches(v)[0])
                    if limit is None and r is not True:
                        r = None
                else:                       # old style: else written inside the failed if
                    inner = _branches(v)[1]
                    if inner:
                        r = check(ctx, [("if", "=", [("limit", "=", [("always", "=", "no")])])] + inner)
            if r is False:
                return False
            if r is None:
                result = None
        return result

    for k, op, v in block:
        if k is None:
            continue
        control = CONTROL.get(k.lower())
        if control and isinstance(v, list):
            if control != "if" and taken is not False:
                continue
            limit = True if control == "else" else check(ctx, get(v, "limit", []))
            taken = limit
            r = True
            if limit is not False:
                r = check(ctx, _branches(v)[0])
                if limit is None and r is not True:
                    r = None
            else:                       # old style: else written inside the failed if
                inner = _branches(v)[1]
                if inner:
                    r = check(ctx, [("if", "=", [("limit", "=", [("always", "=", "no")])])] + inner)
        else:
            r = condition(ctx, k, op, v)
        if r is False:
            return False
        if r is None:
            result = None
    return result


def any_of(ctx, block):
    result = False
    for n, (k, op, v) in enumerate(block):
        if k is None:
            continue
        if k.lower() in CONTROL:
            if CONTROL[k.lower()] != "if":
                continue
            chain = [(k, op, v)]                  # the else / else_if that follow are part of the same answer
            for x in block[n + 1:]:
                if CONTROL.get(str(x[0]).lower()) not in ("else", "else_if"):
                    break
                chain.append(x)
            r = check(ctx, chain)
        else:
            r = condition(ctx, k, op, v)
        if r is True:
            return True
        if r is None:
            result = None
    return result


def condition(ctx, k, op, v):
    f = TRIGGERS.get(k) or TRIGGERS.get(k.lower())
    if f is not None:
        return f(ctx, op, v)
    w = ctx.w
    kind = KINDS.get(k)
    if kind is None:
        kind = KINDS[k] = classify(w.c, k)
    scripted, iterator, character, scope = kind
    if scripted is not None:
        return call_trigger(ctx, k, scripted, v)
    if iterator and isinstance(v, list) and iterator[0] in ("any", "all"):
        return quantify(ctx, iterator[0], iterator[1], v)
    if isinstance(v, list) and character:
        w.deferred[("4", "character scope")] += 1
        return None
    if isinstance(v, list) and scope:
        obj = resolve(ctx, k)
        if obj is None:
            return False
        return check(ctx.into(obj), v)
    if k in w.c.buildings and ctx.state is not None:
        return compare(float(ctx.state.buildings[k]), op, value(ctx, v))
    if k in w.c.buildings and ctx.country is not None and not isinstance(v, list):   # `synthetic_refinery < 8`
        total = sum(w.states[i].buildings[k] for i in w.owned[ctx.country.tag])
        return compare(float(total), op, value(ctx, v))
    if k in DEFERRED:
        w.deferred[(DEFERRED[k], k)] += 1
    else:
        w.unknown_triggers[k] += 1
    return None


KINDS = {}


def classify(c, k):
    """(scripted trigger, iterator, is a character, is a scope) for a condition name."""
    m = ITERATOR.match(k)
    iterator = (m.group(1), m.group(2)) if m and m.group(2) in COLLECTIONS else None
    return c.scripted_triggers.get(k), iterator, k in c.characters, is_scope_key(k)


def substitute(block, params):
    def sub(text):
        if not isinstance(text, str) or "$" not in text:
            return text
        for name, replacement in params.items():
            text = text.replace(f"${name}$", replacement)
        return text

    return [(sub(k), op, substitute(v, params) if isinstance(v, list) else sub(v)) for k, op, v in block]


def call_trigger(ctx, name, body, v):
    if ctx.depth > MAX_DEPTH:
        return None
    inner = ctx.into(ctx.this, 1)
    inner.prevs = ctx.prevs
    if isinstance(v, list):
        return check(inner, substitute(body, {k: x for k, x in items(v) if isinstance(x, str)}))
    r = check(inner, body)
    if v == "no":
        return None if r is None else not r
    return r


# ---------------------------------------------------------------- collections
def _countries(ctx):
    return [c for t, c in ctx.w.countries.items() if ctx.w.owned[t]]


def _states(ctx, ids):
    return [ctx.w.states[i] for i in sorted(ids)]


def _of_country(f):
    def get_them(ctx, body=None):
        c = ctx.country
        return [] if c is None else f(ctx, c)
    return get_them


COLLECTIONS = {
    "country": lambda ctx, body=None: _countries(ctx),
    "other_country": lambda ctx, body=None: [c for c in _countries(ctx) if c is not ctx.country],
    "neighbor_country": _of_country(lambda ctx, c: [ctx.w.countries[t] for t in sorted(ctx.w.neighbours(c.tag))]),
    "enemy_country": _of_country(lambda ctx, c: [ctx.w.countries[t] for t in sorted(ctx.w.enemies(c.tag))]),
    "allied_country": _of_country(lambda ctx, c: [ctx.w.countries[t] for t in sorted(ctx.w.allies(c.tag))]),
    "subject_country": _of_country(lambda ctx, c: [ctx.w.countries[t] for t in sorted(ctx.w.subjects(c.tag))]),
    "occupied_country": _of_country(lambda ctx, c: [x for x in _countries(ctx) if any(
        x.tag in ctx.w.states[i].cores for i in ctx.w.controlled[c.tag] if ctx.w.states[i].owner != c.tag)]),
    "possible_country": lambda ctx, body=None: list(ctx.w.countries.values()),
    "country_with_original_tag": lambda ctx, body=None: [
        c for c in _countries(ctx) if c.original_tag == get(body or [], "original_tag_to_check")],
    "other_country_with_original_tag": lambda ctx, body=None: [
        c for c in _countries(ctx) if c is not ctx.country and
        c.original_tag == get(body or [], "original_tag_to_check")],
    "state": lambda ctx, body=None: list(ctx.w.states.values()),
    "owned_state": _of_country(lambda ctx, c: _states(ctx, ctx.w.owned[c.tag])),
    "controlled_state": _of_country(lambda ctx, c: _states(ctx, ctx.w.controlled[c.tag])),
    "owned_controlled_state": _of_country(
        lambda ctx, c: _states(ctx, ctx.w.owned[c.tag] & ctx.w.controlled[c.tag])),
    "core_state": _of_country(lambda ctx, c: [s for s in ctx.w.states.values() if c.tag in s.cores]),
    "neighbor_state": lambda ctx, body=None: [] if ctx.state is None else _states(
        ctx, ctx.w.c.state_neighbours.get(ctx.state.id, ())),
}
ITERATOR = re.compile(r"^(any|all|every|random)_(.+)$")
PARAMETERS = ("original_tag_to_check", "limit", "random_select_amount", "tooltip", "display_individual_scopes", "include_invisible",
              "prioritize", "random_list_weight")


def quantify(ctx, kind, name, body):
    members = COLLECTIONS[name](ctx, body)
    body = [x for x in body if x[0] not in ("tooltip", "original_tag_to_check")]
    unknown = False
    for obj in members:
        r = check(ctx.into(obj), body)
        if r is True and kind == "any":
            return True
        if r is False and kind == "all":
            return False
        unknown |= r is None
    if unknown:
        return None
    return kind == "all"


def select(ctx, kind, name, body):
    """Members an every_ / random_ effect applies to."""
    members = COLLECTIONS[name](ctx, body)
    limit = get(body, "limit", [])
    chosen = [o for o in members if check(ctx.into(o), limit) is True]
    amount = get(body, "random_select_amount")
    if kind == "random":
        ctx.w.rng.shuffle(chosen)
        prioritize = get(body, "prioritize")
        if isinstance(prioritize, list):
            first = {int(float(x)) for _, _, x in prioritize if number(x) is not None}
            chosen.sort(key=lambda o: getattr(o, "id", None) not in first)
        return chosen[:int(value(ctx, amount, 1))]
    if amount is not None:
        ctx.w.rng.shuffle(chosen)
        return chosen[:int(value(ctx, amount, len(chosen)))]
    return chosen


# ---------------------------------------------------------------- effects
def run(ctx, block):
    taken = True
    for k, _, v in block:
        if k is None:
            continue
        control = CONTROL.get(k.lower())
        if control and isinstance(v, list):
            if control != "if" and taken:
                continue
            ok = control == "else" or check(ctx, get(v, "limit", [])) is True
            taken = ok
            body, alternative, inner_if = [], [], False
            for x in v:
                inner = CONTROL.get(str(x[0]).lower())
                if inner == "if":
                    inner_if = True
                if x[0] == "limit":
                    continue
                (alternative if inner in ("else", "else_if") and not inner_if else body).append(x)
            if ok:
                run(ctx, body)
            elif alternative:           # old style: else written inside the failed if
                run(ctx, [("if", "=", [("limit", "=", [("always", "=", "no")])])] + alternative)
            continue
        apply(ctx, k, v)


def apply(ctx, k, v):
    f = EFFECTS.get(k) or EFFECTS.get(k.lower())
    if f is not None:
        f(ctx, v)
        return
    if k in COSMETIC:
        return
    w = ctx.w
    scripted = w.c.scripted_effects.get(k)
    if scripted is not None:
        if ctx.depth <= MAX_DEPTH:
            inner = ctx.into(ctx.this, 1)
            inner.prevs = ctx.prevs
            if isinstance(v, list):
                scripted = substitute(scripted, {a: x for a, x in items(v) if isinstance(x, str)})
            run(inner, scripted)
        return
    m = ITERATOR.match(k)
    if m and isinstance(v, list) and m.group(2) in COLLECTIONS and m.group(1) in ("every", "random"):
        body = [x for x in v if x[0] not in PARAMETERS]
        for obj in select(ctx, m.group(1), m.group(2), v):
            run(ctx.into(obj), body)
        return
    if isinstance(v, list) and k in w.c.characters:
        w.deferred[("4", "character scope")] += 1
        return
    if isinstance(v, list) and is_scope_key(k):
        obj = resolve(ctx, k)
        if obj is not None:
            run(ctx.into(obj), v)
        return
    if k in DEFERRED:
        w.deferred[(DEFERRED[k], k)] += 1
    else:
        w.unknown_effects[k] += 1


# ---------------------------------------------------------------- weights
def weight(ctx, block, default=1.0):
    """ai_chance, ai_will_do, mean_time_to_happen, plan weights: base then modifiers in order."""
    if not isinstance(block, list):
        return value(ctx, block, default)
    out = default
    for k, v in items(block):
        if k in ("base", "factor", "weight"):
            out = value(ctx, v, out)
        elif k in ("months", "days", "years"):
            out = value(ctx, v, out) * {"months": 30.0, "days": 1.0, "years": 365.0}[k]
        elif k == "add":
            out += value(ctx, v, 0.0)
        elif k == "modifier":
            conditions = [x for x in v if x[0] not in ("factor", "add", "base")]
            if check(ctx, conditions) is True:
                for a, x in items(v):
                    if a == "factor":
                        out *= value(ctx, x, 1.0)
                    elif a == "add":
                        out += value(ctx, x, 0.0)
                    elif a == "base":
                        out = value(ctx, x, out)
    return out


from . import triggers, effects, forces, effects_more       # noqa: E402,F401  registration
from . import balance_of_power, effects_rest       # noqa: E402,F401
from . import effects_characters, effects_economy, effects_intel, effects_civil_war   # noqa: E402,F401
from . import effects_projects   # noqa: E402,F401  (special projects, scientists, nukes: lot 7.6)
