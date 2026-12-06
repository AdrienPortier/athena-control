"""Daily construction economy, state by state, from the game files (lot 2, first version).

Rules read from files: building costs and level caps, factory speeds, 15 civs per project,
state slots, starting laws, Germany's MEFO modifiers, construction and industry technologies.
Rules the files do not state are fields of `Assumptions` (not validated against the game).
Not modelled: focuses, decisions, advisors, trade needs, annexations, war, damage.
"""
import datetime as dt
import re
from dataclasses import dataclass, field, replace

import gamedata as g
from clausewitz import parse_file, items, get

CAP = 20                      # state_max of civ, mil, dockyard
CIVS_PER_PROJECT = 15         # MAX_CIV_FACTORIES_PER_LINE
INFRA_CAP = 5
FACTORY_KINDS = ("industrial_complex", "arms_factory", "dockyard")
SHARED = g.SHARED
START = dt.date(1936, 1, 1)


@dataclass(frozen=True)
class Assumptions:
    powered_speed: float = 5.0          # POWERED_FACTORY_SPEED (4.0 when unpowered)
    infra_per_level: float = 0.2        # construction speed per infrastructure level
    stability: float = 0.76             # history 0.70 + ruling party popularity 0.15 x 0.40
    trade_civs: int = 0                 # civs paid for resource imports
    cg_factor_extra: float = 0.0        # change of MEFO consumer goods factor after 1936
    round_cg_down: bool = True
    # research completion dates (research itself is lot 3)
    techs: tuple = (("construction1", "1936-07-01"), ("concentrated_industry", "1936-07-01"),
                    ("construction2", "1937-07-01"), ("concentrated_industry2", "1937-07-01"),
                    ("construction3", "1939-07-01"), ("concentrated_industry3", "1939-07-01"))


@dataclass(frozen=True)
class Policy:
    switch: str = "1938-01-01"   # civ factories before this date, military after
    infra_states: int = 0        # first raise infrastructure to 5 in this many states
    label: str = ""


def numeric(block):
    out = {}
    for k, v in items(block):
        if not isinstance(v, list):
            try:
                out[k] = float(v)
            except ValueError:
                pass
    return out


def building_data():
    out = {}
    for _, block in items(parse_file(g.path("common", "buildings", "00_buildings.txt")), "buildings"):
        for name, body in items(block):
            if isinstance(body, list):
                out[name] = float(get(body, "base_cost", 0))
    return out


class Country:
    """Starting situation of a country, read from its history file."""

    def __init__(self, tag):
        self.tag = tag
        self.states, _ = g.load_states()
        history = parse_file(g.files("history", "countries", f"{tag} -*.txt")[0])
        self.ideas = []
        self.variables = {}
        self.stability = float(get(history, "set_stability", 0.5))
        dlcs = g.installed_dlcs()
        lines = []
        for k, op, v in history:                    # lines under a satisfied has_dlc condition count too
            if k == "if":
                limit = get(v, "limit", [])
                if all(kk != "has_dlc" or x in dlcs for kk, x in items(limit)) and any(
                        kk == "has_dlc" for kk, _ in items(limit)):
                    lines += v
                continue
            lines.append((k, op, v))
        for k, _, v in lines:
            if k == "add_ideas":
                self.ideas += [x for kk, _, x in v if kk is None] if isinstance(v, list) else [v]
            elif k == "set_variable" and isinstance(v, list):
                for name, val in items(v):
                    try:
                        self.variables[name] = float(val)
                    except (ValueError, TypeError):
                        pass
        ideas = {}
        for f in g.files("common", "ideas", "*.txt"):
            for _, root in items(parse_file(f), "ideas"):
                for _, category in items(root):
                    if isinstance(category, list):
                        for name, body in items(category):
                            if isinstance(body, list):
                                ideas[name] = body
        self.idea_modifiers = {i: numeric(get(ideas[i], "modifier", [])) for i in self.ideas if i in ideas}
        static = parse_file(g.path("common", "modifiers", "00_static_modifiers.txt"))
        self.stability_good = numeric(get(static, "stability_good_modifier", []))
        self.tech = g.named_children(("common", "technologies", "industry.txt"), "technologies")
        self.costs = building_data()

    def base_modifiers(self):
        total = {}
        for mods in self.idea_modifiers.values():
            for k, v in mods.items():
                total[k] = total.get(k, 0) + v
        if self.tag == "GER":                      # MEFO bills dynamic modifier
            for name in ("consumer_goods_factor", "production_speed_arms_factory_factor",
                         "production_speed_dockyard_factor"):
                total[name] = total.get(name, 0) + self.variables.get("GER_industrial_" + name, 0)
        return total


def simulate(country, policy, a=Assumptions(), end=dt.date(1939, 9, 1)):
    owned = [s for s in country.states.values() if s.owner == country.tag]
    level = {s.id: {b: int(s.buildings[b]) for b in SHARED + ("infrastructure",)} for s in owned}
    base_slots = {s.id: s.slots - s.extra_slots for s in owned}
    extra = {s.id: s.extra_slots for s in owned}
    switch = dt.date.fromisoformat(policy.switch)
    techs = sorted((dt.date.fromisoformat(d), t) for t, d in a.techs)
    mods = country.base_modifiers()
    queue, built, history = [], [], []
    slot_factor = 0.0
    infra_targets = [s.id for s in sorted(owned, key=lambda s: -(s.slots - s.used_slots()))[:policy.infra_states]]

    def slots(i):
        return int(base_slots[i] * (1 + slot_factor)) + extra[i]

    def queued(i, b=None):
        return sum(1 for p in queue if p[0] == i and (p[1] == b if b else p[1] != "infrastructure"))

    def next_project(day):
        for i in infra_targets:
            if level[i]["infrastructure"] + queued(i, "infrastructure") < INFRA_CAP:
                return [i, "infrastructure", 0.0]
        kind = "industrial_complex" if day < switch else "arms_factory"
        room = [i for i in level
                if sum(level[i][b] for b in SHARED) + queued(i) < slots(i)
                and level[i][kind] + queued(i, kind) < CAP]
        if not room:
            return None
        best = max(room, key=lambda i: (level[i]["infrastructure"], slots(i) - sum(level[i][b] for b in SHARED), -i))
        return [best, kind, 0.0]

    day = START
    mil_months = 0.0
    while day <= end:
        while techs and techs[0][0] <= day:
            name = techs.pop(0)[1]
            for k, v in numeric(country.tech[name]).items():
                if k == "global_building_slots_factor":
                    slot_factor += v
                elif k.startswith("production_speed"):
                    mods[k] = mods.get(k, 0) + v
        civ = sum(level[i]["industrial_complex"] for i in level)
        mil = sum(level[i]["arms_factory"] for i in level)
        law = mods.get("consumer_goods_expected_value", 0)
        stab = max(0.0, (a.stability - 0.5) / 0.5)
        factor = (mods.get("consumer_goods_factor", 0) + a.cg_factor_extra
                  + stab * country.stability_good.get("consumer_goods_factor", 0))
        ratio = max(0.1, law * (1 + factor))
        consumer = (civ + mil) * ratio
        consumer = int(consumer) if a.round_cg_down else int(round(consumer))
        free = max(0, civ - consumer - a.trade_civs)
        if day.day == 1:
            history.append(dict(date=day, civ=civ, mil=mil, free=free, cg_ratio=ratio, consumer=consumer))
        mil_months += mil / 30.4

        capacity, used = free, 0
        index = 0
        while capacity > 0:
            if index >= len(queue):
                project = next_project(day)
                if project is None:
                    break
                queue.append(project)
            p = queue[index]
            n = min(CIVS_PER_PROJECT, capacity)
            capacity -= n
            i, kind = p[0], p[1]
            bonus = mods.get("production_speed_buildings_factor", 0) + mods.get(f"production_speed_{kind}_factor", 0)
            p[2] += n * a.powered_speed * (1 + bonus) * (1 + a.infra_per_level * level[i]["infrastructure"])
            if p[2] >= country.costs[kind]:
                level[i][kind] += 1
                built.append((day, i, kind))
                queue.pop(index)
            else:
                index += 1
        day += dt.timedelta(days=1)

    return dict(history=history, built=built, level=level, mil_months=mil_months,
                slots={i: slots(i) for i in level})


def at(result, date):
    d = dt.date.fromisoformat(date)
    return [h for h in result["history"] if h["date"] <= d][-1]


def observed(path):
    """First logged snapshot of each month: date, civ, mil, consumer goods ratio (mod's reading)."""
    seen = {}
    pat = re.compile(r"\]\[(\d{4})\.(\d\d)\.\d\d\.\d\d\]: OPT_ML_SNAP;GER;(\d+);(\d+);(\d+);")
    with open(path, encoding="utf-8", errors="replace") as f:
        for line in f:
            m = pat.search(line)
            if m:
                key = dt.date(int(m[1]), int(m[2]), 1)
                seen.setdefault(key, dict(date=key, civ=int(m[3]), mil=int(m[4]), cg=int(m[5]) / 100))
    return [seen[k] for k in sorted(seen)]
