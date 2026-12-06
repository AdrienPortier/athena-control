"""Equipment, battalions, division templates and starting armies, read from the game files.

Not included: doctrines, experience, equipment upgrades, designers, planning and entrenchment.
"""
import re
from collections import Counter

import gamedata as g
from clausewitz import parse_file, items, get, values

STATS = ("soft_attack", "hard_attack", "defense", "breakthrough", "armor_value", "ap_attack",
         "hardness", "build_cost_ic")
SUMMED = ("soft_attack", "hard_attack", "defense", "breakthrough")


def num(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def flat(block):
    return {k: num(v) for k, v in items(block) if not isinstance(v, list) and num(v) is not None}


def walk(block, key):
    for k, v in items(block):
        if k == key:
            yield v
        elif isinstance(v, list):
            yield from walk(v, key)


class Arsenal:
    def __init__(self):
        self.equipment = g.named_children(("common", "units", "equipment", "*.txt"), "equipments")
        self.modules = g.named_children(("common", "units", "equipment", "modules", "*.txt"), "equipment_modules")
        self.units = g.named_children(("common", "units", "*.txt"), "sub_units")
        self.techs = g.named_children(("common", "technologies", "*.txt"), "technologies")
        self.dlcs = g.installed_dlcs()

    def stats(self, name, seen=()):
        """Stats of an equipment: archetype, then parent chain, then its own lines."""
        block = self.equipment.get(name)
        if block is None or name in seen:
            return {}
        out = {}
        for base in (get(block, "archetype"), get(block, "parent")):
            if base:
                out.update(self.stats(base, seen + (name,)))
        out.update({k: v for k, v in flat(block).items() if k in STATS})
        return out

    def with_modules(self, chassis, modules):
        out = {k: 0.0 for k in STATS}
        out.update(self.stats(chassis))
        add, multiply = Counter(), Counter()
        for module in modules:
            m = self.modules.get(module)
            if m is None:
                continue
            add.update(flat(get(m, "add_stats", [])))
            for k, v in flat(get(m, "multiply_stats", [])).items():
                multiply[k] += v
        return {k: (out[k] + add.get(k, 0)) * (1 + multiply.get(k, 0)) for k in STATS}


class Nation:
    """What a country starts with: researched equipment, tank designs, templates and divisions."""

    def __init__(self, arsenal, tag):
        self.a, self.tag = arsenal, tag
        self.history = parse_file(g.files("history", "countries", f"{tag} -*.txt")[0])
        self.techs, self.variants, oob = set(), [], None
        self._read(self.history)
        self.enabled = set()
        for t in self.techs:
            self.enabled.update(values(get(arsenal.techs.get(t, []), "enable_equipments", [])))
        self.templates, self.divisions = {}, Counter()
        if self.oob:
            block = parse_file(g.path("history", "units", f"{self.oob}.txt"))
            for k, v in items(block):
                if k == "division_template":
                    battalions = [n for n, _ in items(get(v, "regiments", []))]
                    support = [n for n, _ in items(get(v, "support", []))]
                    self.templates[get(v, "name")] = (battalions, support)
            for units in (v for k, v in items(block) if k == "units"):
                for k, v in items(units):
                    if k == "division":
                        self.divisions[get(v, "division_template")] += 1

    def _read(self, block):
        """History lines valid in 1936, following has_dlc conditions."""
        self.oob = getattr(self, "oob", None)
        for k, v in items(block):
            if re.match(r"^\d{4}\.\d", k):
                continue
            if k == "set_technology":
                self.techs.update(n for n, _ in items(v))
            elif k in ("set_oob", "oob"):
                self.oob = v
            elif k == "create_equipment_variant":
                self.variants.append(v)
            elif k in ("if", "IF"):
                if self._true(get(v, "limit", [])):
                    self._read([x for x in v if x[0] not in ("limit", "else", "ELSE")])
                else:
                    for kk, vv in items(v):
                        if kk in ("else", "ELSE"):
                            self._read(vv)
            elif k in ("else", "ELSE"):
                continue

    def _true(self, limit):
        for k, v in items(limit):
            if k == "has_dlc" and v not in self.a.dlcs:
                return False
            if k == "NOT" and any(a == "has_dlc" and b in self.a.dlcs for a, b in items(v)):
                return False
        return True

    def equipment_stats(self, archetype):
        """Best model of an archetype this country can use."""
        if archetype.endswith("_chassis"):
            designs = [v for v in self.variants if str(get(v, "type", "")).startswith(archetype)]
            current = [v for v in designs if get(v, "obsolete") != "yes"] or designs
            if current:
                d = current[-1]
                return self.a.with_modules(get(d, "type"), [m for _, m in items(get(d, "modules", []))])
        models = [n for n, b in self.a.equipment.items()
                  if get(b, "archetype") == archetype and n.startswith(archetype)]
        known = [n for n in models if n in self.enabled]
        order = lambda n: (num(get(self.a.equipment[n], "year", 0)) or 0, n)
        name = max(known, key=order) if known else min(models, key=order) if models else archetype
        out = {k: 0.0 for k in STATS}
        out.update(self.a.stats(name))
        return out

    def division(self, battalions, support=()):
        """Combat statistics of one division of this country."""
        names = list(battalions) + list(support)
        total = Counter()
        org, armor, pierce, hard, need = [], [], [], [], Counter()
        terrain = Counter()
        for n in names:
            u = self.a.units[n]
            eq = {k: 0.0 for k in STATS}
            for item, quantity in items(get(u, "need", [])):
                s = self.equipment_stats(item)
                need[item] += num(quantity)
                total["ic"] += num(quantity) * s["build_cost_ic"]
                for k in SUMMED:
                    eq[k] += s[k]
                for k in ("armor_value", "ap_attack", "hardness"):
                    eq[k] = max(eq[k], s[k])
            mult = flat(u)
            for k in SUMMED:
                total[k] += eq[k] * (1 + mult.get(k, 0))
            total["hp"] += mult.get("max_strength", 0)
            total["width"] += mult.get("combat_width", 0)
            total["manpower"] += mult.get("manpower", 0)
            total["supply"] += mult.get("supply_consumption", 0)
            org.append(mult.get("max_organisation", 0))
            total["recovery"] += mult.get("default_morale", 0)
            armor.append(eq["armor_value"])
            pierce.append(eq["ap_attack"])
            hard.append(eq["hardness"])
            if n in battalions:
                for place in ("forest", "hills", "mountain", "urban", "marsh", "plains", "river"):
                    block = get(u, place)
                    if isinstance(block, list):
                        terrain[place, "attack"] += (num(get(block, "attack", 0)) or 0) / len(battalions)
                        terrain[place, "defence"] += (num(get(block, "defence", 0)) or 0) / len(battalions)
        n = len(names)
        out = dict(total)
        out["org"] = sum(org) / n
        out["recovery"] = total["recovery"] / n
        out["armor"] = 0.4 * max(armor) + 0.6 * sum(armor) / n
        out["piercing"] = 0.4 * max(pierce) + 0.6 * sum(pierce) / n
        out["hardness"] = sum(hard) / n
        out["terrain"] = dict(terrain)
        out["need"] = dict(need)
        return out

    def army(self):
        """(template name, number, statistics) of the 1936 divisions."""
        return [(name, count, self.division(*self.templates[name]))
                for name, count in self.divisions.items() if name in self.templates]
