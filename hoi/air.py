"""The air war, day by day and by strategic region (lot 5).

Read from the files: map/strategicregions, air bases, radars and anti-air of the states, the aircraft and
their modules (with the statistics that depend on the mission), NAir, the air constants of NMilitary and
NCountry, the `strategic_air_importance` entries of the AI. The formulas the engine hides are in ASSUMPTIONS.
Nothing happens without aircraft: a country with none gives and receives no air effect.
"""
import os
from collections import Counter

import numpy as np

import gamedata as g
from clausewitz import items, get, values, parse_file

from . import air_aces, air_doctrine, calibration, fuel
from .arsenal import arsenal, num, numbers
from .content import each
from .navy import hulls as _navy_hulls

FIGHTER, CAS, TACTICAL, STRATEGIC = "fighter", "cas", "tactical", "strategic"
MISSION = {FIGHTER: "air_superiority", CAS: "cas", TACTICAL: "cas", STRATEGIC: "strategic_bomber"}
# armament given to an aircraft whose design carries none (a country without a variant of it)
STANDARD = {FIGHTER: ("light_mg_4x", "engine_1_1x"), CAS: ("small_bomb_bay", "engine_1_1x"),
            TACTICAL: ("medium_bomb_bay", "engine_1_2x"), STRATEGIC: ("large_bomb_bay", "engine_1_4x")}
FRONT_WEIGHT = 35000.0        # importance of a main front in combat, scale of the AI files (comment in GER.txt)
SORTIES = 3                   # a day: HOURS_DELAY_AFTER_EACH_COMBAT doubled by the way back (wiki, Air combat)
NIGHT_SHARE = 1 / SORTIES     # ASSUMED: one of the sorties is flown in the dark
KILL_SCALE = 0.01             # damage formula of the wiki; no define named there
LOGISTICS = "logistics"       # mission of the tactical bombers that find no battle: strikes on supply
DISRUPTION_RECOVERY = 0.1     # ASSUMED: share of the supply disruption that heals each day
RAIL_REPAIR = 0.02            # ASSUMED: levels of railway and infrastructure repaired per day and state
RAIL_LOSS_CAP = 0.5           # ASSUMED: most supply that damaged rails can take away
# per-role keys of the daily efficiency regained after a change of region (NAir)
GAIN_KEY = {FIGHTER: "EFFICIENCY_REGION_CHANGE_DAILY_GAIN_FIGHTER", CAS: "EFFICIENCY_REGION_CHANGE_DAILY_GAIN_CAS",
            TACTICAL: "EFFICIENCY_REGION_CHANGE_DAILY_GAIN_TACTICAL_BOMBER",
            STRATEGIC: "EFFICIENCY_REGION_CHANGE_DAILY_GAIN_STRATEGIC_BOMBER"}
NAVAL_BOMBER = "small_plane_naval_bomber_airframe"
TRANSPORT = "transport_plane_equipment"
# national and doctrine modifiers the air war reads
AIR_MODS = ("air_mission_efficiency", "air_superiority_efficiency", "air_cas_efficiency", "air_nav_efficiency",
            "air_escort_efficiency", "air_strategic_bomber_bombing_factor", "air_strategic_bomber_defence_factor",
            "air_accidents_factor", "air_night_penalty", "air_training_xp_gain_factor", "air_mission_xp_gain_factor",
            "air_wing_xp_loss_when_killed_factor", "air_attack_factor", "air_agility_factor", "air_defence_factor",
            "air_range_factor", "army_bonus_air_superiority_factor", "air_untrained_pilots_penalty_factor",
            "experience_gain_air_factor", "air_weather_penalty", "air_strategic_bomber_night_penalty")

ASSUMPTIONS = [
    "air : les escadres sont redistribuées chaque jour entre les régions à partir du stock ; un avion qui change de "
    "région perd EFFICIENCY_REGION_CHANGE_PENALTY_FACTOR de son efficacité et la regagne chaque jour selon son rôle "
    "(NAir) ; la première affectation est gratuite ; pas d'as",
    "air : un avion couvre une région à la part de ses provinces à portée de la meilleure base du pays ; bases "
    "des pays amis non utilisées ; au-delà de la capacité (niveau × 200), seuls les avions logeables volent",
    "air : détection, tirs, pertes, perturbation, escorte et DCA d'État d'après la page « Air combat » du wiki "
    "(communautaire, version 1.15, non vérifiée en jeu) ; 3 sorties par jour dont une de nuit ; la part non "
    "perturbée d'une mission au sol vaut 1 − racine(perturbation / (10 × avions × défense × attaque × vitesse))",
    "air : effet au sol de la supériorité = −35 % (défense, percée) et −30 % (vitesse) × avance adverse × "
    "min(1, supériorité adverse / (pixels × 0,04)), réduit par la DCA des divisions",
    "air : appui au sol, DCA des divisions et places par bataille d'après la page « Air missions » du wiki ; "
    "attaques = attaque au sol × avions / 10, comme à terre, touchant à 40 % (la défense est ignorée) ; "
    "appui partagé entre les batailles dans l'ordre où elles sont jouées ; mission d'interception non utilisée",
    "air : bombardement des usines, chantiers et bases ; niveaux détruits = points × facteur du bâtiment / coût ; "
    "réparés par les usines civiles ; DCA −12 % par niveau ; soutien à la guerre selon NAir",
    "air : avion sans armement au dessin remplacé par l'armement standard de son rôle ; avions embarqués, "
    "transports et reconnaissance ne volent pas dans la guerre aérienne ; les torpilleurs frappent par naval_strikes",
    "air : entraînement : la part des avions qui ne vole pas gagne AIR_WING_XP_TRAINING_MISSION_GAIN_DAILY par jour "
    "jusqu'à AIR_WING_XP_TRAINING_MAX (moyenne de l'escadre, 0 au départ : aucune escadre 1936 n'a d'expérience "
    "dans les fichiers) ; le combat aérien et les missions au sol donnent AIR_WING_XP_AIR_VS_AIR_COMBAT_GAIN et "
    "AIR_WING_XP_GROUND_MISSION_COMPLETED_GAIN × FIELD_EXPERIENCE_FACTOR jusqu'à AIR_WING_XP_MAX ; un avion abattu "
    "retire AIR_WING_XP_LOSS_WHEN_KILLED de la somme, un avion neuf arrive à 0 ; l'expérience du pays gagne "
    "AIR_WING_COUNTRY_XP_FROM_TRAINING_FACTOR par escadre de AIR_WING_AVERAGE_SIZE avions à l'entraînement",
    "air : effet de l'expérience : les modificateurs air_wing_experience_malus_min (à 0) et _bonus_max (à "
    "AIR_WING_XP_MAX) des fichiers, linéaires, nuls à AIR_WING_XP_TRAINING_MAX (hypothèse : 300 = escadre formée)",
    "air : météo : air_mission_efficiency de la province centrale de la région (hors appui au sol, déjà compté à "
    "terre), air_detection sur la détection, air_accidents sur les accidents, air_bombing_targetting sur les bombes",
    "air : frappes logistiques : les bombardiers tactiques sans bataille à appuyer frappent le ravitaillement des "
    "ennemis de la région ; perturbation = puissance × DIRECT_DISRUPTION_DAMAGE_FACTOR / MAX_DISRUPTION_DAMAGE_TO_CONSIDER, "
    "guérie de 10 % par jour, plafonnée à TRUCK_MAX_FACTOR ; rails abîmés par les ressorts TRAIN/INFRA/RAILWAY des "
    "fichiers (niveaux, réparés de 0,02 par jour) ; les bombardiers lourds ajoutent STRATEGIC_BOMBING_RAILWAY_PRIORITY_SCALE "
    "de leurs points aux rails ; le ravitaillement du pays perd la perturbation et jusqu'à 50 % des rails abîmés",
    "air : ravitaillement aérien : capacité par jour = transports × AIR_SUPPLY_CONVERSION_SCALE (unités de ravitaillement), "
    "carburant des transports brûlé comme les autres missions",
    "air : torpilleurs (naval_strikes) : touches = avions × sorties × naval_strike_targetting × "
    "NAVAL_STRIKE_TARGETTING_TO_AMOUNT / 10 ; dégâts = touches × naval_strike_attack × NAVAL_STRIKE_DAMAGE_TO_STR répartis "
    "par points de coque (convois : 60, les coques de leurs fiches, sous-marins exclus) ; coques perdues = dégâts / "
    "points de coque ; convois coulés = dégâts / 60 × CONVOY_SINKING_SPILLOVER",
    "air : parachutages : supériorité aérienne de PARADROP_AIR_SUPERIORITY_RATIO (70 %) dans la région visée (ciel "
    "vide : rien ne s'y oppose), au moins MIN_PLANE_COUNT_PARADROP transports à portée, BASE_UNIT_WEIGHT_IN_TRANSPORT_PLANES "
    "transports par division ; raids de common/raids lus (conditions, équipements, facteurs de réussite linéaires "
    "entre start_weight et weight) ; les bataillons exigés sont comptés dans les modèles du pays",
    "air : doctrines aériennes de hoi/air_doctrine.py : blocs category_* en facteurs sur les statistiques, modificateurs "
    "simples ajoutés à ceux des idées ; army_bonus_air_superiority_factor de l'adversaire augmente la pression au sol",
]


def total_modifiers(w, country, *names):
    from .modifiers import total         # here: modifiers loads the script interpreter, which loads this
    return total(w, country, *names)


def role_of(item):
    if item.startswith("cv_") or any(x in item for x in ("naval", "transport", "scout", "suicide", "maritime")):
        return None
    if "cas" in item.lower():
        return CAS
    if "fighter" in item or item == "small_plane_airframe":
        return FIGHTER
    if item in ("medium_plane_airframe", "tac_bomber_equipment"):
        return TACTICAL
    if item in ("large_plane_airframe", "strat_bomber_equipment"):
        return STRATEGIC
    return None


# ------------------------------------------------------------------ aircraft
STATS = ("air_attack", "air_defence", "air_agility", "maximum_speed", "air_range", "air_superiority",
         "air_ground_attack", "air_bombing", "reliability", "fuel_consumption", "thrust", "weight",
         "naval_strike_attack", "naval_strike_targetting")


def _fitted(w, country, item):
    """(model, modules) this country builds for an archetype, or None."""
    a = arsenal(w.c)
    for name in reversed(list(country.variants)):
        v = country.variants[name]
        if not v["obsolete"] and a.archetype(v["model"]) == item:
            return v["model"], dict(a.raw(v["model"]).get("default_modules", {}), **v["modules"])
    model = a.best_model(item, country.techs)
    return model, dict(a.raw(model).get("default_modules", {}))


def plane(w, country, item, mission, bombs=True):
    """Statistics of one aircraft of this archetype on this mission."""
    a = arsenal(w.c)
    model, modules = _fitted(w, country, item)
    raw = a.raw(model)
    role = role_of(item) or FIGHTER
    main = {FIGHTER: "air_attack", CAS: "air_ground_attack", TACTICAL: "air_ground_attack",
            STRATEGIC: "air_bombing"}[role]

    def build(fitted):
        add, factor = {k: raw.get(k, 0.0) for k in STATS}, Counter()
        for module in fitted:
            body = a.modules.get(module)
            if body is None:
                continue
            for _, block in items(body, "add_stats"):
                for k, v in numbers(block).items():
                    add[k] = add.get(k, 0.0) + v
            for _, block in items(body, "multiply_stats"):
                for k, v in numbers(block).items():
                    factor[k] += v                  # two modules on the same statistic add up
            for _, block in items(body, "mission_type_stats"):
                if mission in values(get(block, "limit", [])):
                    for k, v in numbers(get(block, "add_stats", [])).items():
                        add[k] = add.get(k, 0.0) + v
                    for k, v in numbers(get(block, "add_average_stats", [])).items():
                        add[k] = add.get(k, 0.0) + v
        out = {k: add.get(k, 0.0) * (1 + factor[k]) for k in STATS}
        spare = out["thrust"] - out["weight"]
        out["air_agility"] = max(1.0, out["air_agility"]
                                 + max(0.0, spare) * w.c.defines["NAir"].get("THRUST_WEIGHT_AGILITY_FACTOR", 0.5))
        return out

    out = build(modules.values())
    if out[main] <= 0:
        out = build(STANDARD[role])
    return out


# ------------------------------------------------------------------ the map
_REGIONS = {}


def regions():
    """region id -> provinces (all of them, sea included)."""
    if not _REGIONS:
        for _, root in each("map", "strategicregions", "*.txt"):
            for _, block in items(root, "strategic_region"):
                _REGIONS[int(num(get(block, "id")))] = [int(p) for p in values(get(block, "provinces", []))]
    return _REGIONS


class AirWar:
    def __init__(self, theatre):
        self.t = theatre
        w = self.w = theatre.w
        geo = theatre.geo
        self.d = w.c.defines["NAir"]
        self.capacity_per_level = w.c.defines["NMilitary"].get("AIRBASE_CAPACITY_MULT",
                                  w.c.defines.get("NBuildings", {}).get("AIRBASE_CAPACITY_MULT", 200))
        self.land = {r: [p for p in ps if p in geo.land and p in geo.centre] for r, ps in regions().items()}
        self.land = {r: ps for r, ps in self.land.items() if ps}
        self.region_of = {p: r for r, ps in self.land.items() for p in ps}
        self.xy = {r: np.array([geo.centre[p] for p in ps]) for r, ps in self.land.items()}
        self.centre = {r: xy.mean(axis=0) for r, xy in self.xy.items()}
        self.radius = {r: float(np.hypot(*(xy - self.centre[r]).T).max()) for r, xy in self.xy.items()}
        # pixels of a region: the sum of its provinces' sizes
        self.pixels = {r: float(sum(geo.size.get(p, 0) for p in regions()[r])) for r in self.land}
        self.state_region = {}
        for i, state in w.states.items():
            found = Counter(self.region_of[p] for p in state.provinces if p in self.region_of)
            if found:
                self.state_region[i] = found.most_common(1)[0][0]
        self._cover = {}
        self._plane = {}
        self.superiority = {}              # region -> tag -> value
        self.support = {}                  # region -> tag -> [planes still free today, ground attack]
        self.committed = {}                # region -> tag -> planes on the front (all roles)
        self.lost = Counter()              # tag -> aircraft lost since the start
        self._fraction = Counter()         # (tag, item) -> losses not yet a whole aircraft
        self.bombed = Counter()            # tag -> building levels destroyed since the start
        self.supported = Counter()         # tag -> battle days its aircraft joined
        self.flown = Counter()             # tag -> aircraft summed over those battle days
        self.enemies = {}
        self.sorties = {}                  # tag -> role -> aircraft flying yesterday
        self.fuel_used = {}                # tag -> fuel its aircraft burnt yesterday
        self.supply_fuel_used = {}         # tag -> fuel burnt by air supply before air.day runs
        self.air_supplied = Counter()      # tag -> supply units delivered by transport aircraft
        self.xp = {}                       # tag -> mean experience of its air wings (0 to AIR_WING_XP_MAX)
        self._stock = {}                   # tag -> aircraft seen yesterday (new aircraft arrive with no experience)
        self._mods = {}                    # tag -> national and doctrine air modifiers (weekly)
        self._mods_revision = {}           # tag -> (air doctrine state, revision) used by the cached modifiers
        self.eff = {}                      # (tag, item) -> region -> [aircraft, efficiency] after a change of region
        self._rep = {}                     # region -> its central province (weather)
        self._acc = {}                     # tag -> accident surcharge of today's weather
        self.disrupt = {}                  # (region, victim) -> share of its supply the logistic strikes cut
        self.rail = Counter()              # state id -> levels of railway and infrastructure bombed
        self.struck = Counter()            # tag -> logistic strike points received
        self._prev_air = {}                # tag -> set of regions where `tag` flew yesterday

    # ------------------------------------------------------------------ bases and reach
    def bases(self, tag):
        """(province, capacity) of the air bases this country holds."""
        w = self.w
        out = []
        for i in sorted(w.owned[tag] & w.controlled[tag]):
            state = w.states[i]
            level = state.buildings["air_base"] - state.damage["air_base"]
            if level >= 1:
                p = next((p for p in state.victory_points if p in self.t.geo.centre), None)
                p = p or next((p for p in state.provinces if p in self.t.geo.centre), None)
                if p:
                    out.append((p, int(level) * self.capacity_per_level))
        return out

    def cover(self, base, region, reach):
        """Share of a region's provinces within `reach` km of the base."""
        key = (base, region, int(reach // 50))
        found = self._cover.get(key)
        if found is None:
            geo = self.t.geo
            radius = int(reach // 50) * 50 / geo.km_per_pixel
            delta = np.abs(self.xy[region] - np.array(geo.centre[base]))
            delta[:, 0] = np.minimum(delta[:, 0], geo.width_pixels - delta[:, 0])
            found = self._cover[key] = float((np.hypot(delta[:, 0], delta[:, 1]) <= radius).mean())
        return found

    def reach(self, bases, region, reach):
        geo = self.t.geo
        limit = reach / geo.km_per_pixel + self.radius[region]
        best = 0.0
        cx, cy = self.centre[region]
        for base, _ in bases:
            x, y = geo.centre[base]
            dx = abs(x - cx)
            dx = min(dx, geo.width_pixels - dx)
            if dx <= limit and abs(y - cy) <= limit:
                best = max(best, self.cover(base, region, reach))
                if best >= 1.0:
                    break
        return best

    def stats(self, tag, item):
        key = (tag, item)
        found = self._plane.get(key)
        if found is None:
            role = role_of(item)
            country = self.w.countries[tag]
            found = {m: plane(self.w, country, item, m)
                     for m in ([MISSION[role]] + (["strategic_bomber"] if role == TACTICAL else []))}
            self._plane[key] = found
        return found

    # ------------------------------------------------------------------ the day
    def day(self, active, borders, where):
        w = self.w
        if w.date.toordinal() % 7 == 0:
            self._plane.clear()
            self._mods.clear()
            self._mods_revision.clear()
        self.superiority, self.support, self.committed = {}, {}, {}
        self.fuel_used = dict(self.supply_fuel_used)
        self.supply_fuel_used.clear()
        self.enemies = {t: w.enemies(t) for t in active}
        self.enemies = {t: e for t, e in self.enemies.items() if e}
        flying = {t: self.available(t) for t in self.enemies}
        flying = {t: v for t, v in flying.items() if v}
        self.sorties = {}
        if w.date.toordinal() % 7 == 0:
            self.morale()
        if not flying:
            self.after_day([])
            return
        fronts, fighting = self.front(where)
        factories = self.targets()
        groups = []                        # one per tag, aircraft type and region
        for tag in sorted(flying):
            groups += self.deploy(tag, flying[tag], fronts, fighting, factories)
        # close air support only flies where ground battles are in progress (wiki, Air missions)
        battlefields = {region for found in fighting.values() for region in found}
        strikes = [dict(x, mission=LOGISTICS) for x in groups if x["mission"] == "cas" and x["role"] == TACTICAL
                   and x["region"] not in battlefields
                   and any(fronts.get(t, {}).get(x["region"]) for t in self.enemies[x["tag"]])]
        groups = [x for x in groups if x["mission"] != "cas" or x["region"] in battlefields] + strikes
        self.redeploy(groups)
        self.weather_effects(groups)
        self.burn(groups)
        self.combat(groups)
        self.settle(groups)
        self.bomb(groups, factories)
        self.logistics(groups, fronts)
        self.accidents(flying)
        prev = {}
        for grp in groups:
            if grp["n"] >= 1:
                prev.setdefault(grp["tag"], set()).add(grp["region"])
        self._prev_air = prev
        self.after_day(groups)

    def available(self, tag):
        """role-bearing aircraft in stock: item -> count."""
        return {item: n for item, n in self.w.countries[tag].air.items() if n >= 1 and role_of(item)}

    def front(self, where):
        """tag -> region -> divisions facing an enemy, and how many of them are next to enemy divisions."""
        t = self.t
        fronts, fighting = {}, {}
        for p, here in where.items():
            region = self.region_of.get(p)
            if region is None:
                continue
            for tag, d in here:
                enemies = self.enemies.get(tag)
                if not enemies:
                    continue
                near = [n for n in t.geo.near.get(p, ()) if t.ctrl.get(n) in enemies]
                if not near:
                    continue
                fronts.setdefault(tag, Counter())[region] += 1
                if any(other in enemies for n in near for other, _ in where.get(n, ())):
                    fighting.setdefault(tag, Counter())[region] += 1
        return fronts, fighting

    def targets(self):
        """region -> state ids holding something worth bombing."""
        out = {}
        for i, region in self.state_region.items():
            b = self.w.states[i].buildings
            if b["arms_factory"] + b["industrial_complex"] + b["dockyard"]:
                out.setdefault(region, []).append(i)
        return out

    def deploy(self, tag, stock, fronts, fighting, factories):
        """Share the aircraft of one country between the regions they can reach."""
        w = self.w
        bases = self.bases(tag)
        if not bases:
            return []
        capacity = sum(c for _, c in bases)
        housed = min(1.0, capacity / max(1.0, sum(w.countries[tag].air.values())))
        enemies = self.enemies[tag]
        friends = {t for t in self.enemies if t == tag or (self.enemies[t] & enemies)}
        wanted = Counter()                 # region -> importance of the land war there
        for t in sorted(friends | enemies):          # the front has two sides: battles are fought on both
            for region, n in fronts.get(t, {}).items():
                share = fighting.get(t, {}).get(region, 0)
                wanted[region] += (n + 2 * share) * (1.0 if t == tag or t in enemies else 0.3)
        top = max(wanted.values(), default=0.0)
        land = {r: FRONT_WEIGHT * v / top for r, v in wanted.items()} if top else {}
        industry = {}                      # region -> enemy factories there
        for region, states in factories.items():
            n = sum(w.states[i].buildings["arms_factory"] + w.states[i].buildings["industrial_complex"]
                    for i in states if w.states[i].controller in enemies)
            if n:
                industry[region] = n
        own = {self.state_region[i] for i in w.owned[tag] if i in self.state_region}
        most = max(industry.values(), default=0)
        strategic = {r: FRONT_WEIGHT * n / most for r, n in industry.items()} if most else {}
        priority = self.priorities(tag)
        out = []
        for item, n in stock.items():
            role = role_of(item)
            stats = self.stats(tag, item)
            mission = MISSION[role]
            if role == FIGHTER:
                weights = dict(land)
                for r, v in strategic.items():            # escort only if we actually send bombers or enemy flies there
                    if r in land or any(r in self._prev_air.get(e, ()) for e in self.enemies[tag]):
                        weights[r] = weights.get(r, 0.0) + 0.2 * v
                for r in own:                             # home defence only where enemy aircraft actually appeared
                    if r in land or any(r in self._prev_air.get(e, ()) for e in self.enemies[tag]):
                        weights[r] = weights.get(r, 0.0) + 0.03 * FRONT_WEIGHT
                pd_reg = (getattr(w, "paradrop_region", None) or {}).get(tag)
                if pd_reg is not None:                    # proactive air-superiority push for planned paradrop
                    weights[pd_reg] = weights.get(pd_reg, 0.0) + 1.5 * FRONT_WEIGHT
            elif role == CAS:
                weights = dict(land)
            elif role == TACTICAL:
                weights = dict(land)
                if not any(self.reach(bases, r, stats[mission]["air_range"]) for r in weights):
                    mission, weights = "strategic_bomber", dict(strategic)
            else:
                weights = dict(strategic)
            for r, v in priority.items():
                if r in weights:
                    weights[r] = max(0.0, weights[r] + v)
            s = stats[mission]
            scored = {}
            for region, value in weights.items():
                if value > 0:
                    cover = self.reach(bases, region, s["air_range"])
                    if cover > 0:
                        scored[region] = (value * cover, cover)
            total = sum(v for v, _ in scored.values())
            if not total:
                continue
            for region, (value, cover) in sorted(scored.items()):
                count = n * housed * value / total
                if count >= 1:
                    out.append(dict(tag=tag, item=item, role=role, mission=mission, region=region, n=count,
                                    cover=cover, s=self.trained(tag, item, role, mission, s),
                                    effect=cover * self.efficiency(tag, role), hit=0.0))
        return out

    def priorities(self, tag):
        """region -> value of the `strategic_air_importance` entries."""
        if self.t.ai is None:
            return {}
        if self.w.date.toordinal() % 7 == 0 or tag not in self.t.air_priorities:
            found = self.t.ai.strategy_values(self.w.countries[tag], "strategic_air_importance")
            self.t.air_priorities[tag] = {int(num(k)): v for k, v in found.items() if k is not None}
        return self.t.air_priorities[tag]

    def burn(self, groups):
        """Fuel of the missions; a country that runs dry flies badly."""
        w = self.w
        costs = {"air_superiority": 1.0, "cas": 1.0, "strategic_bomber": 1.0, LOGISTICS: 1.2}   # MISSION_FUEL_COSTS
        mult = self.d.get("FUEL_COST_MULT", 0.35)
        wanted = Counter()
        for grp in groups:
            wanted[grp["tag"]] += grp["n"] * grp["s"]["fuel_consumption"] * costs[grp["mission"]] * mult * 24
        served = {}
        for tag, amount in wanted.items():
            country = w.countries[tag]
            have = fuel.stock(w, country)
            served[tag] = min(1.0, have / amount) if amount else 1.0
            country.fuel = max(0.0, have - amount)
            self.fuel_used[tag] = min(have, amount)
        low = self.d.get("MISSION_EFFICIENCY_MULT_AT_LACK_OF_FUEL", 0.25)
        for grp in groups:
            share = served.get(grp["tag"], 1.0)
            grp["effect"] *= share + (1 - share) * low
            sorties = self.sorties.setdefault(grp["tag"], Counter())
            sorties[grp["role"]] += grp["n"]

    def detection(self, tag, region, planes):
        """Share of the enemy aircraft of a region that this side finds (weather: not yet)."""
        w, d = self.w, self.d
        friends = {tag} | w.allies(tag)
        states = [w.states[i] for i, r in self.state_region.items() if r == region]
        held = sum(1 for s in states if s.controller in friends) / len(states) if states else 0.0
        radar = max((s.buildings["radar_station"] for s in states if s.controller in friends), default=0)
        found = (d.get("DETECT_CHANCE_FROM_OCCUPATION", 0.1) * held
                 + d.get("DETECT_CHANCE_FROM_RADARS", 0.5) * min(1.0, radar / 6)
                 + d.get("DETECT_CHANCE_FROM_AIRCRAFTS", 0.8)
                 * min(1.0, planes / d.get("DETECT_CHANCE_FROM_AIRCRAFTS_EFFECTIVE_COUNT", 3000)))
        bad = max(0.0, 1 + self.region_weather(region).get("air_detection", 0.0))
        return max(0.0, min(1.0, found)) * (1 + d.get("DETECT_CHANCE_FROM_NIGHT", -0.2) * NIGHT_SHARE) * bad

    def kills(self, attackers, a, b):
        """Aircraft of statistics `b` destroyed in one sortie of `attackers` aircraft of statistics `a`."""
        d = self.d
        if a["air_attack"] <= 0 or attackers <= 0:
            return 0.0
        if b["air_defence"] <= 0:
            return float("inf")
        base = attackers * a["air_attack"] * d.get("COMBAT_DAMAGE_STATS_MULTILPIER", 0.2)
        agility = min(d.get("BIGGEST_AGILITY_FACTOR_DIFF", 4.0), b["air_agility"] / max(1.0, a["air_agility"]))
        speed = min(d.get("BIGGEST_SPEED_FACTOR_DIFF", 3.5), a["maximum_speed"] / max(1.0, b["maximum_speed"]))
        damage = base * (1 - d.get("COMBAT_BETTER_AGILITY_DAMAGE_REDUCTION", 0.45) * max(0.0, agility - 1)
                         + d.get("COMBAT_BETTER_SPEED_DAMAGE_INCREASE", 0.65) * max(0.0, speed - 1))
        if a["maximum_speed"] > b["maximum_speed"]:
            damage += (base * d.get("TOP_SPEED_DAMAGE_BONUS_FACTOR", 0.025)
                       * min(a["maximum_speed"], d.get("AIR_WING_MAX_STATS_SPEED", 800)) / 100)
        return max(0.0, damage) * KILL_SCALE * d.get("COMBAT_DAMAGE_SCALE", 1) / b["air_defence"]

    def combat(self, groups):
        """One sortie, seen from each country in turn; the day's losses are `hit`, the disruption `spoil`."""
        d = self.d
        pile = d.get("COMBAT_MULTIPLANE_CAP", 3.0)
        top_speed = d.get("AIR_WING_MAX_STATS_SPEED", 800)
        dark = 1 - 0.5 * NIGHT_SHARE            # static modifier `night`: air_attack_factor = -0.5
        pace = 0.5 * NIGHT_SHARE
        by_region = {}
        for grp in groups:
            grp["disruption"] = 0.0
            by_region.setdefault(grp["region"], []).append(grp)
        for region, here in by_region.items():
            tags = sorted({x["tag"] for x in here})
            seen_by = {}                        # tag -> detection
            for tag in tags:
                foes = [x for x in here if x["tag"] in self.enemies[tag]]
                mine = [x for x in here if x["tag"] == tag]
                if not foes:
                    continue
                found = seen_by[tag] = self.detection(
                    tag, region, sum(x["n"] * (1.0 if x["role"] == FIGHTER else 0.5) for x in mine))
                escorted = (any(x["role"] == FIGHTER for x in foes) and any(x["role"] != FIGHTER for x in foes))
                visible = []
                for b in foes:
                    v = found
                    if b["role"] == FIGHTER and escorted:
                        v = 1.0
                    elif b["mission"] == "cas":
                        v = min(1.0, 2 * found)
                    visible.append(b["n"] * v)
                total = sum(visible)
                if total <= 0:
                    continue
                pool = pile * total
                for a in sorted(mine, key=lambda x: (-x["s"]["air_attack"], -x["s"]["air_agility"], x["item"])):
                    flying = min(pool, a["n"] * a["effect"])
                    pool -= flying
                    for b, v in zip(foes, visible):
                        share = flying * v / total
                        b["hit"] += min(b["n"], self.kills(share, a["s"], b["s"]) * (1 - pace * a["s"].get("night", 1.0))) * SORTIES
                        if a["role"] == FIGHTER and b["role"] != FIGHTER:
                            b["disruption"] += (share * (1 + a["s"]["maximum_speed"] / top_speed
                                                        * d.get("DISRUPTION_SPEED_FACTOR", 1.0))
                                                * (1 + found * d.get("DISRUPTION_DETECTION_FACTOR", 1.0))
                                                * d.get("DISRUPTION_FACTOR", 4.0))
            self.escort(here, seen_by)

    def escort(self, here, seen_by):
        """The country's own fighters take part of the disruption off its bombers; then each wing its own."""
        d = self.d
        top_speed = d.get("AIR_WING_MAX_STATS_SPEED", 800)
        for tag in {x["tag"] for x in here}:
            bombers = [x for x in here if x["tag"] == tag and x["role"] != FIGHTER]
            total = sum(x["disruption"] for x in bombers)
            if total > 0:
                found = seen_by.get(tag, 0.0)
                cover = (1 + self.mods(tag)["air_escort_efficiency"]) * sum(d.get("ESCORT_FACTOR", 2.0) * x["n"] * x["effect"]
                            * (1 + x["s"]["maximum_speed"] / top_speed)
                            * (1 + x["s"]["air_agility"] / d.get("AIR_WING_MAX_STATS_AGILITY", 100))
                            * (1 + x["s"]["air_attack"] / d.get("AIR_WING_MAX_STATS_ATTACK", 100))
                            * (1 + found)
                            for x in here if x["tag"] == tag and x["role"] == FIGHTER)
                kept = max(0.0, 1 - cover / total)
                for x in bombers:
                    x["disruption"] *= kept
            for x in bombers:
                s = x["s"]
                own = ((1 + s["air_defence"] / d.get("AIR_WING_MAX_STATS_DEFENCE", 100)
                        * d.get("DISRUPTION_DEFENCE_DEFENCE_FACTOR", 0.5))
                       * (1 + s["air_attack"] / d.get("AIR_WING_MAX_STATS_ATTACK", 100)
                          * d.get("DISRUPTION_DEFENCE_ATTACK_FACTOR", 0.5))
                       * (1 + s["maximum_speed"] / top_speed * d.get("DISRUPTION_DEFENCE_SPEED_FACTOR", 1.0)))
                x["spoil"] = min(1.0, (x["disruption"] / (10 * max(1.0, x["n"]) * own)) ** 0.5)

    def settle(self, groups):
        """Losses, then superiority and the aircraft available to the ground battles."""
        air_scale = calibration.get(self.w, "air_loss_scale")
        for grp in groups:
            lost = min(grp["n"], grp["hit"] * air_scale)
            grp["n"] -= lost
            self.lose(grp["tag"], grp["item"], lost)
            if grp["role"] == FIGHTER:
                side = self.superiority.setdefault(grp["region"], Counter())
                side[grp["tag"]] += grp["n"] * grp["s"]["air_superiority"] * grp["effect"]
        for grp in groups:
            if grp["mission"] != "cas":
                continue
            attack = grp["s"]["air_ground_attack"] * grp["effect"] * (1 - grp.get("spoil", 0.0))
            if attack <= 0 or grp["n"] <= 0:
                continue
            pool = self.support.setdefault(grp["region"], {}).setdefault(grp["tag"], [0.0, 0.0])
            pool[1] = (pool[1] * pool[0] + attack * grp["n"]) / (pool[0] + grp["n"])
            pool[0] += grp["n"]

    def lose(self, tag, item, amount):
        key = (tag, item)
        self._fraction[key] += amount
        whole = int(self._fraction[key])
        if whole:
            self._fraction[key] -= whole
            country = self.w.countries[tag]
            whole = int(min(whole, country.air[item]))
            if whole and tag in self.xp:
                total = sum(country.air.values())
                gone = self.pilot_loss(tag) * whole
                self.xp[tag] = max(0.0, (self.xp[tag] * total - gone) / max(1.0, total - whole))
            if whole and tag in self._stock:
                self._stock[tag] -= whole
            country.air[item] -= whole
            self.lost[tag] += whole
            wing = air_aces.wing_type(item, role_of(item))
            if wing:
                air_aces.lose(self.w, tag, wing, whole)         # aces die with their aircraft
                air_aces.earn(self.w, tag, wing, whole)         # a bloody engagement also makes aces

    def accidents(self, flying):
        d = self.d
        base = d.get("ACCIDENT_CHANCE_BASE", 0.1) / 100 * d.get("ACCIDENT_CHANCE_BALANCE_MULT", 0.1)
        more = d.get("ACCIDENT_CHANCE_RELIABILITY_MULT", 2.0)
        for tag, stock in flying.items():
            surcharge = max(0.0, 1 + self.mods(tag)["air_accidents_factor"]
                            + self.xp_effects(tag).get("air_accidents_factor", 0.0) + self._acc.get(tag, 0.0))
            for item, n in stock.items():
                s = next(iter(self.stats(tag, item).values()))
                self.lose(tag, item, n * base * surcharge * (1 + more * max(0.0, 1 - s["reliability"])))

    # ------------------------------------------------------------------ what the ground feels
    def advantage(self, tag, region):
        """Enemy share of the superiority in a region minus own share (-1 to 1)."""
        side = self.superiority.get(region)
        if not side:
            return 0.0
        enemies = self.enemies.get(tag, set())
        theirs = sum(v for t, v in side.items() if t in enemies)
        mine = sum(v for t, v in side.items() if t == tag or (t in self.enemies and self.enemies[t] & enemies))
        return (theirs - mine) / (theirs + mine) if theirs + mine > 0 else 0.0

    def pressure(self, tag, p, anti_air=0.0):
        """0 to 1: how strongly enemy air superiority weighs on a division of `tag` in province `p`."""
        region = self.region_of.get(p)
        adv = self.advantage(tag, region) if region in self.superiority else 0.0
        if adv <= 0:
            return 0.0
        enemies = self.enemies.get(tag, set())
        theirs = sum(v for t, v in self.superiority[region].items() if t in enemies)
        full = self.pixels[region] * self.d.get("AIR_REGION_SUPERIORITY_PIXEL_SCALE", 0.04)
        m = self.t.military
        x = max(0.0, anti_air) ** 1.5
        shield = m.get("ENEMY_AIR_SUPERIORITY_DEFENSE", 0.75) * x / (x + m.get("ENEMY_AIR_SUPERIORITY_DEFENSE_STEEPNESS", 625))
        doctrine = max((self.mods(t)["army_bonus_air_superiority_factor"] for t in enemies
                        if t in self.superiority[region]), default=0.0)
        return adv * min(1.0, theirs / max(1.0, full)) * (1 - shield) * self.terrain(p) * max(0.0, 1 + doctrine)

    def terrain(self, p):
        """1 + the terrain's `enemy_army_bonus_air_superiority_factor`."""
        t = self.t.geo
        return 1 + t.categories.get(t.terrain.get(p), {}).get("air", 0.0)

    def room(self, p, enemy_width):
        """Most support aircraft one side can put into a battle."""
        return self.t.military.get("LAND_AIR_COMBAT_MAX_PLANES_PER_ENEMY_WIDTH", 3) * enemy_width * self.terrain(p)

    def take_support(self, tags, p, enemy_width, consume=True):
        """Aircraft that join one battle for one side: (planes, mean ground attack). They are used up.

        With `consume=False` the same answer is given and nothing is taken (the trial day of an attack decision)."""
        pools = self.support.get(self.region_of.get(p))
        if not pools:
            return 0.0, 0.0
        room = self.room(p, enemy_width)
        planes = power = 0.0
        for tag in sorted(set(tags)):
            pool = pools.get(tag)
            if pool and pool[0] > 0 and planes < room:
                taken = min(pool[0], room - planes)
                planes += taken
                power += taken * pool[1]
                if consume:
                    pool[0] -= taken
                    self.supported[tag] += 1
                    self.flown[tag] += taken
        return planes, power / planes if planes else 0.0

    def peek_support(self, tags, p, enemy_width):
        """What `take_support` would give, without using the aircraft up."""
        return self.take_support(tags, p, enemy_width, consume=False)

    def strafe(self, planes, ground_attack, anti_air, hp):
        """Organisation and strength (share of a division) one day of support removes from each target.

        `anti_air` is the average anti-air attack of the divisions attacked, `hp` an array over them. Defence,
        armour and hardness do not count; each sortie falls on one division at random: the expected value.
        """
        m = self.t.military
        reduction = min(self.d.get("ANTI_AIR_MAXIMUM_DAMAGE_REDUCTION_FACTOR", 0.75),
                        anti_air * m.get("ANTI_AIR_TARGETTING_TO_CHANCE", 0.07)
                        * self.d.get("ANTI_AIR_ATTACK_TO_DAMAGE_REDUCTION_FACTOR", 2.5))
        night = self.d.get("CAS_NIGHT_ATTACK_FACTOR", 0.1)
        hits = (planes * ground_attack / 10.0 / len(hp) * (1 - m.get("CHANCE_TO_AVOID_HIT_AT_NO_DEF", 60) / 100)
                * SORTIES * (1 - NIGHT_SHARE + NIGHT_SHARE * night) * (1 - reduction))
        org = np.full(len(hp), hits * (1 + m.get("LAND_AIR_COMBAT_ORG_DICE_SIZE", 5)) / 2
                      * m.get("LAND_AIR_COMBAT_ORG_DAMAGE_MODIFIER", 0.035))
        strength = (hits * (1 + m.get("LAND_AIR_COMBAT_STR_DICE_SIZE", 2)) / 2
                    * m.get("LAND_AIR_COMBAT_STR_DAMAGE_MODIFIER", 0.035) / np.maximum(1.0, hp))
        return org, strength

    def ground_fire(self, tags, p, planes, anti_air):
        """Support aircraft shot down by the divisions they attack (expected, over a day)."""
        if anti_air <= 0 or planes <= 0:
            return
        m = self.t.military
        downed = max(1.0, m.get("ANTI_AIR_ATTACK_TO_AMOUNT", 0.005) / 2 * anti_air * planes)
        shot = min(planes, m.get("ANTI_AIR_TARGETTING_TO_CHANCE", 0.07) * downed * SORTIES)
        region = self.region_of.get(p)
        for tag in sorted(set(tags)):
            if tag not in self.support.get(region, {}):
                continue
            stock = {i: n for i, n in self.w.countries[tag].air.items() if role_of(i) in (CAS, TACTICAL) and n > 0}
            total = sum(stock.values())
            for item, n in stock.items():
                self.lose(tag, item, shot * n / total)
            return

    # ------------------------------------------------------------------ bombing
    def bomb(self, groups, factories):
        w = self.w
        d = self.d
        for grp in groups:
            if grp["mission"] != "strategic_bomber" or grp["n"] <= 0:
                continue
            enemies = self.enemies[grp["tag"]]
            states = [w.states[i] for i in factories.get(grp["region"], []) if w.states[i].controller in enemies]
            if not states:
                continue
            self.state_fire(grp, states)
            points = (grp["n"] * grp["s"]["air_bombing"] * grp["effect"] * (1 - grp.get("spoil", 0.0))
                      * (1 - 0.5 * NIGHT_SHARE * grp["s"].get("night", 1.0))      # night: air_bombing_targetting = -0.5
                      * max(0.0, 1 + grp.get("weather", {}).get("air_bombing_targetting", 0.0))
                      * d.get("AIR_WING_BOMB_DAMAGE_FACTOR", 2))
            spots = [(s, k, s.buildings[k] - s.damage[k]) for s in states            # anti-air draws bombs too
                     for k in ("arms_factory", "industrial_complex", "dockyard", "air_base", "anti_air_building")]
            spots = [x for x in spots if x[2] > 0]
            total = sum(x[2] for x in spots)
            if not total:
                continue
            for state, kind, level in spots:
                body = w.c.buildings.get(kind, [])
                aa = state.buildings["anti_air_building"] - state.damage["anti_air_building"]
                guard = 1.0 if kind in ("air_base", "anti_air_building") else max(0.0, 1 + total_modifiers(
                    w, w.countries[state.controller], "industry_air_damage_factor")["industry_air_damage_factor"])
                dealt = (points * level / total * num(get(body, "damage_factor", 1), 1.0) * guard
                         * max(0.0, 1 + d.get("AA_INDUSTRY_AIR_DAMAGE_FACTOR", -0.12) * aa))
                broken = min(level, dealt / num(get(body, "base_cost"), 10800))
                state.damage[kind] += broken
                self.bombed[state.controller] += broken
                w.countries[state.controller].bombing_week += dealt
            self.rails_bombed(states, points * d.get("STRATEGIC_BOMBING_RAILWAY_PRIORITY_SCALE", 0.2) / 1.2)

    def state_fire(self, grp, states):
        """Expected losses to the anti-air of the enemy states of the region."""
        d = self.d
        level = sum(x.buildings["anti_air_building"] for x in states) / len(states)
        factor = level / 5.0                     # level_cap of anti_air_building
        owner = self.w.countries[states[0].controller]
        extra = total_modifiers(self.w, owner, "static_anti_air_hit_chance_factor", "static_anti_air_damage_factor")
        defence = grp["s"]["air_defence"]
        if factor <= 0 or defence <= 0 or grp["n"] <= 0:
            return
        chance = d.get("ANTI_AIR_PLANE_DAMAGE_CHANCE", 0.1) * factor * (1 + extra["static_anti_air_hit_chance_factor"])
        downed = max(1.0, 0.5 * d.get("ANTI_AIR_PLANE_DAMAGE_FACTOR", 0.8) * factor * grp["n"] / defence
                     * (1 + extra["static_anti_air_damage_factor"]))
        self.lose(grp["tag"], grp["item"], min(grp["n"], chance * downed * SORTIES))

    def morale(self):
        """Weekly: war support lost to the bombs of the week, and its slow recovery."""
        m = self.w.c.defines["NCountry"]
        for c in self.w.countries.values():
            if not c.bombing_week and not c.bombing_support:
                continue
            hit = max(m.get("MAX_BOMBING_WEEKLY_WAR_SUPPORT_PENALTY", -0.006),
                      m.get("BOMBING_WAR_SUPPORT_PENALTY_SCALE", -0.00015) * c.bombing_week)
            rest = min(0.0, c.bombing_support + m.get("BOMBING_WEEKLY_WAR_SUPPORT_PENALTY_DECAY", 0.001))
            c.bombing_support = max(m.get("MAX_BOMBING_WAR_SUPPORT_IMPACT", -0.3), rest + hit)
            c.bombing_week = 0.0

    # ------------------------------------------------------------------ modifiers, experience, efficiency
    def mods(self, tag):
        """National and doctrine modifiers, cached weekly and refreshed when the air doctrine changes."""
        country = self.w.countries[tag]
        state = air_doctrine.state(country)
        versions = getattr(self, "_mods_revision", None)
        if versions is None:
            versions = self._mods_revision = {}
        previous = versions.get(tag)
        found = self._mods.get(tag)
        if found is None or previous is None or previous[0] is not state or previous[1] != state["rev"]:
            nat = total_modifiers(self.w, country, *AIR_MODS)
            plain = air_doctrine.effects(self.w, country).plain
            found = self._mods[tag] = {k: nat.get(k, 0.0) + plain.get(k, 0.0) for k in AIR_MODS}
            versions[tag] = (state, state["rev"])
        return found

    def xp_effects(self, tag):
        """Modifiers the mean experience of the wings gives (static modifiers air_wing_experience_*)."""
        d = self.d
        xp = self.xp.get(tag, 0.0)
        cap, top = d.get("AIR_WING_XP_TRAINING_MAX", 300.0), d.get("AIR_WING_XP_MAX", 1000.0)
        bonus, malus = xp_modifiers()
        if xp < cap:
            t = (1 - xp / cap) * max(0.0, 1 + self.mods(tag)["air_untrained_pilots_penalty_factor"])
            return {k: v * t for k, v in malus.items()}
        t = min(1.0, (xp - cap) / max(1.0, top - cap))
        return {k: v * t for k, v in bonus.items()}

    def pilot_loss(self, tag):
        """Experience that leaves with a pilot shot down."""
        return (self.d.get("AIR_WING_XP_LOSS_WHEN_KILLED", 300.0)
                * max(0.0, 1 + self.mods(tag)["air_wing_xp_loss_when_killed_factor"]))

    def efficiency(self, tag, role):
        """Factor on the mission efficiency from national modifiers and doctrines."""
        m = self.mods(tag)
        extra = {FIGHTER: m["air_superiority_efficiency"], CAS: m["air_cas_efficiency"]}.get(role, 0.0)
        return max(0.1, 1 + m["air_mission_efficiency"] + extra)

    def trained(self, tag, item, role, mission, s):
        """A copy of the statistics with experience, national modifiers and air doctrines applied."""
        m, x = self.mods(tag), self.xp_effects(tag)
        country = self.w.countries[tag]
        out = dict(s)
        out["air_attack"] *= max(0.1, 1 + x.get("air_attack_factor", 0.0) + m["air_attack_factor"])
        out["air_agility"] *= max(0.1, 1 + x.get("air_agility_factor", 0.0) + m["air_agility_factor"])
        out["air_defence"] *= max(0.1, 1 + m["air_defence_factor"])
        out["air_range"] *= max(0.1, 1 + m["air_range_factor"])
        if air_doctrine.category_of(item):
            for stat in air_doctrine.STATS:
                more = air_doctrine.unit_bonus(self.w, country, item, stat)
                if more and stat in out:
                    out[stat] *= max(0.0, 1 + more)
        night = x.get("air_night_penalty", 0.0) + m["air_night_penalty"]
        if mission == "strategic_bomber":
            out["air_bombing"] *= max(0.0, 1 + m["air_strategic_bomber_bombing_factor"])
            out["air_defence"] *= max(0.1, 1 + m["air_strategic_bomber_defence_factor"])
            night += m["air_strategic_bomber_night_penalty"]
        out["night"] = max(0.0, 1 + night)
        wing = air_aces.wing_type(item, role or role_of(item))
        if wing:
            out = air_aces.apply(self.w, tag, item, wing, country.air.get(item, 0.0), out)
        return out

    def redeploy(self, groups):
        """A wing that changes region loses efficiency and regains it by role (NAir); the first posting is free."""
        d = self.d
        penalty = d.get("EFFICIENCY_REGION_CHANGE_PENALTY_FACTOR", 0.9)
        now = {}
        for grp in groups:
            key = (grp["tag"], grp["item"])
            prev = self.eff.get(key)
            if prev is None or grp["n"] <= 0:
                e = 1.0
            else:
                n0, e0 = prev.get(grp["region"], (0.0, 1.0))
                stay = min(grp["n"], n0)
                e = (stay * e0 + (grp["n"] - stay) * (1 - penalty)) / grp["n"]
            grp["effect"] *= e
            gain = d.get(GAIN_KEY.get(grp["role"], ""), d.get("EFFICIENCY_REGION_CHANGE_DAILY_GAIN_DEFAULT", 1.0))
            now.setdefault(key, {})
            old = now[key].get(grp["region"], (0.0, 0.0))
            now[key][grp["region"]] = (old[0] + grp["n"], min(1.0, e + gain))
        for key, regions in self.eff.items():            # wings that stayed on the ground keep healing
            if key not in now:
                gain = d.get("EFFICIENCY_REGION_CHANGE_DAILY_GAIN_DEFAULT", 1.0)
                now[key] = {r: (n, min(1.0, e + gain)) for r, (n, e) in regions.items()}
        self.eff = now

    # ------------------------------------------------------------------ weather
    def region_weather(self, region):
        """Weather modifiers of a strategic region today: those of its central province."""
        weather = getattr(self.t, "weather", None)
        if weather is None or region not in self.land:
            return {}
        p = self._rep.get(region)
        if p is None:
            delta = self.xy[region] - self.centre[region]
            p = self._rep[region] = self.land[region][int(np.argmin(np.hypot(delta[:, 0], delta[:, 1])))]
        return weather.at(p)

    def weather_effects(self, groups):
        """Efficiency of the missions in today's weather; close support is left to the ground battles (war.py)."""
        extra = Counter()
        weight = Counter()
        for grp in groups:
            wx = grp["weather"] = self.region_weather(grp["region"])
            if grp["mission"] != "cas":
                grp["effect"] *= max(0.0, 1 + wx.get("air_mission_efficiency", 0.0)
                                     * max(0.0, 1 + self.mods(grp["tag"])["air_weather_penalty"]))
            extra[grp["tag"]] += grp["n"] * wx.get("air_accidents", 0.0)
            weight[grp["tag"]] += grp["n"]
        self._acc = {t: extra[t] / weight[t] for t in weight if weight[t] > 0}

    # ------------------------------------------------------------------ training, doctrines, healing
    def after_day(self, groups):
        """Experience of the wings, doctrines, and what heals overnight."""
        w, d = self.w, self.d
        cap, top = d.get("AIR_WING_XP_TRAINING_MAX", 300.0), d.get("AIR_WING_XP_MAX", 1000.0)
        field = d.get("FIELD_EXPERIENCE_FACTOR", 0.7)
        regions = {}
        for grp in groups:
            regions.setdefault(grp["region"], set()).add(grp["tag"])
        combat = Counter()
        ground = Counter()
        for grp in groups:
            if grp["n"] <= 0:
                continue
            foes = self.enemies.get(grp["tag"], set())
            if grp["role"] == FIGHTER and regions[grp["region"]] & foes:
                combat[grp["tag"]] += grp["n"]
            elif grp["role"] != FIGHTER:
                ground[grp["tag"]] += grp["n"]
        for tag in sorted(w.countries):
            country = w.countries[tag]
            stock = sum(country.air.values())
            before = self._stock.get(tag)
            self._stock[tag] = stock
            if stock < 1 or country.capitulated:
                continue
            if before is not None and stock > before + 1e-9 and tag in self.xp:
                self.xp[tag] *= before / stock                     # new aircraft arrive with no experience
            xp = self.xp.get(tag, 0.0)
            m = self.mods(tag)
            flown = sum(self.sorties.get(tag, {}).values())
            idle = max(0.0, 1 - flown / stock)
            train = d.get("AIR_WING_XP_TRAINING_MISSION_GAIN_DAILY", 7.0) * (1 + m["air_training_xp_gain_factor"])
            if xp < cap:
                xp = min(cap, xp + idle * train)
            mission = 1 + m["air_mission_xp_gain_factor"]
            xp += (combat[tag] * d.get("AIR_WING_XP_AIR_VS_AIR_COMBAT_GAIN", 0.8)
                   + ground[tag] * d.get("AIR_WING_XP_GROUND_MISSION_COMPLETED_GAIN", 0.28)) / stock * field * mission
            self.xp[tag] = max(0.0, min(top, xp))
            wings = idle * stock / d.get("AIR_WING_AVERAGE_SIZE", 100)
            peacetime_train_share = 0.12 if not w.enemies(tag) else 0.35
            country.xp["air"] += (wings * peacetime_train_share * train * d.get("AIR_WING_COUNTRY_XP_FROM_TRAINING_FACTOR", 0.003)
                                  * (1 + m["experience_gain_air_factor"]))
        air_doctrine.daily(w, {x["tag"] for x in groups if x["n"] > 0})
        for key in list(self.disrupt):
            self.disrupt[key] *= 1 - DISRUPTION_RECOVERY
            if self.disrupt[key] < 0.005:
                del self.disrupt[key]
        for i in list(self.rail):
            self.rail[i] -= RAIL_REPAIR
            if self.rail[i] <= 0:
                del self.rail[i]

    # ------------------------------------------------------------------ strikes on supply
    def logistics(self, groups, fronts):
        """Tactical bombers without a battle to support strike the supply of the enemy divisions of their region."""
        d = self.d
        smooth = d.get("AIR_WING_ATTACK_LOGISTICS_TRAIN_DAMAGE_DISRUPTION_SMOOTHING", 5.0)
        mitigation = d.get("AIR_WING_ATTACK_LOGISTICS_TRAIN_DAMAGE_DISRUPTION_MITIGATION", 6.0)
        biggest = d.get("AIR_WING_ATTACK_LOGISTICS_MAX_DISRUPTION_DAMAGE_TO_CONSIDER", 15.0)
        for grp in groups:
            if grp["mission"] != LOGISTICS or grp["n"] <= 0:
                continue
            victims = [t for t in sorted(self.enemies[grp["tag"]]) if fronts.get(t, {}).get(grp["region"])]
            if not victims:
                continue
            s = grp["s"]
            power = (grp["n"] * s["air_ground_attack"] * grp["effect"] * (1 - grp.get("spoil", 0.0))
                     * (1 - 0.5 * NIGHT_SHARE * s.get("night", 1.0)) / 10.0)
            if power <= 0:
                continue
            share = power / len(victims)
            direct = d.get("AIR_WING_ATTACK_LOGISTICS_DIRECT_DISRUPTION_DAMAGE_FACTOR", 0.01)
            states = [i for i, r in self.state_region.items()
                      if r == grp["region"] and self.w.states[i].controller in victims]
            for t in victims:
                key = (grp["region"], t)
                before = self.disrupt.get(key, 0.0)
                self.disrupt[key] = min(1.0, before + share * direct / biggest)
                self.struck[t] += share
                if states:
                    truck = share * d.get("AIR_WING_ATTACK_LOGISTICS_TRUCK_DAMAGE_FACTOR", 0.27)
                    train = (share * d.get("AIR_WING_ATTACK_LOGISTICS_TRAIN_DAMAGE_FACTOR", 0.04)
                             * smooth / (smooth + before * biggest * mitigation))
                    hurt = (truck * d.get("AIR_WING_ATTACK_LOGISTICS_INFRA_DAMAGE_SPILL_FACTOR", 0.0016)
                            + train * d.get("AIR_WING_ATTACK_LOGISTICS_RAILWAY_DAMAGE_SPILL_FACTOR", 0.006))
                    mine = [i for i in states if self.w.states[i].controller == t]
                    for i in mine:
                        self.rail[i] += hurt / len(mine)

    def rails_bombed(self, states, points):
        """Strategic bombers also hit the railways of the states they bomb (levels = points / building cost)."""
        body = self.w.c.buildings.get("infrastructure", [])
        cost = num(get(body, "base_cost"), 6000.0)
        for state in states:
            i = state.id
            self.rail[i] += points / max(1, len(states)) / cost

    def supply_factor(self, tag, p):
        """Share of the supply of province p that reaches the divisions of `tag` after the logistic strikes (1 = none).

        Hook for war.py `supply_ratio`: `ratio *= self.air.supply_factor(tag, p)`."""
        if not self.disrupt and not self.rail:
            return 1.0
        region = self.region_of.get(p)
        cut = min(self.d.get("AIR_WING_ATTACK_LOGISTICS_TRUCK_MAX_FACTOR", 0.3), self.disrupt.get((region, tag), 0.0))
        i = self.t.geo.state_of.get(p)
        hurt = self.rail.get(i, 0.0)
        if i is not None and hurt:
            hurt = min(RAIL_LOSS_CAP, hurt / max(1.0, self.w.states[i].buildings["infrastructure"]))
        return (1 - cut) * (1 - hurt)

    # ------------------------------------------------------------------ air supply, paradrops, raids
    def air_supply(self, tag, demand, commit=True):
        """Share (0 to 1) of `demand` (supply units a day) that the country's transport aircraft carry; burns fuel."""
        w, d = self.w, self.d
        country = w.countries[tag]
        planes = country.air.get(TRANSPORT, 0.0)
        scale = _define(w, "AIR_SUPPLY_CONVERSION_SCALE", 0.01)
        if planes < _define(w, "MIN_PLANE_COUNT_AIR_SUPPLY", 1) or demand <= 0 or scale <= 0:
            return 0.0
        used = min(planes, demand / scale)
        share = min(1.0, used * scale / demand)
        if commit:
            a = arsenal(w.c)
            burn = (a.raw(a.best_model(TRANSPORT, country.techs)).get("fuel_consumption", 0.2)
                    * used * d.get("FUEL_COST_MULT", 0.35) * 24)
            have = fuel.stock(w, country)
            share *= min(1.0, have / burn) if burn > 0 else 1.0
            country.fuel = max(0.0, have - burn)
            self.fuel_used[tag] = self.fuel_used.get(tag, 0.0) + min(have, burn)
        return share

    def deliver_supply(self, tag, deficits, geo, commit=True):
        """Deliver air supply to in-range shortfall provinces `{prov: missing}`; each plane used once."""
        w, d = self.w, self.d
        country = w.countries[tag]
        planes = country.air.get(TRANSPORT, 0.0)
        scale = _define(w, "AIR_SUPPLY_CONVERSION_SCALE", 0.01)
        if planes < _define(w, "MIN_PLANE_COUNT_AIR_SUPPLY", 1) or not deficits or scale <= 0:
            return {}
        bases = self.bases(tag)
        if not bases:
            return {}
        a = arsenal(w.c)
        raw = a.raw(a.best_model(TRANSPORT, country.techs))
        reach_px = raw.get("air_range", 1000.0) / geo.km_per_pixel
        in_range = {}
        for p, miss in deficits.items():
            if miss <= 0 or p not in geo.centre:
                continue
            px, py = geo.centre[p]
            for base, _ in bases:
                bx, by = geo.centre[base]
                dx = abs(px - bx)
                dx = min(dx, geo.width_pixels - dx)
                if dx * dx + (py - by) * (py - by) <= reach_px * reach_px:
                    in_range[p] = float(miss)
                    break
        total_missing = sum(in_range.values())
        if total_missing <= 0:
            return {}
        used = min(planes, total_missing / scale)
        delivered_total = used * scale
        if commit:
            burn = raw.get("fuel_consumption", 0.2) * used * d.get("FUEL_COST_MULT", 0.35) * 24
            have = fuel.stock(w, country)
            fuel_share = min(1.0, have / burn) if burn > 0 else 1.0
            country.fuel = max(0.0, have - burn)
            burnt = min(have, burn)
            self.supply_fuel_used[tag] = self.supply_fuel_used.get(tag, 0.0) + burnt
            self.fuel_used[tag] = self.fuel_used.get(tag, 0.0) + burnt
            delivered_total *= fuel_share
        if delivered_total <= 0:
            return {}
        delivered = {p: min(miss, delivered_total * (miss / total_missing)) for p, miss in in_range.items()}
        self.air_supplied[tag] += sum(delivered.values())
        return delivered

    def superiority_ratio(self, tag, region):
        """Share of the superiority of a region held by `tag` and its allies (1 when nobody contests the sky)."""
        side = self.superiority.get(region, {})
        enemies = self.enemies.get(tag) or self.w.enemies(tag)
        friends = {tag} | self.w.allies(tag)
        mine = sum(v for t, v in side.items() if t in friends)
        theirs = sum(v for t, v in side.items() if t in enemies)
        return mine / (mine + theirs) if mine + theirs > 0 else 1.0

    def paradrop(self, tag, region, divisions=1):
        """(possible, reason): transport aircraft, 70 % of the air superiority, a base in range."""
        w = self.w
        country = w.countries[tag]
        n = country.air.get(TRANSPORT, 0.0)
        need = max(_define(w, "MIN_PLANE_COUNT_PARADROP", 50),
                   divisions * _define(w, "BASE_UNIT_WEIGHT_IN_TRANSPORT_PLANES", 45.0))
        if n < need:
            return False, "transports"
        if self.superiority_ratio(tag, region) < _define(w, "PARADROP_AIR_SUPERIORITY_RATIO", 0.7):
            return False, "superiority"
        a = arsenal(w.c)
        reach = a.raw(a.best_model(TRANSPORT, country.techs)).get("air_range", 1000.0)
        if region not in self.land or not self.reach(self.bases(tag), region, reach):
            return False, "range"
        return True, "ok"

    def raid_values(self, tag, region=None, **extra):
        """Backing properties of the raid success formulas for the aircraft of `tag`."""
        w = self.w
        country = w.countries[tag]
        out = dict(experience=self.xp.get(tag, 0.0) / self.d.get("AIR_WING_XP_MAX", 1000.0), organisation=100.0,
                   strength=1.0, prep_time=1.0)
        best = max(((n, i) for i, n in country.air.items() if role_of(i) and n > 0), default=None)
        if best:
            role = role_of(best[1])
            s = self.trained(tag, best[1], role, MISSION[role], self.stats(tag, best[1])[MISSION[role]])
            out.update(air_agility=s["air_agility"], air_defence=s["air_defence"], reliability=s["reliability"])
        out["air_superiority"] = self.superiority_ratio(tag, region) if region is not None else 0.0
        out.update(extra)
        return out

    def raid_chance(self, tag, kind, region=None, **extra):
        """(success, critical) probabilities of one raid type (common/raids success_factors)."""
        raid = raid_types()[kind]
        values_ = self.raid_values(tag, region, **extra)
        return raid.chance("success", values_), raid.chance("critical", values_)

    def raid_can_launch(self, tag, kind, target, region=None):
        """(possible, reason) for a raid of `tag` against the country `target`, from the files' conditions."""
        from .script import Ctx, check
        w = self.w
        raid = raid_types().get(kind)
        if raid is None:
            return False, "unknown"
        ctx = Ctx(w, tag, froms=(target,))
        category = raid_categories().get(raid.category, [])
        for name, block in (("category", get(category, "available", [])), ("allowed", raid.allowed),
                            ("available", raid.available), ("launchable", raid.launchable)):
            if block and check(ctx, block) is not True:
                return False, name
        country = w.countries[tag]
        for item, need in raid.essential.items():
            if country.air.get(item, 0.0) < need:
                return False, "essential"
        if raid.requirements and not any(self._meets(country, r) for r in raid.requirements):
            return False, "units"
        if raid.category.startswith("paratrooper") and region is not None:
            if self.superiority_ratio(tag, region) < _define(w, "PARADROP_AIR_SUPERIORITY_RATIO", 0.7):
                return False, "superiority"
        return True, "ok"

    @staticmethod
    def _meets(country, requirement):
        for types, least in requirement["equipment"]:
            have = sum(n for i, n in country.air.items() if air_doctrine.TYPES.get(i, ("",))[0] in types)
            if have < least:
                return False
        for battalion, least in requirement["battalions"].items():
            if not any(country.templates[d["template"]]["battalions"].count(battalion) >= least
                       for d in country.divisions if d["template"] in country.templates):
                return False
        return True


# ------------------------------------------------------------------ module level
_XP = []


def xp_modifiers():
    """(bonus at the highest experience, malus at none): static modifiers air_wing_experience_*."""
    if not _XP:
        found = {}
        for _, root in each("common", "modifiers", "00_static_modifiers.txt"):
            for name, body in items(root):
                if name in ("air_wing_experience_bonus_max", "air_wing_experience_malus_min"):
                    found[name] = numbers(body)
        _XP.append((found.get("air_wing_experience_bonus_max", {}), found.get("air_wing_experience_malus_min", {})))
    return _XP[0]


def _define(w, key, default):
    for space in ("NAir", "NCountry", "NMilitary"):
        found = w.c.defines.get(space, {}).get(key)
        if found is not None:
            return found
    return default


_HULL_HP = {}


def hull_strength():
    """hull -> structural points (max_strength of the hull or of its archetype)."""
    if not _HULL_HP:
        raw = {}
        folder = g.path("common", "units", "equipment")
        for f in sorted(os.listdir(folder)):
            if f.startswith("ship_hull_") and f.endswith(".txt"):
                for k, b in items(get(parse_file(os.path.join(folder, f)), "equipments", [])):
                    if isinstance(b, list):
                        raw[k] = b
        for k, b in raw.items():
            arch = raw.get(get(b, "archetype"), [])
            _HULL_HP[k] = num(get(b, "max_strength", get(arch, "max_strength", 0)))
    return _HULL_HP


def naval_strikes(w, tag, air=None, days=7.0, reach=1.0, enemies=None, apply=False):
    """Hulls and convoys the naval bombers (torpedo bombers) of `tag` sink in `days` days; nothing in navy.py changes.

    Returns dict(planes, engaged, hits, damage, planes_lost, hulls, convoys, victims): `hulls` (hull -> ships) and
    `convoys` are the totals, `victims` splits them by country (hulls, convoys); the caller takes them off the
    fleets and `equipment['convoy']`. `reach` is the share of the enemy ships within range of the bases (1 =
    all). With `apply` and an AirWar the aircraft lost are taken off the stock."""
    d = w.c.defines["NAir"]
    country = w.countries[tag]
    n = country.air.get(NAVAL_BOMBER, 0.0)
    out = dict(planes=n, engaged=0.0, hits=0.0, damage=0.0, planes_lost=0.0, hulls=Counter(), convoys=0.0, victims={})
    foes = w.enemies(tag) if enemies is None else set(enemies)
    allowed = air_aces.orders(w, tag).get("naval_targets")        # player order: which enemies the wings may strike
    if allowed is not None:
        foes = set(foes) & set(allowed)
    if n < 1 or not foes or reach <= 0:
        return out
    s = plane(w, country, NAVAL_BOMBER, "naval_bomber")
    if air is not None:
        s = air.trained(tag, NAVAL_BOMBER, None, "naval_bomber", s)
    hp = hull_strength()
    arch = _navy_hulls().stat
    convoy_hp = 60.0                                   # max_strength of the convoy in convoys.txt
    targets = []                                       # (country, hull or None, count, points)
    for t in sorted(foes):
        c = w.countries.get(t)
        if c is None:
            continue
        for hull, count in c.fleet.items():
            if count > 0 and hp.get(hull, 0) > 0 and arch.get(hull, (0, 0, hull))[2] != "ship_hull_submarine":
                targets.append((t, hull, count, count * hp[hull]))
        if c.equipment["convoy"] > 0:
            targets.append((t, None, c.equipment["convoy"], c.equipment["convoy"] * convoy_hp))
    total = sum(x[3] for x in targets)
    if total <= 0:
        return out
    cap = max(d.get("NAVAL_COMBAT_EXTERNAL_PLANES_MIN_CAP", 20), d.get("NAVAL_COMBAT_EXTERNAL_PLANES_JOIN_RATIO", 0.05) * total)
    engaged = min(n * reach, cap)
    chance = min(1.0, s["naval_strike_targetting"] * d.get("NAVAL_STRIKE_TARGETTING_TO_AMOUNT", 0.3) / 10.0)
    hits = engaged * SORTIES * days * chance
    damage = hits * s["naval_strike_attack"] * d.get("NAVAL_STRIKE_DAMAGE_TO_STR", 1.0)
    spill = d.get("CONVOY_SINKING_SPILLOVER", 0.5)
    for t, hull, count, points in targets:
        share = damage * points / total
        v = out["victims"].setdefault(t, dict(hulls=Counter(), convoys=0.0))
        if hull is None:
            sunk = min(count, share / convoy_hp * spill)
            v["convoys"] += sunk
            out["convoys"] += sunk
        else:
            sunk = min(count, share / hp[hull])
            v["hulls"][hull] += sunk
            out["hulls"][hull] += sunk
    ships = sum(x[2] for x in targets if x[1] is not None)
    guard = ships / (ships + engaged / 10.0) if ships else 0.0
    chance_hit = d.get("ANTI_AIR_PLANE_DAMAGE_CHANCE", 0.1) * guard
    downed = max(1.0, 0.5 * d.get("ANTI_AIR_PLANE_DAMAGE_FACTOR", 0.8) * guard * engaged / max(1.0, s["air_defence"]))
    lost = min(engaged, chance_hit * downed * SORTIES * days)
    out.update(engaged=engaged, hits=hits, damage=damage, planes_lost=lost)
    if apply and air is not None:
        air.lose(tag, NAVAL_BOMBER, lost)
    return out


# ------------------------------------------------------------------ raids of common/raids
RAID_FILES = ("air_raids.txt", "air_raids_custom.txt", "paratrooper_raids.txt", "paratrooper_raids_custom.txt")


class Raid:
    def __init__(self, kind, body):
        self.kind = kind
        self.category = get(body, "category", "")
        self.command_power = num(get(body, "command_power"), 0.0)
        self.days = num(get(body, "days_to_prepare"), 30.0)
        self.allowed = get(body, "allowed", [])
        self.available = get(body, "available", [])
        self.launchable = get(body, "launchable", [])
        self.essential = numbers(get(body, "essential_equipment", []))
        self.requirements = []
        for _, block in items(body, "unit_requirements"):
            eq = []
            for _, e in items(block, "equipment"):
                eq.append((set(values(get(e, "type", []))), num(get(get(e, "amount", []), "min"), 0.0)))
            battalions = {k: num(get(v, "min"), 0.0) for k, v in items(get(block, "battalion_types", []))
                          if isinstance(v, list)}
            self.requirements.append(dict(equipment=eq, battalions=battalions))
        self.formulas = {}
        for name, block in items(get(body, "success_factors", [])):
            if isinstance(block, list):
                self.formulas[name] = (num(get(block, "base"), 0.0),
                                       {k: numbers(v) for k, v in items(block) if isinstance(v, list)})
        self.levels = {k: v for k, v in items(get(body, "success_levels", [])) if isinstance(v, list)}

    def chance(self, name, values_):
        """Probability from a formula: the base plus each modifier, linear from start_weight to weight."""
        base, mods = self.formulas.get(name, (0.0, {}))
        total = base
        for key, m in mods.items():
            x = values_.get(key, 0.0)
            ref = m.get("reference", 1.0)
            start = m.get("start_reference", 0.0)
            t = max(0.0, min(1.0, (x - start) / (ref - start))) if ref != start else 1.0
            first = m.get("start_weight", 0.0)
            total += first + (m.get("weight", 0.0) - first) * t
        return max(0.0, min(1.0, total))

    def plane_loss(self, level):
        """Aircraft lost at an outcome (`raid_damage_units = { plane_loss = N }` of actor_effects)."""
        for _, effect in items(get(self.levels.get(level, []), "actor_effects", [])):
            if isinstance(effect, list) and get(effect, "plane_loss") is not None:
                return num(get(effect, "plane_loss"), 0.0)
        return 0.0


_RAIDS, _CATEGORIES = {}, {}


def raid_types():
    if not _RAIDS:
        for name in RAID_FILES:
            for _, root in each("common", "raids", name):
                for kind, body in items(get(root, "types", [])):
                    if isinstance(body, list):
                        _RAIDS[kind] = Raid(kind, body)
    return _RAIDS


def raid_categories():
    if not _CATEGORIES:
        for _, root in each("common", "raids", "categories", "*.txt"):
            for name, body in items(get(root, "categories", [])):
                if isinstance(body, list):
                    _CATEGORIES[name] = body
    return _CATEGORIES
