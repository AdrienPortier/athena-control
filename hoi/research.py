"""Research: slots, prerequisites, time to complete, year-ahead penalty, bonuses.

Read from the files: research_cost, start_year, paths, dependencies, exclusive branches, the
base cost and the penalty factor (defines). Land and air doctrines have separate modules;
special projects have script effects but no complete research cycle.
"""
from clausewitz import items, get, values

from .arsenal import num, numbers
from .modifiers import total
from .script import Ctx, check, value, weight

ASSUMPTIONS = [
    "durée = research_cost x BASE_TECH_COST jours, divisée par 1 + bonus de vitesse ; avance sur l'année : "
    "durée x (1 + BASE_YEAR_AHEAD_PENALTY_FACTOR x années d'avance), recalculée chaque jour",
    "l'IA tire sa recherche proportionnellement à ai_will_do, divisé par 2 pour une année d'avance",
    "doctrines terrestres et aériennes traitées dans leurs modules ; doctrine navale et cycle complet des projets spéciaux absents",
]

_TREE = {}


class Tree:
    def __init__(self, c):
        self.techs, self.parents = {}, {}
        for name, body in c.technologies.items():
            folder = get(get(body, "folder", []), "name", "")
            if get(body, "research_cost") is None or not folder or "doctrine" in folder:
                continue
            self.techs[name] = body
        for name, body in c.technologies.items():
            for _, path in items(body, "path"):
                child = get(path, "leads_to_tech")
                if child:
                    self.parents.setdefault(child, set()).add(name)


def tree(c):
    found = _TREE.get(id(c))
    if found is None:
        found = _TREE[id(c)] = Tree(c)
    return found


def available(w, country):
    """Technologies this country could put in a slot today."""
    t = tree(w.c)
    busy = {slot["tech"] for slot in country.research}
    ctx = Ctx(w, country)
    out = []
    for name, body in t.techs.items():
        if name in country.techs or name in busy:
            continue
        parents = t.parents.get(name)
        if parents and not parents & country.techs:
            continue
        if any(k not in country.techs for _, block in items(body, "dependencies") for k, _ in items(block)):
            continue
        if any(x in country.techs or x in busy for _, block in items(body, "XOR") for x in values(block)):
            continue
        if any(check(ctx, block) is not True for key in ("allow_branch", "allow") for _, block in items(body, key)):
            continue
        out.append(name)
    return out


def years_ahead(w, body):
    start = num(get(body, "start_year", 0))
    now = w.date.year + (w.date.timetuple().tm_yday - 1) / 365.0
    return max(0.0, start - now)


def bonus_for(w, country, body):
    """Consume the largest matching add_tech_bonus."""
    names = set()
    for _, block in items(body, "categories"):
        names.update(values(block))
    best, size = None, 0.0
    for index, block in enumerate(country.tech_bonuses):
        if not isinstance(block, list):
            continue
        wanted = {v for k, v in items(block) if k == "category"}
        if wanted & names:
            amount = num(get(block, "bonus", 0)) + num(get(block, "ahead_reduction", 0)) / 2
            if amount > size:
                best, size = index, amount
    if best is None:
        return 0.0
    block = country.tech_bonuses[best]
    uses = int(num(get(block, "uses", 1), 1)) - 1
    if uses > 0:
        country.tech_bonuses[best] = [x for x in block if x[0] != "uses"] + [("uses", "=", str(uses))]
    else:
        del country.tech_bonuses[best]
    return num(get(block, "bonus", 0))


def start(w, country, name):
    body = tree(w.c).techs[name]
    from .effects_economy import research_bonus      # technology sharing and industrial organisations
    from .projects import basic_research_bonus       # scientists of the matching specialization
    specs = values(get(body, "special_project_specialization", []))
    country.research.append(dict(tech=name, done=0.0, need=num(get(body, "research_cost", 1), 1) *
                                 w.c.defines["NTechnology"]["BASE_TECH_COST"],
                                 bonus=bonus_for(w, country, body) + research_bonus(w, country, name, body)
                                 + basic_research_bonus(w, country, specs)))
    w.log(country.tag, "research", "start", name)


def learn(w, country, name):
    country.techs.add(name)
    country.tech_mods = None


def daily(w, country, chooser):
    while len(country.research) < country.research_slots:
        options = available(w, country)
        picked = chooser.choose_research(w, country, options) if options else None
        if not picked:
            break
        start(w, country, picked)
    if not country.research:
        return
    penalty = w.c.defines["NTechnology"].get("BASE_YEAR_AHEAD_PENALTY_FACTOR", 2.0)
    speed = 1 + total(w, country, "research_speed_factor")["research_speed_factor"]
    keep = []
    for slot in country.research:
        body = tree(w.c).techs[slot["tech"]]
        slot["done"] += max(0.1, speed + slot["bonus"]) / (1 + penalty * years_ahead(w, body))
        if slot["done"] >= slot["need"]:
            learn(w, country, slot["tech"])
            w.log(country.tag, "research", "done", slot["tech"])
        else:
            keep.append(slot)
    country.research = keep
