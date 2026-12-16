"""The fleets: shipyards, the sea battle by strategic region, the convoy war, repairs and ports (lot 7.1 to 7.3).

Read from the files: history/units/<TAG>_1936_naval_mtg.txt (ships by hull), the hulls of
common/units/equipment/ship_hull_*.txt and convoys.txt (naval_dominance_factor, build_cost_ic, through the
archetype, modules through arsenal.design), the technologies that enable them, the production lines of the
history files (country.dock_lines), common/ai_navy (fleet and taskforce templates: which ships the AI wants),
the defines NProduction (BASE_FACTORY_SPEED_NAV, efficiency) and NNavy (CONVOY_SINKING_SPILLOVER), the naval
bases of the states and map/strategicregions (through sea.py). What the files do not give is in ASSUMPTIONS.
"""
from collections import Counter
import os
import re

import gamedata as g
from .industry import count
from . import calibration, modifiers, naval_doctrine, psi, sea as seamap
from .arsenal import arsenal
from clausewitz import parse_file, items, get

ASSUMPTIONS = [
    "marine : la puissance d'une flotte est la somme des naval_dominance_factor de ses coques (sous-marins à part, "
    "ils ne comptent que comme chasseurs de convois) ; les porte-avions reçoivent un bonus de puissance de surface "
    "jusqu'à +50 % proportionnel aux avions embarqués (cv_*) dans country.air plafonnés à 50 appareils par coque "
    "(repérage, torpilles et portées non simulés)",
    "marine : un convoi n'est sûr que dans la mesure où la flotte de surface amie tient tête à celle des ennemis en "
    "guerre ; les sous-marins ennemis ajoutent un taux de perte hebdomadaire proportionnel à leur nombre, borné, "
    "réduit par les escorteurs (coques légères, croiseurs pour moitié) selon escorteurs / (escorteurs + 2 x sous-marins)",
    "chantiers : les lignes d'avant-guerre de l'historique (country.dock_lines) sont fusionnées par type de coque à "
    "la première semaine ; chaque mois l'IA répartit les chantiers entre types selon la composition optimale "
    "des taskforces de common/ai_navy (nombre de navires x coût), limitée aux types que les technologies permettent",
    "chantiers : production = chantiers x BASE_FACTORY_SPEED_NAV x efficacité par jour ; efficacité de départ 10 %, "
    "plafond BASE_FACTORY_MAX_EFFICIENCY_FACTOR, qui monte de 5 % de l'écart par semaine (le jeu a une courbe "
    "propre) ; un changement de modèle dans un même type garde 90 % de l'efficacité, un nouveau type repart à 10 % ; "
    "pas de rationnement de production sur les coques (hull_resources expose la demande en ressources de country.dock_lines)",
    "conception : la coque produite est la plus forte (naval_dominance_factor) des coques ship_hull_<type>[_n] "
    "dont une technologie du pays permet la production, ou d'une variante du pays (country.variants) ; modules par "
    "défaut sinon, coût de arsenal.design ; une coque ne se rééquipe pas après coup",
    "convois : les chantiers consacrent à la ligne « convoy » jusqu'à 15 % (30 % en guerre) de leur capacité tant que "
    "le stock est sous 100 + 8 par chantier (hypothèse : le jeu vise une quantité liée aux routes commerciales)",
    "combat naval : la zone de rencontre de deux pays en guerre est la région stratégique médiane du plus court "
    "chemin entre leurs zones d'attache (région des bases navales les plus fortes) ; chaque semaine 60 % de la flotte "
    "de surface y est engagée, répartie entre ses adversaires ; pertes = 6 % x 2 x part adverse, moitié coulée, "
    "moitié en réparation ; en dessous de 25 % de la force adverse la flotte rompt (pertes de moitié)",
    "maîtrise d'une zone : le camp dont la force engagée vaut 1,5 fois celle de tous les ennemis présents, ou seul "
    "présent ; un pays dont l'ennemi maîtrise la zone de rencontre voit 40 % de son commerce maritime verrouillé (blocus de surface)",
    "guerre des convois : la moitié des sous-marins chasse les convois de chaque ennemi ; convois coulés = stock x "
    "interception x CONVOY_SINKING_SPILLOVER ; les sous-marins perdent 0,4 % + 3 % x couverture d'escorte ; mines : "
    "0,01 % de la flotte légère ennemie par semaine, balayées de 10 % + 0,4 % par escorteur, perte de commerce "
    "min(10 %, moitié de la densité)",
    "ports et réparations : les navires endommagés quittent la flotte active et reviennent chaque semaine à raison "
    "de min(50 %, 10 % + 1 % par niveau de base navale tenue) ; sans base navale, pas de réparation",
    "expérience navale : 0,25 point par semaine pour un pays avec une flotte (+3 x pertes engagées) dans country.xp"
    "['navy'] ; l'équipage (0 à 1) monte de 0,2 % par semaine à la paix (plafond 0,4) et de 1 % + 4 % par perte "
    "engagée au combat ; il majore la force engagée de 25 % au plus ; la doctrine navale vient de hoi/naval_doctrine.py",
]
RAID_PER_SUB = 0.004          # fraction of enemy convoys sunk per week per submarine, before escorts
RAID_CAP = 0.5
SORTIE = 0.6                  # share of the surface fleet put to sea against the enemies
BASE_LOSS = 0.06              # weekly loss of the engaged part at parity is twice this
RETREAT = 0.25
SUNK = 0.5                    # share of the losses that is sunk, the rest is repaired
MASTER = 1.5
LOCK = 0.4
SUB_SORTIE = 0.5
SUB_LOSS = 0.004
SUB_LOSS_COVER = 0.03
MINE_LAY = 0.0001
MINE_SWEEP = 0.1
MINE_SWEEP_PER_ESCORT = 0.004
MINE_CAP = 0.1
REPAIR_BASE, REPAIR_PER_BASE, REPAIR_CAP = 0.1, 0.01, 0.5
CONVOY_BASE, CONVOY_PER_DOCK = 100.0, 8.0
EFFICIENCY_START, EFFICIENCY_CLOSING = 0.1, 0.05
VARIANT_KEEP = 0.9
CREW_PEACE, CREW_PEACE_CAP, CREW_WAR, CREW_LOSS, CREW_BONUS = 0.002, 0.4, 0.01, 4.0, 0.25
CV_PLANES = ("cv_small_plane_airframe", "cv_small_plane_cas_airframe", "cv_small_plane_naval_bomber_airframe")
CARRIER_CAPACITY = 50.0       # planes per carrier hull (NNavy CARRIER_PLANES_AMOUNT_FOR_POSITIONING)
CARRIER_AIR_BONUS = 0.5       # max +50% surface dominance when carrier decks are full
KINDS = ("ship_hull_heavy", "ship_hull_carrier", "ship_hull_cruiser", "ship_hull_light", "ship_hull_submarine")
ELIGIBLE = re.compile(r"^ship_hull_(heavy|carrier|cruiser|light|submarine)(_\d)?$")
AI_TYPE = {"battleship": "ship_hull_heavy", "battle_cruiser": "ship_hull_heavy", "heavy_cruiser": "ship_hull_cruiser",
           "light_cruiser": "ship_hull_cruiser", "destroyer": "ship_hull_light", "submarine": "ship_hull_submarine",
           "carrier": "ship_hull_carrier", "escort_carrier": "ship_hull_carrier"}
FALLBACK_MIX = {"ship_hull_heavy": 0.15, "ship_hull_carrier": 0.1, "ship_hull_cruiser": 0.2,
                "ship_hull_light": 0.35, "ship_hull_submarine": 0.2}


class Hulls:
    def __init__(self):
        self.stat = {}
        raw = {}
        folder = g.path("common", "units", "equipment")
        for f in sorted(os.listdir(folder)):
            if f.startswith("ship_hull_") and f.endswith(".txt"):
                for k, b in items(get(parse_file(os.path.join(folder, f)), "equipments", [])):
                    if isinstance(b, list):
                        raw[k] = b
        for k, b in raw.items():
            arch = raw.get(get(b, "archetype"), [])
            dom = get(b, "naval_dominance_factor", get(arch, "naval_dominance_factor", 0))
            cost = get(b, "build_cost_ic", get(arch, "build_cost_ic", 0))
            self.stat[k] = (float(dom), float(cost), get(b, "archetype", k))


_HULLS = []


def hulls():
    if not _HULLS:
        _HULLS.append(Hulls())
    return _HULLS[0]


def fleet_of(tag):
    """Counter(hull -> ships) of the 1936 naval order of battle; empty when the country has none."""
    for suffix in ("_1936_naval_mtg.txt", "_1936_naval.txt"):
        f = g.path("history", "units", tag + suffix)
        if os.path.exists(f):
            out = Counter()
            _walk(parse_file(f), out)
            return out
    return Counter()


def _walk(block, out):
    for k, _, v in block:
        if k == "ship" and isinstance(v, list):
            for e in get(v, "equipment", []) and items(get(v, "equipment")):
                if isinstance(e[1], list):
                    out[e[0]] += float(get(e[1], "amount", 1))
        elif isinstance(v, list):
            _walk(v, out)


def carrier_air_factor(fleet, w, country):
    """Surface power multiplier for active carrier hulls given `country.air` cv_* planes and naval doctrines."""
    h = hulls().stat
    carriers = sum(n for hull, n in fleet.items() if n > 0 and h.get(hull, (0.0, 0.0, hull))[2] == "ship_hull_carrier")
    if carriers <= 0:
        return 1.0
    planes = sum(max(0.0, float(country.air.get(p, 0.0))) for p in CV_PLANES)
    if planes <= 0:
        return 1.0
    fill = min(1.0, planes / (carriers * CARRIER_CAPACITY))
    cv_atk = naval_doctrine.bonus(w, country, "navy_carrier_air_attack_factor")
    sortie = naval_doctrine.bonus(w, country, "sortie_efficiency")
    return 1.0 + CARRIER_AIR_BONUS * fill * max(0.0, 1.0 + cv_atk + 0.5 * sortie)


# national modifiers -> effect on the strength of a surface fleet (ASSUMED weights: gunnery counts whole, the rest in part)
NAVAL_WEIGHT = {"naval_damage_factor": 1.0, "naval_defense_factor": 1.0, "naval_hit_chance": 1.0, "naval_coordination": 0.5,
                "naval_detection": 0.25, "spotting_chance": 0.25, "screening_efficiency": 0.5, "screening_without_screens": 0.25,
                "navy_fuel_consumption_factor": 0.0, "ships_at_battle_start": 0.25, "naval_morale_factor": 0.5, "naval_torpedo_damage_reduction_factor": 0.25,
                "critical_receive_chance": -0.25, "positioning": 0.5, "naval_speed_factor": 0.25}
NAVAL_NATIONAL = tuple(NAVAL_WEIGHT) + ("navy_capital_ship_attack_factor", "navy_capital_ship_defence_factor", "navy_screen_attack_factor",
                                        "navy_submarine_attack_factor")


def power(fleet, w=None, country=None):
    """(surface dominance, submarines); applies naval doctrines and carrier air groups when `w` and `country` are given."""
    h = hulls().stat
    if w is None or country is None:
        surface = subs = 0.0
        for hull, n in fleet.items():
            dom, _, arch = h.get(hull, (0.0, 0.0, hull))
            if arch == "ship_hull_submarine":
                subs += n
            else:
                surface += n * dom
        return surface, subs
    nat = modifiers.total(w, country, *NAVAL_NATIONAL)
    quality = max(0.1, 1 + psi.literal(w, "navy.national_bonus", 1.0) * sum(NAVAL_WEIGHT[k] * nat[k] for k in NAVAL_WEIGHT))
    dmg = naval_doctrine.bonus(w, country, "naval_damage_factor")
    dfn = naval_doctrine.bonus(w, country, "naval_defense_factor")
    cap_atk = naval_doctrine.bonus(w, country, "navy_capital_ship_attack_factor") + nat["navy_capital_ship_attack_factor"]
    cap_def = naval_doctrine.bonus(w, country, "navy_capital_ship_defence_factor") + nat["navy_capital_ship_defence_factor"]
    scr_atk = naval_doctrine.bonus(w, country, "navy_screen_attack_factor") + nat["navy_screen_attack_factor"]
    sub_atk = naval_doctrine.bonus(w, country, "navy_submarine_attack_factor") + nat["navy_submarine_attack_factor"]
    cv_mult = carrier_air_factor(fleet, w, country)
    surface = subs = 0.0
    for hull, n in fleet.items():
        if n <= 0:
            continue
        dom, _, arch = h.get(hull, (0.0, 0.0, hull))
        if arch == "ship_hull_submarine":
            subs += n * max(0.1, 1.0 + sub_atk)
            continue
        mult = 1.0
        if arch == "ship_hull_heavy":
            mult += cap_atk + 0.5 * cap_def
        elif arch in ("ship_hull_light", "ship_hull_cruiser"):
            mult += scr_atk
        elif arch == "ship_hull_carrier":
            mult = cv_mult
        surface += n * dom * max(0.1, mult) * quality
    surface *= max(0.1, 1.0 + dmg + 0.5 * dfn)
    return surface, subs


def screens(fleet):
    """Escort strength: light hulls, cruisers for half."""
    h = hulls().stat
    out = 0.0
    for hull, n in fleet.items():
        arch = h.get(hull, (0, 0, hull))[2]
        out += n if arch == "ship_hull_light" else 0.5 * n if arch == "ship_hull_cruiser" else 0.0
    return out


def load(w):
    for tag, c in w.countries.items():
        c.fleet = fleet_of(tag)


# ---------------------------------------------------------------------------------------------- state
def state(w):
    """What the sea war remembers between weeks; kept on the world so that copies carry it."""
    st = w.__dict__.get("navy_state")
    if st is None:
        st = w.navy_state = dict(repair={}, home={}, home_month={}, master={}, zone_power={}, raid={}, lock={},
                                 mines={}, mine_loss={}, crew={}, sunk=Counter(), sunk_convoys=Counter(),
                                 planned=set(), mix={})
    return st


def safety(w, tags, enemies):
    """Share of convoys of `tags` that survive a week against the fleets of `enemies`."""
    mine = sum(power(w.countries[t].fleet, w, w.countries[t])[0] for t in tags if t in w.countries)
    subs = sum(power(w.countries[t].fleet, w, w.countries[t])[1]
               * max(0.1, 1.0 + naval_doctrine.bonus(w, w.countries[t], "convoy_raiding_efficiency_factor"))
               for t in enemies if t in w.countries)
    theirs = sum(power(w.countries[t].fleet, w, w.countries[t])[0] for t in enemies if t in w.countries)
    escort = sum(screens(w.countries[t].fleet)
                 * max(0.1, 1.0 + naval_doctrine.bonus(w, w.countries[t], "convoy_escort_efficiency"))
                 for t in tags if t in w.countries)
    cover = mine / (mine + 0.5 * theirs) if mine + theirs > 0 else 1.0
    guard = escort / (escort + 2 * subs) if escort + subs > 0 else 1.0
    sub_scale = calibration.get(w, "sub_raid_scale")
    raid = min(RAID_CAP, RAID_PER_SUB * sub_scale * subs) * (1 - cover * 0.8) * (1 - 0.8 * guard)
    st = w.__dict__.get("navy_state")
    lock = mines = 0.0
    if st and tags and enemies:
        lock = sum(st["lock"].get(t, 0.0) for t in tags) / len(tags)
        mines = sum(st["mine_loss"].get(t, 0.0) for t in tags) / len(tags)
    return max(0.05, (1 - raid) * (0.5 + 0.5 * cover) * (1 - lock) * (1 - mines))


def blockade(w, tag):
    """Share of the convoys of `tag` that a week at sea loses (0 at peace); war.py can scale trade and supply by 1 - this."""
    enemies = w.enemies(tag) if tag in w.countries else set()
    return 1.0 - safety(w, [tag], enemies) if enemies else 0.0


def master(w, zone):
    """Tag that holds the sea region `zone` after the last week, or None."""
    return state(w)["master"].get(zone)


def home_zone(w, tag):
    """Strategic region of the strongest naval bases the country controls (refreshed each month), or None."""
    st = state(w)
    month = (w.date.year, w.date.month)
    if st["home_month"].get(tag) != month:
        st["home_month"][tag] = month
        sea = seamap.current(w)
        levels = Counter()
        for i in w.owned.get(tag, ()):
            s = w.states[i]
            if s.controller != tag:
                continue
            for p, b in s.province_buildings.items():
                lvl = b.get("naval_base", 0)
                if lvl:
                    z = sea.zone_of_port(p)
                    if z is not None:
                        levels[z] += lvl
        st["home"][tag] = min(levels, key=lambda z: (-levels[z], z)) if levels else None
    return st["home"].get(tag)


def port_levels(w, tag):
    return sum(b.get("naval_base", 0) for i in w.owned.get(tag, ()) if w.states[i].controller == tag
               for b in w.states[i].province_buildings.values())


# ---------------------------------------------------------------------------------------------- yards
def _ai_files():
    out = {}
    base = g.path("common", "ai_navy")
    for kind in ("fleet", "taskforce"):
        for f in sorted(os.listdir(os.path.join(base, kind))):
            if f.endswith("_templates.txt"):
                out.setdefault(f.split("_")[0], {})[kind] = os.path.join(base, kind, f)
    return out


_AI = {}


def ai_mix(tag):
    """Ship-type shares of the AI's wanted fleet (taskforce optimal_composition x fleet counts), by archetype."""
    key = tag if tag in ("ENG", "FRA", "GER", "ITA", "JAP", "SOV", "USA") else "generic"
    if key not in _AI:
        files = _ai_files().get(key, {})
        ships = Counter()
        if "fleet" in files and "taskforce" in files:
            comp = {}
            for name, _, block in parse_file(files["taskforce"]):
                if isinstance(block, list):
                    comp[name] = {t: float(get(b, "amount", 0)) for t, b in items(get(block, "optimal_composition", []))
                                  if isinstance(b, list)}
            for _, _, fleet in parse_file(files["fleet"]):
                if not isinstance(fleet, list):
                    continue
                for field, weight in (("required_taskforces", 1.0), ("optional_taskforces", 0.5)):
                    for tf, n in items(get(fleet, field, [])):
                        for ship, amount in comp.get(tf, {}).items():
                            if ship in AI_TYPE:
                                ships[AI_TYPE[ship]] += weight * float(n) * amount
        _AI[key] = ships
    return _AI[key]


def available(w, c):
    """archetype -> best hull model the country can build (technologies and its own variants)."""
    stat = hulls().stat
    enabled = {m for t in c.techs for m in arsenal(w.c).enables.get(t, ())}
    enabled.update(v["model"] for v in c.variants.values() if not v.get("obsolete"))
    best = {}
    for m in enabled:
        if m in stat and ELIGIBLE.match(m):
            arch = stat[m][2]
            if arch not in best or (stat[m][0], m) > (stat[best[arch]][0], best[arch]):
                best[arch] = m
    return best


def convoy_model(w, c):
    a = arsenal(w.c)
    return a.best_model("convoy", c.techs) if a.models.get("convoy") else None


def line_cost(w, line):
    if "cost" not in line:
        line["cost"] = max(1.0, float(arsenal(w.c).design(line["model"], line.get("modules"))["ic"]))
    return line["cost"]


def hull_resources(w, country):
    """Counter of resources consumed by `country.dock_lines`."""
    out = Counter()
    a = arsenal(w.c)
    for line in country.dock_lines:
        f = float(line.get("factories", 0.0))
        if f <= 0 or "model" not in line:
            continue
        for res, amount in a.design(line["model"], line.get("modules")).get("resources", {}).items():
            out[res] += amount * f
    return out


def merge_history(w, c):
    """One line per hull type from the history lines, keeping the efficiency and the best model."""
    stat = hulls().stat
    merged = {}
    for l in c.dock_lines:
        item = l.get("item")
        f = float(l.get("factories", 0))
        if not f:
            continue
        m = merged.get(item)
        if m is None:
            merged[item] = dict(l, factories=f)
            merged[item].pop("cost", None)
        else:
            total = m["factories"] + f
            m["efficiency"] = (m["efficiency"] * m["factories"] + l.get("efficiency", EFFICIENCY_START) * f) / total
            m["progress"] = m.get("progress", 0.0) + l.get("progress", 0.0)
            m["factories"] = total
            if stat.get(l["model"], (0,))[0] > stat.get(m["model"], (0,))[0]:
                m.update(model=l["model"], modules=l.get("modules"))
                m.pop("cost", None)
    c.dock_lines = list(merged.values())


def plan(w, c):
    """Monthly: split the dockyards between hull types and convoys, bring the models up to date."""
    st = state(w)
    docks = count(w, c.tag, "dockyard")
    if c.tag not in st["planned"]:
        st["planned"].add(c.tag)
        merge_history(w, c)
    if not docks:
        return
    stat = hulls().stat
    best = available(w, c)
    wanted = Counter()
    n_pol = (getattr(w, "naval_policy", None) or {}).get(c.tag)
    if n_pol == "subs":
        mix = {"ship_hull_submarine": 0.75, "ship_hull_light": 0.25}
    elif n_pol == "surface":
        mix = {"ship_hull_heavy": 0.30, "ship_hull_cruiser": 0.30, "ship_hull_light": 0.35, "ship_hull_submarine": 0.05}
    elif n_pol == "carriers":
        mix = {"ship_hull_carrier": 0.25, "ship_hull_cruiser": 0.25, "ship_hull_light": 0.40, "ship_hull_submarine": 0.10}
    else:
        mix = ai_mix(c.tag)
    for arch, n in mix.items():
        if arch in best:
            wanted[arch] = n * max(1.0, float(arsenal(w.c).design(best[arch])["ic"]))
    if not wanted:
        for arch, n in FALLBACK_MIX.items():
            if arch in best:
                wanted[arch] = n
    enemies = w.enemies(c.tag)
    war = bool(enemies)
    if war and "ship_hull_light" in wanted and sum(power(w.countries[e].fleet)[1] for e in enemies if e in w.countries) >= 5:
        wanted["ship_hull_light"] *= 1.5
    total = sum(wanted.values())
    stock = c.equipment["convoy"]
    target = CONVOY_BASE + CONVOY_PER_DOCK * docks
    cshare = min(0.3 if war else 0.15, max(0.0, 0.4 * (target - stock) / target)) if convoy_model(w, c) else 0.0
    goal = {a: docks * (1 - cshare) * n / total for a, n in wanted.items()} if total else {}
    if cshare:
        goal["convoy"] = docks * cshare
    lines = {l["item"]: l for l in c.dock_lines}
    for item, f in goal.items():
        model = convoy_model(w, c) if item == "convoy" else best[item]
        line = lines.get(item)
        if line is None:
            line = dict(item=item, model=model, modules=None, factories=0.0, efficiency=EFFICIENCY_START, progress=0.0)
            c.dock_lines.append(line)
            lines[item] = line
        elif line["model"] != model and (item == "convoy" or stat.get(model, (0,))[0] > stat.get(line["model"], (0,))[0]):
            line.update(model=model, modules=None, efficiency=line["efficiency"] * VARIANT_KEEP)
            line.pop("cost", None)
        old = line["factories"]
        if f > old:
            line["efficiency"] = (line["efficiency"] * old + EFFICIENCY_START * (f - old)) / f if f else 0.0
        line["factories"] = f
    for item, line in lines.items():
        if item not in goal:
            line["factories"] = 0.0


def produce(w, c):
    """One week of the yards: progress on each line, finished hulls into the fleet, convoys into the stock."""
    docks = count(w, c.tag, "dockyard")
    used = sum(l["factories"] for l in c.dock_lines)
    if not docks or not used:
        return
    d = w.c.defines.get("NProduction", {})
    speed = float(d.get("BASE_FACTORY_SPEED_NAV", 2.0))
    top = float(d.get("BASE_FACTORY_MAX_EFFICIENCY_FACTOR", 50)) / 100.0
    m = modifiers.total(w, c, "industrial_capacity_dockyard", "production_factory_max_efficiency_factor")
    from .industry import static
    s = modifiers.stability(w, c)
    side, weight = ("stability_good_modifier", (s - 0.5) / 0.5) if s >= 0.5 else ("stability_bad_modifier", (0.5 - s) / 0.5)
    output = max(0.0, 1 + m["industrial_capacity_dockyard"] + weight * static(side).get("industrial_capacity_dockyard", 0.0))
    top *= 1 + m["production_factory_max_efficiency_factor"]
    scale = min(1.0, docks / used)
    for l in c.dock_lines:
        f = l["factories"] * scale
        if f <= 0:
            continue
        l["efficiency"] = min(top, l["efficiency"] + EFFICIENCY_CLOSING * max(0.0, top - l["efficiency"]))
        l["progress"] = l.get("progress", 0.0) + f * speed * 7 * l["efficiency"] * output
        cost = line_cost(w, l)
        done = int(l["progress"] // cost)
        if done:
            l["progress"] -= done * cost
            if l["item"] == "convoy":
                c.equipment["convoy"] += done
            else:
                c.fleet[l["model"]] += done
            c.produced[l["model"]] += done


# ---------------------------------------------------------------------------------------------- sea war
def _hurt(w, c, st, fraction):
    """Surface ships engaged: `fraction` of the fleet is hit, part sunk, the rest goes to the dockyards."""
    stat = hulls().stat
    pool = st["repair"].setdefault(c.tag, Counter())
    for hull, n in list(c.fleet.items()):
        if stat.get(hull, (0, 0, ""))[2] == "ship_hull_submarine" or n <= 0:
            continue
        lost = n * fraction
        from . import carriers                                # embarked aircraft go down with sunk carriers
        carriers.on_sunk(w, c, hull, lost * SUNK)
        c.fleet[hull] -= lost
        pool[hull] += lost * (1 - SUNK)
        st["sunk"][c.tag] += lost * SUNK
        if c.fleet[hull] <= 1e-9:
            del c.fleet[hull]


def _repair(w, c, st):
    pool = st["repair"].get(c.tag)
    if not pool:
        return
    ports = port_levels(w, c.tag)
    if not ports:
        return
    rate = min(REPAIR_CAP, REPAIR_BASE + REPAIR_PER_BASE * ports)
    for hull, n in list(pool.items()):
        back = n * rate
        pool[hull] -= back
        c.fleet[hull] += back
        if pool[hull] < 1e-6:
            c.fleet[hull] += pool.pop(hull)


def _crew(st, tag):
    return st["crew"].get(tag, 0.0)


def _meet(sea, a, b):
    path = sea.zone_path(min(a, b), max(a, b))          # the same sea for both sides
    return path[len(path) // 2] if path else None


def sea_war(w):
    """Weekly: battles by sea region, then submarines, mines and blockade against each country's convoys."""
    st = state(w)
    fleets = {t: c for t, c in w.countries.items() if w.owned.get(t) and not c.capitulated and sum(c.fleet.values()) > 0}
    foes = {t: {e for e in w.enemies(t) if e in fleets} for t in fleets}
    fighting = [t for t in fleets if foes[t]]
    st["master"], st["zone_power"] = {}, {}
    st["raid"], st["lock"], st["mine_loss"] = {}, {}, {}
    loss = Counter()
    if fighting:
        sea = seamap.current(w)
        home = {t: home_zone(w, t) for t in fleets}
        commit = {}                                           # zone -> tag -> share of the fleet
        for a in fighting:
            reach = {b: _meet(sea, home[a], home[b]) for b in foes[a] if home[a] is not None and home[b] is not None}
            reach = {b: z for b, z in reach.items() if z is not None}
            for b, z in reach.items():
                commit.setdefault(z, Counter())[a] += SORTIE / len(reach)
        for z, present in commit.items():
            force = {t: power(fleets[t].fleet, w, fleets[t])[0] * share * (1 + CREW_BONUS * _crew(st, t))
                     for t, share in present.items()}
            st["zone_power"][z] = dict(force)
            for t in present:
                enemy = sum(p for u, p in force.items() if u in foes[t])
                if enemy > 0 and force[t] > 0:
                    f = BASE_LOSS * 2 * enemy / (force[t] + enemy)
                    if force[t] < RETREAT * enemy:
                        f *= 0.5
                    loss[t] += present[t] * f
            top = max(force, key=force.get)
            rivals = sum(p for u, p in force.items() if u in foes[top])
            if force[top] > 0 and force[top] >= MASTER * rivals:
                st["master"][z] = top
                for t in present:                             # the loser's sea trade crosses a sea the winner holds
                    if t in foes[top]:
                        st["lock"][t] = LOCK
    for t, c in fleets.items():
        if loss[t]:
            _hurt(w, c, st, min(0.5, loss[t]))
    # crew and experience
    for t, c in w.countries.items():
        if t not in fleets:
            continue
        engaged = loss[t]
        if engaged:
            st["crew"][t] = min(1.0, _crew(st, t) + CREW_WAR + CREW_LOSS * engaged)
        elif _crew(st, t) < CREW_PEACE_CAP:
            st["crew"][t] = _crew(st, t) + CREW_PEACE
        c.xp["navy"] = min(500.0, c.xp["navy"] + 0.25 + 3 * engaged)
    # the convoy war
    spill = float(w.c.defines.get("NNavy", {}).get("CONVOY_SINKING_SPILLOVER", 0.5))
    victims = {
        t: [v for v in w.enemies(t)
            if w.owned.get(v) and not w.countries[v].capitulated and w.countries[v].equipment["convoy"] > 0]
        for t in fleets
    }
    raiders = [t for t in fleets if victims[t]]
    sub_losses = Counter()
    for v in {x for xs in victims.values() for x in xs}:
        c = w.countries[v]
        guard = screens(c.fleet) * max(0.1, 1.0 + naval_doctrine.bonus(w, c, "convoy_escort_efficiency"))
        attackers = [a for a in raiders if v in victims[a]]
        subs = sum(power(w.countries[a].fleet, w, w.countries[a])[1]
                   * max(0.1, 1.0 + naval_doctrine.bonus(w, w.countries[a], "convoy_raiding_efficiency_factor"))
                   * SUB_SORTIE / len(victims[a]) for a in attackers)
        cover = guard / (guard + 2 * subs) if guard + subs > 0 else 1.0
        sub_scale = calibration.get(w, "sub_raid_scale")
        raid = min(RAID_CAP, RAID_PER_SUB * sub_scale * subs) * (1 - 0.8 * cover)
        old = st["mines"].get(v, 0.0)
        lay = sum(MINE_LAY * (screens(w.countries[a].fleet) + 0.4 * power(w.countries[a].fleet)[1])
                  * max(0.1, 1.0 + naval_doctrine.bonus(w, w.countries[a], "mines_planting_by_fleets_factor"))
                  for a in attackers)
        sweep = min(0.8, (MINE_SWEEP + MINE_SWEEP_PER_ESCORT * guard)
                    * max(0.1, 1.0 + naval_doctrine.bonus(w, c, "mines_sweeping_by_fleets_factor")))
        dens = old * (1 - sweep) + lay
        st["mines"][v] = dens
        st["mine_loss"][v] = min(MINE_CAP, 0.5 * dens)
        st["raid"][v] = raid
        sunk = c.equipment["convoy"] * min(0.9, raid + st["mine_loss"][v]) * spill
        c.equipment["convoy"] -= sunk
        st["sunk_convoys"][v] += sunk
        for a in attackers:
            n = power(w.countries[a].fleet)[1]
            sub_losses[a] += n * (SUB_LOSS + SUB_LOSS_COVER * cover) * SUB_SORTIE / max(1, len(victims[a]))
    stat = hulls().stat
    for a, lost in sub_losses.items():
        c = w.countries[a]
        total = power(c.fleet)[1]
        for hull, n in list(c.fleet.items()):
            if stat.get(hull, (0, 0, ""))[2] == "ship_hull_submarine" and total:
                c.fleet[hull] -= min(n, lost * n / total)
                st["sunk"][a] += min(n, lost * n / total)
    st["engaged"] = {t for t, v in loss.items() if v > 0} | set(raiders)
    from . import carriers
    st["carrier_strikes"] = carriers.weekly(w, {t: foes[t] for t in fighting})


def weekly(w):
    """Yards, repairs, sea battles, convoy war, naval doctrines. Call once a week."""
    st = state(w)
    first = w.date.day <= 7
    for c in w.countries.values():
        if c.capitulated or not w.owned.get(c.tag):
            continue
        if first or c.tag not in st["planned"]:
            plan(w, c)
        produce(w, c)
        _repair(w, c, st)
    sea_war(w)
    naval_doctrine.weekly(w, st.get("engaged", ()))
