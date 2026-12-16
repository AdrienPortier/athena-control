"""Balances of power (common/bop): the modifiers of the range where the needle stands, its weekly drift, and their script."""
import glob

import gamedata as g
from clausewitz import get, items

from .content import load
from .script import DEFERRED, Ctx, run, value
from .effects import country_effect
from .triggers import country_trigger

ASSUMPTIONS = [
    "équilibre des pouvoirs : l'aiguille bouge une fois par semaine de 7 x power_balance_daily + power_balance_weekly (modificateurs du pays et "
    "modificateurs ajoutés par script) ; une plage s'applique de sa borne basse incluse à sa borne haute exclue",
]
_FILES = {}


def definitions():
    if not _FILES:
        for path in glob.glob(g.path("common", "bop", "*.txt")):
            for name, body in items(load(path)):
                if isinstance(body, list):
                    _FILES[name] = body
    return _FILES


def _sides(country, name):
    body = definitions().get(name, [])
    return country.balance_sides.get(name) or (get(body, "left_side"), get(body, "right_side"))


def _range(country, name):
    """The block of the range in force, or None."""
    body = definitions().get(name)
    if body is None:
        return None
    x = country.balances[name]
    active = _sides(country, name)
    blocks = [r for _, r in items(body, "range")]
    for _, side in items(body, "side"):
        if get(side, "id") in active:
            blocks += [r for _, r in items(side, "range")]
    for r in blocks:
        low, high = float(get(r, "min", -1)), float(get(r, "max", 1))
        if low <= x < high or (x >= 1 and high >= 1):
            return r
    return None


def modifiers(w, country):
    """Sum of the modifiers of the ranges in force and of the modifiers added to the balances."""
    out = {}
    for name in country.balances:
        blocks = [get(_range(country, name) or [], "modifier", [])]
        blocks += [w.c.modifiers.get(m, []) if hasattr(w.c, "modifiers") else [] for m in country.balance_mods.get(name, ())]
        for block in blocks:
            for k, v in items(block):
                if not isinstance(v, list):
                    out[k] = out.get(k, 0.0) + value(Ctx(w, country), v, 0.0)
    return out


def _extra(w):
    """Static modifiers of common/modifiers, where the modifiers of the balances are written."""
    if not hasattr(w.c, "modifiers"):
        w.c.modifiers = {}
        for path in glob.glob(g.path("common", "modifiers", "*.txt")):
            for k, v in items(load(path)):
                if isinstance(v, list):
                    w.c.modifiers[k] = v
    return w.c.modifiers


def weekly(w):
    from .modifiers import total
    _extra(w)
    for country in list(w.countries.values()):
        if not country.balances or not w.owned.get(country.tag):
            continue
        m = total(w, country, "power_balance_daily", "power_balance_weekly")
        for name in list(country.balances):
            move(w, country, name, 7 * m["power_balance_daily"] + m["power_balance_weekly"])


def move(w, country, name, step):
    """Move the needle; entering and leaving a range runs its scripts."""
    before = _range(country, name)
    country.balances[name] = max(-1.0, min(1.0, country.balances[name] + step))
    after = _range(country, name)
    if after is not before:
        for block, key in ((before, "on_deactivate"), (after, "on_activate")):
            script = get(block or [], key)
            if isinstance(script, list) and name in country.balances:
                run(Ctx(w, country), script)


@country_effect("set_power_balance")
def _set(ctx, c, v):
    name = get(v, "id")
    if name is None:
        return
    start = get(v, "set_value")
    if start is None:
        start = c.balances.get(name) if get(v, "set_default") != "yes" else None
        if start is None:
            start = get(definitions().get(name, []), "initial_value", 0)
    c.balances[name] = max(-1.0, min(1.0, value(ctx, start, 0.0)))
    left, right = _sides(c, name)
    c.balance_sides[name] = (get(v, "left_side") or left, get(v, "right_side") or right)


@country_effect("add_power_balance_value")
def _add(ctx, c, v):
    name = get(v, "id")
    if name in c.balances:
        move(ctx.w, c, name, value(ctx, get(v, "value"), 0))


@country_effect("add_power_balance_modifier")
def _add_mod(ctx, c, v):
    _extra(ctx.w)
    held = c.balance_mods.setdefault(get(v, "id"), [])
    if get(v, "modifier") not in held:
        held.append(get(v, "modifier"))


@country_effect("remove_power_balance_modifier")
def _remove_mod(ctx, c, v):
    held = c.balance_mods.get(get(v, "id"), [])
    if get(v, "modifier") in held:
        held.remove(get(v, "modifier"))


@country_trigger("has_power_balance_modifier")
def _has_mod(ctx, c, op, v):
    return get(v, "modifier") in c.balance_mods.get(get(v, "id"), ())


@country_trigger("is_power_balance_side_active")
def _side_active(ctx, c, op, v):
    name = get(v, "id")
    if name not in c.balances:
        return False
    left, right = _sides(c, name)
    x = c.balances[name]
    return get(v, "side") == (left if x < 0 else right) and x != 0


@country_trigger("has_any_power_balance")
def _any(ctx, c, op, v):
    return bool(c.balances) == (v == "yes")


@country_trigger("is_power_balance_in_range")
def _in_range(ctx, c, op, v):
    name = get(v, "id")
    if name not in c.balances:
        return False
    for k, o, wanted in v:
        if k != "range":
            continue
        body = definitions().get(name, [])
        rows = [r for _, r in items(body, "range")] + [r for _, s in items(body, "side") for _, r in items(s, "range")]
        target = next((r for r in rows if get(r, "id") == wanted), None)
        if target is None:
            return False
        low, high = float(get(target, "min", -1)), float(get(target, "max", 1))
        x = c.balances[name]
        if o == ">":
            return x >= high
        if o == "<":
            return x < low
        return low <= x < high or (x >= 1 and high >= 1)
    return None


DEFERRED.pop("set_power_balance", None)
