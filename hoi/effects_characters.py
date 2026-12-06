"""Script effects and conditions: characters, country leaders, unit leaders and advisors (lot 4).

A character is a scope (`GER_adolf_hitler = { ... }`, every_unit_leader, every_character...): `ctx.this` is then a
`characters.Char`. Effects: add/create/retire/kill country leaders and their roles and traits, characters' flags and
traits, unit leader roles and levels, advisors. Conditions: has_trait, has_character_flag, is_country_leader,
has_country_leader_with_trait / _ideology, is_field_marshal, is_unit_leader, can_be_country_leader, has_ideology,
is_hired_as_advisor, skill levels. What the simulator reads of them is in ASSUMPTIONS and characters.py.
"""
import datetime as dt
import re

import gamedata as g
from clausewitz import items, get

from . import characters as C
from .script import (DEFERRED, EFFECTS, TRIGGERS, COLLECTIONS, effect, trigger, compare, value, run, check, tag_of)
from .effects import country_effect
from .triggers import country_trigger, yes
from .world import Country

ASSUMPTIONS = [
    "personnages : un personnage est une portée ; ses rôles (chef de pays, chef d'unité, conseiller) sont lus dans "
    "common/characters (bloc `instance` : le premier dont `allowed` n'est pas faux) et modifiés par les scripts ; un "
    "personnage créé par un script (create_*) porte son nom en clair ; every_character parcourt les personnages "
    "recrutés vivants du pays",
    "chefs de pays : chaque parti (groupe d'idéologie) a un chef, celui promu par un script, sinon le premier "
    "personnage recruté pouvant le diriger ; le chef au pouvoir est celui du parti du gouvernement et country.leader "
    "le suit ; un rôle dont `expire` est passé n'est plus utilisable ; retirer ou tuer le chef fait passer le parti au "
    "suivant ; is_country_leader vaut pour le chef de n'importe quel parti, has_country_leader aussi sauf "
    "ruling_only = yes",
    "traits de chefs : has_trait lit les traits de tous les rôles du personnage ; add_trait va aux rôles d'unité, à "
    "défaut au rôle de chef actif, à défaut au conseiller (ou à celui du `slot` donné) ; seuls les traits de chef au "
    "pouvoir et de conseillers embauchés donnent leurs modificateurs numériques (country_leader/*.txt) au pays ; les "
    "effets propres aux traits d'unité ne sont lus que par leurs niveaux (as generals.py)",
    "chefs d'unité : niveaux de 1 à 9 ; add_skill_level et add_attack/... les relèvent ; gain_xp s'accumule sans "
    "monter de niveau ; promote_leader d'un chef sans rôle de parti fait d'un général de corps un maréchal ; "
    "demote_leader l'inverse ; retire et remove_unit_leader_role retirent le rôle d'unité ; l'état-major lu par la "
    "guerre (generals.team) vient des personnages dès qu'un script a touché au pays",
    "conseillers : un conseiller embauché est l'idée portant son idea_token dans country.ideas (as le jeu) ; "
    "activate_advisor n'a ni coût ni test de place, hire_advisor (pour le joueur) teste recrutement, `allowed`, "
    "`available`, place (1 par emplacement, 3 pour high_command) et coût en pouvoir politique ; is_army_chief, "
    "is_political_advisor... valent pour qui a le rôle dans l'emplacement, embauché ou non",
    "set_nationality : le personnage quitte l'état-major de son pays pour celui du nouveau, sans rien promouvoir ; "
    "les drapeaux de personnage valent `days` jours s'il est donné ; add_timed_unit_leader_trait expire à date",
    "non lus : operative (agents), scientist, add_ace, ledger/portraits, les blocs visible/available des rôles de chef ; "
    "`owner = { }` depuis un personnage n'est pas résolu",
]

for _name in ("add_country_leader_role", "retire_country_leader", "set_nationality", "add_country_leader_trait",
              "remove_country_leader_trait", "start_civil_war_character", "set_character_flag", "clr_character_flag",
              "create_country_leader", "create_field_marshal", "create_corps_commander", "create_navy_leader",
              "add_advisor_role", "remove_advisor_role", "activate_advisor", "deactivate_advisor", "kill_country_leader",
              "every_character", "random_character", "every_country_leader", "add_unit_leader_trait",
              "remove_unit_leader_trait", "add_skill_level", "add_attack", "add_defense", "add_planning",
              "add_logistics", "add_trait", "remove_trait", "promote_leader", "every_unit_leader", "every_army_leader",
              "random_unit_leader", "random_army_leader", "remove_country_leader_role", "swap_country_leader_traits",
              "swap_ruler_traits", "set_unit_leader_flag", "random_navy_leader", "every_navy_leader",
              "remove_unit_leader_role", "retire_ideology_leader", "set_can_be_fired_in_advisor_role", "retire",
              "demote_leader", "kill_ideology_leader", "add_corps_commander_role", "add_field_marshal_role",
              "add_naval_commander_role", "gain_xp", "kill_character", "add_timed_unit_leader_trait",
              "clr_unit_leader_flag", "set_country_leader_ideology", "add_maneuvering", "add_coordination",
              "has_trait", "has_character_flag", "has_country_leader_with_trait", "is_country_leader",
              "any_army_leader", "has_country_leader_ideology", "can_be_country_leader", "is_hired_as_advisor",
              "any_character", "is_field_marshal", "is_unit_leader", "has_ideology", "any_unit_leader", "skill",
              "is_character", "is_advisor", "is_political_advisor", "is_corps_commander", "is_navy_leader",
              "is_army_chief", "is_air_chief", "is_army_leader", "advisor_can_be_fired", "any_navy_leader",
              "has_unit_leader_flag"):
    DEFERRED.pop(_name, None)


# ------------------------------------------------------------------ names of the characters as scopes
def _names_in_files():
    """Names of the blocks at the first level of the `characters` files (a scan by brace depth, no parsing)."""
    found = set()
    pattern = re.compile(r"\s*([^\s=#{}\"]+)\s*=\s*\{")
    try:
        for f in g.files("common", "characters", "*.txt"):
            depth = 0
            with open(f, encoding="utf-8", errors="replace") as handle:
                for line in handle:
                    line = line.split("#", 1)[0]
                    if depth == 1:
                        m = pattern.match(line)
                        if m:
                            found.add(m.group(1))
                    depth += line.count("{") - line.count("}")
    except OSError:
        pass
    return found


CHARACTER_NAMES = _names_in_files()


def _scope_effect(name):
    def inside(ctx, v):
        ch = C.char(ctx.w, name)
        if ch is not None and isinstance(v, list):
            run(ctx.into(ch), v)
    return inside


def _scope_trigger(name):
    def inside(ctx, op, v):
        ch = C.char(ctx.w, name)
        if ch is None:
            return False
        return check(ctx.into(ch), v) if isinstance(v, list) else None
    return inside


for _name in CHARACTER_NAMES:
    if _name not in EFFECTS:
        EFFECTS[_name] = _scope_effect(_name)
    if _name not in TRIGGERS:
        TRIGGERS[_name] = _scope_trigger(_name)


# ------------------------------------------------------------------ helpers
def _here(ctx):
    return ctx.this if isinstance(ctx.this, C.Char) else None


def _find(ctx, token):
    if isinstance(token, C.Char):
        return token
    if not isinstance(token, str):
        return None
    return C.char(ctx.w, token)


def _target(ctx, v):
    """The character an effect names with `character =`, else the one in scope."""
    if isinstance(v, list):
        name = get(v, "character")
        if name is not None:
            return _find(ctx, name)
    return _here(ctx)


def _country(ctx, ch=None):
    """Country an effect on a character belongs to: the scope country, the character's, else the one that called."""
    if ctx.country is not None:
        return ctx.country
    if ch is not None:
        c = C.owner_country(ctx.w, ch)
        if c is not None:
            return c
    for x in ctx.prevs + (ctx.root,):
        if isinstance(x, Country):
            return x
    return None


def _word(v, key):
    return get(v, key) if isinstance(v, list) else v


def _is_yes(v):
    return v != "no"


# ------------------------------------------------------------------ country leaders
@effect("add_country_leader_role")
def _add_leader_role(ctx, v):
    if not isinstance(v, list):
        return
    ch = _target(ctx, v)
    c = _country(ctx, ch) if ch else None
    if ch is None or c is None:
        return
    added = None
    for _, block in items(v, "country_leader"):
        t = get(block, "ideology")
        if t:
            ch.leader_roles[t] = C.leader_role(block)
            ch.retired.discard(t)
            added = t
    C.recruit(ctx.w, c, ch)
    if get(v, "promote_leader") == "yes" and added:
        C.promote(ctx.w, c, ch, added)
    C.sync(ctx.w, c)


@country_effect("create_country_leader")
def _create_leader(ctx, c, v):
    name = get(v, "name") if isinstance(v, list) else None
    t = get(v, "ideology") if isinstance(v, list) else None
    if not name or not t:
        return
    ch = C.synthetic(ctx.w, name, c.tag)
    ch.leader_roles[t] = C.leader_role(v)
    ch.retired.discard(t)
    C.recruit(ctx.w, c, ch)
    C.promote(ctx.w, c, ch, t)


def _leader_in_scope(ctx):
    """(country, character) the leader effects mean: the scope character, else the country's ruling leader."""
    ch = _here(ctx)
    if ch is not None:
        return C.owner_country(ctx.w, ch), ch
    c = ctx.country
    return (c, C.ruling(ctx.w, c)[0]) if c is not None else (None, None)


@effect("retire_country_leader")
def _retire_leader(ctx, v):
    if v == "no":
        return
    c, ch = _leader_in_scope(ctx)
    if c is not None and ch is not None:
        C.remove_leader(ctx.w, c, ch)


@effect("kill_country_leader")
def _kill_leader(ctx, v):
    if v == "no":
        return
    c, ch = _leader_in_scope(ctx)
    if c is not None and ch is not None:
        C.remove_leader(ctx.w, c, ch, kill=True)


def _ideology_leader(kill):
    def f(ctx, c, v):
        t = _word(v, "ideology")
        if not t:
            return
        ch, _ = C.party_leader(ctx.w, c, C.defs().group_of(t))
        if ch is not None:
            C.remove_leader(ctx.w, c, ch, kill=kill)
    return f


country_effect("retire_ideology_leader")(_ideology_leader(False))
country_effect("kill_ideology_leader")(_ideology_leader(True))


@effect("remove_country_leader_role")
def _remove_leader_role(ctx, v):
    ch = _target(ctx, v)
    if ch is None:
        return
    t = _word(v, "ideology")
    d = C.defs()
    for role in [r for r in ch.leader_roles if t is None or r == t or d.group_of(r) == d.group_of(t)]:
        del ch.leader_roles[role]
        ch.retired.discard(role)
    c = C.owner_country(ctx.w, ch)
    if c is not None:
        for group, pair in list(C.party_leaders(ctx.w, c.tag).items()):
            if pair[0] == ch.name and pair[1] not in ch.leader_roles:
                del C.party_leaders(ctx.w, c.tag)[group]
        C.sync(ctx.w, c)


def _leader_traits(ctx, v):
    """List of traits of the leader role an effect means: the ideology given, else the active (character) or ruling one."""
    given = _word(v, "ideology") if isinstance(v, list) else None
    d = C.defs()
    ch = _here(ctx)
    if ch is not None:
        if given:
            t = next((r for r in ch.leader_roles if r == given or d.group_of(r) == d.group_of(given)), None)
        else:
            t = C.active_role(ctx.w, ch)
        return ch.leader_roles[t]["traits"] if t in ch.leader_roles else None
    c = ctx.country
    if c is None:
        return None
    if given:
        holder, t = C.party_leader(ctx.w, c, d.group_of(given))
        return holder.leader_roles[t]["traits"] if holder else None
    _, role, _ = C.ruling(ctx.w, c)
    return role["traits"] if role else None


def _touch_leader(ctx):
    c = ctx.country or (C.owner_country(ctx.w, _here(ctx)) if _here(ctx) else None)
    if c is not None:
        C.sync(ctx.w, c)
        ctx.w.__dict__.pop("char_modifiers", None)


@effect("add_country_leader_trait")
def _add_leader_trait(ctx, v):
    traits, name = _leader_traits(ctx, v), _word(v, "trait")
    if traits is not None and name and name not in traits:
        traits.append(name)
        _touch_leader(ctx)


@effect("remove_country_leader_trait")
def _remove_leader_trait(ctx, v):
    traits, name = _leader_traits(ctx, v), _word(v, "trait")
    if traits is not None and name in traits:
        traits.remove(name)
        _touch_leader(ctx)


@effect("swap_country_leader_traits", "swap_ruler_traits")
def _swap_leader_traits(ctx, v):
    if not isinstance(v, list):
        return
    traits, old, new = _leader_traits(ctx, v), get(v, "remove"), get(v, "add")
    if traits is None:
        return
    if old in traits:
        traits.remove(old)
    if new and new not in traits:
        traits.append(new)
    _touch_leader(ctx)


@effect("set_country_leader_ideology")
def _set_leader_ideology(ctx, v):
    c, ch = _leader_in_scope(ctx)
    new = _word(v, "ideology")
    if c is None or ch is None or not new:
        return
    old = C.active_role(ctx.w, ch)
    if old in ch.leader_roles and old != new:
        ch.leader_roles[new] = ch.leader_roles.pop(old)
        C.party_leaders(ctx.w, c.tag).pop(C.defs().group_of(old), None)
        C.promote(ctx.w, c, ch, new)


@country_effect("promote_character")
def _promote_character(ctx, c, v):
    ch = _find(ctx, v if isinstance(v, str) else get(v, "character"))
    if ch is not None:
        C.promote(ctx.w, c, ch, get(v, "ideology") if isinstance(v, list) else None)


@effect("promote_leader")
def _promote_leader(ctx, v):
    if v == "no":
        return
    ch = _here(ctx)
    if ch is None:
        return
    c = _country(ctx, ch)
    t = _word(v, "ideology") if isinstance(v, list) else None
    if ch.leader_roles and c is not None:
        C.promote(ctx.w, c, ch, t)
    elif "corps_commander" in ch.unit and "field_marshal" not in ch.unit:
        ch.unit["field_marshal"] = ch.unit.pop("corps_commander")
        C.touch(ctx.w, ch.nat)


@effect("demote_leader")
def _demote_leader(ctx, v):
    ch = _here(ctx)
    if v != "no" and ch is not None and "field_marshal" in ch.unit:
        ch.unit["corps_commander"] = ch.unit.pop("field_marshal")
        C.touch(ctx.w, ch.nat)


@effect("set_nationality")
def _set_nationality(ctx, v):
    ch = _here(ctx)
    target = _word(v, "target_country") or _word(v, "target") if isinstance(v, list) else v
    tag = tag_of(ctx, target) if target else None
    if ch is None or tag not in ctx.w.countries:
        return
    C.recruit(ctx.w, ctx.w.countries[tag], ch)


# ------------------------------------------------------------------ flags
def _set_flag(store, ctx, v):
    if isinstance(v, list):
        name, val, days = get(v, "flag"), value(ctx, get(v, "value", 1), 1), get(v, "days")
    else:
        name, val, days = v, 1.0, None
    if name:
        end = ctx.w.date + dt.timedelta(days=int(value(ctx, days, 0))) if days is not None else None
        store[name] = (val, ctx.w.date, end)


def _flag(store, ctx, v):
    name = get(v, "flag") if isinstance(v, list) else v
    held = store.get(name)
    if held is not None and held[2] is not None and ctx.w.date >= held[2]:
        store.pop(name)
        held = None
    if held is None:
        return False
    if isinstance(v, list):
        for k, op, x in v:
            if k == "value":
                return compare(held[0], op, value(ctx, x))
    return True


@effect("set_character_flag")
def _set_character_flag(ctx, v):
    ch = _target(ctx, v)
    if ch is not None:
        _set_flag(ch.flags, ctx, v)


@effect("clr_character_flag")
def _clr_character_flag(ctx, v):
    ch = _target(ctx, v)
    if ch is not None:
        ch.flags.pop(_word(v, "flag"), None)


@effect("set_unit_leader_flag")
def _set_unit_flag(ctx, v):
    ch = _here(ctx)
    if ch is not None:
        _set_flag(ch.unit_flags, ctx, v)


@effect("clr_unit_leader_flag")
def _clr_unit_flag(ctx, v):
    ch = _here(ctx)
    if ch is not None:
        ch.unit_flags.pop(_word(v, "flag"), None)


# ------------------------------------------------------------------ traits of characters
def _trait_lists(w, ch, slot=None):
    """Lists of traits that `add_trait` fills: the advisor's of the slot, else the unit roles', else the leader role's."""
    if slot is not None:
        return [r["traits"] for r in ch.advisor_roles.values() if r["slot"] == slot]
    if ch.unit:
        return [r["traits"] for r in ch.unit.values()]
    role = C.active_role(w, ch)
    if role in ch.leader_roles:
        return [ch.leader_roles[role]["traits"]]
    return [r["traits"] for r in list(ch.advisor_roles.values())[:1]]


def _all_trait_lists(w, ch):
    return ([r["traits"] for r in ch.unit.values()] + [r["traits"] for r in ch.leader_roles.values()]
            + [r["traits"] for r in ch.advisor_roles.values()])


@effect("add_trait")
def _add_trait(ctx, v):
    ch, name = _target(ctx, v), _word(v, "trait")
    slot = get(v, "slot") if isinstance(v, list) else None
    if ch is None or not name:
        return
    for traits in _trait_lists(ctx.w, ch, slot)[:None if ch.unit and slot is None else 1]:
        if name not in traits:
            traits.append(name)
    C.touch(ctx.w, ch.nat)
    ctx.w.__dict__.pop("char_modifiers", None)


@effect("remove_trait")
def _remove_trait(ctx, v):
    ch, name = _target(ctx, v), _word(v, "trait")
    slot = get(v, "slot") if isinstance(v, list) else None
    if ch is None or not name:
        return
    lists = _trait_lists(ctx.w, ch, slot) if slot is not None else _all_trait_lists(ctx.w, ch)
    for traits in lists:
        while name in traits:
            traits.remove(name)
    C.touch(ctx.w, ch.nat)
    ctx.w.__dict__.pop("char_modifiers", None)


@effect("add_unit_leader_trait")
def _add_unit_trait(ctx, v):
    ch, name = _here(ctx), _word(v, "trait")
    if ch is None or not name:
        return
    for role in ch.unit.values():
        if name not in role["traits"]:
            role["traits"].append(name)
    C.touch(ctx.w, ch.nat)


@effect("add_timed_unit_leader_trait")
def _add_timed_trait(ctx, v):
    ch = _here(ctx)
    name, days = _word(v, "trait"), value(ctx, get(v, "days", 0), 0) if isinstance(v, list) else 0
    if ch is None or not name:
        return
    for role in ch.unit.values():
        if name not in role["traits"]:
            role["traits"].append(name)
            role["trait_expiry"][name] = ctx.w.date + dt.timedelta(days=int(days))
    C.touch(ctx.w, ch.nat)


@effect("remove_unit_leader_trait")
def _remove_unit_trait(ctx, v):
    ch, name = _here(ctx), _word(v, "trait")
    if ch is None or not name:
        return
    for role in ch.unit.values():
        while name in role["traits"]:
            role["traits"].remove(name)
        role["trait_expiry"].pop(name, None)
    C.touch(ctx.w, ch.nat)


# ------------------------------------------------------------------ unit leaders
def _grant_unit_role(ctx, ch, kind, v, c):
    ch.unit[kind] = C.unit_role(v if isinstance(v, list) else [])
    C.recruit(ctx.w, c, ch)


def _unit_role_effect(kind):
    def f(ctx, v):
        ch = _target(ctx, v)
        c = _country(ctx, ch) if ch else None
        if ch is not None and c is not None and isinstance(v, list):
            _grant_unit_role(ctx, ch, kind, v, c)
    return f


def _create_unit_leader(kind):
    def f(ctx, c, v):
        if not isinstance(v, list):
            return
        name = get(v, "name") or C.fresh_name(ctx.w, c.tag, kind)
        ch = C.synthetic(ctx.w, name, c.tag)
        _grant_unit_role(ctx, ch, kind, v, c)
    return f


for _effect, _kind in (("add_corps_commander_role", "corps_commander"), ("add_field_marshal_role", "field_marshal"),
                       ("add_naval_commander_role", "navy_leader")):
    effect(_effect)(_unit_role_effect(_kind))
for _effect, _kind in (("create_corps_commander", "corps_commander"), ("create_field_marshal", "field_marshal"),
                       ("create_navy_leader", "navy_leader")):
    country_effect(_effect)(_create_unit_leader(_kind))


def _level_effect(stat):
    def f(ctx, v):
        ch = _here(ctx)
        if ch is None:
            return
        n = int(value(ctx, v, 0))
        for role in ch.unit.values():
            role[stat] = max(1, min(C.MAX_LEVEL, role[stat] + n))
        C.touch(ctx.w, ch.nat)
    return f


for _effect, _stat in (("add_skill_level", "skill"), ("add_attack", "attack"), ("add_defense", "defense"),
                       ("add_planning", "planning"), ("add_logistics", "logistics"),
                       ("add_maneuvering", "maneuvering"), ("add_coordination", "coordination")):
    effect(_effect)(_level_effect(_stat))


@effect("gain_xp")
def _gain_xp(ctx, v):
    ch = _here(ctx)
    if ch is not None:
        for role in ch.unit.values():
            role["xp"] += value(ctx, v, 0)


@effect("remove_unit_leader_role", "retire")
def _remove_unit_role(ctx, v):
    ch = _here(ctx)
    if ch is not None and v != "no" and ch.unit:
        ch.unit.clear()
        C.touch(ctx.w, ch.nat)


# ------------------------------------------------------------------ advisors
def _advisor_roles(ctx, v):
    """(country, character, token or None) an advisor effect names."""
    ch = _target(ctx, v)
    return (_country(ctx, ch) if ch else None), ch


@effect("add_advisor_role")
def _add_advisor_role(ctx, v):
    if not isinstance(v, list):
        return
    ch = _target(ctx, v)
    c = _country(ctx, ch) if ch else None
    if ch is None or c is None:
        return
    for _, block in items(v, "advisor"):
        role = C.advisor_role(block, ch.name)
        ch.advisor_roles[role["idea_token"]] = role
        C.register_advisor(ctx.w, ch, role["idea_token"], role["slot"])
        if get(v, "activate") == "yes":
            C.activate(ctx.w, c, ch, role["idea_token"])
    C.recruit(ctx.w, c, ch)


@effect("remove_advisor_role")
def _remove_advisor_role(ctx, v):
    c, ch = _advisor_roles(ctx, v)
    if ch is None:
        return
    slot = get(v, "slot") if isinstance(v, list) else None
    for token in [t for t, r in ch.advisor_roles.items() if slot is None or r["slot"] == slot]:
        del ch.advisor_roles[token]
        if c is not None:
            C.deactivate(ctx.w, c, token)


@country_effect("activate_advisor")
def _activate_advisor(ctx, c, v):
    token = _word(v, "character") or _word(v, "advisor")
    ch = _find(ctx, token)
    if ch is not None:
        C.activate(ctx.w, c, ch)
        return
    found = C.advisor_index(ctx.w).get(token)
    holder = C.char(ctx.w, found[0]) if found else None
    if holder is not None:
        C.activate(ctx.w, c, holder, token)


@country_effect("deactivate_advisor")
def _deactivate_advisor(ctx, c, v):
    token = _word(v, "character") or _word(v, "advisor")
    ch = _find(ctx, token)
    for t in (list(ch.advisor_roles) if ch is not None else [token]):
        C.deactivate(ctx.w, c, t)


@effect("set_can_be_fired_in_advisor_role")
def _set_can_be_fired(ctx, v):
    ch = _target(ctx, v)
    if ch is None or not isinstance(v, list):
        return
    slot, on = get(v, "slot"), get(v, "value", "yes") != "no"
    for r in ch.advisor_roles.values():
        if slot is None or r["slot"] == slot:
            r["can_be_fired"] = on


# ------------------------------------------------------------------ collections: every_/random_/any_/all_ ...
def _staff(kinds=None, leaders=False):
    def get_them(ctx, body=None):
        c = ctx.country
        if c is None:
            return []
        if leaders:
            return [ch for ch in C.members(ctx.w, c) if C.is_party_leader(ctx.w, ch)]
        if kinds is None:
            return C.members(ctx.w, c)
        return C.unit_leaders(ctx.w, c, kinds)
    return get_them


COLLECTIONS.update({
    "character": _staff(), "country_leader": _staff(leaders=True), "unit_leader": _staff(C.UNIT_KINDS),
    "army_leader": _staff(C.ARMY), "navy_leader": _staff(("navy_leader",)),
    "corps_commander": _staff(("corps_commander",)), "field_marshal": _staff(("field_marshal",))})


# ------------------------------------------------------------------ conditions
def _char_trigger(*names):
    def register(f):
        def wrapped(ctx, op, v):
            ch = _here(ctx)
            return None if ch is None else f(ctx, ch, op, v)
        trigger(*names)(wrapped)
        return f
    return register


def _all_traits(ctx, ch):
    out = []
    for role in ch.unit.values():
        out += C.unit_traits(ctx.w, role)
    for role in list(ch.leader_roles.values()) + list(ch.advisor_roles.values()):
        out += role["traits"]
    return out


@trigger("has_trait")
def _has_trait(ctx, op, v):
    ch = _here(ctx)
    if ch is None:
        return None
    return (_word(v, "trait") if isinstance(v, list) else v) in _all_traits(ctx, ch)


@trigger("has_character_flag")
def _has_character_flag(ctx, op, v):
    ch = _here(ctx)
    return None if ch is None else _flag(ch.flags, ctx, v)


@trigger("has_unit_leader_flag")
def _has_unit_flag(ctx, op, v):
    ch = _here(ctx)
    return None if ch is None else _flag(ch.unit_flags, ctx, v)


@country_trigger("has_country_leader_with_trait")
def _leader_with_trait(ctx, c, op, v):
    _, role, _ = C.ruling(ctx.w, c)
    return role is not None and v in role["traits"]


@country_trigger("has_country_leader_ideology")
def _leader_ideology(ctx, c, op, v):
    _, _, t = C.ruling(ctx.w, c)
    return t is not None and (t == v or C.defs().group_of(t) == v)


@country_trigger("has_country_leader")
def _has_country_leader(ctx, c, op, v):
    if isinstance(v, list):
        name = get(v, "character") or get(v, "name")
        only = get(v, "ruling_only") == "yes"
        t = get(v, "ideology")
    else:
        name, only, t = v, False, None
    if name is None and t is None:
        return None
    w = ctx.w
    leaders = [C.ruling(w, c)[0]] if only else [C.party_leader(w, c, grp)[0] for grp in {
        C.defs().group_of(x) for ch in C.members(w, c) for x in ch.leader_roles}]
    return any(ch is not None and (name is None or ch.name == name or ch.display == name) and
               (t is None or any(r == t or C.defs().group_of(r) == C.defs().group_of(t) for r in ch.leader_roles))
               for ch in leaders)


@trigger("is_country_leader")
def _is_country_leader(ctx, op, v):
    ch = _here(ctx)
    return None if ch is None else yes(v, C.is_party_leader(ctx.w, ch))


@trigger("can_be_country_leader")
def _can_be_country_leader(ctx, op, v):
    ch = _find(ctx, v) if v not in ("yes", "no") else _here(ctx)
    if ch is None:
        return False if v not in ("yes", "no") else None
    able = not ch.dead and any(C.role_usable(ctx.w, ch, t) for t in ch.leader_roles)
    return able if v not in ("no",) else not able


@trigger("has_ideology")
def _has_ideology(ctx, op, v):
    ch = _here(ctx)
    if ch is None:
        return None
    return any(t == v or C.defs().group_of(t) == v for t in ch.leader_roles)


@trigger("is_character")
def _is_character(ctx, op, v):
    ch = _here(ctx)
    return None if ch is None else ch.name == v


@trigger("has_id")
def _has_id(ctx, op, v):
    ch = _here(ctx)
    if ch is None:
        return None
    return any(compare(float(r["legacy_id"]), op, value(ctx, v)) for r in ch.unit.values())


def _kind_trigger(name, kinds):
    @_char_trigger(name)
    def f(ctx, ch, op, v):
        return yes(v, any(k in ch.unit for k in kinds))
    return f


for _name, _kinds in (("is_field_marshal", ("field_marshal",)), ("is_corps_commander", ("corps_commander",)),
                      ("is_navy_leader", ("navy_leader",)), ("is_army_leader", C.ARMY),
                      ("is_unit_leader", C.UNIT_KINDS)):
    _kind_trigger(_name, _kinds)


def _slot_trigger(name, slot):
    @_char_trigger(name)
    def f(ctx, ch, op, v):
        return yes(v, any(r["slot"] == slot for r in ch.advisor_roles.values()))
    return f


for _name, _slot in (("is_political_advisor", "political_advisor"), ("is_army_chief", "army_chief"),
                     ("is_air_chief", "air_chief"), ("is_navy_chief", "navy_chief")):
    _slot_trigger(_name, _slot)


@_char_trigger("has_advisor_role")
def _has_advisor_role(ctx, ch, op, v):
    return any(r["slot"] == v for r in ch.advisor_roles.values())


@_char_trigger("is_advisor")
def _is_advisor(ctx, ch, op, v):
    return yes(v, bool(ch.advisor_roles))


@_char_trigger("is_hired_as_advisor")
def _is_hired(ctx, ch, op, v):
    c = C.owner_country(ctx.w, ch)
    return yes(v, c is not None and bool(C.hired(ctx.w, c, ch)))


@_char_trigger("advisor_can_be_fired")
def _can_be_fired(ctx, ch, op, v):
    roles = [r for t, r in ch.advisor_roles.items()]
    return yes(v, bool(roles) and all(r["can_be_fired"] for r in roles))


def _level_trigger(name, stat):
    @_char_trigger(name)
    def f(ctx, ch, op, v):
        if not ch.unit:
            return compare(0.0, op, value(ctx, v))
        return any(compare(float(C.levels(ctx.w, ch, k)[stat]), op, value(ctx, v)) for k in ch.unit)
    return f


for _name, _stat in (("skill", "skill"), ("attack_skill_level", "attack"), ("defense_skill_level", "defense"),
                     ("planning_skill_level", "planning"), ("logistics_skill_level", "logistics"),
                     ("maneuvering_skill_level", "maneuvering"), ("coordination_skill_level", "coordination")):
    _level_trigger(_name, _stat)


# ------------------------------------------------------------------ keeping the ruling leader in step
def _after_politics():
    original = EFFECTS.get("set_politics")
    if original is None or getattr(original, "characters_aware", False):
        return

    def set_politics(ctx, v):
        original(ctx, v)
        c = ctx.country
        if c is not None:
            C.sync(ctx.w, c)

    set_politics.characters_aware = True
    EFFECTS["set_politics"] = set_politics


_after_politics()
C.install_team()
