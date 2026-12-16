"""Industry of every country: factories, energy, resources, trade, construction, production.

Read from the files: building costs and level caps, factory speeds, efficiency start and cap,
energy constants, resource amounts and the factory price of imports, law and technology
modifiers, stability modifiers. Formulas the files do not give are in ASSUMPTIONS.
"""
import glob
import math
from collections import Counter

import gamedata as g
from clausewitz import items, get

from . import fuel
from .arsenal import arsenal, num, numbers
from .content import load
from . import psi as _psi
from .forces import design
from .modifiers import total, stability
from .world import SHARED

ASSUMPTIONS = [
    "extraction = quantité de l'état x (1 + INFRASTRUCTURE_RESOURCE_BONUS x niveau d'infrastructure) "
    "x (1 + bonus d'extraction) ; la part `min_export` de la loi de commerce n'est pas disponible",
    "commerce : achats par lots de 8 unités (1 usine civile au vendeur), les plus grandes industries "
    "d'abord ; vendeurs joignables par la terre (sans traverser un ennemi) avant les vendeurs d'outre-mer, "
    "puis les mieux pourvus ; ni convois, ni blocus, ni embargos, ni relations commerciales",
    "raffineries : le caoutchouc des bâtiments ne reçoit pas le bonus d'infrastructure",
    "énergie : consommation par usine = min(ENERGY_COST_CAP, BASE_ENERGY_COST + "
    "ENERGY_SCALING_COST_BY_FACTORY_COUNT x usines) ; les usines sans énergie travaillent à la vitesse "
    "non alimentée",
    "construction : vitesse x (1 + 0,2 par niveau d'infrastructure)",
    "efficacité : gain quotidien = 0,001 x (plafond² / efficacité actuelle) ; changer de modèle en "
    "garde 70 %",
    "ressource manquante : -5 % par unité et par usine de la ligne, -90 % au plus",
    "satellites : la part `cic_to_overlord_factor` / `mic_to_overlord_factor` de leur niveau d'autonomie, "
    "arrondie à l'usine inférieure, passe au suzerain",
    "les rendements d'occupation sont appliqués aux usines et ressources ; les modificateurs des personnages "
    "passent par modifiers.total ; le cycle complet des organisations industrielles n'est pas simulé",
    "l'IA construit des usines civiles jusqu'au 1er juillet 1937, des militaires ensuite ou en guerre, dans "
    "l'état à la meilleure infrastructure ; raffineries et silos jusqu'au seuil `building_target` des "
    "fichiers, avant les usines ; ni infrastructure ni autres bâtiments",
    "l'IA répartit ses usines militaires chaque mois selon le coût des équipements manquants plus une "
    "réserve de nouvelles divisions ; la part de l'aviation reste celle de 1936",
]

CIVS_PER_PROJECT = 15
FACTORIES_PER_LINE = 15
INFRA_SPEED = 0.2
LOT = 8                       # resource units bought with one civilian factory (cic = 0.125)
PLANE = "airframe"

NAMES = ("consumer_goods_expected_value", "consumer_goods_factor", "min_export", "local_resources_factor",
         "local_resources_coal_factor", "factory_energy_consumption", "global_building_slots_factor",
         "industrial_capacity_factory", "production_speed_buildings_factor",
         "production_speed_industrial_complex_factor", "production_speed_arms_factory_factor",
         "production_speed_infrastructure_factor", "production_factory_max_efficiency_factor",
         "production_factory_start_efficiency_factor", "production_factory_efficiency_gain_factor",
         "production_speed_dockyard_factor", "production_speed_bunker_factor", "production_speed_coastal_bunker_factor",
         "production_speed_anti_air_building_factor", "production_speed_air_base_factor", "production_speed_naval_base_factor",
         "production_speed_radar_station_factor", "production_speed_synthetic_refinery_factor", "production_speed_fuel_silo_factor",
         "country_resource_steel", "country_resource_aluminium", "country_resource_rubber", "country_resource_oil",
         "country_resource_tungsten", "country_resource_chromium", "country_resource_coal", "cic_construction_boost",
         "industry_repair_factor", "production_lack_of_resource_penalty_factor")

_STATIC = {}


def static(name):
    if not _STATIC:
        for k, v in items(load(g.path("common", "modifiers", "00_static_modifiers.txt"))):
            if isinstance(v, list):
                _STATIC[k] = numbers(v)
    return _STATIC.get(name, {})


def define(w, block, name, default):
    return _psi.defines(w, block).get(name, default)


def count(w, tag, kind):
    return w.factories(tag, (kind,))


def decision_civs(w, country):
    from .intel import agency_civs
    return sum(s.get("civs", 0) for s in country.decisions.values()) + agency_civs(country)


_BUILDING_RESOURCES = {}


def rights_holder(w, state, name):
    """The country that receives this resource instead of the controller, if the grant still holds."""
    holder = state.rights.get(name)
    if holder is None or not w.owned.get(holder) or w.at_war(holder, state.controller):
        return None
    return holder


def _per_level(w):
    """(base amounts, tech -> bonuses) of the resources that buildings produce, read once."""
    if not _BUILDING_RESOURCES:
        base, bonus, unlock = {}, {}, {}
        for kind, body in w.c.buildings.items():
            for k, v in items(body):
                if k.startswith("local_resources_") and not isinstance(v, list):
                    base[(kind, k[len("local_resources_"):])] = num(v, 0.0)
        for tech, body in w.c.technologies.items():
            for _, block in items(body, "enable_building"):
                unlock.setdefault(get(block, "building"), set()).add(tech)
            for _, done in items(body, "on_research_complete"):
                for _, v in items(done, "modify_building_resources"):
                    bonus.setdefault(tech, []).append(((get(v, "building"), get(v, "resource")), num(get(v, "amount"), 0.0)))
        _BUILDING_RESOURCES.update(base=base, bonus=bonus, unlock=unlock)
    return _BUILDING_RESOURCES


def building_resources(w, country):
    """(building, resource) -> units one level gives this country."""
    data = _per_level(w)
    out = Counter(data["base"])
    for tech in country.techs & data["bonus"].keys():
        for key, amount in data["bonus"][tech]:
            out[key] += amount
    out.update(country.building_resources)
    return out


def unlocked(w, country, kind):
    """Whether the country has a technology that allows this building (if one is required)."""
    needed = _per_level(w)["unlock"].get(kind)
    return not needed or bool(needed & country.techs)


def by_land(w, country):
    """Countries reachable from this one without crossing the sea or an enemy."""
    ckey = (w.date, getattr(w, "ctrl_rev", 0), len(w.wars), country.tag)
    cache = getattr(w, "_by_land_cache", None)
    if cache is None or cache[0] != ckey[:3]:
        cache = (ckey[:3], {})
        w._by_land_cache = cache
    hit = cache[1].get(country.tag)
    if hit is not None:
        return hit
    enemies = w.enemies(country.tag)
    todo = list(w.owned[country.tag] & w.controlled[country.tag])
    seen, out = set(todo), set()
    while todo:
        for j in w.c.state_neighbours.get(todo.pop(), ()):
            holder = w.states[j].controller
            if j not in seen and holder not in enemies:
                seen.add(j)
                todo.append(j)
                out.add(holder)
    cache[1][country.tag] = out
    return out


_AUTONOMY = {}


def autonomy_shares(level):
    """(civilian, military) share of a subject's factories that its overlord gets at this autonomy level."""
    if not _AUTONOMY:
        for path in glob.glob(g.path("common", "autonomous_states", "*.txt")):
            for _, body in items(load(path), "autonomy_state"):
                mods = get(body, "modifier", [])
                _AUTONOMY[get(body, "id")] = (num(get(mods, "cic_to_overlord_factor"), 0.0),
                                              num(get(mods, "mic_to_overlord_factor"), 0.0))
    return _AUTONOMY.get(level, (0.0, 0.0))


def transferred(w, tag):
    """(civilian, military) factories this country receives (positive) or hands over (negative)."""
    country = w.countries[tag]
    civ = mil = 0
    pairs = [(t, tag, -1) for t in ([tag] if country.overlord else [])]
    pairs += [(t, t, 1) for t, c in w.countries.items() if c.overlord == tag and w.owned[t]]
    for subject, _, sign in pairs:
        shares = autonomy_shares(w.countries[subject].autonomy)
        civ += sign * int(count(w, subject, "industrial_complex") * shares[0])
        mil += sign * int(count(w, subject, "arms_factory") * shares[1])
    return civ, mil


# ------------------------------------------------------------------ the weekly balance
def balance(w, country):
    """Everything a country has before trade."""
    m = total(w, country, *NAMES)
    s = stability(w, country)
    good, bad = max(0.0, (s - 0.5) / 0.5), max(0.0, (0.5 - s) / 0.5)
    civ, mil, dock = (count(w, country.tag, k) for k in ("industrial_complex", "arms_factory", "dockyard"))
    from . import occupation
    abroad = [w.states[i] for i in w.owned[country.tag] & w.controlled[country.tag] if country.tag not in w.states[i].cores]
    kept_back = [0.0, 0.0, 0.0]                      # colonies and annexed states only yield a part of their factories
    for state in abroad:
        part = occupation.own_share(w, state)
        for n, k in enumerate(("industrial_complex", "arms_factory", "dockyard")):
            kept_back[n] += (1 - part) * max(0, state.buildings[k] - state.damage[k])
    civ, mil, dock = (max(0, math.floor(n - x + 1e-9)) for n, x in zip((civ, mil, dock), kept_back))
    given = transferred(w, country.tag)
    civ, mil = max(0, civ + given[0]), max(0, mil + given[1])
    taken = country.occupation_yield
    civ, mil = civ + int(taken["civ"]), mil + int(taken["mil"])
    dock += int(taken.get("dock", 0))
    for i in w.owned[country.tag]:
        w.states[i].slot_factor = m["global_building_slots_factor"]

    bonus = define(w, "NProduction", "INFRASTRUCTURE_RESOURCE_BONUS",
                   define(w, "NBuildings", "INFRASTRUCTURE_RESOURCE_BONUS", 0.15))
    mined, granted = Counter(), Counter()
    synthetic = building_resources(w, country)

    def extracted(state, name, amount):
        factor = 1 + m["local_resources_factor"] + (m["local_resources_coal_factor"] if name == "coal" else 0)
        part = occupation.own_share(w, state, "local_resources") if state.owner == state.controller else 1.0
        return amount * (1 + bonus * state.buildings["infrastructure"]) * factor * part

    for i in w.owned[country.tag] & w.controlled[country.tag]:
        state = w.states[i]
        for name, amount in state.resources.items():
            if rights_holder(w, state, name) in (None, country.tag):
                mined[name] += extracted(state, name, amount)
        for (kind, name), per_level in synthetic.items():
            mined[name] += per_level * max(0, state.buildings[kind] - state.damage[kind])
    for i in w.rights:
        state = w.states[i]
        if state.controller != country.tag:
            for name, amount in state.resources.items():
                if rights_holder(w, state, name) == country.tag:
                    granted[name] += extracted(state, name, amount)
    for name, amount in taken["resources"].items():
        granted[name] += amount
    for name in ("steel", "aluminium", "rubber", "oil", "tungsten", "chromium", "coal"):    # trade agreements written as ideas
        granted[name] += m["country_resource_" + name]
    from . import subjects
    if country.overlord and w.owned.get(country.overlord):
        for name, amount in subjects.resources_from(w, country.tag).items():
            mined[name] = max(0.0, mined[name] - amount)
    for name, amount in subjects.resources_for(w, country.tag).items():
        granted[name] += amount
    share = min(1.0, max(0.0, m["min_export"]))
    kept = Counter({r: math.floor(x * (1 - share)) for r, x in mined.items()})
    offered = Counter({r: math.floor(x * share) for r, x in mined.items()})
    for name, amount in granted.items():
        kept[name] += math.floor(amount)

    factories = civ + mil + dock
    per = min(define(w, "NProduction", "ENERGY_COST_CAP", 6.6),
              define(w, "NProduction", "BASE_ENERGY_COST", 0.25)
              + define(w, "NProduction", "ENERGY_SCALING_COST_BY_FACTORY_COUNT", 0.0225) * factories)
    energy = factories * per * max(0.0, 1 + m["factory_energy_consumption"])

    needed = Counter()
    for line in country.lines:
        d = line_design(w, country, line)
        if d:
            for name, amount in d["resources"].items():
                needed[name] += amount * line["factories"]
    if country.dock_lines:
        from . import navy
        for name, amount in navy.hull_resources(w, country).items():
            needed[name] += amount
    base = define(w, "NProduction", "BASE_COUNTRY_ENERGY_PRODUCTION", 10.0)
    per_coal = define(w, "NProduction", "RESOURCE_TO_ENERGY_COEFFICIENT", 9.0)
    needed["coal"] += math.ceil(max(0.0, energy - base) / per_coal)

    expected = m["consumer_goods_expected_value"]
    factor = (m["consumer_goods_factor"] + good * static("stability_good_modifier").get("consumer_goods_factor", 0)
              + bad * static("stability_bad_modifier").get("consumer_goods_factor", 0))
    minimum = define(w, "NProduction", "MINIMUM_NUMBER_OF_FACTORIES_TAKEN_BY_CONSUMER_GOODS_PERCENT", 0.1)
    consumer = min(civ, int((civ + mil) * max(minimum, expected * (1 + factor))))

    output = (m["industrial_capacity_factory"]
              + good * static("stability_good_modifier").get("industrial_capacity_factory", 0)
              + bad * static("stability_bad_modifier").get("industrial_capacity_factory", 0))
    return dict(fuel_oil=fuel.oil_wanted(w, country),
                civ=civ, mil=mil, dock=dock, consumer=consumer, kept=kept, offered=offered, needed=needed,
                energy=energy, coal_energy=per_coal, base_energy=base, imports=Counter(), import_civs=0,
                export_civs=0, output=output, mods=m, powered=1.0, free=0)


def refresh(w):
    """Balances of all countries, then the world market."""
    existing = [c for t, c in w.countries.items() if w.owned[t]]
    from . import lendlease
    for country in existing:
        country.eco = balance(w, country)
        for name, x in lendlease.resource_flow(w, country.tag).items():
            country.eco["imports"][name] += x            # resources lent to this country
        for name, x in lendlease.resource_outflow(w, country.tag).items():
            country.eco["offered"][name] -= x            # resources it lends out are not for sale
    market = {}
    for country in existing:
        for name, amount in country.eco["offered"].items():
            if amount > 0:
                market.setdefault(name, {})[country.tag] = amount
    order = sorted(existing, key=lambda c: (-(c.eco["civ"] + c.eco["mil"]), c.tag))
    reach = {}
    trade_convoys = Counter()
    from . import navy
    for country in order + order:        # second round: factories earned by exporting can import too
        eco = country.eco
        budget = eco["civ"] + eco["export_civs"] - eco["consumer"] - decision_civs(w, country)
        enemies = w.enemies(country.tag)
        tied = sum(d["sea"]["convoys"] for d in country.divisions if d.get("sea"))
        free_convoys = max(0.0, country.equipment["convoy"] - tied - trade_convoys[country.tag])
        sea_eff = navy.safety(w, [country.tag], enemies) if enemies else 1.0
        for name in sorted(eco["needed"], key=lambda n: (n == "oil", n)) + (["oil"] if eco["fuel_oil"] and "oil" not in eco["needed"] else []):
            deficit = (eco["needed"][name] - eco["kept"][name] - eco["imports"][name]
                       + (eco["fuel_oil"] if name == "oil" else 0))
            sellers = market.get(name, {})
            while deficit > 0 and eco["import_civs"] < budget:
                if country.tag not in reach:
                    reach[country.tag] = by_land(w, country)
                land = reach[country.tag]
                choices = [(t in land, a, t) for t, a in sellers.items()
                           if t != country.tag and a >= 1 and t not in enemies
                           and (t, country.tag) not in w.embargoes and (country.tag, t) not in w.embargoes
                           and (t in land or free_convoys >= 1.0)]
                if not choices:
                    break
                by_ground, amount, seller = max(choices)
                if by_ground:
                    shipped = min(LOT, amount)
                    delivered = shipped
                else:
                    shipped = min(LOT, amount, free_convoys)
                    if shipped < 1.0:
                        break
                    free_convoys -= shipped
                    trade_convoys[country.tag] += shipped
                    delivered = shipped * sea_eff
                sellers[seller] -= shipped
                eco["imports"][name] += delivered
                eco["import_civs"] += 1
                w.countries[seller].eco["export_civs"] += 1
                deficit -= delivered
    for country in existing:
        eco = country.eco
        coal = eco["kept"]["coal"] + eco["imports"]["coal"]
        supply = eco["base_energy"] + coal * eco["coal_energy"]
        eco["powered"] = min(1.0, supply / eco["energy"]) if eco["energy"] > 0 else 1.0
        eco["free"] = max(0, eco["civ"] + eco["export_civs"] - eco["consumer"] - eco["import_civs"]
                          - decision_civs(w, country))


def free_civs(w, country):
    """Civilian factories available for projects now."""
    if country.eco is None:
        return 0
    eco = country.eco
    return max(0, eco["civ"] + eco["export_civs"] - eco["consumer"] - eco["import_civs"] - decision_civs(w, country))


def speed(eco, base, powered):
    return eco["powered"] * powered + (1 - eco["powered"]) * base


# ------------------------------------------------------------------ construction
def cost(w, kind):
    return num(dict((k, v) for k, v in items(w.c.buildings.get(kind, []))).get("base_cost"), 10800)


def extra_cost(w, kind):
    """Added to the cost for each level already there (forts, ports, silos)."""
    return num(get(w.c.buildings.get(kind, []), "per_level_extra_cost"), 0.0)


def level_cap(w, kind):
    for k, v in items(w.c.buildings.get(kind, []), "level_cap"):
        for a, b in items(v):
            if a == "state_max":
                return int(num(b, 20))
    return 20


def room(w, country, state, kind, queued):
    """Whether one more level of `kind` fits in this state."""
    if state.owner != country.tag or state.controller != country.tag or state.impassable:
        return False
    here = [p for p in queued if p["state"] == state.id]
    if state.buildings[kind] + sum(1 for p in here if p["kind"] == kind) >= level_cap(w, kind):
        return False
    if not unlocked(w, country, kind):
        return False
    if kind in SHARED and state.used_slots() + sum(1 for p in here if p["kind"] in SHARED) >= state.slots:
        return False
    return not state.demilitarized or kind != "arms_factory"


def repair(w, country, civs, per_civ):
    """Bomb damage is repaired first (ASSUMED order); returns the civilian factories left."""
    factor = define(w, "NBuildings", "BASE_FACTORY_REPAIR_FACTOR",
                    define(w, "NProduction", "BASE_FACTORY_REPAIR_FACTOR", 2.0))
    for i in sorted(w.owned[country.tag] & w.controlled[country.tag]):
        state = w.states[i]
        for kind in [k for k, v in state.damage.items() if v > 0]:
            if civs <= 0:
                return 0
            used = min(CIVS_PER_PROJECT, civs)
            civs -= used
            state.damage[kind] = max(0.0, state.damage[kind] - used * per_civ * factor / cost(w, kind))
    return civs


def construction(w, country, chooser):
    from . import logistics
    eco = country.eco
    civs = free_civs(w, country)
    if civs <= 0:
        return
    queue = country.construction
    index = 0
    per_civ = speed(eco, define(w, "NProduction", "BASE_FACTORY_SPEED", 4.0),
                    define(w, "NProduction", "POWERED_FACTORY_SPEED", 5.0))
    civs = repair(w, country, civs, per_civ)
    supplies = getattr(chooser, "choose_supply", None)
    picked = supplies(w, country, queue) if supplies else None
    if picked:
        project = dict(state=picked[0], kind=picked[1], progress=0.0, province=picked[2])
        if len(picked) > 3:
            project["to"] = picked[3]                        # a railway links two provinces
        queue.insert(0, project)
        w.log(country.tag, "construction", "start", picked[1], str(picked[0]))
    while civs > 0:
        if index >= len(queue):
            picked = chooser.choose_construction(w, country, queue) if len(queue) < 20 else None
            if picked is None:
                return
            project = dict(state=picked[0], kind=picked[1], progress=0.0)
            if len(picked) > 2:
                project["province"] = picked[2]              # forts and ports stand in a province
            queue.append(project)
            country.projects_started += 1
            w.log(country.tag, "construction", "start", picked[1], str(picked[0]))
        project = queue[index]
        state = w.states[project["state"]]
        if state.controller != country.tag if project["kind"] in logistics.KINDS else state.owner != country.tag:
            queue.pop(index)
            continue
        used = min(CIVS_PER_PROJECT, civs)
        civs -= used
        kind = project["kind"]
        bonus = eco["mods"]["production_speed_buildings_factor"] + eco["mods"].get(f"production_speed_{kind}_factor", 0)
        target = project.get("province")
        level = state.province_buildings.get(target, {}).get(kind, 0) if target else state.buildings[kind]
        if kind == "rail_way":
            level = logistics.rail_level(w, target, project["to"])
        price = cost(w, kind) + level * extra_cost(w, kind)
        project["progress"] += (used * per_civ * max(0.0, 1 + bonus)
                                * (1 + INFRA_SPEED * state.buildings["infrastructure"]))
        if project["progress"] >= price:
            if kind in logistics.KINDS:
                logistics.finish(w, project)
                w.log(country.tag, "construction", "built", kind, str(state.id))
            elif target:
                built = state.province_buildings.setdefault(target, {})
                built[kind] = built.get(kind, 0) + 1
                if kind == "naval_base":
                    state.buildings[kind] += 0
                w.log(country.tag, "construction", "built", kind, str(state.id))
            elif state.buildings[kind] < level_cap(w, kind):
                state.buildings[kind] += 1
                w.log(country.tag, "construction", "built", kind, str(state.id))
            queue.pop(index)
        else:
            index += 1


# ------------------------------------------------------------------ military production
def line_design(w, country, line):
    if line.get("modules"):
        return arsenal(w.c).design(line["model"], line["modules"])
    if line.get("model"):
        return arsenal(w.c).design(line["model"])
    return design(w, country, line["item"])


def start_efficiency(eco):
    return 0.10 + (eco["mods"]["production_factory_start_efficiency_factor"] if eco else 0.0)


def efficiency_cap(eco):
    return 0.50 + eco["mods"]["production_factory_max_efficiency_factor"]


def lack_penalty(resources, n, available, short, rate=0.05, factor=0.0):
    """Part de production perdue par une chaîne de `n` usines qui demandent chacune `resources`.

    `available` (stock restant) et `short` (manque cumulé des chaînes déjà servies) sont mis à jour : les chaînes sont
    servies dans l'ordre de priorité, les premières usines d'abord. Chaque usine qui manque d'une ressource perd
    `rate` par unité manquante depuis le début de la file (plafond 100 %) ; la perte de la chaîne est la moyenne sur
    ses usines, ressource par ressource, puis la plus grande. Règle mesurée dans le jeu 1.20.2.1
    (notes/REGISTRE_MECANISMES.md)."""
    worst = 0.0
    for name, amount in resources.items():
        got = min(available[name], amount * n)
        available[name] -= got
        lost = 0.0
        for j in range(n):
            deficit = amount - max(0.0, min(amount, got - amount * j))
            if deficit > 1e-9:
                short[name] = short.get(name, 0.0) + deficit
                lost += min(1.0, rate * short[name] * (1 + factor))
        worst = max(worst, lost / n)
    return worst


def production(w, country):
    eco = country.eco
    available = eco["kept"] + eco["imports"]
    factories = eco["mil"]
    per_factory = speed(eco, define(w, "NProduction", "BASE_FACTORY_SPEED_MIL", 3.5),
                        define(w, "NProduction", "POWERED_FACTORY_SPEED_MIL", 4.5))
    cap = efficiency_cap(eco)
    gain = 1 + eco["mods"]["production_factory_efficiency_gain_factor"]
    short = {}                                  # manque cumulé le long de la file, par ressource
    rate = -define(w, "NProduction", "PRODUCTION_RESOURCE_LACK_PENALTY", -0.05)
    for line in country.lines:
        n = min(line["factories"], factories)
        if n <= 0:
            continue
        factories -= n
        d = line_design(w, country, line)
        if d is None or d["ic"] <= 0:
            continue
        penalty = lack_penalty(d["resources"], n, available, short, rate,
                               eco["mods"].get("production_lack_of_resource_penalty_factor", 0.0))
        line["progress"] += n * per_factory * line["efficiency"] * max(0.0, 1 + eco["output"]) * (1 - penalty)
        pieces = int(line["progress"] // d["ic"])
        if pieces:
            line["progress"] -= pieces * d["ic"]
            country.produced[line["item"]] += pieces
            (country.air if PLANE in line["item"] else country.equipment)[line["item"]] += pieces
        line["efficiency"] = min(cap, line["efficiency"] + _psi.literal(w, "industry.efficiency_gain", 0.001) * gain * cap * cap / max(0.01, line["efficiency"]))


def allocate(w, country, wanted):
    """Set the factories of each equipment line; `wanted` maps item -> factories."""
    eco = country.eco
    start = start_efficiency(eco)
    old = {}
    for line in country.lines:
        old.setdefault(line["item"], []).append(line)
    lines = []
    changes = []
    for item, n in wanted.items():
        if n <= 0:
            continue
        previous = old.get(item, [])
        had = sum(x["factories"] for x in previous)
        d = design(w, country, item)
        if d is None:
            continue
        efficiency = (sum(x["efficiency"] * x["factories"] for x in previous) / had) if had else start
        progress = sum(x["progress"] for x in previous)
        model = previous[0]["model"] if previous else None
        if previous and model != d["model"] and not previous[0].get("modules"):
            efficiency = max(start, efficiency * _psi.literal(w, "industry.model_change_keep", 0.7))
        if n > had and had:
            efficiency = (efficiency * had + start * (n - had)) / n
        keep_design = previous and previous[0].get("modules")
        lines.append(dict(item=item, model=model if keep_design else d["model"],
                          modules=previous[0]["modules"] if keep_design else None,
                          factories=n, efficiency=efficiency, progress=progress))
        if n != had:
            changes.append(f"{item} {had}->{n}")
    for item, previous in old.items():
        if wanted.get(item, 0) <= 0:
            changes.append(f"{item} {sum(x['factories'] for x in previous)}->0")
    country.lines = lines
    if changes:
        w.log(country.tag, "production", "lines", ", ".join(changes))


def apportion(weights, seats):
    """Largest remainder; every positive weight gets a seat while there are enough."""
    wanted = {k: v for k, v in weights.items() if v > 0}
    if not wanted or seats <= 0:
        return {}
    ranked = sorted(wanted, key=lambda k: -wanted[k])[:seats]
    out = dict.fromkeys(ranked, 1)
    rest = seats - len(ranked)
    whole = sum(wanted[k] for k in ranked)
    shares = {k: rest * wanted[k] / whole for k in ranked}
    for k in ranked:
        out[k] += int(shares[k])
    left = seats - sum(out.values())
    for k in sorted(ranked, key=lambda k: -(shares[k] - int(shares[k])))[:left]:
        out[k] += 1
    return out
