"""Script effects and conditions that the audit of 16 December found missing (AUDIT_MECANIQUES.md), by use in the game files.

Ships, equipment, units and technologies that change hands, autonomy points, truces, embargoes, resistance, occupation laws.
"""
import datetime as dt

from clausewitz import get, items

from .arsenal import arsenal, num
from .script import DEFERRED, EFFECTS, check, compare, effect, resolve, tag_of, value
from .effects import country_effect, state_effect
from .triggers import country_trigger, state_trigger, yes

ASSUMPTIONS = [
    "transfer_ship : une coque du type demandé (la plus moderne du pays), sans nom ; transfer_navy : toute la flotte",
    "transfer_units_fraction : la part `army_ratio` des divisions, `navy_ratio` des navires, `air_ratio` des avions et "
    "`stockpile_ratio` du stock passe à la cible ; `size` sert de valeur par défaut",
    "delete_unit : les divisions du modèle et de l'état demandés ; disband = yes rend le matériel et les hommes, sinon ils sont perdus",
    "set_truce : aucune déclaration de guerre entre les deux pays avant l'échéance ; send_embargo : plus de commerce entre les deux pays",
    "add_autonomy_score : points en pour-cent, positifs vers la liberté ; add_autonomy_ratio : part directe de l'échelle",
    "distance_to : distance entre centres d'états, KM_PER_PIXEL km par pixel de la carte (équateur 40 075 km pour 5632 pixels)",
    "add_units_to_division_template : bataillons ajoutés au modèle, les divisions existantes se recomplètent",
]
KM_PER_PIXEL = 40075.0 / 5632
SHIP_HULLS = {"destroyer": "ship_hull_light", "light_cruiser": "ship_hull_cruiser", "heavy_cruiser": "ship_hull_cruiser",
              "battleship": "ship_hull_heavy", "battle_cruiser": "ship_hull_heavy", "carrier": "ship_hull_carrier",
              "submarine": "ship_hull_submarine"}


def _other(ctx, v, key="target"):
    t = tag_of(ctx, get(v, key) if isinstance(v, list) else v)
    return ctx.w.countries.get(t) if t else None


# ------------------------------------------------------------------ what changes hands
@country_effect("transfer_ship")
def _transfer_ship(ctx, c, v):
    from . import navy
    other = _other(ctx, v)
    if other is None:
        return
    kind = get(v, "type")
    arch = SHIP_HULLS.get(kind, kind)
    stat = navy.hulls().stat
    pool = [h for h, n in c.fleet.items() if n >= 1 and (arch is None or stat.get(h, (0, 0, ""))[2] == arch)]
    if pool:
        hull = max(pool, key=lambda h: (stat.get(h, (0,))[0], h))
        c.fleet[hull] -= 1
        other.fleet[hull] += 1


@country_effect("transfer_navy")
def _transfer_navy(ctx, c, v):
    other = _other(ctx, v)
    if other is not None and other is not c:
        for hull, n in list(c.fleet.items()):
            other.fleet[hull] += n
        c.fleet.clear()


@country_effect("send_equipment", "send_equipment_fraction")
def _send(ctx, c, v):
    other = _other(ctx, v)
    if other is None or other is c:
        return
    name = get(v, "type") or get(v, "equipment")
    if name is None:
        return
    item = arsenal(ctx.w.c).archetype(name)
    n = max(0.0, min(c.equipment[item], value(ctx, get(v, "amount"), 0)))
    c.equipment[item] -= n
    other.equipment[item] += n


@country_effect("transfer_units_fraction")
def _transfer_units(ctx, c, v):
    other = _other(ctx, v)
    if other is None or other is c:
        return
    size = value(ctx, get(v, "size", 0), 0)

    def ratio(key):
        return max(0.0, min(1.0, value(ctx, get(v, key, size), size)))
    moved = round(ratio("army_ratio") * len(c.divisions))
    for d in c.divisions[len(c.divisions) - moved:]:
        template = c.templates.get(d["template"])
        if template is not None:
            other.templates.setdefault(d["template"], template)
            other.divisions.append(d)
    del c.divisions[len(c.divisions) - moved:]
    for key, mine, theirs in (("navy_ratio", c.fleet, other.fleet), ("air_ratio", c.air, other.air),
                              ("stockpile_ratio", c.equipment, other.equipment)):
        share = ratio(key)
        for item, n in list(mine.items()):
            if n > 0 and share:
                part = int(n * share) if key == "navy_ratio" else n * share
                mine[item] -= part
                theirs[item] += part


@country_effect("inherit_technology")
def _inherit(ctx, c, v):
    other = _other(ctx, v)
    if other is not None:
        c.techs |= other.techs
        c.tech_mods = None
        c.design_cache = {}


# ------------------------------------------------------------------ units
def _drop(ctx, c, keep, refund):
    left = []
    for d in c.divisions:
        if keep(d):
            left.append(d)
        elif refund:
            for item, n in d["held"].items():
                c.equipment[item] += n
        else:
            c.casualties += 0.0                   # removed units are not war losses; their men return to the pool
    c.divisions[:] = left


@country_effect("delete_unit", "delete_units")
def _delete_unit(ctx, c, v):
    if not isinstance(v, list):
        return
    name = get(v, "division_template") or get(v, "template")
    state = get(v, "state")
    where = None
    if state is not None:
        from .script import state_of
        s = state_of(ctx, state)
        where = set(s.provinces) if s else set()
    _drop(ctx, c, lambda d: (name is not None and d["template"] != name) or (where is not None and d["province"] not in where),
          get(v, "disband") == "yes")


@country_effect("add_units_to_division_template")
def _grow_template(ctx, c, v):
    template = c.templates.get(get(v, "template_name"))
    if template is None or "battalions" not in template:
        return
    c.templates[get(v, "template_name")] = arsenal(ctx.w.c).template(
        list(template["battalions"]) + [n for n, _ in items(get(v, "regiments", []))],
        list(template.get("support", ())) + [n for n, _ in items(get(v, "support", []))])


@effect("damage_units")
def _damage_units(ctx, v):
    from .script import Ctx, state_of
    state = state_of(ctx, get(v, "state")) if get(v, "state") is not None else ctx.state
    if state is None:
        return
    org, strength = (max(0.0, min(1.0, num(get(v, k, 0), 0.0))) for k in ("org_damage", "str_damage"))
    limit = get(v, "limit")
    here = set(state.provinces)
    for c in list(ctx.w.countries.values()):
        hit = [d for d in c.divisions if d["province"] in here]
        if hit and (not isinstance(limit, list) or check(Ctx(ctx.w, c), limit) is True):
            for d in hit:
                if "org" in d:
                    d["org"] *= 1 - org
                if "str" in d:
                    d["str"] *= 1 - strength


# ------------------------------------------------------------------ autonomy
def _freedom(w, c, gain):
    from . import subjects
    if not c.overlord or subjects.level_of(c) is None:
        return
    c.freedom = max(0.0, min(1.0, subjects.freedom(c) + gain))
    if c.freedom >= 1.0:
        subjects.release(w, c.tag)


@country_effect("add_autonomy_score")
def _autonomy_score(ctx, c, v):
    from .subjects import SOURCE_OF_FREEDOM
    _freedom(ctx.w, c, value(ctx, get(v, "value") if isinstance(v, list) else v, 0) / SCORE_SCALE / SOURCE_OF_FREEDOM)


@country_effect("add_autonomy_ratio")
def _autonomy_ratio(ctx, c, v):
    _freedom(ctx.w, c, value(ctx, get(v, "value") if isinstance(v, list) else v, 0))


SCORE_SCALE = 10.0              # ASSUMED: the scripts use amounts of +-25 to +-200 points on a scale of 1000


@country_trigger("compare_autonomy_state")
def _cmp_level(ctx, c, op, v):
    from . import subjects
    mine, theirs = subjects.level_of(c), subjects.levels().get(v)
    if theirs is None:
        return None
    return compare(mine.floor if mine else 2.0, op, theirs.floor)


@country_trigger("compare_autonomy_progress_ratio")
def _cmp_progress(ctx, c, op, v):
    from . import subjects
    f = subjects.freedom(c)
    return compare(1.0 if f is None else f, op, value(ctx, v))


@country_effect("release_autonomy")
def _release_autonomy(ctx, c, v):
    from . import effects
    t = tag_of(ctx, get(v, "target"))
    if not t:
        return
    other = ctx.w.countries.get(t)
    if other is None or not ctx.w.owned.get(t):
        effects.release(ctx, c, t, True)
        other = ctx.w.countries.get(t)
    if other is not None and other.overlord == c.tag and get(v, "autonomy_state"):
        other.autonomy = get(v, "autonomy_state")
        other.freedom = num(get(v, "freedom_level"), None) if get(v, "freedom_level") is not None else None


@country_effect("release_puppet_on_controlled")
def _puppet_controlled(ctx, c, v):
    EFFECTS["release_puppet"](ctx, v)


# ------------------------------------------------------------------ truces and embargoes
@country_effect("set_truce")
def _truce(ctx, c, v):
    other = _other(ctx, v)
    if other is not None:
        ctx.w.truces[frozenset((c.tag, other.tag))] = ctx.w.date + dt.timedelta(days=int(value(ctx, get(v, "days", 180), 180)))


@country_trigger("has_truce_with")
def _has_truce(ctx, c, op, v):
    t = tag_of(ctx, v)
    return ctx.w.truce(c.tag, t) if t else False


@country_effect("send_embargo")
def _embargo(ctx, c, v):
    other = _other(ctx, v)
    if other is not None:
        ctx.w.embargoes.add((c.tag, other.tag))


@country_effect("break_embargo")
def _break_embargo(ctx, c, v):
    other = _other(ctx, v)
    if other is not None:
        ctx.w.embargoes.discard((c.tag, other.tag))


@country_trigger("is_embargoed_by")
def _embargoed_by(ctx, c, op, v):
    return (tag_of(ctx, v), c.tag) in ctx.w.embargoes


@country_trigger("is_embargoing")
def _embargoing(ctx, c, op, v):
    return (c.tag, tag_of(ctx, v)) in ctx.w.embargoes


# ------------------------------------------------------------------ resistance and occupation laws
@state_effect("start_resistance", "force_enable_resistance")
def _start_resistance(ctx, s, v):
    rec = ctx.w.occupied.get(s.id)
    if rec is not None and v != "no":
        rec["res"] = max(rec["res"], 10.0)


def _known_law(ctx, v):
    from .occupation import ALIASES, rules
    name = ALIASES.get(v, v) if isinstance(v, str) else None
    return name if name in rules(ctx.w.c).laws else None


@effect("set_occupation_law", "set_occupation_law_where_available")
def _set_law(ctx, v):
    law = _known_law(ctx, v)
    if law is None and v != "default_law":
        return
    if ctx.state is not None:
        rec = ctx.w.occupied.get(ctx.state.id)
        if rec is not None:
            rec["law"] = law
    elif ctx.country is not None:
        ctx.country.occupation_law = law


@state_trigger("has_active_resistance")
def _active(ctx, s, op, v):
    rec = ctx.w.occupied.get(s.id)
    return yes(v, bool(rec and rec["res"] > 0))


def _mean(field):
    def read(ctx, c, op, v):
        t = tag_of(ctx, get(v, "occupied_country_tag")) if isinstance(v, list) else None
        rows = [rec[field] for i, rec in ctx.w.occupied.items()
                if rec["by"] == c.tag and (t is None or t in ctx.w.states[i].cores)]
        x = sum(rows) / len(rows) if rows else 0.0
        if isinstance(v, list):
            for k, o, y in v:
                if k == "value":
                    return compare(x, o, value(ctx, y))
        return compare(x, op, value(ctx, v))
    return read


country_trigger("core_compliance")(_mean("com"))
country_trigger("core_resistance")(_mean("res"))


# ------------------------------------------------------------------ other conditions
def _bound(ctx, v, *keys):
    for k, o, y in v:
        if k in keys:
            return o, value(ctx, y)
    return ">", 0.0


@state_trigger("distance_to")
def _distance(ctx, s, op, v):
    from .geography import geography
    geo = geography(ctx.w.c)
    target = resolve(ctx, get(v, "target"))
    if target is None:
        return None
    if hasattr(target, "capital"):
        target = ctx.w.states.get(target.capital)

    def centre(state):
        p = next((p for p in state.provinces if p in geo.centre), None)
        return geo.centre.get(p)
    a, b = centre(s), centre(target) if target is not None and hasattr(target, "provinces") else None
    if a is None or b is None:
        return None
    dx = abs(a[0] - b[0])
    dx = min(dx, geo.width_pixels - dx)
    op, x = _bound(ctx, v, "value")
    return compare(KM_PER_PIXEL * (dx * dx + (a[1] - b[1]) ** 2) ** 0.5, op, x)


@country_trigger("ic_ratio")
def _ic_ratio(ctx, c, op, v):
    t = tag_of(ctx, get(v, "tag"))
    if not t:
        return None
    op, x = _bound(ctx, v, "ratio")
    return compare(ctx.w.factories(c.tag) / max(1, ctx.w.factories(t)), op, x)


@country_trigger("naval_strength_ratio")
def _naval_ratio(ctx, c, op, v):
    from . import navy
    other = _other(ctx, v, "tag")
    if other is None:
        return None
    op, x = _bound(ctx, v, "ratio")
    theirs = navy.power(other.fleet)[0]
    return compare(navy.power(c.fleet)[0] / theirs if theirs else 100.0, op, x)


AIR_TYPES = {"fighter": ("small_plane_airframe", "small_plane"), "cas": ("small_plane_cas_airframe", "cas"),
             "heavy_fighter": ("medium_plane_fighter_airframe",), "tactical_bomber": ("medium_plane_airframe",),
             "strategic_bomber": ("large_plane_airframe",), "naval_bomber": ("small_plane_naval_bomber_airframe",)}


@country_trigger("has_deployed_air_force_size")
def _air_size(ctx, c, op, v):
    kinds = AIR_TYPES.get(get(v, "type"))
    n = sum(x for item, x in c.air.items() if kinds is None or item in kinds)
    op, x = _bound(ctx, v, "size")
    return compare(n, op, x)


@country_trigger("political_power_daily")
def _pp_daily(ctx, c, op, v):
    from .modifiers import total
    m = total(ctx.w, c, "political_power_gain", "political_power_factor")
    return compare((2.0 + m["political_power_gain"]) * (1 + m["political_power_factor"]), op, value(ctx, v))


def _original(other):
    def read(ctx, c, op, v):
        from .script import Ctx
        wanted = get(v, "original_tag_to_check") or get(v, "target")
        tag = tag_of(ctx, wanted) or wanted
        rest = [x for x in v if x[0] not in ("original_tag_to_check", "target", "tooltip")]
        return any(x.original_tag == tag and ctx.w.exists(x.tag) and (x is not c or not other)
                   and check(Ctx(ctx.w, x, froms=ctx.froms), rest) is True for x in list(ctx.w.countries.values()))
    return read


country_trigger("any_other_country_with_original_tag_of")(_original(True))
country_trigger("any_country_with_original_tag_of")(_original(False))


@country_effect("set_political_party")
def _party(ctx, c, v):
    ideology, share = get(v, "ideology"), value(ctx, get(v, "popularity"), 0)
    if not ideology:
        return
    scale = 100.0 if sum(c.popularity.values()) > 1.5 else 1.0
    share = share / 100 * scale
    others = sum(x for k, x in c.popularity.items() if k != ideology)
    for k in list(c.popularity):
        if k != ideology:
            c.popularity[k] *= (scale - share) / others if others else 0.0
    c.popularity[ideology] = share


@effect("set_victory_points")
def _victory_points(ctx, v):
    from .geography import geography
    p = int(value(ctx, get(v, "province"), 0))
    state = ctx.w.states.get(geography(ctx.w.c).state_of.get(p))
    if state is not None:
        state.victory_points[p] = float(value(ctx, get(v, "value"), 0))


for _n in ("transfer_ship", "transfer_navy", "send_equipment", "transfer_units_fraction", "inherit_technology", "delete_unit",
           "delete_units", "add_units_to_division_template", "damage_units", "add_autonomy_score", "add_autonomy_ratio",
           "release_autonomy", "release_puppet_on_controlled", "set_truce", "send_embargo", "break_embargo", "start_resistance",
           "force_enable_resistance", "set_occupation_law", "set_occupation_law_where_available", "set_political_party",
           "set_victory_points"):
    DEFERRED.pop(_n, None)
