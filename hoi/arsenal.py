"""Equipment, modules, battalions and technologies, read once from the installation.

Every number comes from common/units, common/units/equipment, common/technologies and
common/resources. Not read yet: equipment upgrades, industrial organisations, doctrines.
"""
import os

from clausewitz import items, get, values

from .content import each, named
from .identity_cache import cached

STATS = ("soft_attack", "hard_attack", "defense", "breakthrough", "armor_value", "ap_attack",
         "hardness", "reliability", "air_attack", "maximum_speed", "fuel_consumption")


def num(x, default=0.0):
    try:
        return float(x)
    except (TypeError, ValueError):
        return default


def numbers(block):
    out = {}
    for k, v in items(block):
        if not isinstance(v, list):
            try:
                out[k] = float(v)
            except ValueError:
                pass
    return out


class Arsenal:
    def __init__(self, c):
        self.c = c
        self.equipment = named(("common", "units", "equipment", "*.txt"), "equipments")
        self.modules = named(("common", "units", "equipment", "modules", "*.txt"), "equipment_modules")
        self.units = named(("common", "units", "*.txt"), "sub_units")
        self.resources = {}
        for _, root in each("common", "resources", "*.txt"):
            for _, block in items(root, "resources"):
                for name, body in items(block):
                    self.resources[name] = numbers(body)
        self._duplicates()
        self.naval = set()                    # built in dockyards (navy: lot 7)
        for path, root in each("common", "units", "equipment", "*.txt"):
            file = os.path.basename(path)
            if file.startswith(("ship_", "convoys", "support_ships", "repair_ships", "mothership")):
                for _, block in items(root, "equipments"):
                    self.naval.update(k for k, _ in items(block))
        self.models = {}                      # archetype -> model names
        for name, body in self.equipment.items():
            if get(body, "is_archetype") != "yes":
                self.models.setdefault(self.archetype(name), []).append(name)
        self._cache = {}
        self.enables = {}                     # technology -> equipment names it enables
        for name, body in c.technologies.items():
            self.enables[name] = [x for _, v in items(body, "enable_equipments") for x in values(v)]

    def _duplicates(self):
        """`duplicate_archetypes`: copies of a chassis family under other names (CAS, tank variants...)."""
        for _, root in each("common", "units", "equipment", "*.txt"):
            for _, block in items(root, "duplicate_archetypes"):
                for name, body in items(block):
                    source = get(body, "archetype")
                    if source not in self.equipment:
                        continue
                    self.equipment[name] = [x for x in self.equipment[source]] + [("is_archetype", "=", "yes")]
                    family = [n for n, b in list(self.equipment.items()) if get(b, "archetype") == source]
                    for model in family:
                        copy = model.replace(source, name, 1)
                        if copy != model:
                            self.equipment[copy] = [("archetype", "=", name)] + [
                                x for x in self.equipment[model] if x[0] != "archetype"]

    # ------------------------------------------------------------------
    def archetype(self, name):
        body = self.equipment.get(name)
        if body is None:
            return name
        return get(body, "archetype") or name

    def raw(self, name, seen=()):
        """Stats, cost and resources of a model: archetype, then parent chain, then its own lines."""
        body = self.equipment.get(name)
        if body is None or name in seen:
            return {}
        out = {}
        for base in (get(body, "archetype"), get(body, "parent")):
            if base and base != name:
                out.update(self.raw(base, seen + (name,)))
        for k, v in numbers(body).items():
            out[k] = v
        for _, block in items(body, "resources"):
            out["resources"] = numbers(block)
        for _, block in items(body, "default_modules"):
            out["default_modules"] = dict(items(block))
        return out

    def design(self, model, modules=None):
        """What one piece costs and does: dict(ic, resources, stats)."""
        key = (model, tuple(sorted(modules.items())) if modules else None)
        found = self._cache.get(key)
        if found:
            return found
        raw = self.raw(model)
        stats = {k: raw.get(k, 0.0) for k in STATS}
        ic = raw.get("build_cost_ic", 0.0)
        resources = dict(raw.get("resources", {}))
        fitted = modules or raw.get("default_modules") or {}
        add, factor = {}, {}
        for slot, module in fitted.items():
            body = self.modules.get(module)
            if body is None:
                continue
            for _, block in items(body, "add_stats"):
                for k, v in numbers(block).items():
                    add[k] = add.get(k, 0.0) + v
            for _, block in items(body, "multiply_stats"):
                for k, v in numbers(block).items():
                    factor[k] = factor.get(k, 0.0) + v
            for _, block in items(body, "build_cost_resources"):
                for k, v in numbers(block).items():
                    resources[k] = resources.get(k, 0.0) + v
        for k in STATS:
            stats[k] = (stats[k] + add.get(k, 0.0)) * (1 + factor.get(k, 0.0))
        ic = (ic + add.get("build_cost_ic", 0.0)) * (1 + factor.get("build_cost_ic", 0.0))
        out = dict(model=model, ic=ic, resources={k: v for k, v in resources.items() if v > 0}, stats=stats)
        self._cache[key] = out
        return out

    def best_model(self, archetype, techs):
        """Most recent model of an archetype that the technologies enable, else the oldest one."""
        enabled = {m for t in techs for m in self.enables.get(t, ())}
        models = self.models.get(archetype, [])
        if not models:
            return archetype
        order = lambda n: (num(get(self.equipment[n], "year", 0)), num(self.raw(n).get("priority", 0)), n)
        known = [n for n in models if n in enabled]
        return max(known, key=order) if known else min(models, key=order)

    # ------------------------------------------------------------------
    def template(self, battalions, support=()):
        """Needs of one division: dict(need{archetype: n}, manpower, training_days, width, supply)."""
        need, manpower, days, width, supply = {}, 0.0, 0.0, 0.0, 0.0
        for name in list(battalions) + list(support):
            unit = self.units.get(name)
            if unit is None:
                continue
            for _, block in items(unit, "need"):
                for k, v in numbers(block).items():
                    need[k] = need.get(k, 0.0) + v
            manpower += num(get(unit, "manpower", 0))
            days = max(days, num(get(unit, "training_time", 0)))
            if name in battalions:
                width += num(get(unit, "combat_width", 0))
            supply += num(get(unit, "supply_consumption", 0))
        return dict(need=need, manpower=manpower, training_days=days, width=width, supply=supply,
                    battalions=list(battalions), support=list(support))

    def combat(self, template, designs, bonus=None):
        """Combat statistics of a full division; `designs` maps archetype -> design dict.

        `bonus(name, unit)` gives what doctrines add to a battalion: factors on the four combat statistics,
        points of organisation and strength."""
        total = dict.fromkeys(("soft_attack", "hard_attack", "defense", "breakthrough", "hp"), 0.0)
        org, armor, pierce, hard = [], [], [], []
        names = template["battalions"] + template["support"]
        for name in names:
            unit = self.units.get(name)
            if unit is None:
                continue
            equipped = dict.fromkeys(STATS, 0.0)
            for _, block in items(unit, "need"):
                for archetype, quantity in numbers(block).items():
                    stats = designs[archetype]["stats"]
                    for k in ("soft_attack", "hard_attack", "defense", "breakthrough"):
                        equipped[k] += stats[k]
                    for k in ("armor_value", "ap_attack", "hardness"):
                        equipped[k] = max(equipped[k], stats[k])
            multipliers = numbers(unit)
            extra = bonus(name, unit) if bonus else {}
            for k in ("soft_attack", "hard_attack", "defense", "breakthrough", "max_organisation", "max_strength",
                      "air_attack", "armor_value", "ap_attack", "hardness"):
                if extra.get(k):
                    multipliers[k] = multipliers.get(k, 0.0) + extra[k]
            for k in ("soft_attack", "hard_attack", "defense", "breakthrough"):
                total[k] += equipped[k] * max(0.0, 1 + multipliers.get(k, 0.0))
            for k in ("armor_value", "ap_attack", "hardness"):          # only the bonuses: the battalion's own line is not a factor
                equipped[k] *= 1 + extra.get(k, 0.0)
            equipped["hardness"] = min(1.0, equipped["hardness"])
            total["hp"] += numbers(unit).get("max_strength", 0.0) + extra.get("max_strength", 0.0)
            org.append((numbers(unit).get("max_organisation", 0.0) + extra.get("max_organisation", 0.0)) * (1 + extra.get("org_factor", 0.0)))
            armor.append(equipped["armor_value"])
            pierce.append(equipped["ap_attack"])
            hard.append(equipped["hardness"])
        # fuel burnt per hour: each battalion burns what its equipment says (ASSUMED, see fuel.ASSUMPTIONS)
        total["fuel"] = sum(designs[a]["stats"]["fuel_consumption"] for name in names if name in self.units
                            for _, block in items(self.units[name], "need") for a in numbers(block))
        motorised = [name for name in names if name in self.units and any(
            designs[a]["stats"]["fuel_consumption"] for _, block in items(self.units[name], "need")
            for a in numbers(block))]
        total["fuel_share"] = len(motorised) / len(names) if names else 0.0
        total["air_attack"] = sum(designs[a]["stats"]["air_attack"] * (1 + numbers(self.units[name]).get("air_attack", 0.0)
                                                                       + (bonus(name, self.units[name]).get("air_attack", 0.0) if bonus else 0.0))
                                  for name in names if name in self.units
                                  for _, block in items(self.units[name], "need") for a in numbers(block))
        n = max(1, len(org))
        total["org"] = sum(org) / n
        total["armor"] = 0.4 * max(armor, default=0) + 0.6 * sum(armor) / n
        total["piercing"] = 0.4 * max(pierce, default=0) + 0.6 * sum(pierce) / n
        total["hardness"] = sum(hard) / n
        return total


_ARSENAL = {}


def arsenal(c):
    return cached(_ARSENAL, c, lambda: Arsenal(c))
