"""Conditions of the game scripts. See script.py for the three-valued convention."""
from clausewitz import items, get, values

from .script import (DEFERRED, trigger, check, any_of, compare, value, resolve, tag_of, state_of,
                     parse_date, array_values, factory_count, math_block, variable_slot)
from .world import Country, State
from . import modifiers


def yes(v, truth):
    return truth if v != "no" else not truth


def country_trigger(*names):
    """A condition evaluated on the current country; None when the scope is not a country."""
    def register(f):
        def wrapped(ctx, op, v):
            c = ctx.country
            r = None if c is None else f(ctx, c, op, v)
            return r if r is None or r is True or r is False else bool(r)       # numpy bools are not `True`
        trigger(*names)(wrapped)
        return f
    return register


def state_trigger(*names):
    def register(f):
        def wrapped(ctx, op, v):
            s = ctx.state
            r = None if s is None else f(ctx, s, op, v)
            return r if r is None or r is True or r is False else bool(r)
        trigger(*names)(wrapped)
        return f
    return register


def other(ctx, v):
    """Tag given as argument, None when it does not designate a country."""
    return tag_of(ctx, v)


def relation(*names):
    """Condition between the current country and the country given as argument."""
    def register(f):
        def wrapped(ctx, op, v):
            c = ctx.country
            t = other(ctx, v) if c is not None else None
            if c is None or t is None:
                return False if c is not None else None
            return f(ctx.w, c, t)
        trigger(*names)(wrapped)
        return f
    return register


# ---------------------------------------------------------------- logic and flow
@trigger("AND", "hidden_trigger", "THIS_AND")
def _and(ctx, op, v):
    return check(ctx, v)


@trigger("custom_trigger_tooltip", "custom_override_tooltip")
def _tooltip_block(ctx, op, v):
    return check(ctx, [x for x in v if x[0] != "tooltip"])


@trigger("OR")
def _or(ctx, op, v):
    return any_of(ctx, v)


@trigger("NOT", "not")
def _not(ctx, op, v):
    r = any_of(ctx, v)
    return None if r is None else not r


@trigger("count_triggers")
def _count(ctx, op, v):
    wanted = value(ctx, get(v, "amount"), 1)
    results = [check(ctx, [x]) for x in v if x[0] != "amount"]
    true, unknown = results.count(True), results.count(None)
    return True if true >= wanted else (None if true + unknown >= wanted else False)


@trigger("tooltip", "log", "is_debug_text")
def _true(ctx, op, v):
    return True


@trigger("is_debug", "is_tutorial", "is_demo_version")
def _debug(ctx, op, v):
    return v == "no"


@trigger("always")
def _always(ctx, op, v):
    return v == "yes"


@trigger("has_dlc")
def _dlc(ctx, op, v):
    return v in ctx.w.c.dlcs


@trigger("is_historical_focus_on")
def _historical(ctx, op, v):
    return yes(v, ctx.w.settings.historical)


@trigger("has_game_rule")
def _game_rule(ctx, op, v):
    rule = get(v, "rule")
    current = ctx.w.settings.rules.get(rule, ctx.w.c.game_rules.get(rule))
    return current == get(v, "option")


@trigger("difficulty")
def _difficulty(ctx, op, v):
    levels = {"very_easy": 0, "easy": 1, "normal": 2, "hard": 3, "very_hard": 4}
    return compare(float(levels[ctx.w.settings.difficulty]), op, value(ctx, v))


@trigger("date")
def _date(ctx, op, v):
    d = parse_date(v)
    if d is None:
        return None
    return ctx.w.date >= d if op == ">" else ctx.w.date < d if op == "<" else ctx.w.date == d


@trigger("has_start_date")
def _start_date(ctx, op, v):
    d = parse_date(v)
    return None if d is None else (parse_date("1936.1.1") > d if op == ">" else parse_date("1936.1.1") < d)


@trigger("threat", "world_tension")
def _threat(ctx, op, v):
    x = value(ctx, v)
    return compare(ctx.w.tension / 100, op, x)


# ---------------------------------------------------------------- variables
COMPARISONS = {"equals": "=", "not_equals": "!=", "greater_than": ">", "greater_than_or_equals": ">=",
               "less_than": "<", "less_than_or_equals": "<="}


@trigger("check_variable")
def _check_variable(ctx, op, v):
    if get(v, "var") is not None:
        return compare(value(ctx, get(v, "var")), COMPARISONS.get(get(v, "compare", "equals"), "="),
                       value(ctx, get(v, "value")))
    for k, o, x in v:
        if k not in (None, "tooltip"):
            return compare(value(ctx, k), o, value(ctx, x))
    return None


@trigger("has_variable")
def _has_variable(ctx, op, v):
    container, key = variable_slot(ctx, v)
    return key in container


def _temp_trigger(name):
    def f(ctx, op, v):
        from .script import EFFECTS
        EFFECTS[name](ctx, v)
        return True
    trigger(name)(f)


for _name in ("set_temp_variable", "add_to_temp_variable", "subtract_from_temp_variable",
              "multiply_temp_variable", "divide_temp_variable", "clamp_temp_variable", "round_temp_variable",
              "modulo_temp_variable", "set_variable", "add_to_variable"):
    _temp_trigger(_name)


@trigger("is_in_array")
def _in_array(ctx, op, v):
    if get(v, "array") is not None:
        name, wanted = get(v, "array"), get(v, "value", "THIS")
    else:
        name, wanted = next(((k, x) for k, x in items(v)), (None, None))
    if name is None:
        return None
    array = array_values(ctx, name)
    obj = resolve(ctx, wanted)
    if obj is not None and any(a is obj for a in array):
        return True
    x = value(ctx, wanted)
    return any(not isinstance(a, (Country, State)) and a == x for a in array)


@trigger("any_of_scopes", "all_of_scopes")
def _of_scopes(ctx, op, v):
    array = array_values(ctx, get(v, "array"))
    body = [x for x in v if x[0] not in ("array", "tooltip")]
    results = [check(ctx.into(o), body) for o in array if o is not None]
    return True if True in results else (None if None in results else False)


# ---------------------------------------------------------------- identity
@trigger("tag")
def _tag(ctx, op, v):
    c = ctx.country
    t = other(ctx, v)
    return None if c is None else c.tag == (t or v)


@country_trigger("original_tag")
def _original(ctx, c, op, v):
    t = other(ctx, v)
    return c.original_tag == (ctx.w.countries[t].original_tag if t else v)


@country_trigger("has_cosmetic_tag")
def _cosmetic(ctx, c, op, v):
    return c.cosmetic == v


@trigger("exists")
def _exists(ctx, op, v):
    c = ctx.this
    if isinstance(c, Country):
        return yes(v, ctx.w.exists(c.tag))
    return yes(v, c is not None)


@country_trigger("has_shine_effect_on_focus")
def _has_shine(ctx, c, op, v):
    return v in getattr(c, "shining", ())


@trigger("country_exists")
def _country_exists(ctx, op, v):
    t = other(ctx, v)
    return bool(t) and ctx.w.exists(t)


@country_trigger("is_ai")
def _is_ai(ctx, c, op, v):
    return yes(v, c.tag != ctx.w.settings.player)


@country_trigger("is_major")
def _is_major(ctx, c, op, v):
    return yes(v, ctx.w.is_major(c.tag))


@country_trigger("has_government")
def _government(ctx, c, op, v):
    t = other(ctx, v) if v in ("ROOT", "FROM", "PREV", "THIS") else None
    return c.government == (ctx.w.countries[t].government if t else v)


@country_trigger("has_elections")
def _elections(ctx, c, op, v):
    return yes(v, c.elections_allowed)


@country_trigger("has_political_power")
def _pp(ctx, c, op, v):
    return compare(c.political_power, op, value(ctx, v))


@country_trigger("has_stability")
def _stability(ctx, c, op, v):
    return compare(modifiers.stability(ctx.w, c), op, value(ctx, v))


@country_trigger("has_war_support")
def _war_support(ctx, c, op, v):
    return compare(modifiers.war_support(ctx.w, c), op, value(ctx, v))


@country_trigger("command_power")
def _command_power(ctx, c, op, v):
    return compare(c.command_power, op, value(ctx, v))


for _key, _branch in (("has_army_experience", "army"), ("has_navy_experience", "navy"),
                      ("has_air_experience", "air")):
    def _xp(ctx, op, v, branch=_branch):
        c = ctx.country
        return None if c is None else compare(c.xp[branch], op, value(ctx, v))
    trigger(_key)(_xp)


# ---------------------------------------------------------------- flags, ideas, focuses, technologies
def flag_check(flags, ctx, v, op):
    if not isinstance(v, list):
        return v in flags and flags[v][0] != 0
    name = get(v, "flag")
    if name not in flags:
        return False
    stored, set_on = flags[name]
    out = True
    for k, o, x in v:
        if k == "value":
            out &= compare(float(stored), o, value(ctx, x)) is True
        elif k == "days":
            out &= compare(float((ctx.w.date - set_on).days), o, value(ctx, x)) is True
        elif k == "date":
            d = parse_date(x)
            out &= d is not None and (set_on > d if o == ">" else set_on < d)
    return out


@country_trigger("has_country_flag")
def _country_flag(ctx, c, op, v):
    return flag_check(c.flags, ctx, v, op)


@state_trigger("has_state_flag")
def _state_flag(ctx, s, op, v):
    return flag_check(s.flags, ctx, v, op)


@trigger("has_global_flag")
def _global_flag(ctx, op, v):
    return flag_check(ctx.w.global_flags, ctx, v, op)


@country_trigger("has_idea")
def _idea(ctx, c, op, v):
    return v in c.ideas


@country_trigger("has_available_idea_with_traits", "has_idea_with_trait")
def _idea_trait(ctx, c, op, v):
    ctx.w.deferred[("3", "has_idea_with_trait")] += 1
    return None


@country_trigger("amount_taken_ideas")
def _amount_ideas(ctx, c, op, v):
    slots = set(values(get(v, "slots", [])))
    n = sum(1 for i in c.ideas if i in ctx.w.c.ideas and (not slots or ctx.w.c.ideas[i][0] in slots))
    for k, o, x in v:
        if k == "amount":
            return compare(float(n), o, value(ctx, x))
    return None


@country_trigger("has_completed_focus")
def _completed(ctx, c, op, v):
    return v in c.done


@country_trigger("focus_progress")
def _focus_progress(ctx, c, op, v):
    focus = get(v, "focus")
    if focus in c.done:
        progress = 1.0
    elif focus == c.focus:
        body = ctx.w.c.focus_index.get(focus, [])
        progress = c.focus_days / (value(ctx, get(body, "cost", "10"), 10) * 7)
    else:
        progress = 0.0
    for k, o, x in v:
        if k == "progress":
            return compare(progress, o, value(ctx, x))
    return None


@country_trigger("has_focus_tree")
def _focus_tree(ctx, c, op, v):
    return c.tree == v


@country_trigger("has_tech")
def _tech(ctx, c, op, v):
    return v in c.techs


@country_trigger("has_dynamic_modifier")
def _dynamic(ctx, c, op, v):
    holder = ctx.this
    name = get(v, "modifier") if isinstance(v, list) else v
    return name in holder.dynamic


@trigger("has_decision")
def _has_decision(ctx, op, v):
    c = ctx.country
    return None if c is None else v in c.decisions


@country_trigger("has_active_mission")
def _mission(ctx, c, op, v):
    return v in c.decisions


# ASSUMED: a rule nobody wrote is off, except these (the files set them "no" to take them away)
RULE_DEFAULTS = {"can_join_factions": True}


@country_trigger("has_active_rule", "has_rule")
def _rule(ctx, c, op, v):
    if v in c.rules:                          # set by a script
        return c.rules[v] is True
    ideology = ctx.w.c.ideology_rules.get(c.government, {})
    return ideology.get(v, RULE_DEFAULTS.get(v, False)) is True


@country_trigger("has_character")
def _character(ctx, c, op, v):
    return v in c.characters and v not in c.dead_characters


@country_trigger("has_power_balance")
def _has_bop(ctx, c, op, v):
    return get(v, "id") in c.balances


@country_trigger("power_balance_value")
def _bop_value(ctx, c, op, v):
    x = c.balances.get(get(v, "id"))
    if x is None:
        return False
    for k, o, y in v:
        if k == "value":
            return compare(x, o, value(ctx, y))
    return None


# ---------------------------------------------------------------- diplomacy
relation("has_war_with")(lambda w, c, t: w.at_war(c.tag, t))
relation("has_war_together_with")(lambda w, c, t: bool(w.enemies(c.tag) & w.enemies(t)))
relation("is_in_faction_with")(lambda w, c, t: c.faction is not None and c.faction == w.countries[t].faction
                               and c.tag != t)
relation("is_ally_with")(lambda w, c, t: (c.faction is not None and c.faction == w.countries[t].faction)
                         or c.overlord == t or w.countries[t].overlord == c.tag)
relation("is_subject_of")(lambda w, c, t: c.overlord == t)
relation("is_puppet_of")(lambda w, c, t: c.overlord == t and c.autonomy == "autonomy_puppet")
relation("has_subject")(lambda w, c, t: w.countries[t].overlord == c.tag)
relation("has_guaranteed")(lambda w, c, t: t in c.guarantees)
relation("is_guaranteed_by")(lambda w, c, t: c.tag in w.countries[t].guarantees)
relation("has_non_aggression_pact_with")(lambda w, c, t: t in c.pacts)
relation("has_military_access_to")(lambda w, c, t: t in c.access)
relation("gives_military_access_to")(lambda w, c, t: c.tag in w.countries[t].access)
relation("has_docking_rights")(lambda w, c, t: t in c.docking)
relation("is_neighbor_of")(lambda w, c, t: t in w.neighbours(c.tag))
relation("is_lend_leasing")(lambda w, c, t: t in c.lend_lease)
relation("has_volunteers_amount_from")(lambda w, c, t: t in c.volunteers)


@country_trigger("is_in_faction")
def _in_faction(ctx, c, op, v):
    if v in ("yes", "no"):
        return yes(v, c.faction is not None)
    t = other(ctx, v)
    return bool(t) and c.faction is not None and ctx.w.countries[t].faction == c.faction


@country_trigger("is_on_same_continent_as")
def _same_continent(ctx, c, op, v):
    t = other(ctx, v)
    mine = ctx.w.c.state_continent.get(c.capital)
    return bool(t) and mine is not None and ctx.w.c.state_continent.get(ctx.w.countries[t].capital) == mine


@country_trigger("compare_ideology_with_faction")
def _faction_support(ctx, c, op, v):
    """Support in this country for the ideology of the given leader."""
    t = other(ctx, get(v, "leader"))
    test = next(((o, x) for k, o, x in v if k == "value"), None)
    if not t or test is None:
        return None
    return compare(c.popularity.get(ctx.w.countries[t].government, 0.0), test[0], value(ctx, test[1]))


@country_trigger("is_faction_leader")
def _leader(ctx, c, op, v):
    f = ctx.w.faction_of(c.tag)
    return yes(v, bool(f) and f.leader == c.tag)


@country_trigger("has_faction_template")
def _template(ctx, c, op, v):
    f = ctx.w.faction_of(c.tag)
    return bool(f) and f.template == v


@country_trigger("has_war")
def _has_war(ctx, c, op, v):
    return yes(v, ctx.w.has_war(c.tag))


@country_trigger("has_war_with_major")
def _war_major(ctx, c, op, v):
    return yes(v, any(ctx.w.is_major(t) for t in ctx.w.enemies(c.tag)))


@country_trigger("has_defensive_war")
def _defensive(ctx, c, op, v):
    return yes(v, any(e in ctx.w.aggressors for e in ctx.w.enemies(c.tag)))


@country_trigger("has_offensive_war")
def _offensive(ctx, c, op, v):
    return yes(v, c.tag in ctx.w.aggressors and ctx.w.has_war(c.tag))


@country_trigger("has_civil_war")
def _civil_war(ctx, c, op, v):
    ctx.w.deferred[("4", "has_civil_war (no civil war simulated)")] += 1
    return v == "no"


@country_trigger("is_subject")
def _is_subject(ctx, c, op, v):
    return yes(v, c.overlord is not None)


@country_trigger("is_puppet")
def _is_puppet(ctx, c, op, v):
    return yes(v, c.autonomy == "autonomy_puppet")


@country_trigger("num_subjects")
def _num_subjects(ctx, c, op, v):
    return compare(float(len(ctx.w.subjects(c.tag))), op, value(ctx, v))


@country_trigger("has_autonomy_state")
def _autonomy(ctx, c, op, v):
    return c.autonomy == v


@country_trigger("has_capitulated")
def _capitulated(ctx, c, op, v):
    return yes(v, c.capitulated)


@country_trigger("is_government_in_exile")
def _exile(ctx, c, op, v):
    ctx.w.deferred[("8", "is_government_in_exile")] += 1
    return v == "no"


@country_trigger("surrender_progress")
def _surrender(ctx, c, op, v):
    progress = 0.0
    if ctx.w.has_war(c.tag):
        theatre = getattr(ctx.w, "theatre", None)
        if theatre is None:
            ctx.w.deferred[("4", "surrender_progress at war")] += 1
            return None
        # share of the way to capitulation (the surrender limit counts as 1)
        progress = min(1.0, theatre.surrender_progress(c.tag) / theatre.surrender_limit(c.tag))
    return compare(progress, op, value(ctx, v))


@country_trigger("has_wargoal_against")
def _wargoal(ctx, c, op, v):
    t = other(ctx, get(v, "target") if isinstance(v, list) else v)
    kind = get(v, "type") if isinstance(v, list) else None
    return t in c.wargoals and (kind is None or c.wargoals[t]["type"] == kind)


@country_trigger("is_justifying_wargoal_against")
def _justifying(ctx, c, op, v):
    return other(ctx, v) in c.justifying


@country_trigger("has_annex_war_goal")
def _annex_goal(ctx, c, op, v):
    t = other(ctx, v)
    return t in c.wargoals and c.wargoals[t]["type"] == "annex_everything"


@country_trigger("has_opinion")
def _opinion(ctx, c, op, v):
    t = other(ctx, get(v, "target"))
    if t is None:
        return False
    for k, o, x in v:
        if k == "value":
            return compare(ctx.w.opinion(c.tag, t), o, value(ctx, x))
    return None


@country_trigger("has_opinion_modifier")
def _opinion_modifier(ctx, c, op, v):
    return any(v in m for m in c.opinions.values())


@country_trigger("has_relation_modifier")
def _relation_modifier(ctx, c, op, v):
    return get(v, "modifier") in c.opinions.get(other(ctx, get(v, "target")), {})


# ---------------------------------------------------------------- industry and territory
def counting(name):
    def f(ctx, op, v):
        c = ctx.country
        return None if c is None else compare(float(factory_count(ctx.w, c.tag, name)), op, value(ctx, v))
    trigger(name)(f)


for _name in ("num_of_factories", "num_of_civilian_factories", "num_of_military_factories",
              "num_of_naval_factories"):
    counting(_name)


@country_trigger("num_of_civilian_factories_available_for_projects")
def _free_civs(ctx, c, op, v):
    from .industry import free_civs
    return compare(float(free_civs(ctx.w, c)), op, value(ctx, v))


@country_trigger("num_of_controlled_states")
def _num_states(ctx, c, op, v):
    return compare(float(len(ctx.w.controlled[c.tag])), op, value(ctx, v))


@country_trigger("has_resources_in_country", "has_resources_amount")
def _resources(ctx, c, op, v):
    resource = get(v, "resource")
    states = ctx.w.controlled[c.tag]
    s = ctx.state
    total = s.resources.get(resource, 0) if s else sum(ctx.w.states[i].resources.get(resource, 0) for i in states)
    for k, o, x in v:
        if k == "amount":
            return compare(float(total), o, value(ctx, x))
    return None


@country_trigger("owns_state")
def _owns(ctx, c, op, v):
    s = state_of(ctx, v)
    return bool(s) and s.owner == c.tag


@country_trigger("controls_state")
def _controls(ctx, c, op, v):
    s = state_of(ctx, v)
    return bool(s) and s.controller == c.tag


@country_trigger("has_full_control_of_state")
def _full_control(ctx, c, op, v):
    s = state_of(ctx, v)
    return bool(s) and s.owner == c.tag and s.controller == c.tag


@country_trigger("is_on_continent")
def _continent(ctx, c, op, v):
    s = ctx.state or ctx.w.states.get(c.capital)
    return bool(s) and ctx.w.c.state_continent.get(s.id) == v


@trigger("state")
def _state_is(ctx, op, v):
    s = ctx.state
    return None if s is None else s.id == int(value(ctx, v, -1))


@trigger("is_core_of")
def _is_core(ctx, op, v):
    t = other(ctx, v)
    s = ctx.state
    return None if s is None else t in s.cores


@trigger("is_claimed_by")
def _is_claimed(ctx, op, v):
    s = ctx.state
    return None if s is None else other(ctx, v) in s.claims


@state_trigger("is_owned_by")
def _owned_by(ctx, s, op, v):
    return s.owner == other(ctx, v)


@state_trigger("is_controlled_by")
def _controlled_by(ctx, s, op, v):
    return s.controller == other(ctx, v)


@state_trigger("is_fully_controlled_by", "is_owned_and_controlled_by")
def _fully(ctx, s, op, v):
    t = other(ctx, v)
    return s.owner == t and s.controller == t


@state_trigger("is_coastal")
def _coastal(ctx, s, op, v):
    return yes(v, s.id in ctx.w.c.coastal_states)


@state_trigger("impassable")
def _impassable(ctx, s, op, v):
    return yes(v, s.impassable)


@state_trigger("is_capital")
def _is_capital(ctx, s, op, v):
    c = ctx.w.countries.get(s.owner)
    return yes(v, bool(c) and c.capital == s.id)


@state_trigger("is_demilitarized_zone")
def _demilitarized(ctx, s, op, v):
    return yes(v, s.demilitarized)


@trigger("region")
def _region(ctx, op, v):
    s = ctx.state
    return None if s is None else ctx.w.c.state_region.get(s.id) == int(value(ctx, v, -1))


@state_trigger("has_state_category")
def _category(ctx, s, op, v):
    return s.category == v


@state_trigger("state_population", "state_population_k")
def _population(ctx, s, op, v):
    return compare(float(s.manpower), op, value(ctx, v))


@state_trigger("is_in_home_area")
def _home(ctx, s, op, v):
    c = ctx.root if isinstance(ctx.root, Country) else ctx.w.countries.get(s.owner)
    capital = ctx.w.states.get(c.capital) if c else None
    if capital is None:
        return None
    ctx.w.deferred[("4", "home area (same continent assumed)")] += 1
    return yes(v, ctx.w.c.state_continent.get(s.id) == ctx.w.c.state_continent.get(capital.id))


@state_trigger("free_building_slots")
def _free_slots(ctx, s, op, v):
    building = get(v, "building")
    definition = ctx.w.c.buildings.get(building, [])
    cap = get(definition, "level_cap", [])
    free = s.free_slots() if get(cap, "state_max") is None and building in (
        "industrial_complex", "arms_factory", "dockyard", "synthetic_refinery", "fuel_silo", "rocket_site",
        "nuclear_reactor") else int(value(ctx, get(cap, "state_max", "10"), 10) - s.buildings[building])
    for k, o, x in v:
        if k == "size":
            return compare(float(free), o, value(ctx, x))
    return free > 0


@state_trigger("any_province_building_level")
def _province_building(ctx, s, op, v):
    name = get(v, "building")
    best = max([b.get(name, 0) for b in s.province_buildings.values()] or [0])
    for k, o, x in v:
        if k == "level":
            return compare(float(best), o, value(ctx, x))
    return None


@state_trigger("has_resistance")
def _resistance(ctx, s, op, v):
    ctx.w.deferred[("4", "resistance")] += 1
    return yes(v, s.resistance > 0)


# military and character conditions wait for the lots that simulate them
DEFERRED.update({n: "4" for n in (
    "strength_ratio", "has_trait", "has_id", "skill", "is_character", "is_country_leader",
    "is_hired_as_advisor", "has_character_flag", "divisions_in_state", "has_army_manpower", "army_manpower_in_state",
    "has_army_size", "alliance_strength_ratio", "enemies_strength_ratio", "compliance", "has_template",
    "controls_province", "has_deployed_air_force_size", "has_navy_size", "any_unit_leader", "any_army_leader",
    "any_character", "num_divisions", "num_battalions", "has_volunteers_amount_from_total",
    "is_unit_leader", "has_ideology", "any_country_leader", "has_nationality", "can_be_country_leader")})
DEFERRED.update({n: "3" for n in (
    "has_resources_amount_all", "stockpile_ratio", "has_fuel_ratio", "fuel_ratio", "has_mio_flag",
    "has_completed_project", "is_special_project_completed", "has_doctrine", "has_grand_doctrine",
    "political_power_growth", "num_of_available_civilian_factories", "num_of_available_military_factories",
    "num_research_slots", "is_researching_technology", "has_equipment_in_production")})
DEFERRED.update({n: "8" for n in (
    "has_intelligence_agency", "network_strength", "network_national_coverage", "has_done_agency_upgrade",
    "intel_level_over", "has_operative", "is_operative", "any_operative_leader", "any_collection_element",
    "all_collection_element", "has_collaboration", "is_exiled_in", "legitimacy", "has_legitimacy")})


for _ideology in ("democratic", "communism", "fascism", "neutrality"):
    def _popularity(ctx, op, v, ideology=_ideology):
        c = ctx.country
        return None if c is None else compare(c.popularity.get(ideology, 0.0), op, value(ctx, v))
    trigger(_ideology)(_popularity)


@trigger("has_event_target")
def _has_target(ctx, op, v):
    return v in ctx.targets or v in ctx.w.event_targets


@country_trigger("num_faction_members")
def _members(ctx, c, op, v):
    f = ctx.w.faction_of(c.tag)
    return compare(float(len(f.members) if f else 0), op, value(ctx, v))


relation("has_defensive_war_with")(lambda w, c, t: w.at_war(c.tag, t) and t in w.aggressors)
relation("has_offensive_war_with")(lambda w, c, t: w.at_war(c.tag, t) and c.tag in w.aggressors)

DEFERRED.update({"is_power_balance_in_range": "1", "has_power_balance_modifier": "1",
                 "has_added_tension_amount": "1", "has_country_leader_with_trait": "4",
                 "has_country_leader_ideology": "4",
                 "resistance": "4", "distance_to": "7", "is_in_tech_sharing_group": "3",
                 "compare_autonomy_state": "8", "compare_autonomy_progress_ratio": "8",
                 "has_border_war_with": "4", "has_border_war": "4", "naval_strength_comparison": "7",
                 "can_construct_building": "3", "amount_research_slots": "3", "any_war_score": "8",
                 "is_hosting_exile": "8", "is_field_marshal": "4", "has_resources_in_collection": "3",
                 "has_design_based_on": "3", "ships_in_area": "7", "ships_in_state_ports": "7"})

relation("has_attache_from")(lambda w, c, t: False)     # no attaché is simulated
DEFERRED.update({"num_divisions_in_states": "4", "num_planes_stationed_in_regions": "5",
                 "has_casualties_war_support": "4", "has_convoys_war_support": "7", "has_bombing_war_support": "5",
                 "political_power_daily": "1", "manpower_per_military_factory": "3",
                 "any_other_country_with_original_tag_of": "1"})


@country_trigger("has_country_leader")
def _country_leader(ctx, c, op, v):
    name = get(v, "character") or get(v, "name")
    return None if name is None else c.leader == name
