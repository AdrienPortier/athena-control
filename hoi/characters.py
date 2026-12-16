"""Characters: country leaders, unit leaders and advisors, with the state that scripts change.

Read from common/characters (roles of every character, `instance` blocks chosen by their `allowed`),
common/ideologies (type -> group), common/country_leader (traits and what they give), common/unit_leader (levels
the unit leader traits add). The state lives in the world: `w.chars` (name -> Char, built on first use),
`w.party_leaders` (country -> group -> (character, ideology type)). What a country already holds stays where it was:
`country.characters` (recruited), `country.dead_characters`, `country.leader` (ruling leader, kept in step by `sync`),
hired advisors are ideas named by their `idea_token` in `country.ideas`.
"""
import datetime as dt
import math

from clausewitz import items, get, values

from .content import each, named
from .world import number

ARMY = ("corps_commander", "field_marshal")
UNIT_KINDS = ("corps_commander", "field_marshal", "navy_leader")
SKILLS = ("attack", "defense", "planning", "logistics", "maneuvering", "coordination")
MAX_LEVEL = 9
SLOT_CAPACITY = {"high_command": 3, "political_advisor": 3}          # common/idea_tags: every other advisor slot holds one advisor
DEFAULT_ADVISOR_COST = 150.0         # DEFAULT_PP_COST_FOR_POLITICAL_ADVISOR
MILITARY_ADVISOR_COST = 50.0         # DEFAULT_PP_COST_FOR_MILITARY_ADVISOR
MILITARY_SLOTS = ("army_chief", "navy_chief", "air_chief", "high_command", "theorist")


# ------------------------------------------------------------------ what the files say
class Defs:
    def __init__(self):
        self.bodies = named(("common", "characters", "*.txt"), "characters")
        self.group = {}
        for _, root in each("common", "ideologies", "*.txt"):
            for _, block in items(root, "ideologies"):
                for ideology, body in items(block):
                    self.group[ideology] = ideology
                    for kind, _ in items(get(body, "types", [])):
                        self.group[kind] = ideology
        self.traits = {}                         # leader or advisor trait -> its flat numeric modifiers
        for _, root in each("common", "country_leader", "*.txt"):
            for _, block in items(root, "leader_traits"):
                for name, body in items(block):
                    if isinstance(body, list):
                        self.traits[name] = {k: number(v) for k, v in items(body)
                                             if not isinstance(v, list) and number(v) is not None}
        self.unit_trait_levels = {}              # unit leader trait -> levels it adds
        for _, root in each("common", "unit_leader", "*traits.txt"):
            for _, body in items(root):
                for name, b in items(body):
                    if isinstance(b, list):
                        found = {s: int(number(get(b, f"{s}_skill", 0), 0)) for s in SKILLS}
                        if any(found.values()):
                            self.unit_trait_levels[name] = found
        self.advisors = {}                       # idea token -> (character, slot)
        for name, body in self.bodies.items():
            for block in [body] + [b for _, b in items(body, "instance")]:
                for _, adv in items(block, "advisor"):
                    token = get(adv, "idea_token")
                    if token:
                        self.advisors[token] = (name, get(adv, "slot"))

    def group_of(self, ideology):
        return self.group.get(ideology, ideology)


_DEFS = []


def defs():
    if not _DEFS:
        _DEFS.append(Defs())
    return _DEFS[0]


def parse_date(text):
    try:
        y, m, d = (int(x) for x in str(text).strip('"').split(".")[:3])
        return dt.date(y, m, d)
    except (ValueError, TypeError):
        return None


def _skill(block, key, default=1):
    return int(number(get(block, key, default), default))


def unit_role(block):
    role = dict(skill=_skill(block, "skill"), traits=list(values(get(block, "traits", []))), xp=0.0,
                legacy_id=int(number(get(block, "legacy_id", -1), -1)), trait_expiry={})
    for s in SKILLS:
        role[s] = _skill(block, f"{s}_skill")
    return role


def leader_role(block):
    return dict(traits=list(values(get(block, "traits", []))), expire=parse_date(get(block, "expire")))


def advisor_role(block, name):
    default = MILITARY_ADVISOR_COST if get(block, "slot") in MILITARY_SLOTS else DEFAULT_ADVISOR_COST
    return dict(slot=get(block, "slot"), idea_token=get(block, "idea_token", name), cost=number(get(block, "cost", default), default),
                traits=list(values(get(block, "traits", []))), can_be_fired=get(block, "can_be_fired", "yes") != "no")


class Char:
    """A character. Blocks of conditions stay in the definitions (`Defs`), not here, so a copy of the world is light."""

    def __init__(self, name, display=None):
        self.name = name
        self.display = display or name
        self.nat = None                          # tag of the country it serves
        self.flags = {}                          # flag -> (value, date, expiry)
        self.unit_flags = {}
        self.variables = {}                      # script variables of the character's scope
        self.leader_roles = {}                   # ideology type -> dict(traits, expire)
        self.retired = set()                     # ideology types it no longer leads
        self.unit = {}                           # kind -> dict(skill, attack..., traits, xp)
        self.advisor_roles = {}                  # idea token -> dict(slot, cost, traits, can_be_fired)
        self.dead = False

    @property
    def owner(self):                             # lets `step` find the country (overlord, faction_leader...)
        return self.nat

    def kinds(self):
        return [k for k in UNIT_KINDS if k in self.unit]


def chars(w):
    found = getattr(w, "chars", None)
    if found is None:
        found = w.chars = {}
    return found


def party_leaders(w, tag):
    book = getattr(w, "party_leaders", None)
    if book is None:
        book = w.party_leaders = {}
    return book.setdefault(tag, {})


def touch(w, tag):
    """Remember that this country's staff differs from the files (see `team`)."""
    if tag:
        found = getattr(w, "chars_touched", None)
        if found is None:
            found = w.chars_touched = set()
        found.add(tag)


def _home(w, name):
    for tag, c in w.countries.items():
        if name in c.characters:
            return tag
    prefix = name.split("_")[0]
    return prefix if prefix in w.countries else None


def char(w, name):
    """The character called `name`, built from the files on first use; None for an unknown name."""
    if isinstance(name, Char):
        return name
    book = chars(w)
    found = book.get(name)
    if found is not None:
        return found
    body = defs().bodies.get(name)
    if body is None:
        return None
    found = book[name] = Char(name)
    found.nat = _home(w, name)
    from .script import Ctx, check              # script.py imports this module through effects_characters
    probe = Ctx(w, next(iter(w.countries)))
    blocks = [body]
    for _, inst in items(body, "instance"):
        allowed = get(inst, "allowed")
        if not isinstance(allowed, list) or check(probe, allowed) is not False:
            blocks.append(inst)
            break
    for block in blocks:
        for _, b in items(block, "country_leader"):
            found.leader_roles[get(b, "ideology")] = leader_role(b)
        for kind in UNIT_KINDS:
            for _, b in items(block, kind):
                found.unit[kind] = unit_role(b)
        for _, b in items(block, "advisor"):
            role = advisor_role(b, name)
            found.advisor_roles[role["idea_token"]] = role
    return found


def synthetic(w, name, tag):
    """A character made by a script (create_country_leader, create_corps_commander...)."""
    book = chars(w)
    found = book.get(name)
    if found is None:
        found = book[name] = Char(name, name)
    found.nat = tag
    return found


def fresh_name(w, tag, kind):
    n = getattr(w, "generated_characters", 0) + 1
    w.generated_characters = n
    return f"{tag}_generated_{kind}_{n}"


def recruit(w, c, ch):
    """Put the character in the country's staff (and take it out of the one that held it)."""
    if ch.nat and ch.nat != c.tag and ch.nat in w.countries:
        old = w.countries[ch.nat]
        old.characters.pop(ch.name, None)
        for group, pair in list(party_leaders(w, old.tag).items()):
            if pair[0] == ch.name:
                del party_leaders(w, old.tag)[group]
        touch(w, old.tag)
        sync(w, old)
    c.characters[ch.name] = True
    ch.nat = c.tag
    ch.dead = False
    c.dead_characters.discard(ch.name)
    touch(w, c.tag)


def members(w, c):
    """Characters recruited by the country that are still alive."""
    out = []
    for name in c.characters:
        if name in c.dead_characters:
            continue
        ch = char(w, name)
        if ch is not None and not ch.dead:
            out.append(ch)
    return out


def owner_country(w, ch):
    return w.countries.get(ch.nat) if ch.nat else None


# ------------------------------------------------------------------ country leaders
def role_usable(w, ch, ideology):
    r = ch.leader_roles.get(ideology)
    return r is not None and ideology not in ch.retired and (r["expire"] is None or w.date < r["expire"])


def roles_in_group(w, ch, group):
    d = defs()
    return [t for t in ch.leader_roles if d.group_of(t) == group and role_usable(w, ch, t)]


def party_leader(w, c, group):
    """(character, ideology type) leading the party of `group`: the one promoted, else the first recruited able to."""
    pair = party_leaders(w, c.tag).get(group)
    if pair:
        ch = char(w, pair[0])
        if ch and not ch.dead and pair[0] in c.characters and pair[0] not in c.dead_characters \
                and role_usable(w, ch, pair[1]):
            return ch, pair[1]
    for ch in members(w, c):
        found = roles_in_group(w, ch, group)
        if found:
            party_leaders(w, c.tag)[group] = (ch.name, found[0])          # settled until it stops being valid
            return ch, found[0]
    party_leaders(w, c.tag).pop(group, None)
    return None, None


def ruling(w, c):
    """(character, role dict) of the ruling country leader, None when nobody leads under the government."""
    ch, ideology = party_leader(w, c, c.government)
    sync(w, c, ch)
    return (ch, ch.leader_roles[ideology], ideology) if ch else (None, None, None)


def sync(w, c, ch=False):
    if ch is False:
        ch, _ = party_leader(w, c, c.government)
    c.leader = ch.name if ch else None


def promote(w, c, ch, ideology=None):
    """Make the character leader of the party of one of its roles (`ideology`: type or group; default first role)."""
    d = defs()
    choices = [t for t in ch.leader_roles if ideology is None or t == ideology or d.group_of(t) == d.group_of(ideology)]
    choices = [t for t in choices if role_usable(w, ch, t)] or choices
    if not choices:
        return False
    t = choices[0]
    ch.retired.discard(t)
    recruit(w, c, ch)
    party_leaders(w, c.tag)[d.group_of(t)] = (ch.name, t)
    sync(w, c)
    return True


def active_role(w, ch):
    """The leader role of a character that counts: the party it leads, else its first role."""
    c = owner_country(w, ch)
    if c is not None:
        for pair in party_leaders(w, c.tag).values():
            if pair[0] == ch.name and pair[1] in ch.leader_roles:
                return pair[1]
    return next(iter(ch.leader_roles), None)


def is_party_leader(w, ch, ruling_only=False):
    c = owner_country(w, ch)
    if c is None:
        return False
    if ruling_only:
        return ruling(w, c)[0] is ch
    return any(party_leader(w, c, g)[0] is ch for g in {defs().group_of(t) for t in ch.leader_roles})


def remove_leader(w, c, ch, kill=False):
    """The character stops leading its party (retired) or dies (killed); the party falls back on another."""
    for group, pair in list(party_leaders(w, c.tag).items()):
        if pair[0] == ch.name:
            ch.retired.add(pair[1])
            del party_leaders(w, c.tag)[group]
    if kill:
        ch.dead = True
        c.dead_characters.add(ch.name)
        touch(w, c.tag)
    sync(w, c)


# ------------------------------------------------------------------ unit leaders
def unit_traits(w, role):
    """Traits of a unit role, those that ran out dropped."""
    gone = [t for t, d in role["trait_expiry"].items() if w.date >= d]
    for t in gone:
        role["trait_expiry"].pop(t)
        if t in role["traits"]:
            role["traits"].remove(t)
    return role["traits"]


def levels(w, ch, kind):
    """Levels of a unit leader (its own plus those of its traits), between 1 and the maximum."""
    role = ch.unit[kind]
    out = {s: role[s] for s in SKILLS}
    for t in unit_traits(w, role):
        for s, n in defs().unit_trait_levels.get(t, {}).items():
            out[s] += n
    out = {s: max(1, min(MAX_LEVEL, v)) for s, v in out.items()}
    out["skill"] = max(1, min(MAX_LEVEL, role["skill"]))
    out["kind"] = kind
    return out


def army_levels(w, c):
    """Levels of every recruited army commander (field marshal rank first when the character has both)."""
    out = []
    for ch in members(w, c):
        for kind in ("field_marshal", "corps_commander"):
            if kind in ch.unit:
                out.append(levels(w, ch, kind))
                break
    return out


def unit_leaders(w, c, kinds=UNIT_KINDS):
    return [ch for ch in members(w, c) if any(k in ch.unit for k in kinds)]


# ------------------------------------------------------------------ advisors
def advisor_index(w):
    """idea token -> (character, slot): the files' advisors and those scripts added."""
    extra = getattr(w, "script_advisors", None)
    if not extra:
        return defs().advisors
    merged = getattr(w, "_merged_advisors", None)
    if merged is None:
        merged = w._merged_advisors = {**defs().advisors, **extra}
    return merged


def register_advisor(w, ch, token, slot):
    if not hasattr(w, "script_advisors"):
        w.script_advisors = {}
    w.script_advisors[token] = (ch.name, slot)
    w._merged_advisors = None


def hired(w, c, ch):
    return [t for t in ch.advisor_roles if t in c.ideas]


def hired_in_slot(w, c, slot):
    out = []
    for ch in members(w, c):
        for t, r in ch.advisor_roles.items():
            if t in c.ideas and r["slot"] == slot:
                out.append((ch, t))
    return out


def activate(w, c, ch, token=None):
    """Hire the advisor (no cost, no slot test: what a script does)."""
    roles = [token] if token in ch.advisor_roles else list(ch.advisor_roles)[:1]
    for t in roles:
        c.ideas.add(t)
        c.idea_expiry.pop(t, None)
    if roles:
        recruit(w, c, ch)
    return bool(roles)


def deactivate(w, c, token):
    c.ideas.discard(token)
    c.idea_expiry.pop(token, None)


def advisor_block(name, token):
    """The advisor entry of a character file, [] for an advisor made by a script."""
    body = defs().bodies.get(name, [])
    return next((adv for blk in [body] + [b for _, b in items(body, "instance")] for _, adv in items(blk, "advisor")
                 if get(adv, "idea_token", name) == token), [])


def hire_advisor(w, c, token):
    """The player's way to hire: needs the character recruited, `available` true, a free slot and the political power.

    Returns None when hired, else the reason it is refused."""
    found = advisor_index(w).get(token)
    ch = char(w, found[0]) if found else None
    if ch is None or token not in ch.advisor_roles:
        return "unknown advisor"
    if ch.name not in c.characters or ch.dead:
        return "not recruited"
    if token in c.ideas:
        return "already hired"
    role = ch.advisor_roles[token]
    if len(hired_in_slot(w, c, role["slot"])) >= SLOT_CAPACITY.get(role["slot"], 1):
        return "slot full"
    block = advisor_block(ch.name, token)
    from .script import Ctx, check
    ctx = Ctx(w, c)
    for key in ("allowed", "available"):
        cond = get(block, key)
        if isinstance(cond, list) and check(ctx, cond) is not True:
            return key + " fails"
    if c.political_power < role["cost"]:
        return "not enough political power"
    c.political_power -= role["cost"]
    activate(w, c, ch, token)
    return None


def fire_advisor(w, c, token):
    for ch in members(w, c):
        role = ch.advisor_roles.get(token)
        if role and token in c.ideas:
            if not role["can_be_fired"]:
                return False
            deactivate(w, c, token)
            return True
    return False


# ------------------------------------------------------------------ what the characters give a country
def modifiers(w, c):
    """Modifiers of the ruling leader's traits and of the hired advisors' traits, summed (cached on what they depend on)."""
    d = defs()
    index = advisor_index(w)
    ch, role, _ = ruling(w, c)
    traits = list(role["traits"]) if role else []
    for token in c.ideas:
        found = index.get(token)
        if found:
            holder = char(w, found[0])
            adv = holder.advisor_roles.get(token) if holder else None
            if adv:
                traits += adv["traits"]
    key = tuple(traits)
    cache = getattr(w, "char_modifiers", None)
    if cache is None:
        cache = w.char_modifiers = {}
    held = cache.get(c.tag)
    if held and held[0] == key:
        return held[1]
    out = {}
    for t in traits:
        for k, v in d.traits.get(t, {}).items():
            out[k] = out.get(k, 0.0) + v
    cache[c.tag] = (key, out)
    return out


# ------------------------------------------------------------------ the army staff the war reads
def install_team():
    """generals.team reads the files only; once a script changed the staff of a country it reads the characters."""
    from . import generals
    original = generals.team
    if getattr(original, "characters_aware", False):
        return

    def team(w, country):
        if country.tag not in getattr(w, "chars_touched", ()):
            return original(w, country)
        mine = army_levels(w, country)
        places = max(1, math.ceil(len(country.divisions) / generals.DIVISIONS_PER_LEADER))
        mine.sort(key=lambda x: -(x["attack"] + x["defense"] + x["planning"] + x["logistics"]))
        chosen = mine[:places]
        return {s: sum(x[s] for x in chosen) / places for s in generals.STATS + ("skill",)}

    team.characters_aware = True
    generals.team = team
