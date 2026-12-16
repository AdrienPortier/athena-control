"""Loads the content of a local Hearts of Iron IV installation. Nothing is retyped by hand.

Set HOI4_DIR to the installation folder if it is not the default below.
"""
import csv
import glob
import os
import re
from collections import Counter

from clausewitz import parse_file, items, get, values

HOI4 = os.environ.get("HOI4_DIR", r"E:\SteamLibrary\steamapps\common\Hearts of Iron IV")
BOOKMARK = "1936.1.1"
FACTORIES = ("industrial_complex", "arms_factory", "dockyard")
SHARED = ("industrial_complex", "arms_factory", "dockyard", "synthetic_refinery",
          "fuel_silo", "rocket_site", "nuclear_reactor")


def path(*parts):
    return os.path.join(HOI4, *parts)


def files(*parts):
    return sorted(glob.glob(path(*parts), recursive=True))


# Expansions inactive in the two recorded games (save header dlcs=1535): the replica is compared with them under the same list.
NOT_RECORDED = ("Trial of Allegiance", "Gotterdammerung", "Graveyard of Empires", "Prototype Vehicles", "No Compromise, No Surrender",
                "Peace For Our Time", "Thunder at Our Gates", "To The Bitter End")


def installed_dlcs():
    """Active expansions: all the installed ones, minus those of HOI4_WITHOUT_DLC ("recorded", or names separated by ';')."""
    without = os.environ.get("HOI4_WITHOUT_DLC", "")
    off = set(NOT_RECORDED) if without == "recorded" else {x.strip() for x in without.split(";")}
    return _dlc_files() - off


def _dlc_files():
    names = set()
    for f in files("dlc", "*", "*.dlc") + files("integrated_dlc", "*", "*.dlc"):
        n = get(parse_file(f), "name")
        if n:
            names.add(n)
    return names


class Triggers:
    """Evaluates the few conditions met in 1936 state history. Unknown ones are counted."""

    def __init__(self, dlcs):
        self.dlcs = dlcs
        self.unknown = Counter()

    def all(self, block):
        return all(self.one(k, v) for k, v in items(block))

    def one(self, k, v):
        if k == "has_dlc":
            return v in self.dlcs
        if k == "NOT":
            return not any(self.one(a, b) for a, b in items(v))
        if k == "AND":
            return self.all(v)
        if k == "OR":
            return any(self.one(a, b) for a, b in items(v))
        self.unknown[k] += 1
        return False


class State:
    def __init__(self, block, triggers, categories):
        self.id = int(get(block, "id"))
        self.name = get(block, "name")
        self.manpower = int(float(get(block, "manpower", 0)))
        self.category = get(block, "state_category")
        self.provinces = [int(p) for p in values(get(block, "provinces", []))]
        self.resources = {k: float(v) for k, v in items(get(block, "resources", []))}
        self.max_level_factor = float(get(block, "buildings_max_level_factor", 1))
        self.owner = None
        self.cores = []
        self.buildings = Counter()          # state level
        self.province_buildings = Counter()  # forts, ports, ... summed over provinces
        self.victory_points = {}
        self.extra_slots = 0
        self._apply(get(block, "history", []), triggers)
        self.slots = int(categories.get(self.category, 0) * self.max_level_factor) + self.extra_slots

    def _apply(self, block, triggers):
        for k, v in items(block):
            if k == "owner":
                self.owner = v
            elif k == "add_core_of":
                self.cores.append(v)
            elif k == "victory_points":
                vp = values(v)
                self.victory_points[int(vp[0])] = float(vp[1])
            elif k == "add_extra_state_shared_building_slots":
                self.extra_slots += int(v)
            elif k == "buildings":
                for b, lvl in items(v):
                    if isinstance(lvl, list):
                        for pb, pl in items(lvl):
                            if not isinstance(pl, list):
                                self.province_buildings[pb] += float(pl)
                    else:
                        self.buildings[b] = float(lvl)
            elif k == "transfer_state_to":
                self.owner = v
            elif k.lower() == "if":
                if triggers.all(get(v, "limit", [])):
                    self._apply([e for e in v if e[0] != "limit"], triggers)
                else:
                    for other in (b for a, b in items(v) if a == "else"):
                        self._apply(other, triggers)
            elif re.match(r"^\d{4}\.\d", k):
                continue    # later bookmarks

    def used_slots(self):
        return int(sum(self.buildings[b] for b in SHARED))


def state_categories():
    out = {}
    for f in files("common", "state_category", "*.txt"):
        for _, block in items(parse_file(f), "state_categories"):
            for name, body in items(block):
                out[name] = int(get(body, "local_building_slots", 0))
    return out


def load_states():
    triggers = Triggers(installed_dlcs())
    cats = state_categories()
    states = {}
    for f in files("history", "states", "*.txt"):
        for _, block in items(parse_file(f), "state"):
            s = State(block, triggers, cats)
            states[s.id] = s
    return states, triggers


def country_totals(states):
    out = {}
    for s in states.values():
        c = out.setdefault(s.owner, Counter())
        c["states"] += 1
        c["manpower"] += s.manpower
        c["slots"] += s.slots
        c["used_slots"] += s.used_slots()
        for b in FACTORIES + ("infrastructure",):
            c[b] += s.buildings[b]
        for r, q in s.resources.items():
            c[r] += q
    return out


def province_definitions():
    """province id -> (rgb, type, coastal, terrain)"""
    out = {}
    with open(path("map", "definition.csv"), encoding="utf-8", errors="replace") as f:
        for row in csv.reader(f, delimiter=";"):
            if len(row) >= 7 and row[0].isdigit():
                out[int(row[0])] = ((int(row[1]), int(row[2]), int(row[3])), row[4], row[5] == "true", row[6])
    return out


def railways():
    out = []
    for line in open(path("map", "railways.txt"), encoding="utf-8"):
        n = [int(x) for x in line.split("#")[0].split()]
        if len(n) >= 4:
            out.append((n[0], n[2:2 + n[1]]))    # (level, provinces)
    return out


def supply_nodes():
    out = []
    for line in open(path("map", "supply_nodes.txt"), encoding="utf-8"):
        n = line.split("#")[0].split()
        if len(n) >= 2:
            out.append(int(n[1]))
    return out


def named_children(pattern, container):
    """Names of the blocks defined inside every `container = { ... }` of the matching files."""
    out = {}
    for f in files(*pattern):
        for _, block in items(parse_file(f), container):
            if isinstance(block, list):
                for name, body in items(block):
                    if isinstance(body, list) and not name.startswith("@"):
                        out[name] = body
    return out


def top_level(pattern):
    out = {}
    for f in files(*pattern):
        for name, body in items(parse_file(f)):
            if isinstance(body, list) and not name.startswith("@"):
                out[name] = body
    return out


def second_level(pattern):
    """Entries nested one level down (categories containing entries)."""
    out = {}
    for _, body in top_level(pattern).items():
        for name, child in items(body):
            if isinstance(child, list):
                out[name] = child
    return out


def focus_ids():
    out = set()

    def walk(block):
        for k, v in items(block):
            if k in ("focus", "shared_focus", "joint_focus") and isinstance(v, list):
                i = get(v, "id")
                if i:
                    out.add(i)
            elif k == "focus_tree":
                walk(v)

    for f in files("common", "national_focus", "*.txt"):
        walk(parse_file(f))
    return out


def content_inventory():
    """category -> number of definitions read from the installation."""
    inv = {}
    inv["equipment (archetypes and models)"] = len(named_children(("common", "units", "equipment", "*.txt"), "equipments"))
    inv["equipment modules"] = len(named_children(("common", "units", "equipment", "modules", "*.txt"), "equipment_modules"))
    inv["battalions and support companies"] = len(named_children(("common", "units", "*.txt"), "sub_units"))
    inv["technologies"] = len(named_children(("common", "technologies", "*.txt"), "technologies"))
    inv["doctrine files"] = len(files("common", "doctrines", "**", "*.txt"))
    inv["national focuses"] = len(focus_ids())
    inv["decisions"] = len(second_level(("common", "decisions", "*.txt")))
    inv["ideas, laws, advisors"] = _count_ideas()
    inv["military industrial organisations"] = len(top_level(("common", "military_industrial_organization", "organizations", "*.txt")))
    inv["special project files"] = len(files("common", "special_projects", "**", "*.txt"))
    inv["intelligence agency upgrades"] = len(second_level(("common", "intelligence_agency_upgrades", "*.txt")))
    inv["buildings"] = len(named_children(("common", "buildings", "*.txt"), "buildings"))
    inv["terrain types"] = len(named_children(("common", "terrain", "*.txt"), "categories"))
    inv["AI strategy files"] = len(files("common", "ai_strategy", "*.txt"))
    return inv


def _count_ideas():
    names = set()
    for f in files("common", "ideas", "*.txt"):
        for _, root in items(parse_file(f), "ideas"):
            for _, category in items(root):
                if isinstance(category, list):
                    names.update(k for k, v in items(category) if isinstance(v, list))
    return len(names)
