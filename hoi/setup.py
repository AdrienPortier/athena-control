"""The world of 1 January 1936: history files executed as effects. Later bookmarks are skipped."""
from clausewitz import items, get, values

from . import forces, industry
from .effects import appoint
from .script import Ctx, run, check, weight
from .world import World, DATED, number


def new_world(settings=None, journal=True):
    w = World(settings, journal=journal)
    _states(w)
    _countries(w)
    _default_laws(w)
    for country in w.countries.values():
        appoint(w, country)
    for tag, country in w.countries.items():
        if w.owned[tag]:
            for name in country.oobs:
                forces.load_oob(w, country, name)
    _focus_trees(w)
    industry.refresh(w)
    w.journal.rows.clear()          # setting up the start is not an action
    w.tension = 0.0
    return w


def _states(w):
    for ident, block in w.c.state_history.items():
        state = w.states[ident]
        history = get(block, "history", [])
        owner = get(history, "owner")
        if owner is None:
            continue
        w.set_owner(state, owner)
        _state_history(w, state, history)


def _state_history(w, state, block):
    ctx = Ctx(w, state.owner, this=state)
    for k, op, v in block:
        if k is None or DATED.match(k) or k == "owner":
            continue
        if k == "controller":
            w.set_controller(state, v)
        elif k == "victory_points":
            pair = values(v)
            state.victory_points[int(float(pair[0]))] = float(pair[1])
        elif k == "buildings":
            _buildings(w, ctx, state, v)
        elif k in ("if", "IF"):
            if check(ctx, get(v, "limit", [])) is True:
                _state_history(w, state, [x for x in v if x[0] not in ("limit", "else")])
            else:
                for a, alternative in items(v, "else"):
                    _state_history(w, state, alternative)
        else:
            run(ctx, [(k, op, v)])


def _buildings(w, ctx, state, block):
    for kind, level in items(block):
        if kind.isdigit():
            built = state.province_buildings.setdefault(int(kind), {})
            for name, x in items(level):
                if isinstance(x, list):
                    if check(ctx, get(x, "allowed", [])) is not True:
                        continue
                    x = get(x, "level", 1)
                built[name] = number(x, 0)
        elif isinstance(level, list):
            if check(ctx, get(level, "allowed", [])) is True:
                state.buildings[kind] = number(get(level, "level", 1), 0)
        else:
            state.buildings[kind] = number(level, 0)


def _countries(w):
    for tag in w.c.tags:
        history = w.c.history.get(tag)
        if history is None:
            continue
        ctx = Ctx(w, tag)
        run(ctx, [x for x in history if x[0] is None or not DATED.match(x[0])])


def _default_laws(w):
    defaults = {}
    for name, (slot, body) in w.c.ideas.items():
        prefixed = len(name) > 3 and name[:3].isupper() and name[3] == "_"
        if slot in w.c.law_slots and get(body, "default") == "yes" and not prefixed:
            defaults.setdefault(slot, name)
    for country in w.countries.values():
        held = {w.c.ideas[i][0] for i in country.ideas if i in w.c.ideas}
        for slot, name in defaults.items():
            if slot in ("economy", "trade_laws", "mobilization_laws") and slot not in held:
                country.ideas.add(name)


def _focus_trees(w):
    default = next((name for name, t in w.c.trees.items() if t["default"]), None)
    for tag, country in w.countries.items():
        if not w.exists(tag):
            country.tree = default
            continue
        country.tree = choose_tree(w, tag) or country.tree or default


def choose_tree(w, tag):
    """Tree whose country weight is highest and positive."""
    best, score = None, 0.0
    ctx = Ctx(w, tag)
    for name, tree in w.c.trees.items():
        if tree["select"]:
            s = weight(ctx, tree["select"], 1.0)
            if s > score:
                best, score = name, s
    return best
