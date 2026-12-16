"""Script effects and conditions the audit found missing for the great powers (see NUIT.md, audit of 7 December).

Units: create_unit, delete_unit_template_and_units, create_ship, destroy_ships. Occupation: add/set compliance,
add/set resistance, add_resistance_target. Doctrines: add_doctrine_cost_reduction, add_mastery_bonus. Conditions:
has_template, divisions_in_state, army_manpower_in_state, controls_province, has_navy_size,
naval_strength_comparison, compliance, resistance, occupation_law. What these read of the simulator is in ASSUMPTIONS.
"""
import datetime as dt

from clausewitz import items, get, parse_text

from .arsenal import num
from .script import DEFERRED, effect, trigger, compare, value
from .effects import country_effect, state_effect
from .triggers import country_trigger, state_trigger, yes

ASSUMPTIONS = [
    "create_unit : la division naît dans la province de points de victoire (sinon la première province de terre) de "
    "l'état courant ou de la capitale, avec start_equipment_factor (1 par défaut) de son équipement sans toucher au "
    "stock ; force_equipment_variants et les chefs ne sont pas lus",
    "create_ship : un navire est ajouté à la flotte du pays (coque lue dans type, sinon dans la variante) ; "
    "destroy_ships retire le nombre demandé de coques du type (ou de la définition), à défaut les plus petites",
    "compliance, résistance : lues et écrites sur l'enregistrement d'occupation de l'état ; sans occupation, l'effet "
    "ne fait rien ; add_resistance_target s'ajoute à l'objectif de résistance jusqu'à la fin de l'occupation",
    "add_doctrine_cost_reduction : réduit le prochain achat de doctrine terrestre (catégorie land ou non précisée) "
    "d'autant, par usage ; add_mastery_bonus : multiplie le gain de maîtrise de la piste nommée pendant `days` jours "
    "(piste terrestre seulement, les autres sont ignorées)",
    "has_navy_size et naval_strength_comparison comptent toutes les coques (ou la puissance de surface) sans "
    "distinguer les types ; divisions_in_state compte les divisions dans les provinces de l'état",
]


def _theatre(ctx):
    return getattr(ctx.w, "theatre", None)


def _cmp(block, *keys):
    """(op, value) of the first of `keys` in a block of conditions, or None."""
    for k, op, v in block:
        if k in keys:
            return op, v
    return None


def _spot(ctx, c):
    """Province where a unit created in the current scope appears."""
    from .geography import geography
    geo = geography(ctx.w.c)
    state = ctx.state or ctx.w.states.get(c.capital)
    if state is None:
        return None
    land = [p for p in state.provinces if p in geo.land]
    for p in land:
        if p in state.victory_points:
            return p
    return land[0] if land else None


@effect("create_unit")
def _create_unit(ctx, v):
    c = ctx.country
    if c is None or not isinstance(v, list):
        return
    owner = get(v, "owner")
    if owner is not None:
        from .script import tag_of
        tag = tag_of(ctx, owner)
        c = ctx.w.countries.get(tag, c) if tag else c
    text = get(v, "division")
    if not isinstance(text, str):
        return
    if text.endswith('\\'):                  # the reader drops the closing quote of \\"name\\" at the end of the text
        text += '"'
    block = parse_text(text.replace('\\"', '"'))
    name = get(block, "division_template")
    template = c.templates.get(name)
    spot = _spot(ctx, c)
    if template is None or spot is None:
        ctx.w.errors["create_unit without template or place"] += 1
        return
    fill = num(get(block, "start_equipment_factor", 1.0), 1.0)
    held = {item: need * fill for item, need in template["need"].items()}
    for _ in range(max(1, int(value(ctx, get(v, "count"), 1)))):
        for item, n in held.items():
            c.script_gain[item] += n
        c.divisions.append(dict(template=name, province=spot, held=dict(held),
                                experience=num(get(block, "start_experience_factor", 0.0))))


@country_effect("delete_unit_template_and_units")
def _delete_template(ctx, c, v):
    name = get(v, "division_template") if isinstance(v, list) else v
    c.templates.pop(name, None)
    c.divisions[:] = [d for d in c.divisions if d["template"] != name]
    c.training[:] = [d for d in c.training if d["template"] != name]


@country_effect("create_ship")
def _create_ship(ctx, c, v):
    hull = get(v, "type")
    if hull:
        c.fleet[hull] += 1


@country_effect("destroy_ships")
def _destroy_ships(ctx, c, v):
    count = int(value(ctx, get(v, "count", 1), 1)) if isinstance(v, list) else int(value(ctx, v, 1))
    kind = get(v, "type") if isinstance(v, list) else None
    from . import navy
    pool = [h for h in c.fleet if c.fleet[h] > 0 and (kind is None or kind in h or navy.hulls().stat.get(h, (0, 0, ""))[2].endswith(kind))]
    pool.sort(key=lambda h: navy.hulls().stat.get(h, (0.0,))[0])
    for h in pool:
        if count <= 0:
            break
        take = min(count, c.fleet[h])
        c.fleet[h] -= take
        count -= take


def _record(ctx, s):
    return ctx.w.occupied.get(s.id)


def _amount(ctx, v):
    return value(ctx, get(v, "amount", get(v, "value", 0)), 0) if isinstance(v, list) else value(ctx, v, 0)


@state_effect("add_compliance")
def _add_compliance(ctx, s, v):
    rec = _record(ctx, s)
    if rec is not None:
        rec["com"] = max(0.0, min(100.0, rec["com"] + _amount(ctx, v)))


@state_effect("set_compliance")
def _set_compliance(ctx, s, v):
    rec = _record(ctx, s)
    if rec is None:
        s.history_compliance = max(0.0, min(100.0, _amount(ctx, v)))       # state file, read before the records exist
    if rec is not None:
        rec["com"] = max(0.0, min(100.0, _amount(ctx, v)))


@state_effect("add_resistance")
def _add_resistance(ctx, s, v):
    rec = _record(ctx, s)
    if rec is not None:
        rec["res"] = max(0.0, min(100.0, rec["res"] + _amount(ctx, v)))


@state_effect("set_resistance")
def _set_resistance(ctx, s, v):
    rec = _record(ctx, s)
    if rec is not None:
        rec["res"] = max(0.0, min(100.0, _amount(ctx, v)))


@state_effect("add_resistance_target")
def _add_resistance_target(ctx, s, v):
    rec = _record(ctx, s)
    if rec is not None:
        rec["bias"] = rec.get("bias", 0.0) + _amount(ctx, v)


@country_effect("add_doctrine_cost_reduction")
def _doctrine_reduction(ctx, c, v):
    if not isinstance(v, list):
        return
    category = get(v, "category", "land_doctrine")
    cat = str(category)
    entry = dict(name=get(v, "name"), amount=num(get(v, "cost_reduction", 0.0)), uses=int(num(get(v, "uses", 1), 1)))
    if "land" in cat or category == "all":
        c.doctrine.setdefault("reductions", []).append(dict(entry))
    if "air" in cat or category == "all":
        from . import air_doctrine
        air_doctrine.state(c).setdefault("reductions", []).append(dict(entry))
    if "naval" in cat or "sea" in cat or category == "all":
        from . import naval_doctrine
        naval_doctrine.state(c).setdefault("reductions", []).append(dict(entry))


@country_effect("add_mastery_bonus")
def _mastery_bonus(ctx, c, v):
    if not isinstance(v, list):
        return
    from . import air_doctrine, naval_doctrine
    days = int(num(get(v, "days", 0), 0))
    track = get(v, "track")
    folder = str(get(v, "folder", ""))
    entry = dict(name=get(v, "name"), bonus=num(get(v, "bonus", 0.0)), track=track,
                 until=ctx.w.date + dt.timedelta(days=days) if days else None)
    if track in air_doctrine.doctrines(ctx.w.c).tracks or "air" in folder:
        air_doctrine.state(c).setdefault("bonuses", []).append(entry)
    elif track in naval_doctrine.doctrines(ctx.w.c).tracks or "naval" in folder or "sea" in folder:
        naval_doctrine.state(c).setdefault("bonuses", []).append(entry)
    else:
        c.doctrine.setdefault("bonuses", []).append(entry)


# ------------------------------------------------------------------ conditions
@country_trigger("has_template")
def _has_template(ctx, c, op, v):
    return v in c.templates


@country_trigger("divisions_in_state")
def _divisions_in_state(ctx, c, op, v):
    th = _theatre(ctx)
    if th is None or not isinstance(v, list):
        return None
    sid = int(num(get(v, "state", 0)))
    size = _cmp(v, "size")
    n = sum(1 for d in c.divisions if d["province"] is not None and th.geo.state_of.get(d["province"]) == sid)
    return n > 0 if size is None else compare(float(n), size[0], value(ctx, size[1]))


@country_trigger("army_manpower_in_state")
def _army_manpower_in_state(ctx, c, op, v):
    th = _theatre(ctx)
    if th is None or not isinstance(v, list):
        return None
    sid = int(num(get(v, "state", 0)))
    amount = _cmp(v, "amount")
    men = 0.0
    for d in c.divisions:
        if d["province"] is not None and th.geo.state_of.get(d["province"]) == sid:
            men += c.templates[d["template"]]["manpower"] * d.get("str", 1.0)
    return men > 0 if amount is None else compare(men, amount[0], value(ctx, amount[1]))


@country_trigger("controls_province")
def _controls_province(ctx, c, op, v):
    th = _theatre(ctx)
    return None if th is None else th.ctrl.get(int(num(v))) == c.tag


@country_trigger("has_navy_size")
def _has_navy_size(ctx, c, op, v):
    size = _cmp(v, "size") if isinstance(v, list) else None
    if size is None:
        return None
    return compare(float(sum(c.fleet.values())), size[0], value(ctx, size[1]))


@country_trigger("naval_strength_comparison")
def _naval_strength(ctx, c, op, v):
    from .script import tag_of
    other = tag_of(ctx, get(v, "other")) if isinstance(v, list) else None
    ratio = _cmp(v, "ratio") if isinstance(v, list) else None
    if other is None or other not in ctx.w.countries or ratio is None:
        return None
    from . import navy
    mine, theirs = navy.power(c.fleet)[0], navy.power(ctx.w.countries[other].fleet)[0]
    return compare(mine / theirs if theirs else 100.0, ratio[0], value(ctx, ratio[1]))


@state_trigger("compliance")
def _compliance(ctx, s, op, v):
    rec = ctx.w.occupied.get(s.id)
    return compare(rec["com"] if rec else 0.0, op, value(ctx, v))


@state_trigger("resistance")
def _resistance(ctx, s, op, v):
    rec = ctx.w.occupied.get(s.id)
    return compare(rec["res"] if rec else 0.0, op, value(ctx, v))


@state_trigger("has_resistance")
def _has_resistance(ctx, s, op, v):
    rec = ctx.w.occupied.get(s.id)
    return yes(v, bool(rec and rec["res"] > 0))


@country_trigger("occupation_law")
def _occupation_law(ctx, c, op, v):
    from .occupation import law_of
    return law_of(ctx.w, c.tag) == v


for _name in ("create_unit", "delete_unit_template_and_units", "create_ship", "destroy_ships", "add_compliance",
              "set_compliance", "add_resistance", "set_resistance", "add_resistance_target",
              "add_doctrine_cost_reduction", "add_mastery_bonus", "has_template", "divisions_in_state",
              "army_manpower_in_state", "controls_province", "has_navy_size", "naval_strength_comparison",
              "compliance", "resistance", "has_resistance", "occupation_law"):
    DEFERRED.pop(_name, None)


# ------------------------------------------------------------------ missions, buildings, victory points
@country_effect("add_days_mission_timeout")
def _mission_timeout(ctx, c, v):
    if not isinstance(v, list):
        return
    state = c.decisions.get(get(v, "mission"))
    if state is not None and state.get("ends") is not None:
        state["ends"] += dt.timedelta(days=int(value(ctx, get(v, "days", 0), 0)))


@state_effect("damage_building")
def _damage_building(ctx, s, v):
    if not isinstance(v, list):
        return
    kind = get(v, "type")
    if kind in s.buildings:
        s.buildings[kind] = max(0.0, s.buildings[kind] - value(ctx, get(v, "damage", 0), 0))


@effect("add_victory_points")
def _victory_points(ctx, v):
    if not isinstance(v, list):
        return
    p = int(num(get(v, "province", 0)))
    th = _theatre(ctx)
    state = ctx.state
    if state is None:
        from .geography import geography
        sid = geography(ctx.w.c).state_of.get(p)
        state = ctx.w.states.get(sid)
    if state is not None:
        state.victory_points[p] = max(0.0, state.victory_points.get(p, 0.0) + value(ctx, get(v, "value", 0), 0))


for _name in ("add_days_mission_timeout", "damage_building", "add_victory_points"):
    DEFERRED.pop(_name, None)
