"""State of the whole world: countries, states, factions, wars, and the action journal.

Everything starts from the history files, executed as effects by script.py.
Rules that are not read from the files are marked `ASSUMED`.
"""
import datetime as dt
import heapq
import random
import re
from collections import Counter

from clausewitz import items, get, values
from .content import content
from . import doctrine

START = dt.date(1936, 1, 1)
DATED = re.compile(r"^\d{4}\.\d+\.\d+")
FACTORY = ("industrial_complex", "arms_factory", "dockyard")
SHARED = ("industrial_complex", "arms_factory", "dockyard", "synthetic_refinery", "fuel_silo",
          "rocket_site", "nuclear_reactor")


def number(x, default=None):
    try:
        return float(x)
    except (TypeError, ValueError):
        return default


class State:
    def __init__(self, ident, block, categories):
        self.id = ident
        self.name = get(block, "name")
        self.manpower = int(number(get(block, "manpower", 0), 0))
        self.category = get(block, "state_category")
        self.category_slots = categories.get(self.category, 0)
        self.level_factor = number(get(block, "buildings_max_level_factor", 1), 1.0)
        self.provinces = [int(p) for p in values(get(block, "provinces", []))]
        self.resources = {k: number(v, 0.0) for k, v in items(get(block, "resources", []))}
        self.impassable = get(block, "impassable") == "yes"
        self.owner = None
        self.controller = None
        self.cores = set()
        self.claims = set()
        self.buildings = Counter()            # state level
        self.province_buildings = {}          # province -> Counter
        self.damage = Counter()               # building levels destroyed by bombs, until repaired
        self.rights = {}                      # resource -> country that receives it instead of the controller
        self.victory_points = {}
        self.extra_slots = 0
        self.slot_factor = 0.0
        self.flags = {}
        self.variables = {}
        self.arrays = {}
        self.dynamic = {}
        self.resistance = 0.0
        self.compliance = 0.0
        self.demilitarized = False

    @property
    def slots(self):
        return int(self.category_slots * self.level_factor * (1 + self.slot_factor)) + self.extra_slots

    def used_slots(self):
        return int(sum(self.buildings[b] for b in SHARED))

    def free_slots(self):
        return self.slots - self.used_slots()


ALWAYS_MAJOR = ("CHI",)          # a major power in the twelve saves of the recorded games, whatever its industry


class Country:
    def __setstate__(self, state):
        """A game saved before a mechanism was added starts with that mechanism at rest."""
        rest = dict(balance_sides={}, balance_mods={}, morale_hits={}, casualties_seen=state.get("casualties", 0.0), mobilized=None,
                    projects_started=0, truck_need=0.0, losses=Counter(),
                    reserved=False, redesigned={})
        self.__dict__.update({k: v for k, v in rest.items() if k not in state})
        self.__dict__.update(state)
        self.occupation_yield.setdefault("dock", 0.0)

    def __init__(self, tag):
        self.tag = tag
        self.original_tag = tag
        self.cosmetic = None
        self.government = "neutrality"
        self.popularity = {}
        self.elections_allowed = False
        self.political_power = 0.0
        self.stability = 0.5
        self.war_support = 0.5
        self.command_power = 0.0
        self.xp = Counter()                   # army, navy, air
        self.doctrine = doctrine.fresh()      # grand doctrine, subdoctrines, mastery (doctrine.py)
        self.fleet = Counter()                # hull -> ships (navy.py)
        self.script_gain = Counter()          # equipment that scripts put in new divisions (create_unit)
        self.manpower_added = 0.0
        self.capital = None
        self.ideas = set()
        self.idea_expiry = {}
        self.dynamic = {}                     # modifier name -> expiry date or None
        self.flags = {}                       # flag -> (value, date set)
        self.variables = {}
        self.arrays = {}
        self.tree = None
        self.done = {}                        # focus id -> date completed
        self.focus = None
        self.focus_days = 0.0                 # days already spent on the current focus
        self.stored_days = 0.0
        self.focus_discount = {}              # focus id -> days saved
        self.unlocked = set()
        self.decisions = {}                   # name -> dict(date, until)
        self.decision_cooldown = {}
        self.faction = None
        self.overlord = None
        self.autonomy = None
        self.reserved = False                # dynamic country kept for later (`reserve_dynamic_country`)
        self.freedom = None                   # score of freedom of a subject, 0 to 1 (subjects.py)
        self.autonomy_changed = None          # date of the last change of level (subjects.py)
        self.wargoals = {}                    # target -> dict(type, expires, states)
        self.justifying = {}                  # target -> dict(type, ready)
        self.guarantees = set()               # countries this one guarantees
        self.pacts = set()                    # non aggression pacts
        self.access = set()                   # countries that grant this one military access
        self.docking = set()
        self.volunteers = set()
        self.lend_lease = set()
        self.opinions = {}                    # target -> {modifier: value}
        self.techs = set()
        self.building_resources = Counter()   # (building, resource) -> bonus per level from focuses
        self.tech_bonuses = []
        self.research_slots = 3
        self.rules = {}
        self.characters = {}                  # recruited, in order
        self.leader = None
        self.dead_characters = set()
        self.balances = {}                    # balance of power -> value
        self.balance_sides = {}               # balance of power -> (left side, right side) in force
        self.balance_mods = {}                # balance of power -> modifiers added by scripts
        self.morale_hits = {}                 # cause (casualties, convoys) -> war support lost (negative)
        self.casualties_seen = 0.0            # casualties already counted in the weekly morale
        self.mobilized = None                 # men the recruitment law has actually called up; None until first used
        self.projects_started = 0             # construction projects queued, to place the non-factory ones
        self.truck_need = 0.0                 # lorries the supply hubs near its fronts would use
        self.equipment = Counter()            # stockpile by equipment archetype
        self.air = Counter()                  # aircraft by archetype
        self.offsite = Counter()              # offsite buildings
        self.produced = Counter()             # everything the lines have delivered
        self.templates = {}                   # name -> needs, manpower, training days (forces.py)
        self.oobs = []                        # history/units files to load
        self.variants = {}                    # design name -> model and modules
        self.intel = None                     # agency, operatives, networks, levels, exile (intel.py, created on use)
        self.lines = []                       # military production lines
        self.dock_lines = []                  # starting naval production, not simulated yet
        self.divisions = []                   # template, province, equipment held, experience
        self.losses = Counter()               # men lost by kind of fighting and enemy (diagnosis)
        self.casualties = 0.0                 # men lost
        self.garrison = 0.0                   # men set aside to garrison occupied states
        self.occupation_law = None            # law for the states it occupies (default: occupation.DEFAULT_LAW)
        self.occupation_yield = dict(civ=0.0, mil=0.0, dock=0.0, resources=Counter())
        self.fuel = None                      # reserve; None until first used (fuel.py)
        self.fuel_burn = 0.0                  # burnt yesterday
        self.bombing_week = 0.0               # bomb damage received this week
        self.bombing_support = 0.0            # war support lost to bombing (negative)
        self.training = []
        self.mix = None                       # starting proportions of templates
        self.redesigned = {}                  # template replaced by the AI -> its new version
        self.air_share = None
        self.construction = []                # queued buildings
        self.research = []                    # technologies in the slots
        self.tech_mods = None                 # cache: summed country modifiers of the technologies
        self.eco = None                       # weekly industrial balance (industry.py)
        self.strength_cache = None
        self.capitulated = False
        self.event_targets = {}
        self.ai_strategy = []
        self.major = False
        # economy and technology scripts (effects_economy.py)
        self.cic_bank = 0.0                   # funds of the civilian factory bank (add_cic)
        self.subsidies = []                   # equipment subsidies (add_equipment_subsidy)
        self.licenses = []                    # production licences received (create_production_license)
        self.equipment_bonuses = []           # add_equipment_bonus blocks
        self.design_cache = {}                # design with licences and bonuses, emptied when they change
        self.tech_groups = set()              # technology sharing groups
        self.tech_share_bonus = Counter()     # group -> bonus added by modify_tech_sharing_bonus
        self.breakthrough = Counter()         # specialization -> progress towards the next point
        self.breakthrough_points = Counter()  # specialization -> points
        self.mios = {}                        # military industrial organisations touched by scripts
        self.projects = set()                 # special projects completed
        self.market_access = set()            # countries granted market access


class Faction:
    def __init__(self, ident, leader, name=None, template=None):
        self.id = ident
        self.name = name or ident
        self.template = template
        self.rules = []                       # names in common/factions/rules
        self.leader = leader
        self.members = [leader]


class Settings:
    def __init__(self, historical=True, rules=None, difficulty="normal", player=None, seed=0):
        self.historical = historical
        self.rules = rules or {}              # game rule -> option
        self.difficulty = difficulty
        self.player = player                  # tag driven by the policy, or None
        self.seed = seed


class Journal:
    """Every action and every notable fact, with its cause and where the choice came from."""

    FIELDS = ("date", "tag", "domain", "action", "detail", "cause", "origin")

    def __init__(self, enabled=True):
        self.enabled = enabled
        self.rows = []

    def add(self, date, tag, domain, action, detail="", cause="", origin="rule"):
        if self.enabled:
            self.rows.append((date, tag, domain, action, detail, cause, origin))

    def select(self, tag=None, domain=None, action=None):
        return [r for r in self.rows if (tag is None or r[1] == tag) and (domain is None or r[2] == domain)
                and (action is None or r[3] == action)]


class World:
    def __setstate__(self, state):
        for name, value in dict(truces={}, embargoes=set(), war_tension={}, notices=[]).items():
            self.__dict__[name] = value
        self.__dict__.update(state)

    def __init__(self, settings=None, c=None, journal=True):
        self.c = c or content()
        self.settings = settings or Settings()
        self.rng = random.Random(self.settings.seed)
        self.date = START
        self.rights = set()                   # states whose resources go to another country
        self.occupied = {}                    # state -> resistance, compliance, occupier (occupation.py)
        self.occupied_by = {}                 # occupier -> its occupied states
        self.ctrl_rev = 0
        self.journal = Journal(journal)
        self.states = {i: State(i, b, self.c.state_categories) for i, b in self.c.state_history.items()}
        self.countries = {}
        self.owned = {}
        self.controlled = {}
        for tag in self.c.tags:
            self.country(tag)
        self.factions = {}
        self.wars = set()                     # frozenset({a, b})
        self.war_dates = {}
        self.truces = {}                      # pair -> last day of the truce
        self.embargoes = set()                # (country, country it no longer trades with)
        self.peaces = set()                   # pairs that made peace and are not at war again
        self.aggressors = set()               # countries that declared a war
        self.global_flags = {}
        self.flag_expiry = []                 # (date, flag dictionary, name)
        self.variables = {}
        self.arrays = {}
        self.event_targets = {}
        self.tension = 0.0
        self.war_tension = {}                 # war (pair) -> tension of its declaration
        self.queue = []                       # (date, order, tag, event id, from tag)
        self._order = 0
        self.fired = Counter()                # event id -> times
        self.notices = []                     # (on_action, root tag, from tag, state id) the engine has to run
        self.draws = None                     # list of (labels, probabilities, chosen) when recorded
        # coverage: what the interpreter could not evaluate or apply
        self.unknown_triggers = Counter()
        self.unknown_effects = Counter()
        self.deferred = Counter()             # (lot, name)
        self.errors = Counter()

    # ---------------- countries and states ----------------
    def country(self, tag):
        country = self.countries.get(tag)
        if country is None:
            country = self.countries[tag] = Country(tag)
            self.owned[tag] = set()
            self.controlled[tag] = set()
        return country

    def set_owner(self, state, tag, controller=True):
        if state.owner is not None:
            self.owned[state.owner].discard(state.id)
        state.owner = tag
        self.country(tag)
        self.owned[tag].add(state.id)
        if controller:
            self.set_controller(state, tag)

    def set_controller(self, state, tag):
        if state.controller is not None:
            self.controlled[state.controller].discard(state.id)
        state.controller = tag
        self.country(tag)
        self.controlled[tag].add(state.id)
        self.ctrl_rev = getattr(self, "ctrl_rev", 0) + 1

    def exists(self, tag):
        return bool(self.owned.get(tag))

    def alive(self):
        return [c for t, c in self.countries.items() if self.owned[t]]

    def factories(self, tag, kinds=FACTORY):
        """Factories in states both owned and controlled."""
        total = 0
        for i in self.owned[tag] & self.controlled[tag]:
            s = self.states[i]
            total += sum(s.buildings[k] - s.damage[k] for k in kinds)
        return int(total)

    def is_major(self, tag):
        """NDiplomacy: the MIN_MAJOR_COUNTRIES countries with most factories, those above a share of their average, and the flagged ones."""
        if not self.exists(tag):
            return False
        if self.countries[tag].major or tag in ALWAYS_MAJOR:
            return True
        day, found = getattr(self, "_majors", (None, ()))
        if day != self.date:
            d = self.c.defines.get("NDiplomacy", {})
            size = {t: self.factories(t) for t in self.countries if self.owned.get(t)}
            top = sorted(size, key=lambda t: (-size[t], t))[:int(d.get("MIN_MAJOR_COUNTRIES", 7))]
            bar = d.get("ADDITIONAL_MAJOR_COUNTRIES_IC_RATIO", 0.7) * sum(size[t] for t in top) / max(1, len(top))
            found = frozenset(top) | {t for t, n in size.items() if n > bar}
            self._majors = (self.date, found)
        return tag in found

    def neighbours(self, tag):
        mine = self.controlled.get(tag, ())
        out = set()
        for i in mine:
            for j in self.c.state_neighbours.get(i, ()):
                other = self.states[j].controller
                if other and other != tag:
                    out.add(other)
        return out

    # ---------------- diplomacy ----------------
    def at_war(self, a, b):
        return frozenset((a, b)) in self.wars

    def enemies(self, tag):
        return {next(iter(w - {tag})) for w in self.wars if tag in w and len(w) == 2}

    def has_war(self, tag):
        return any(tag in w for w in self.wars)

    def subjects(self, tag):
        cache = getattr(self, "_subjects_cache", None)
        rev = (self.date, len(self.countries))
        if cache is None or cache[0] != rev:
            by_over = {}
            for t, c in self.countries.items():
                if c.overlord is not None:
                    by_over.setdefault(c.overlord, []).append(t)
            cache = (rev, by_over)
            self._subjects_cache = cache
        return list(cache[1].get(tag, ()))

    def faction_of(self, tag):
        ident = self.countries[tag].faction
        return self.factions.get(ident) if ident else None

    def allies(self, tag):
        faction = self.faction_of(tag)
        out = set(faction.members) if faction else set()
        out.discard(tag)
        return out

    def create_faction(self, leader, name=None, template=None):
        country = self.country(leader)
        if country.faction:
            return self.factions[country.faction]
        ident = template or name or f"faction_{leader}"
        while ident in self.factions:
            ident += "_"
        faction = self.factions[ident] = Faction(ident, leader, name, template)
        from .factions import default_rules   # factions reads scripts, which import this module
        faction.rules = default_rules(template)
        country.faction = ident
        self.log(leader, "diplomacy", "create_faction", ident)
        return faction

    def join_faction(self, tag, leader, scripted=False):
        """`scripted`: effect of a focus or event, which ignores the tension rule (see factions.ASSUMPTIONS)."""
        from . import specials
        if not scripted and self.country(tag).faction != self.country(leader).faction and specials.tension_gate(self, tag, "join_faction"):
            return                                            # the government wants more world tension first
        faction = self.faction_of(leader) or self.create_faction(leader)
        country = self.country(tag)
        if country.faction == faction.id:
            return
        if country.faction:
            self.leave_faction(tag)
        faction.members.append(tag)
        country.faction = faction.id
        self.add_tension(self.c.defines["NDiplomacy"]["TENSION_FACTION_JOIN"] * self.tension_scale(tag),
                         f"{tag} joins {faction.id}")
        self.log(tag, "diplomacy", "join_faction", faction.id)
        for enemy in list(self.enemies(faction.leader)):      # ASSUMED: a new member joins the leader's wars
            if self.at_war(faction.leader, enemy) and enemy not in faction.members:
                self.add_war(tag, enemy, cause="joined " + faction.id)

    def leave_faction(self, tag):
        country = self.country(tag)
        faction = self.factions.get(country.faction)
        country.faction = None
        if not faction:
            return
        if tag in faction.members:
            faction.members.remove(tag)
        if faction.leader == tag or not faction.members:
            for member in faction.members:
                self.countries[member].faction = None
            del self.factions[faction.id]
        self.log(tag, "diplomacy", "leave_faction", faction.id)

    def add_war(self, a, b, cause=""):
        if a == b or not self.exists(a) or not self.exists(b) or self.at_war(a, b):
            return
        self.wars.add(frozenset((a, b)))
        self.peaces.discard(frozenset((a, b)))
        self.war_dates[frozenset((a, b))] = self.date
        for x, y in ((a, b), (b, a)):
            self.countries[x].pacts.discard(y)
            self.countries[x].guarantees.discard(y)
            self.countries[x].justifying.pop(y, None)
        self.log(a, "war", "war", b, cause)

    def defenders_of(self, target, attacker):
        """Who would fight for `target`: itself, subjects, faction, overlord and guarantors."""
        defence = {target} | set(self.subjects(target)) | self.allies(target)
        overlord = self.countries[target].overlord
        if overlord:
            defence |= {overlord} | self.allies(overlord)
        for tag, country in self.countries.items():
            if target in country.guarantees and self.exists(tag):
                defence |= {tag} | self.allies(tag) | set(self.subjects(tag))
        defence -= {attacker} | set(self.subjects(attacker)) | self.allies(attacker)
        return defence

    def truce(self, a, b):
        until = self.truces.get(frozenset((a, b)))
        return until is not None and until >= self.date

    def declare_war(self, attacker, target, cause=""):
        """Attacker and its subjects against the target and everybody who defends it."""
        if not self.exists(target) or not self.exists(attacker) or self.at_war(attacker, target):
            return
        side = {attacker} | set(self.subjects(attacker))
        defence = self.defenders_of(target, attacker)
        d = self.c.defines["NDiplomacy"]
        with_goal = target in self.countries[attacker].wargoals
        amount = (d["TENSION_CB_WAR"] if with_goal else d["TENSION_NO_CB_WAR"]) * self.tension_scale(attacker)
        self.add_tension(amount, f"{attacker} declares on {target}")
        self.war_tension[frozenset((attacker, target))] = amount
        self.aggressors.add(attacker)
        self.log(attacker, "war", "declare_war", target, cause)
        for a in side:
            for d in defence:
                self.add_war(a, d, cause or f"{attacker} declares on {target}")
        self.countries[attacker].wargoals.pop(target, None)

    def end_war(self, a, b):
        """Peace between two countries; their subjects follow (ASSUMED, see factions.ASSUMPTIONS)."""
        for x in [a] + self.subjects(a):
            for y in [b] + self.subjects(b):
                if (x, y) == (a, b) or self.at_war(x, y):
                    self.wars.discard(frozenset((x, y)))
                    self.peaces.add(frozenset((x, y)))
        self.peace_tension(a, b)
        self.log(a, "war", "peace", b)

    def peace_tension(self, a, b):
        """A finished war takes back part of the tension of its declaration (TENSION_PEACE_FACTOR x tension x ..._THREAT_FACTOR)."""
        d = self.c.defines["NDiplomacy"]
        amount = self.war_tension.pop(frozenset((a, b)), 0.0)
        self.add_tension(-amount * d.get("TENSION_PEACE_FACTOR", 0.8) * d.get("TENSION_PEACE_FACTOR_THREAT_FACTOR", 0.6)
                         * self.tension / 100, f"peace between {a} and {b}")

    def set_overlord(self, subject, overlord, autonomy="autonomy_puppet"):
        country = self.country(subject)
        former, country.overlord = country.overlord, overlord
        self._subjects_cache = None           # overlord links changed: the date-keyed cache would be stale
        country.autonomy = autonomy if overlord else None
        country.freedom = None                # restarts at the floor of the new level (subjects.py)
        if overlord:
            for other in list(self.enemies(subject)):
                if other == overlord:
                    self.end_war(subject, other)
            theirs = self.countries[overlord].faction
            if country.faction and country.faction != theirs:       # ASSUMED, see factions.ASSUMPTIONS
                self.leave_faction(subject)
            if theirs and country.faction is None:
                self.factions[theirs].members.append(subject)
                country.faction = theirs
            self.log(overlord, "diplomacy", "puppet", subject, autonomy or "")
            self.notices.append(("on_puppet", subject, overlord, None))
        elif former:
            self.notices.append(("on_subject_free", subject, former, None))

    def annex(self, taker, target):
        """All states of the target change hands; the target stops existing."""
        if taker == target or not self.owned.get(target):
            return
        gained = list(self.owned[target])
        for i in gained:
            state = self.states[i]
            held = state.controller
            self.set_owner(state, taker, controller=held in (target, taker))
        for i in list(self.controlled[target]):
            self.set_controller(self.states[i], taker)
        for enemy in list(self.enemies(target)):
            self.wars.discard(frozenset((target, enemy)))
            self.peace_tension(target, enemy)
        self.leave_faction(target)
        for subject in self.subjects(target):
            self.set_overlord(subject, None)
        country = self.countries[target]
        country.overlord = None
        self._subjects_cache = None
        country.focus = None
        for other in self.countries.values():
            other.wargoals.pop(target, None)
            other.justifying.pop(target, None)
            other.guarantees.discard(target)
            other.pacts.discard(target)
        self.add_tension(self.annex_tension(taker, gained), f"annexation of {target}")
        self.log(taker, "diplomacy", "annex", target, f"{len(gained)} states")

    def annex_tension(self, taker, states):
        # ASSUMED formula: per state, claim factor x TENSION_STATE_VALUE, x 10 to give a few points per
        # country annexed; the defines name the factors but not how the engine combines them
        d = self.c.defines["NDiplomacy"]
        total = 0.0
        for i in states:
            state = self.states[i]
            if taker in state.cores:
                continue
            total += d["TENSION_ANNEX_CLAIM"] if taker in state.claims else d["TENSION_ANNEX_NO_CLAIM"]
        return total * d["TENSION_STATE_VALUE"] * 10 * self.tension_scale(taker)

    def tension_scale(self, actor=None):
        """Time scale of the defines, times the size of the country that acts.

        BASE_TENSION_MAJOR_COUNTRY_INDEX names the country (second by its factories) the size is measured against. ASSUMED:
        factories of the actor over its factories, 1 at most."""
        d = self.c.defines["NDiplomacy"]
        size = 1.0
        if actor is not None:
            n = {t: (c.eco or {}).get("civ", 0) + (c.eco or {}).get("mil", 0) + (c.eco or {}).get("dock", 0) for t, c in self.countries.items()}
            ranks = sorted(n.values(), reverse=True)
            base = ranks[int(self.c.defines.get("NCountry", {}).get("BASE_TENSION_MAJOR_COUNTRY_INDEX", 1))]
            size = min(1.0, n.get(actor, 0) / base) if base > 0 else 1.0
        months = max(0, (self.date.year - 1936) * 12 + self.date.month - 1)
        return size * d["TENSION_SIZE_FACTOR"] * max(d["TENSION_TIME_SCALE_MIN"],
                                              1 + d["TENSION_TIME_SCALE_MONTHLY_FACTOR"] * months)

    def add_tension(self, amount, cause=""):
        if amount:
            self.tension = min(100.0, max(0.0, self.tension + amount))
            self.journal.add(self.date, "---", "world", "tension", round(self.tension, 1), cause)

    # ---------------- time and bookkeeping ----------------
    def schedule(self, tag, event, delay_days=0.0, origin=None):
        self._order += 1
        when = self.date + dt.timedelta(days=int(round(delay_days)))
        heapq.heappush(self.queue, (when, self._order, tag, event, origin))

    def log(self, tag, domain, action, detail="", cause="", origin="rule"):
        self.journal.add(self.date, tag, domain, action, detail, cause, origin)

    def opinion(self, tag, target):
        total = sum(self.countries[tag].opinions.get(target, {}).values())
        return max(-200.0, min(200.0, total))

    def totals(self, tag):
        out = Counter(states=len(self.owned[tag]))
        for i in self.owned[tag]:
            s = self.states[i]
            out["manpower"] += s.manpower
            out["slots"] += s.slots
            out["civ"] += int(s.buildings["industrial_complex"])
            out["mil"] += int(s.buildings["arms_factory"])
            out["dock"] += int(s.buildings["dockyard"])
        return out
