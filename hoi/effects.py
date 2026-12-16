"""Effects of the game scripts. See script.py."""
import datetime as dt

from clausewitz import items, get, values

from .script import (COSMETIC, DEFERRED, effect, run, check, value, resolve, tag_of, state_of, weight, substitute,
                     variable_slot, math_block, array_values, array_store, raw_variable, MAX_DEPTH)
from .world import Country, State, FACTORY, SHARED
from . import factions, fuel

COSMETIC.update((
    "custom_effect_tooltip", "effect_tooltip", "log", "show_ideas_tooltip", "unlock_decision_tooltip",
    "unlock_decision_category_tooltip", "tooltip", "custom_tooltip", "custom_override_tooltip", "add_news",
    "play_sound", "goto_state", "set_party_name", "set_province_name", "set_state_name", "reset_state_name",
    "reset_province_name", "show_mio_tooltip", "show_unit_leaders_tooltip", "event_option_tooltip",
    "mark_focus_tree_layout_dirty", "set_faction_name", "set_faction_icon", "set_country_leader_description",
    "set_country_leader_name", "set_country_leader_portrait", "set_portraits", "force_update_dynamic_modifier",
    "set_character_name", "ai_chance", "name", "picture", "set_faction_spymaster_icon", "highlight_color",
    "show_decision_tooltip", "set_state_flag_tooltip", "show_effect_tooltip", "set_demilitarized_zone_tooltip"))

DEFERRED.update({n: "3" for n in (
    "create_equipment_variant", "add_mastery_bonus", "add_doctrine_cost_reduction", "add_mio_size", "add_mio_funds",
    "add_mio_research_bonus", "add_mio_task_capacity", "unlock_mio_policy_tooltip", "complete_mio_trait",
    "create_production_license", "add_equipment_production", "add_equipment_subsidy", "add_breakthrough_progress",
    "set_grand_doctrine", "set_sub_doctrine", "add_to_tech_sharing_group", "remove_from_tech_sharing_group",
    "add_cic",
    "complete_special_project", "set_technology_not_historical", "add_design_template_limit", "add_mio_policy",
    "unlock_mio_trait_tooltip", "add_doctrine", "set_mio_flag", "add_equipment_bonus", "add_project_progress",
    "add_special_project_progress", "set_equipment_fraction", "give_market_access", "set_trade")})
DEFERRED.update({n: "4" for n in (
    "create_unit", "division_template", "delete_unit_template_and_units", "delete_unit", "delete_units",
    "damage_building", "add_compliance", "add_resistance", "build_railway", "promote_leader",
    "add_unit_leader_trait", "add_trait", "remove_trait", "every_unit_leader", "every_army_leader",
    "random_unit_leader", "random_army_leader", "add_country_leader_role", "retire_country_leader",
    "set_nationality", "add_country_leader_trait", "remove_country_leader_trait",
    "set_character_flag", "clr_character_flag", "add_days_mission_timeout",
    "starting_train_buffer", "starting_truck_buffer", "create_country_leader", "create_field_marshal",
    "create_corps_commander", "create_navy_leader", "create_operative_leader", "add_advisor_role",
    "remove_advisor_role", "activate_advisor", "deactivate_advisor", "set_border_war_data",
    "set_province_controller", "transfer_units_fraction", "load_oob", "set_garrison_strength",
    "add_nationalities", "kill_country_leader", "every_character", "random_character", "every_country_leader",
    "country_lock_all_division_template", "set_division_template_lock", "teleport_armies", "start_border_war",
    "remove_unit_leader_trait", "add_attack", "add_defense", "add_planning", "add_logistics", "add_skill_level",
    "kill_character", "set_stage_coup", "add_corps_commander_role", "add_field_marshal_role",
    "add_naval_commander_role", "gain_xp")})
DEFERRED.update({n: "4" for n in ("set_compliance", "set_resistance", "start_resistance", "force_disable_resistance",
                                  "cancel_resistance", "add_resistance_target")})
DEFERRED.update({"add_mastery": "3", "add_relation_rule_override": "1", "strategic_province_location": "4",
                 "strategic_state_location": "4"})
DEFERRED.update({n: "7" for n in ("create_ship", "transfer_ship", "transfer_navy", "destroy_ships", "add_nukes",
                                  "launch_nuke")})
DEFERRED.update({n: "8" for n in (
    "add_intel", "create_intelligence_agency", "add_collaboration", "steal_random_tech_bonus", "add_operation_token",
    "create_import", "set_occupation_law", "liberate_country", "inherit_technology", "set_legitimacy",
    "add_legitimacy", "every_collection_element", "random_collection_element", "capture_operative",
    "free_operative", "turn_operative", "harm_operative_leader", "network_strength_add")})


def country_effect(*names):
    def register(f):
        def wrapped(ctx, v):
            c = ctx.country
            if c is not None:
                f(ctx, c, v)
        effect(*names)(wrapped)
        return f
    return register


def state_effect(*names):
    def register(f):
        def wrapped(ctx, v):
            s = ctx.state
            if s is not None:
                f(ctx, s, v)
        effect(*names)(wrapped)
        return f
    return register


def names_in(v):
    return values(v) if isinstance(v, list) else [v]


def days_of(ctx, v, default=None):
    if not isinstance(v, list):
        return default
    total, found = 0.0, False
    for k, factor in (("days", 1), ("months", 30), ("years", 365), ("hours", 1 / 24), ("random_days", 0.5),
                      ("random_hours", 1 / 48), ("random", 1 / 48)):
        x = get(v, k)
        if x is not None and not isinstance(x, list):
            total += value(ctx, x, 0) * factor
            found = True
    return total if found else default


# ---------------------------------------------------------------- blocks and randomness
@effect("hidden_effect")
def _hidden(ctx, v):
    run(ctx, v)


@effect("random")
def _random(ctx, v):
    chance = value(ctx, get(v, "chance"), 100)
    if ctx.w.rng.random() * 100 < chance:
        run(ctx, [x for x in v if x[0] not in ("chance", "log", "seed")])


def path_flag(block):
    """The AI path flag an entry of a random_list sets, if any."""
    for k, _, v in block:
        if k == "set_country_flag" and isinstance(v, str) and "RANDOM" in v.upper():
            return v
        if isinstance(v, list) and k != "modifier":
            found = path_flag(v)
            if found:
                return found
    return None


@effect("random_list")
def _random_list(ctx, v):
    entries = []
    for k, body in items(v):
        if k in ("log", "seed") or not isinstance(body, list):
            continue
        w = value(ctx, k, 0.0)
        for name, m in items(body, "modifier"):
            if check(ctx, [x for x in m if x[0] not in ("factor", "add")]) is True:
                for a, x in items(m):
                    if a == "factor":
                        w *= value(ctx, x, 1)
                    elif a == "add":
                        w += value(ctx, x, 0)
        entries.append((max(0.0, w), body))
    total = sum(w for w, _ in entries)
    if total <= 0:
        return
    pick = ctx.w.rng.random() * total
    for n, (w, body) in enumerate(entries):
        pick -= w
        if pick < 0:
            if ctx.w.draws is not None:
                labels = [path_flag(b) for _, b in entries]
                if any(labels):
                    ctx.w.draws.append((labels, [x / total for x, _ in entries], n))
            run(ctx, [x for x in body if x[0] != "modifier"])
            return


@effect("meta_effect")
def _meta(ctx, v):
    params = {}
    for k, x in items(v):
        if k not in ("text", "debug"):
            params[k] = x

    def sub(text):
        if isinstance(text, str) and "[" in text:
            for key, x in params.items():
                if f"[{key}]" in text:
                    if isinstance(x, str) and x.startswith("[?"):
                        x = value(ctx, x[2:].rstrip("]"), 0)
                        x = str(int(x)) if x == int(x) else str(x)
                    text = text.replace(f"[{key}]", str(x))
        return text

    def walk(block):
        return [(sub(k), op, walk(x) if isinstance(x, list) else sub(x)) for k, op, x in block]

    run(ctx, walk(get(v, "text", [])))


@effect("while_loop_effect")
def _while(ctx, v):
    limit = get(v, "limit", [])
    body = [x for x in v if x[0] not in ("limit", "break")]
    for _ in range(1000):
        if check(ctx, limit) is not True:
            break
        run(ctx, body)


@effect("for_loop_effect")
def _for(ctx, v):
    start, end = value(ctx, get(v, "start"), 0), value(ctx, get(v, "end"), 0)
    step, name = value(ctx, get(v, "add"), 1) or 1, get(v, "value", "v")
    body = [x for x in v if x[0] not in ("start", "end", "add", "value", "break", "compare")]
    i, n = start, 0
    while i < end and n < 2000:
        ctx.temps[name] = i
        run(ctx, body)
        i, n = i + step, n + 1


@effect("for_each_loop")
def _for_each(ctx, v):
    name, index = get(v, "value", "v"), get(v, "index", "i")
    body = [x for x in v if x[0] not in ("array", "value", "index", "break", "tooltip")]
    for i, element in enumerate(list(array_values(ctx, get(v, "array")))):
        ctx.temps[name], ctx.temps[index] = element, float(i)
        run(ctx, body)


@effect("for_each_scope_loop")
def _for_each_scope(ctx, v):
    body = [x for x in v if x[0] not in ("array", "break", "tooltip")]
    for element in list(array_values(ctx, get(v, "array"))):
        if isinstance(element, (Country, State)):
            run(ctx.into(element), body)


@effect("random_scope_in_array")
def _random_in_array(ctx, v):
    limit = get(v, "limit", [])
    chosen = [o for o in array_values(ctx, get(v, "array"))
              if isinstance(o, (Country, State)) and check(ctx.into(o), limit) is True]
    if chosen:
        run(ctx.into(ctx.w.rng.choice(chosen)), [x for x in v if x[0] not in ("array", "limit", "break")])


# ---------------------------------------------------------------- variables and arrays
def pairs_of(v):
    """(name, raw value) of the set_variable family, in either syntax."""
    if get(v, "var") is not None:
        return [(get(v, "var"), get(v, "value"))]
    return [(k, x) for k, x in items(v) if k != "tooltip"]


def assign(ctx, name, x, temp):
    obj = resolve(ctx, x) if isinstance(x, str) and (x.split(".")[0] in (
        "ROOT", "THIS", "PREV", "FROM", "owner", "controller") or x.startswith("event_target:")) else None
    result = obj if obj is not None else value(ctx, x, 0.0)
    if temp:
        ctx.temps[name.split("@")[0] if "@" not in name else name] = result
    else:
        container, key = variable_slot(ctx, name)
        container[key] = result


def arithmetic(operation, temp):
    def f(ctx, v):
        for name, x in pairs_of(v):
            if temp and name in ctx.temps:
                container, key = ctx.temps, name
            elif temp:
                container, key = ctx.temps, name
            else:
                container, key = variable_slot(ctx, name)
            old = container.get(key, 0.0)
            if isinstance(old, (Country, State)):
                continue
            container[key] = operation(old, value(ctx, x, 0.0))
    return f


for _verb, _suffix, _op in (("add_to", "", lambda a, b: a + b), ("subtract_from", "", lambda a, b: a - b),
                            ("multiply", "", lambda a, b: a * b), ("divide", "", lambda a, b: a / b if b else a),
                            ("modulo", "", lambda a, b: a % b if b else a)):
    effect(f"{_verb}_variable")(arithmetic(_op, False))
    effect(f"{_verb}_temp_variable")(arithmetic(_op, True))


@effect("set_variable")
def _set_variable(ctx, v):
    for name, x in pairs_of(v):
        assign(ctx, name, x, False)


@effect("set_temp_variable")
def _set_temp(ctx, v):
    for name, x in pairs_of(v):
        assign(ctx, name, x, True)


@effect("clamp_variable", "clamp_temp_variable")
def _clamp(ctx, v):
    name = get(v, "var")
    container, key = variable_slot(ctx, name)
    x = container.get(key, 0.0)
    if get(v, "min") is not None:
        x = max(x, value(ctx, get(v, "min"), x))
    if get(v, "max") is not None:
        x = min(x, value(ctx, get(v, "max"), x))
    container[key] = x


@effect("round_variable", "round_temp_variable")
def _round(ctx, v):
    container, key = variable_slot(ctx, v if isinstance(v, str) else get(v, "var"))
    container[key] = float(round(container.get(key, 0.0)))


@effect("clear_variable")
def _clear(ctx, v):
    container, key = variable_slot(ctx, v)
    container.pop(key, None)


@effect("add_to_array", "add_to_temp_array")
def _add_to_array(ctx, v):
    if get(v, "array") is not None:
        name, x = get(v, "array"), get(v, "value", "THIS")
    else:
        name, x = next(((k, a) for k, a in items(v)), (None, None))
    if name is None:
        return
    obj = resolve(ctx, x) if isinstance(x, str) else None
    array_store(ctx, name).append(obj if obj is not None else value(ctx, x, 0.0))


@effect("remove_from_array", "remove_from_temp_array")
def _remove_from_array(ctx, v):
    name = get(v, "array") or next((k for k, _ in items(v)), None)
    if name is None:
        return
    array = array_store(ctx, name)
    x = get(v, "value") if get(v, "array") else get(v, name)
    index = get(v, "index")
    if index is not None:
        i = int(value(ctx, index, -1))
        if 0 <= i < len(array):
            del array[i]
        return
    obj = resolve(ctx, x) if isinstance(x, str) else None
    target = obj if obj is not None else value(ctx, x, 0.0)
    for i, a in enumerate(array):
        if a is target or a == target:
            del array[i]
            return


@effect("clear_array", "clear_temp_array")
def _clear_array(ctx, v):
    array_store(ctx, v).clear()


# ---------------------------------------------------------------- targets and events
# what a country made by `create_dynamic_country` takes from its original (ASSUMED: no army, no stockpile)
INHERITED = ("government", "popularity", "elections_allowed", "stability", "war_support", "ideas", "techs",
             "templates", "variants", "tree", "research_slots", "capital", "manpower_added")


@effect("create_dynamic_country")
def _dynamic(ctx, v):
    """A new country on a free dynamic tag (D01...), then the block runs in its scope (Vichy)."""
    w = ctx.w
    original = resolve(ctx, get(v, "original_tag"))
    if not isinstance(original, Country):
        return
    free = next((t for t in (f"D{n:02d}" for n in range(1, 100))
                 if not w.owned.get(t) and not getattr(w.countries.get(t), "reserved", False)), None) if original else None
    if free is None:
        return
    country = w.country(free)
    country.original_tag = original.original_tag
    for name in INHERITED:
        held = getattr(original, name)
        setattr(country, name, held.copy() if hasattr(held, "copy") else held)
    country.tech_mods = None
    saved = get(v, "save_event_target_as")
    if saved:
        ctx.targets[saved] = country
    saved = get(v, "save_global_event_target_as")
    if saved:
        ctx.targets[saved] = w.event_targets[saved] = country
    own = ("original_tag", "save_event_target_as", "save_global_event_target_as")
    run(ctx.into(country), [item for item in v if item[0] not in own])
    w.log(free, "diplomacy", "dynamic_country", country.original_tag)


@country_effect("activate_shine_on_focus")
def _shine(ctx, c, v):
    """The mark on a focus that somebody works on in the background: the scripts read it (Germany's inner circle)."""
    c.__dict__.setdefault("shining", set()).add(v)


@country_effect("deactivate_shine_on_focus")
def _no_shine(ctx, c, v):
    c.__dict__.setdefault("shining", set()).discard(v)


@country_effect("reserve_dynamic_country")
def _reserve(ctx, c, v):
    """A dynamic country kept for later although it owns nothing (the sides of a civil war)."""
    c.reserved = v == "yes"


@effect("save_event_target_as")
def _save_target(ctx, v):
    ctx.targets[v] = ctx.this


@effect("save_global_event_target_as")
def _save_global(ctx, v):
    ctx.w.event_targets[v] = ctx.this
    ctx.targets[v] = ctx.this


@effect("clear_global_event_target")
def _clear_target(ctx, v):
    ctx.w.event_targets.pop(v, None)


@effect("clear_global_event_targets")
def _clear_targets(ctx, v):
    ctx.w.event_targets.clear()


def send_event(ctx, v):
    c = ctx.country
    if c is None:
        return
    if isinstance(v, list):
        ident, delay = get(v, "id"), days_of(ctx, v, 0.0)
        for k, x in items(v, "random"):
            if isinstance(x, list):
                _random(ctx, x)
    else:
        ident, delay = v, 0.0
    sender = ctx.root if isinstance(ctx.root, Country) else None
    froms = ((sender,) if sender else ()) + ctx.froms
    ctx.w.schedule(c.tag, ident, delay, (froms[:4], dict(ctx.targets)))


effect("country_event", "news_event", "unit_leader_event", "operative_leader_event")(send_event)


@effect("state_event")
def _state_event(ctx, v):
    send_event(ctx, v)


# ---------------------------------------------------------------- politics
@country_effect("add_political_power")
def _add_pp(ctx, c, v):
    c.political_power += value(ctx, v, 0)


@country_effect("set_political_power")
def _set_pp(ctx, c, v):
    c.political_power = value(ctx, v, 0)


def appoint(w, c):
    """ASSUMED: the first recruited character able to lead under the ruling ideology."""
    if c.leader and c.government in w.c.leads.get(c.leader, ()):
        return
    c.leader = next((n for n in c.characters if n not in c.dead_characters and c.government in w.c.leads.get(n, ())),
                    None)


@country_effect("promote_character")
def _promote(ctx, c, v):
    name = v if isinstance(v, str) else get(v, "character")
    if name in ctx.w.c.characters:
        c.characters[name] = True
        c.leader = name


def clamp01(x):
    return max(0.0, min(1.0, x))


@country_effect("add_stability")
def _add_stability(ctx, c, v):
    c.stability = clamp01(c.stability + value(ctx, v, 0))


@country_effect("set_stability")
def _set_stability(ctx, c, v):
    c.stability = clamp01(value(ctx, v, c.stability))


@country_effect("add_war_support")
def _add_support(ctx, c, v):
    c.war_support = clamp01(c.war_support + value(ctx, v, 0))


@country_effect("set_war_support")
def _set_support(ctx, c, v):
    c.war_support = clamp01(value(ctx, v, c.war_support))


@country_effect("add_command_power")
def _command(ctx, c, v):
    c.command_power += value(ctx, v, 0)


def experience(branch):
    def f(ctx, c, v):
        c.xp[branch] = max(0.0, c.xp[branch] + value(ctx, v, 0))
    return f


for _branch in ("army", "navy", "air"):
    country_effect(f"{_branch}_experience", f"add_{_branch}_experience")(experience(_branch))


@country_effect("add_manpower")
def _add_manpower(ctx, c, v):
    if ctx.state is not None:
        ctx.state.manpower += int(value(ctx, v, 0))
    else:
        c.manpower_added += value(ctx, v, 0)


@country_effect("add_popularity")
def _popularity(ctx, c, v):
    ideology = get(v, "ideology")
    if ideology == "ruling_party":
        ideology = c.government
    old = c.popularity.get(ideology, 0.0)
    new = clamp01(old + value(ctx, get(v, "popularity"), 0))
    others = sum(x for k, x in c.popularity.items() if k != ideology)
    c.popularity[ideology] = new
    if others > 0:                      # the other parties share what is left, in proportion
        for k in c.popularity:
            if k != ideology:
                c.popularity[k] *= (1 - new) / others


@country_effect("set_popularities")
def _popularities(ctx, c, v):
    c.popularity = {k: value(ctx, x, 0) / 100 for k, x in items(v)}


@country_effect("set_politics")
def _politics(ctx, c, v):
    ruling = get(v, "ruling_party")
    if ruling and ruling not in ctx.w.c.ideology_rules:        # a scope: that country's ideology
        other = resolve(ctx, ruling)
        ruling = other.government if isinstance(other, Country) else None
    if ruling:
        if ruling != c.government and ctx.w.date > dt.date(1936, 1, 1):
            ctx.w.log(c.tag, "politics", "government", ruling)
        c.government = ruling
        appoint(ctx.w, c)
    if get(v, "elections_allowed") is not None:
        c.elections_allowed = get(v, "elections_allowed") == "yes"
    if get(v, "last_election") is not None:
        from .civil_war import schedule_election
        schedule_election(ctx.w, c.tag, get(v, "last_election"), value(ctx, get(v, "election_frequency"), 48))


@country_effect("set_cosmetic_tag")
def _set_cosmetic(ctx, c, v):
    c.cosmetic = v


@country_effect("drop_cosmetic_tag")
def _drop_cosmetic(ctx, c, v):
    c.cosmetic = None


@country_effect("set_capital", "capital")
def _capital(ctx, c, v):
    if isinstance(v, list):
        v = get(v, "state")
    s = state_of(ctx, v)
    if s:
        c.capital = s.id


@country_effect("set_major")
def _major(ctx, c, v):
    c.major = v == "yes"


@country_effect("set_rule")
def _set_rule(ctx, c, v):
    for k, x in items(v):
        if k != "desc":
            c.rules[k] = x == "yes"


@country_effect("recruit_character", "generate_character")
def _recruit(ctx, c, v):
    name = v if isinstance(v, str) else get(v, "token_base", get(v, "token"))
    if name:
        c.characters[name] = True


@country_effect("retire_character")
def _retire(ctx, c, v):
    c.dead_characters.add(v)


@country_effect("remove_power_balance")
def _remove_bop(ctx, c, v):
    c.balances.pop(get(v, "id"), None)


# ---------------------------------------------------------------- flags
def set_flag(flags, ctx, v):
    if isinstance(v, list):
        name, x = get(v, "flag"), value(ctx, get(v, "value"), 1)
        days = days_of(ctx, v)
    else:
        name, x, days = v, 1, None
    flags[name] = (x, ctx.w.date)
    if days is not None:
        ctx.w.flag_expiry.append((ctx.w.date + dt.timedelta(days=days), flags, name))


def modify_flag(flags, ctx, v):
    name = get(v, "flag")
    old = flags.get(name, (0, ctx.w.date))[0]
    flags[name] = (old + value(ctx, get(v, "value"), 1), ctx.w.date)


@country_effect("set_country_flag")
def _country_flag(ctx, c, v):
    set_flag(c.flags, ctx, v)


@country_effect("clr_country_flag")
def _clr_country_flag(ctx, c, v):
    c.flags.pop(v, None)


@country_effect("modify_country_flag")
def _mod_country_flag(ctx, c, v):
    modify_flag(c.flags, ctx, v)


@state_effect("set_state_flag")
def _state_flag(ctx, s, v):
    set_flag(s.flags, ctx, v)


@state_effect("clr_state_flag")
def _clr_state_flag(ctx, s, v):
    s.flags.pop(v, None)


@state_effect("modify_state_flag")
def _mod_state_flag(ctx, s, v):
    modify_flag(s.flags, ctx, v)


@effect("set_global_flag")
def _global_flag(ctx, v):
    set_flag(ctx.w.global_flags, ctx, v)


@effect("clr_global_flag")
def _clr_global(ctx, v):
    ctx.w.global_flags.pop(v, None)


@effect("modify_global_flag")
def _mod_global(ctx, v):
    modify_flag(ctx.w.global_flags, ctx, v)


# ---------------------------------------------------------------- ideas and modifiers
def add_idea(ctx, c, name, days=None):
    slot = ctx.w.c.ideas.get(name, (None, []))[0]
    if slot in ctx.w.c.law_slots:       # one law per category
        c.ideas -= {i for i in c.ideas if ctx.w.c.ideas.get(i, (None,))[0] == slot}
    c.ideas.add(name)
    if days is not None:
        c.idea_expiry[name] = ctx.w.date + dt.timedelta(days=days)
    else:
        c.idea_expiry.pop(name, None)
    body = ctx.w.c.ideas.get(name, (None, []))[1]
    on_add = get(body, "on_add")
    if isinstance(on_add, list) and ctx.depth <= MAX_DEPTH:
        run(ctx.into(c, 1), on_add)


@country_effect("add_ideas")
def _add_ideas(ctx, c, v):
    for name in names_in(v):
        add_idea(ctx, c, name)


@country_effect("remove_ideas")
def _remove_ideas(ctx, c, v):
    for name in names_in(v):
        c.ideas.discard(name)
        c.idea_expiry.pop(name, None)


@country_effect("swap_ideas")
def _swap(ctx, c, v):
    c.ideas.discard(get(v, "remove_idea"))
    add_idea(ctx, c, get(v, "add_idea"))


@country_effect("add_timed_idea")
def _timed(ctx, c, v):
    add_idea(ctx, c, get(v, "idea"), days_of(ctx, v, 30))


@country_effect("modify_timed_idea")
def _modify_timed(ctx, c, v):
    name = get(v, "idea")
    if name in c.idea_expiry:
        c.idea_expiry[name] += dt.timedelta(days=days_of(ctx, v, 0))


@effect("add_dynamic_modifier")
def _add_dynamic(ctx, v):
    holder = ctx.this
    if holder is None:
        return
    days = days_of(ctx, v)
    holder.dynamic[get(v, "modifier")] = None if days is None else ctx.w.date + dt.timedelta(days=days)


@effect("remove_dynamic_modifier")
def _remove_dynamic(ctx, v):
    if ctx.this is not None:
        ctx.this.dynamic.pop(get(v, "modifier") if isinstance(v, list) else v, None)


# ---------------------------------------------------------------- opinions and diplomacy
def opinion(ctx, who, about, name, days=None):
    body = ctx.w.c.opinion_modifiers.get(name, [])
    who.opinions.setdefault(about.tag, {})[name] = value(ctx, get(body, "value", "0"), 0)


@country_effect("add_opinion_modifier")
def _opinion_add(ctx, c, v):
    t = tag_of(ctx, get(v, "target"))
    if t:
        opinion(ctx, c, ctx.w.countries[t], get(v, "modifier"))


@country_effect("reverse_add_opinion_modifier")
def _opinion_reverse(ctx, c, v):
    t = tag_of(ctx, get(v, "target"))
    if t:
        opinion(ctx, ctx.w.countries[t], c, get(v, "modifier"))


@country_effect("remove_opinion_modifier")
def _opinion_remove(ctx, c, v):
    t = tag_of(ctx, get(v, "target"))
    if t:
        c.opinions.get(t, {}).pop(get(v, "modifier"), None)


@country_effect("add_relation_modifier", "remove_relation_modifier")
def _relation_modifier(ctx, c, v):
    t = tag_of(ctx, get(v, "target"))
    if t:
        mods = c.opinions.setdefault(t, {})
        mods.setdefault(get(v, "modifier"), 0.0)


def goal_states(ctx, v):
    out = []
    for k, x in items(v):
        if k == "generator" and isinstance(x, list):
            out += [int(float(a)) for a in values(x)]
    return out


@country_effect("create_wargoal")
def _wargoal(ctx, c, v):
    t = tag_of(ctx, get(v, "target"))
    if not t or t == c.tag:
        return
    days = value(ctx, get(v, "expire"), -1)
    if days < 0 and get(v, "expire") is None:
        days = ctx.w.c.defines.get("NDiplomacy", {}).get("DEFAULT_WARGOAL_EXPIRE_DAYS", 365)
    expires = None if days <= 0 else ctx.w.date + dt.timedelta(days=days)
    c.wargoals[t] = dict(type=get(v, "type", "annex_everything"), expires=expires, states=goal_states(ctx, v))
    ctx.w.log(c.tag, "diplomacy", "wargoal", t, c.wargoals[t]["type"])


@country_effect("remove_wargoal")
def _remove_wargoal(ctx, c, v):
    t = tag_of(ctx, get(v, "target") if isinstance(v, list) else v)
    c.wargoals.pop(t, None)


@country_effect("declare_war_on")
def _declare(ctx, c, v):
    t = tag_of(ctx, get(v, "target"))
    if t:
        ctx.w.declare_war(c.tag, t, "scripted")


@country_effect("add_to_war")
def _add_to_war(ctx, c, v):
    ally = tag_of(ctx, get(v, "targeted_alliance"))
    enemy = tag_of(ctx, get(v, "enemy"))
    if ally and enemy:
        ctx.w.add_war(c.tag, enemy, f"joins {ally}")


@country_effect("white_peace")
def _white_peace(ctx, c, v):
    t = tag_of(ctx, v if isinstance(v, str) else get(v, "tag", get(v, "target")))
    if t:
        ctx.w.end_war(c.tag, t)


@country_effect("give_guarantee")
def _guarantee(ctx, c, v):
    t = tag_of(ctx, v)
    if t and t != c.tag:
        c.guarantees.add(t)
        ctx.w.add_tension(ctx.w.c.defines["NDiplomacy"]["TENSION_GUARANTEE"] * ctx.w.tension_scale(),
                          f"{c.tag} guarantees {t}")
        ctx.w.log(c.tag, "diplomacy", "guarantee", t)


def relation_set(name):
    return {"military_access": "access", "docking_rights": "docking", "non_aggression_pact": "pacts",
            "guarantee": "guarantees"}.get(name)


@country_effect("diplomatic_relation")
def _relation(ctx, c, v):
    t = tag_of(ctx, get(v, "country"))
    kind = get(v, "relation")
    attribute = relation_set(kind)
    if not t or not attribute:
        ctx.w.deferred[("1", f"diplomatic_relation {kind}")] += 1
        return
    active = get(v, "active", "yes") == "yes"
    other = ctx.w.countries[t]
    # access and docking are held by the country that benefits: the target of the effect
    holder, about = (other, c.tag) if attribute in ("access", "docking") else (c, t)
    values_ = getattr(holder, attribute)
    values_.add(about) if active else values_.discard(about)
    if attribute == "pacts":
        other.pacts.add(c.tag) if active else other.pacts.discard(c.tag)
    if active:
        ctx.w.log(c.tag, "diplomacy", kind, t)


@country_effect("add_nap")
def _nap(ctx, c, v):
    t = tag_of(ctx, v if isinstance(v, str) else get(v, "target"))
    if t:
        c.pacts.add(t)
        ctx.w.countries[t].pacts.add(c.tag)


@country_effect("create_faction")
def _create_faction(ctx, c, v):
    ctx.w.create_faction(c.tag, name=v)


@country_effect("create_faction_from_template")
def _create_template(ctx, c, v):
    template = v if isinstance(v, str) else get(v, "template")
    name = None if isinstance(v, str) else get(v, "name")
    ctx.w.create_faction(c.tag, name=name, template=template)


@country_effect("add_to_faction")
def _add_faction(ctx, c, v):
    t = tag_of(ctx, v)
    if t and ctx.w.exists(t):
        ctx.w.join_faction(t, c.tag, scripted=True)


@country_effect("remove_from_faction")
def _remove_faction(ctx, c, v):
    t = tag_of(ctx, v)
    if t:
        ctx.w.leave_faction(t)


@country_effect("leave_faction")
def _leave(ctx, c, v):
    ctx.w.leave_faction(c.tag)


@country_effect("dismantle_faction")
def _dismantle(ctx, c, v):
    f = ctx.w.faction_of(c.tag)
    if f:
        for member in list(f.members):
            ctx.w.countries[member].faction = None
        del ctx.w.factions[f.id]


@country_effect("set_faction_leader")
def _set_leader(ctx, c, v):
    f = ctx.w.faction_of(c.tag)
    if f:
        f.leader = c.tag


@effect("add_named_threat")
def _threat(ctx, v):
    ctx.w.add_tension(value(ctx, get(v, "threat"), 0) * ctx.w.tension_scale(), get(v, "name", ""))


@effect("add_threat")
def _add_threat(ctx, v):
    ctx.w.add_tension(value(ctx, v, 0), "scripted")


# ---------------------------------------------------------------- subjects and territory
@country_effect("puppet")
def _puppet(ctx, c, v):
    t = tag_of(ctx, v if isinstance(v, str) else get(v, "target"))
    if t and t != c.tag:
        ctx.w.set_overlord(t, c.tag)


@country_effect("set_autonomy")
def _set_autonomy(ctx, c, v):
    t = tag_of(ctx, get(v, "target"))
    level = get(v, "autonomy_state", get(v, "autonomous_state"))
    if isinstance(level, list):
        level = get(level, "id", "autonomy_puppet")
    if not t or t == c.tag:
        return
    if level in ("autonomy_free", None):
        if ctx.w.countries[t].overlord == c.tag:
            ctx.w.set_overlord(t, None)
    else:
        ctx.w.set_overlord(t, c.tag, level)
        from . import subjects
        subjects.start_at(ctx.w.countries[t], value(ctx, get(v, "freedom_level"), None) if get(v, "freedom_level") else None)


@country_effect("end_puppet")
def _end_puppet(ctx, c, v):
    t = tag_of(ctx, v)
    if t:
        ctx.w.set_overlord(t, None)


def release(ctx, c, target, as_puppet):
    w = ctx.w
    held = [i for i in sorted(w.owned[c.tag]) if target in w.states[i].cores]
    if not held or target == c.tag:
        return
    for i in held:
        w.set_owner(w.states[i], target)
    released = w.countries[target]
    if released.capital not in w.owned[target]:
        released.capital = held[0]
    if as_puppet:
        w.set_overlord(target, c.tag)
    w.log(c.tag, "diplomacy", "release", target)
    w.notices.append(("on_release_as_puppet" if as_puppet else "on_release_as_free", target, c.tag, None))


@country_effect("release")
def _release(ctx, c, v):
    t = tag_of(ctx, v)
    if t:
        release(ctx, c, t, False)


@country_effect("release_puppet", "release_on_controlled")
def _release_puppet(ctx, c, v):
    t = tag_of(ctx, v)
    if t:
        release(ctx, c, t, True)


@country_effect("annex_country")
def _annex(ctx, c, v):
    t = tag_of(ctx, get(v, "target"))
    if t:
        ctx.w.annex(c.tag, t)


@country_effect("transfer_state")
def _transfer(ctx, c, v):
    s = state_of(ctx, v)
    if s:
        ctx.w.set_owner(s, c.tag)
        ctx.w.log(c.tag, "territory", "state", s.id)


@state_effect("transfer_state_to")
def _transfer_to(ctx, s, v):
    t = tag_of(ctx, v)
    if t:
        ctx.w.set_owner(s, t)


@effect("set_state_owner")
def _set_owner(ctx, v):
    c = ctx.country
    s = state_of(ctx, v)
    if c and s:
        ctx.w.set_owner(s, c.tag, controller=False)


@effect("set_state_controller")
def _set_controller(ctx, v):
    c = ctx.country
    s = state_of(ctx, v)
    if c and s:
        ctx.w.set_controller(s, c.tag)


@state_effect("set_state_owner_to")
def _owner_to(ctx, s, v):
    t = tag_of(ctx, v)
    if t:
        ctx.w.set_owner(s, t, controller=False)


@state_effect("set_state_controller_to")
def _controller_to(ctx, s, v):
    t = tag_of(ctx, v)
    if t:
        ctx.w.set_controller(s, t)


def state_set(attribute, add):
    """add_state_core / add_state_claim ... : country scope, state argument."""
    def f(ctx, c, v):
        s = state_of(ctx, v)
        if s:
            getattr(s, attribute).add(c.tag) if add else getattr(s, attribute).discard(c.tag)
    return f


def country_set(attribute, add):
    """add_core_of / add_claim_by ... : state scope, country argument."""
    def f(ctx, s, v):
        t = tag_of(ctx, v) or (v if isinstance(v, str) and len(v) == 3 else None)
        if t:
            getattr(s, attribute).add(t) if add else getattr(s, attribute).discard(t)
    return f


country_effect("add_state_core")(state_set("cores", True))
country_effect("remove_state_core")(state_set("cores", False))
country_effect("add_state_claim")(state_set("claims", True))
country_effect("remove_state_claim")(state_set("claims", False))
state_effect("add_core_of")(country_set("cores", True))
state_effect("remove_core_of")(country_set("cores", False))
state_effect("add_claim_by")(country_set("claims", True))
state_effect("remove_claim_by")(country_set("claims", False))


@state_effect("add_building_construction", "set_building_level")
def _build(ctx, s, v):
    kind = get(v, "type")
    level = int(value(ctx, get(v, "level"), 1))
    definition = ctx.w.c.buildings.get(kind, [])
    cap = get(definition, "level_cap", [])
    province = get(v, "province")
    if province is not None:
        if isinstance(province, list):
            wanted = []
            for k, x in items(province):
                if k == "id":
                    wanted += values(x) if isinstance(x, list) else [x]
            if not wanted:              # all_provinces, limit_to_border...: the exact choice is lot 4
                wanted = s.provinces[:1]
        else:
            wanted = [province]
        for p in wanted:
            p = int(value(ctx, p, 0))
            built = s.province_buildings.setdefault(p, {})
            built[kind] = built.get(kind, 0) + level
        return
    if kind in SHARED and get(cap, "state_max") is None:
        level = max(0, min(level, s.free_slots()))
    top = value(ctx, get(cap, "state_max", "20"), 20)
    s.buildings[kind] = min(top, s.buildings[kind] + level)


@state_effect("remove_building")
def _remove_building(ctx, s, v):
    kind = get(v, "type")
    s.buildings[kind] = max(0, s.buildings[kind] - int(value(ctx, get(v, "level"), 1)))


@state_effect("add_extra_state_shared_building_slots")
def _slots(ctx, s, v):
    s.extra_slots += int(value(ctx, v, 0))


@state_effect("set_state_category")
def _category(ctx, s, v):
    s.category = v
    s.category_slots = ctx.w.c.state_categories.get(v, s.category_slots)


@state_effect("add_resource")
def _resource(ctx, s, v):
    kind = get(v, "type")
    s.resources[kind] = s.resources.get(kind, 0) + value(ctx, get(v, "amount"), 0)


@country_effect("give_resource_rights")
def _give_rights(ctx, c, v):
    receiver = tag_of(ctx, get(v, "receiver"))
    s = state_of(ctx, get(v, "state"))
    if receiver is None or s is None:
        return
    listed = get(v, "resources")
    for name in (values(listed) if isinstance(listed, list) else list(s.resources)):
        s.rights[name] = receiver
    ctx.w.rights.add(s.id)


@country_effect("remove_resource_rights")
def _remove_rights(ctx, c, v):
    s = state_of(ctx, v)
    if s:
        s.rights.clear()


@country_effect("modify_building_resources")
def _building_resources(ctx, c, v):
    c.building_resources[(get(v, "building"), get(v, "resource"))] += value(ctx, get(v, "amount"), 0)


@state_effect("set_demilitarized_zone")
def _demilitarize(ctx, s, v):
    s.demilitarized = v == "yes"


@country_effect("add_offsite_building")
def _offsite(ctx, c, v):
    c.offsite[get(v, "type", "?")] += value(ctx, get(v, "level"), 1)


# ---------------------------------------------------------------- technology, focus, decisions, stocks
@country_effect("set_technology")
def _technology(ctx, c, v):
    for k, x in items(v):
        if k == "popup":
            continue
        c.techs.add(k) if value(ctx, x, 1) > 0 else c.techs.discard(k)
    c.tech_mods = None


@country_effect("add_research_slot")
def _slot(ctx, c, v):
    c.research_slots += int(value(ctx, v, 1))


@country_effect("set_research_slots")
def _set_slots(ctx, c, v):
    c.research_slots = int(value(ctx, v, c.research_slots))


@country_effect("add_tech_bonus")
def _tech_bonus(ctx, c, v):
    c.tech_bonuses.append(v)


@country_effect("add_fuel")
def _add_fuel(ctx, c, v):
    c.fuel = max(0.0, min(fuel.capacity(ctx.w, c), fuel.stock(ctx.w, c) + value(ctx, v, 0)))


@country_effect("set_fuel")
def _set_fuel(ctx, c, v):
    c.fuel = max(0.0, value(ctx, v, 0))


@country_effect("set_fuel_ratio")
def _fuel_ratio(ctx, c, v):
    c.fuel = max(0.0, min(1.0, value(ctx, v, 0))) * fuel.capacity(ctx.w, c)


@country_effect("set_convoys")
def _convoys(ctx, c, v):
    c.equipment["convoy"] = value(ctx, v, 0)


@country_effect("give_military_access")
def _give_access(ctx, c, v):
    t = tag_of(ctx, v)
    if t:
        ctx.w.countries[t].access.add(c.tag)
        ctx.w.log(c.tag, "diplomacy", "military_access", t)


@country_effect("add_ai_strategy")
def _ai_strategy(ctx, c, v):
    entry = []                    # ROOT, FROM, PREV name a country of this moment: resolve it now
    for k, op, x in v:
        if k == "id" and isinstance(x, str) and x.split(".")[0].upper() in ("ROOT", "FROM", "PREV", "THIS"):
            x = tag_of(ctx, x) or x
        entry.append((k, op, x))
    c.ai_strategy.append(entry)


@country_effect("set_faction_rule", "add_faction_rule")
def _faction_rule(ctx, c, v):
    f = ctx.w.faction_of(c.tag)
    name = v if isinstance(v, str) else get(v, "rule")
    if f and name:
        kind = get(factions.rules().get(name, []), "type")      # one rule of each type, joining included
        f.rules = [r for r in f.rules if get(factions.rules().get(r, []), "type") != kind] + [name]


@country_effect("load_focus_tree")
def _load_tree(ctx, c, v):
    name = v if isinstance(v, str) else get(v, "tree")
    if name in ctx.w.c.trees:
        keep = not isinstance(v, list) or get(v, "keep_completed") == "yes"
        c.tree = name
        c.focus, c.focus_days = None, 0.0
        if not keep:
            c.done.clear()


@country_effect("unlock_national_focus")
def _unlock(ctx, c, v):
    c.unlocked.add(v)


@country_effect("complete_national_focus")
def _complete(ctx, c, v):
    name = v if isinstance(v, str) else get(v, "focus")
    if name and name not in c.done and ctx.depth <= MAX_DEPTH:
        c.done[name] = ctx.w.date
        body = ctx.w.c.focus_index.get(name, [])
        run(ctx.into(c, 1), get(body, "completion_reward", []))


@country_effect("uncomplete_national_focus")
def _uncomplete(ctx, c, v):
    c.done.pop(v if isinstance(v, str) else get(v, "focus"), None)


@country_effect("activate_decision", "activate_mission", "activate_targeted_decision")
def _activate(ctx, c, v):
    if isinstance(v, list):
        name, target = get(v, "decision"), tag_of(ctx, get(v, "target"))
    else:
        name, target = v, None
    if name:
        c.decisions[name] = dict(date=ctx.w.date, target=target, active=True)


@country_effect("remove_decision", "remove_mission", "remove_targeted_decision")
def _remove_decision(ctx, c, v):
    name = get(v, "decision") if isinstance(v, list) else v
    c.decisions.pop(name, None)


@country_effect("reduce_focus_completion_cost")
def _focus_discount(ctx, c, v):
    amount = value(ctx, get(v, "cost"), 0) * 7
    for k, x in items(v):
        if k == "focus":
            for name in names_in(x):
                c.focus_discount[name] = c.focus_discount.get(name, 0.0) + amount


COSMETIC.update(("unlock_military_industrial_organization_tooltip", "play_song",
                 "character_list_tooltip", "activate_mission_tooltip"))
DEFERRED.update({n: "8" for n in ("add_autonomy_score", "add_autonomy_ratio", "upgrade_intelligence_agency",
                                  "send_equipment", "add_contested_owner", "send_embargo", "release_autonomy",
                                  "start_peace_conference", "release_puppet_on_controlled")})
DEFERRED.update({n: "4" for n in ("remove_country_leader_role", "swap_country_leader_traits", "set_unit_leader_flag",
                                  "add_ace", "swap_ruler_traits", "add_units_to_division_template",
                                  "set_division_template_cap", "random_navy_leader", "add_province_modifier",
                                  "change_tag_from", "remove_unit_leader_role", "add_civil_war_target",
                                  "retire_ideology_leader", "set_can_be_fired_in_advisor_role", "set_political_party",
                                  "cancel_border_war", "set_border_war", "add_victory_points", "set_victory_points",
                                  "construct_building_in_random_province", "retire", "demote_leader", "character",
                                  "damage_units", "kill_ideology_leader", "every_navy_leader")})
DEFERRED.update({n: "1" for n in ("add_faction_influence_ratio", "add_faction_initiative", "add_faction_goal_slot",
                                  "add_faction_goal", "set_faction_manifest", "set_truce")})
DEFERRED.update({n: "3" for n in ("every_military_industrial_organization", "add_daily_mastery",
                                  "add_breakthrough_points", "modify_tech_sharing_bonus", "random_scientist")})


# ---- doctrines (land and air use separate state) ----
for _name in ("set_grand_doctrine", "set_sub_doctrine", "add_mastery"):
    DEFERRED.pop(_name, None)


@country_effect("set_grand_doctrine")
def _set_grand_doctrine(ctx, c, v):
    from . import air_doctrine, doctrine, naval_doctrine
    name = v if isinstance(v, str) else None
    if name in doctrine.doctrines(ctx.w.c).land:
        doctrine.set_grand(c, name)
    elif name in air_doctrine.doctrines(ctx.w.c).grand:
        air_doctrine.set_grand(c, name)
    elif name in naval_doctrine.doctrines(ctx.w.c).grand:
        naval_doctrine.set_grand(c, name)


@country_effect("set_sub_doctrine")
def _set_sub_doctrine(ctx, c, v):
    from . import air_doctrine, doctrine, naval_doctrine
    if not isinstance(v, list):
        name = str(v)
        if name in doctrine.doctrines(ctx.w.c).subs:
            doctrine.set_sub(ctx.w, c, name)
        elif name in air_doctrine.doctrines(ctx.w.c).subs:
            air_doctrine.set_sub(ctx.w, c, name)
        elif name in naval_doctrine.doctrines(ctx.w.c).subs:
            naval_doctrine.set_sub(ctx.w, c, name)


@country_effect("add_mastery")
def _add_mastery(ctx, c, v):
    from . import air_doctrine, doctrine, naval_doctrine
    sub, amount = get(v, "sub_doctrine"), get(v, "amount")
    if sub in doctrine.doctrines(ctx.w.c).subs and amount is not None:
        doctrine.add_mastery(ctx.w, c, sub, value(ctx, amount, 0.0))
    elif sub in air_doctrine.doctrines(ctx.w.c).subs and amount is not None:
        state = air_doctrine.state(c)
        state["mastery"][sub] += value(ctx, amount, 0.0)
        state["rev"] += 1
    elif sub in naval_doctrine.doctrines(ctx.w.c).subs and amount is not None:
        naval_doctrine.add_mastery(ctx.w, c, sub, value(ctx, amount, 0.0))


@country_effect("start_civil_war")
def _start_civil_war(ctx, c, v):
    from . import civil_war
    civil_war.start_civil_war(ctx, c, v)
