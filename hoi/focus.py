"""National focuses: what can be chosen, how long it takes, what completing it does.

From the files: cost x 7 days, prerequisites (all blocks, any focus inside a block), exclusions,
available, bypass, cancel, allow_branch. From NFocus: 1 day of progress per day, at most 10 days saved
while idle. ASSUMED: a focus costs no political power; an unevaluable `available` blocks the focus.
"""
from clausewitz import items, get, values

from .script import Ctx, check, run, value

DAYS_PER_WEEK_COST = 7
SAVED_MAX = 10.0


def body_of(w, country, name):
    return w.c.trees.get(country.tree, {}).get("focuses", {}).get(name) or w.c.focus_index.get(name)


def groups(body, key):
    return [[x for _, x in items(v, "focus")] for k, v in items(body) if k == key]


class Index:
    """Per tree: prerequisites and exclusions, read once."""

    cache = {}

    @classmethod
    def of(cls, w, tree):
        found = cls.cache.get(tree)
        if found is None:
            found = []
            for name, body in w.c.trees[tree]["focuses"].items():
                found.append((name, groups(body, "prerequisite"),
                              [x for g in groups(body, "mutually_exclusive") for x in g],
                              get(body, "allow_branch"), get(body, "available")))
            cls.cache[tree] = found
        return found


def available(w, country):
    if country.tree not in w.c.trees:
        return []
    ctx = Ctx(w, country)
    done = country.done
    out = []
    for name, need, exclusive, branch, condition in Index.of(w, country.tree):
        if name in done or name == country.focus:
            continue
        if any(not any(x in done for x in group) for group in need if group):
            continue
        if any(x in done for x in exclusive):
            continue
        if branch is not None and check(ctx, branch) is False:
            continue
        if condition is not None and check(ctx, condition) is not True:
            continue
        out.append(name)
    return out


def duration(w, country, name):
    body = body_of(w, country, name)
    cost = value(Ctx(w, country), get(body, "cost", "10"), 10.0)
    return max(1.0, cost * DAYS_PER_WEEK_COST - country.focus_discount.get(name, 0.0))


def start(w, country, name, origin="rule"):
    country.focus = name
    country.focus_days, country.stored_days = country.stored_days, 0.0
    select = get(body_of(w, country, name), "select_effect")
    if select:
        run(Ctx(w, country), select)
    w.log(country.tag, "focus", "start", name, origin=origin)


def complete(w, country, name, reward=True):
    country.done[name] = w.date
    if reward:
        run(Ctx(w, country), get(body_of(w, country, name), "completion_reward", []))
    w.log(country.tag, "focus", "complete" if reward else "bypass", name)


def daily(w, country):
    """One day of the current focus: bypass, cancel, progress, completion."""
    if country.focus is None:
        country.stored_days = min(SAVED_MAX, country.stored_days + 1)
        return
    name = country.focus
    body = body_of(w, country, name)
    if body is None:
        country.focus = None
        return
    ctx = Ctx(w, country)
    bypass = get(body, "bypass")
    if bypass and check(ctx, bypass) is True:
        country.focus = None
        complete(w, country, name, reward=False)
        return
    cancel = get(body, "cancel")
    exclusive = [x for g in groups(body, "mutually_exclusive") for x in g]
    invalid = any(x in country.done for x in exclusive) or (cancel and check(ctx, cancel) is True)
    if not invalid and get(body, "cancel_if_invalid", "yes") == "yes" and get(body, "continue_if_invalid") != "yes":
        condition = get(body, "available")
        invalid = condition is not None and check(ctx, condition) is False
    if invalid:
        country.focus = None
        w.log(country.tag, "focus", "cancel", name)
        return
    country.focus_days += 1
    if country.focus_days >= duration(w, country, name):
        country.focus, country.focus_days = None, 0.0
        complete(w, country, name)
