"""Land war on the province map: positions, supply, orders, battles, retreats, capitulation.

Divisions are the ones of forces.py; this module gives them a place, organisation and strength.
Rules read from the files are combined with reconstructed formulas and operational heuristics,
documented in ASSUMPTIONS. Weather, generals, occupation, air and naval transport are connected;
their presence does not imply a complete or externally validated model.
"""
import random
import datetime as dt
import math
from collections import Counter, deque

import numpy as np
from scipy.optimize import linear_sum_assignment

from clausewitz import items, get, values

from . import calibration, combat, fuel, supply
from .sea import sea
from .arsenal import arsenal, num
from .forces import designs_for
from .geography import geography
from .air import AirWar
from .modifiers import total, war_support
from . import doctrine, tactics, generals, national, occupation, navy, psi, subjects
from .script import Ctx, check
from .weather import Weather

ASSUMPTIONS = [
    "débarquements : un pays en guerre dont les convois sont sûrs à LANDING_SAFETY ou plus envoie chaque semaine "
    "jusqu'à LANDINGS divisions disponibles sur des côtes ennemies sans défenseur (points de victoire d'abord, "
    "puis proximité) ; la division prend la province à l'arrivée si elle est restée vide",
    "débarquement sur une côte défendue : un plan par pays (NAVAL_INVASION_PLAN_CAP), prêt après NAVAL_INVASION_PREPARE_DAYS, "
    "au plus BASE_NAVAL_INVASION_DIVISION_CAP divisions, seulement si la flotte de surface amie pèse au moins la moitié "
    "du total avec celle des ennemis et si l'essai d'un jour de combat (mêmes formules) est favorable ; le jour de l'arrivée "
    "le combat d'un jour applique AMPHIBIOUS_LANDING_PENALTY, la modification `amphibious` du bataillon, le coefficient "
    "d'attaque et de défense AMPHIBIOUS_INVADE_* pris à mi-chemin entre ses bornes basse et haute (le jeu l'interpole "
    "selon l'avancement de l'invasion, non simulé), les forts côtiers comme des forts terrestres ; le bonus de plan "
    "est celui accumulé pendant la préparation (NAVAL_INVASION_PLANNING_BONUS_GAIN, plafonné à PLANNING_MAX) ; "
    "l'attaque réussit si plus aucun défenseur n'est dans la province à la fin du jour, sinon les divisions rentrent "
    "au port d'embarquement (pas de combat de plusieurs jours, pas de soutien naval ni de bombardement côtier)",
    "plans de bataille : la province visée à chaque jour est classée par rapport de force x (1 + OBJECTIVE_WEIGHT x valeur), "
    "valeur = attrait des points de victoire (distance en provinces jusqu'au plus proche, borné à OBJECTIVE_DEPTH, "
    "poids du point de victoire) + poche coupée (provinces ennemies privées de leur capitale si la cible tombe, "
    "bornées à CUT_LOOKAHEAD) ; la division la plus rapide en carburant exploite une province vide",
    "encerclement : un ensemble de provinces tenues par un camp, sans accès à sa capitale ni à un port, d'au plus "
    "POCKET_MAX provinces et touchant l'ennemi, est une poche : ses divisions subissent ENCIRCLED_PENALTY et ne "
    "reçoivent que le ravitaillement que le réseau leur donne (aucun hors capitale)",
    "chars : bonus et malus de terrain de chaque bataillon (`attack`, `defence`, `movement` par terrain, `river`, "
    "`amphibious` des fichiers d'unités) moyennés sur les bataillons de ligne de la division ; la vitesse du fleuve "
    "(RIVER_CROSSING_SPEED_PENALTY) s'applique à toutes les marches ; la largeur : au plus deux fois la largeur "
    "de la province en divisions engagées, le reste reste libre (surlargeur de combat.day)",
    "déploiement : chaque division reçoit un poste à une frontière terrestre, en paix comme en guerre ; "
    "menace d'un voisin : ennemi ou attendu 1 ; garant d'un de mes voisins et ses alliés 0,7 ; autre idéologie "
    "0,35 ; même idéologie ou pacte 0,1 (en guerre, les voisins hors guerre comptent cinq fois moins) ; "
    "répartition au prorata de menace x (1 + divisions de l'ennemi à côté)",
    "attaque : une province est attaquée si un jour de ce combat, joué sur des copies avec les mêmes formules, "
    "casse la défense ou lui coûte au moins une fois (l'agresseur) ou 1,9 fois (les autres) l'organisation que "
    "perd l'attaque ; pas d'essai sous 15 % de la puissance de la défense",
    "une division sur chaque province de frontière avant d'en mettre une deuxième ; la dernière d'une "
    "province au contact de l'ennemi ne la quitte pas pour un autre poste",
    "une case vide face à l'ennemi prend aussitôt une division d'une case voisine qui en a au moins deux",
    "après un combat, deux divisions au plus avancent dans la province prise, et la dernière d'une province "
    "encore au contact de l'ennemi n'en part pas",
    "au plus 6 divisions par province de frontière et 3 par province en réserve derrière elle ; aucune dans "
    "une zone démilitarisée ; les divisions sans chemin terrestre vers une frontière restent où elles sont",
    "avant une guerre, le pays qui a un but de guerre, sa cible et ceux qui la défendraient (garants, alliés) "
    "déploient leurs divisions aux frontières correspondantes",
    "mouvement : vitesse du bataillon le plus lent, divisée par le coût du terrain ; loin du front, "
    "redéploiement stratégique à la vitesse ferroviaire",
    "après un combat gagné, la province n'est prise qu'une fois la distance parcourue (au tiers de la "
    "vitesse pendant le combat)",
    "récupération : default_morale x 24 d'organisation par jour ; effectifs repris à 5 % par jour hors combat",
    "ravitaillement insuffisant : pénalités des fichiers au prorata du manque, après 3 jours ; sous 35 % "
    "de ravitaillement, perte quotidienne de 1 % de force au plus",
    "préparation (bonus de plan) : +2 % par jour au front sans combattre pour l'agresseur, 30 % au plus",
    "capitulation : points de victoire tenus par l'ennemi au-delà de BASE_SURRENDER_LIMIT et des "
    "modificateurs ; tout le territoire passe au vainqueur ; la paix suit quand un camp n'a plus personne",
    "pas de renforts envoyés chez un allié outre-mer sans front propre",
    "aviation dans la décision d'attaque : l'essai d'un jour compte l'appui aérien disponible (sans le consommer) et "
    "la supériorité locale (pression de `air.pressure`) comme le combat réel",
]

PRE_FILTER = 0.15
BEACH_HEAD = 3                # ASSUMED: divisions sent together to one undefended coast
LANDINGS = 6                  # divisions an aggressor may put ashore per week
LANDING_SAFETY = 0.6          # convoy safety (hence naval balance) needed to attempt a landing                   # ASSUMED: below this share of the defence's power, no trial is even run
EXCHANGE = {True: 1.0, False: 1.9}  # ASSUMED: org lost by the defence / org lost by the attack that makes an attack worth it
FORT = -0.15
EXECUTION = {"careful": 1.5, "balanced": 1.0, "rush": 0.6, "rush_weak": 0.6}     # ASSUMED: exchange asked by each execution_type
FRONT_CAP, REAR_CAP = 6, 3          # ASSUMED: divisions the conduct puts in one province
ADVANCE_CAP = 2                     # ASSUMED: divisions that move into a province just taken, per day
PORT_LEVEL_DEFAULT = 1
OBJECTIVE_WEIGHT = 1.0        # ASSUMED: weight of the objective value against the force ratio
OBJECTIVE_DEPTH = 12          # ASSUMED: provinces over which a victory point draws the attack
CUT_LOOKAHEAD = 40            # ASSUMED: largest pocket looked for when a province is chosen
POCKET_MAX = 60               # ASSUMED: largest cut-off area that counts as encircled
WIDTHS = 2.0                  # ASSUMED: provinces' width the attackers sent to one target may fill (front and reserves)
NAVAL_EDGE = 0.5              # ASSUMED: share of the surface power of both sides a landing on a defended coast needs


_AREAS = {}


def ai_areas():
    """name -> strategic regions, from common/ai_areas."""
    if not _AREAS:
        import glob
        import os
        import gamedata
        from .content import load
        for path in sorted(glob.glob(os.path.join(os.path.dirname(gamedata.path("common", "ai_areas", "default.txt")), "*.txt"))):
            for _, block in items(load(path), "areas"):
                for name, body in items(block):
                    _AREAS[name] = {int(x) for _, b in items(body, "strategic_regions") for x in values(b) if str(x).isdigit()}
    return _AREAS


def speed_of(w, template, designs, doctrines=None):
    """km/h of the slowest line battalion."""
    a = arsenal(w.c)
    slowest = None
    for name in template["battalions"]:
        unit = a.units.get(name)
        if unit is None:
            continue
        speeds = [designs[i]["stats"]["maximum_speed"] for _, block in items(unit, "need") for i, _ in items(block)]
        base = max(speeds, default=0.0) or 4.0
        value = base * (1 + num(get(unit, "maximum_speed", 0)))
        if doctrines is not None:
            value *= max(0.1, 1 + doctrines.for_unit(name, unit).get("maximum_speed", 0.0) + doctrines.mods["army_speed_factor"]
                         + (doctrines.mods["army_armor_speed_factor"] if "category_all_armor" in values(get(unit, "categories", [])) else 0.0))
        slowest = value if slowest is None else min(slowest, value)
    return slowest or 4.0


def terrain_modifiers(w, template, geo, bonus=None):
    """{terrain: {"attack", "defence", "movement"}}: what the files give each line battalion on that ground, averaged,
    plus what the support companies give (in full) and what the technologies add (national.Units)."""
    units = arsenal(w.c).units
    names = [n for n in template["battalions"] if n in units]
    known = set(geo.categories) | {"river", "amphibious", "fort"}
    out = {}
    for n in names:
        for key, _, block in units[n]:
            if key in known and isinstance(block, list):
                row = out.setdefault(key, dict.fromkeys(("attack", "defence", "movement"), 0.0))
                for field in row:
                    try:
                        row[field] += float(get(block, field, 0) or 0) / len(names)
                    except (TypeError, ValueError):
                        pass
    companies = [n for n in template["support"] if n in units]
    for n in companies:
        for key, _, block in units[n]:
            if key in known and isinstance(block, list):
                row = out.setdefault(key, dict.fromkeys(("attack", "defence", "movement"), 0.0))
                for field in row:
                    row[field] += num(get(block, field, 0))
    if bonus is not None:
        for group, share in ((names, 1 / max(1, len(names))), (companies, 1.0)):
            for n in group:
                for key, fields in bonus.for_ground(n, units[n]).items():
                    if key in known:
                        row = out.setdefault(key, dict.fromkeys(("attack", "defence", "movement"), 0.0))
                        for field in row:
                            row[field] += share * fields.get(field, 0.0)
    return out


def recovery_of(w, template, doctrines=None):
    a = arsenal(w.c)
    found = [num(get(a.units[n], "default_morale", 0.3), 0.3) * (1 + (doctrines.for_unit(n, a.units[n]).get("default_morale", 0.0)
                                                                   if doctrines is not None else 0.0))
              for n in template["battalions"] + template["support"] if n in a.units]
    out = sum(found) / len(found) if found else 0.3
    if doctrines is not None:
        out = max(0.0, (out + doctrines.mods["army_morale"]) * (1 + doctrines.mods["army_morale_factor"] + doctrines.mods["army_org_regain"]))
    return out


class Theatre:
    def __init__(self, w, on_capitulation=lambda tag, victor: None):
        self.w = w
        self.on_capitulation = on_capitulation
        from .effects_economy import local_geography
        self.geo = local_geography(w)           # the shared map plus this world's railways
        self.sea = sea(w.c, self.geo)
        from . import psi as _psi
        self.d = _psi.defines(w, "NSupply")
        self.convoy_per_supply = w.c.defines["NCountry"]["SUPPLY_CONVOY_FACTOR"]
        self.military = _psi.defines(w, "NMilitary")
        self.constants = combat.constants(w)
        # numba keeps its own generator outside the pickled world: reseed it before every fight from a stream we own
        self._combat_rng = random.Random(w.settings.seed % (2 ** 31))
        self.held = {}                       # province -> tag, where it differs from its state
        self._stats = {}                     # (tag, template) -> statistics, refreshed weekly
        self._teams = {}                     # tag -> levels of its commanders, refreshed weekly
        self.ratios = {}                     # (coalition, province) -> supply ratio
        self.supply_log = {}                 # coalition -> (demand, delivered)
        self.casualties = Counter()          # tag -> men lost
        self.battles = 0
        self.tactic_effect = [0.0, 0.0, 0]    # sum of the attackers' and defenders' damage changes, battles counted
        self.planned = set()                 # countries that already have posts
        self.ai = None                       # set by the engine: read for the air priorities
        self.air_priorities = {}
        self.air = AirWar(self)
        self.weather = Weather(self)
        navy.load(w)
        self.war_start_vp = {}
        self.ctrl = {}
        self._ctrl_rev = -1
        self._borders_cache = None
        self._borders_dirty = True
        self.pockets = {}                    # coalition -> provinces cut off from its capitals
        self.invasions = {}                  # tag -> {"to": province, "ready": date} of its assault plan
        self.orders_of_battle = {}           # tag -> [(target province, value)] chosen today
        self._goals = {}

    # ------------------------------------------------------------------ who holds what
    def controller(self, p):
        return self.held.get(p) or self.w.states[self.geo.state_of[p]].controller

    def _control_map(self):
        states = self.w.states
        state_of = self.geo.state_of
        rev = getattr(self.w, "ctrl_rev", 0)
        if self.ctrl and getattr(self, "_ctrl_rev", -1) == rev:
            if not self.held:
                return
            changed = False
            for p, tag in list(self.held.items()):
                st = states[state_of[p]]
                owner = st.owner
                if owner != tag and not self.w.at_war(owner, tag) and not self.w.countries[owner].capitulated:
                    del self.held[p]
                    self.ctrl[p] = st.controller
                    changed = True
            if changed:
                self._borders_dirty = True
                self._map_rev = getattr(self, "_map_rev", 0) + 1
            return
        self.ctrl = {p: states[state_of[p]].controller for p in self.geo.land}
        for p, tag in list(self.held.items()):
            owner = states[state_of[p]].owner
            if owner != tag and not self.w.at_war(owner, tag) and not self.w.countries[owner].capitulated:
                del self.held[p]             # the war that gave it is over
            else:
                self.ctrl[p] = tag
        self._ctrl_rev = rev
        self._borders_dirty = True
        self._map_rev = getattr(self, "_map_rev", 0) + 1

    def take(self, p, tag):
        w = self.w
        loser = self.ctrl.get(p)
        self.held[p] = tag
        self.ctrl[p] = tag
        if loser != tag:
            self._map_rev = getattr(self, "_map_rev", 0) + 1
        cache = getattr(self, "_borders_cache", None)
        if cache is not None and not getattr(self, "_borders_dirty", True):
            if loser != tag:
                if loser in cache:
                    cache[loser].pop(p, None)
                near_p = self.geo.near.get(p, ())
                ctrl = self.ctrl
                p_others = {q for q in near_p if ctrl.get(q) != tag}
                if p_others:
                    cache.setdefault(tag, {})[p] = p_others
                elif tag in cache:
                    cache[tag].pop(p, None)
                for q in near_p:
                    holder = ctrl.get(q)
                    if holder == tag:
                        s = cache.get(holder, {}).get(q)
                        if s is not None:
                            s.discard(p)
                            if not s:
                                cache[holder].pop(q, None)
                    else:
                        cache.setdefault(holder, {}).setdefault(q, set()).add(p)
        else:
            self._borders_dirty = True
        state = w.states[self.geo.state_of[p]]
        land = [q for q in state.provinces if q in self.geo.land]
        if all(self.ctrl[q] == tag for q in land):
            w.set_controller(state, tag)
            for q in land:
                self.held.pop(q, None)
            w.log(tag, "war", "state_taken", str(state.id), loser or "")
        elif p in state.victory_points:
            w.log(tag, "war", "city_taken", str(p), loser or "")

    def friends(self, tag):
        """Countries whose territory this one may use."""
        w = self.w
        country = w.countries[tag]
        out = {tag} | country.access
        faction = w.faction_of(tag)
        if faction:
            out |= set(faction.members)
        if country.overlord:
            out.add(country.overlord)
        out |= {t for t, c in w.countries.items() if c.overlord == tag}
        return out - w.enemies(tag)

    def coalition(self, tag):
        faction = self.w.faction_of(tag)
        if faction:
            return frozenset(faction.members)
        overlord = self.w.countries[tag].overlord
        return frozenset((tag, overlord)) if overlord else frozenset((tag,))

    # ------------------------------------------------------------------ divisions
    def home(self, country):
        state = self.w.states.get(country.capital)
        if state is None or state.controller != country.tag:
            owned = sorted(self.w.owned[country.tag] & self.w.controlled[country.tag])
            if not owned:
                return None
            state = max((self.w.states[i] for i in owned), key=lambda s: sum(s.victory_points.values()))
        land = [p for p in state.provinces if p in self.geo.land]
        if not land:
            return None
        return max(land, key=lambda p: (state.victory_points.get(p, 0), -p))

    def prepare(self, country):
        """Give every division its place and condition."""
        home = None
        for d in country.divisions:
            if "org" not in d:
                d.update(org=1.0, str=1.0, dug=0, plan=0.0, step=None, moved=0.0, lack=0.0, unsupplied=0,
                         fighting=False)
            if d["province"] not in self.geo.land and not d.get("sea"):
                home = home or self.home(country)
                d["province"] = home

    def stats(self, country, name):
        template = country.templates[name]
        obsolete = sum(1 for v in country.variants.values() if not v.get("obsolete"))
        key = (country.tag, name, id(template), country.doctrine["rev"], len(country.techs),
               len(country.variants), obsolete, len(country.licenses), len(country.equipment_bonuses),
               national.land(self.w, country)["key"])
        hit = self._stats.get(key)              # the template is kept with its stats: an edited
        found = hit[1] if isinstance(hit, tuple) and hit[0] is template else None   # template may reuse the id
        if found is None:
            designs = designs_for(self.w, country, template)
            doctrines = doctrine.effects(self.w, country)
            units = national.Units(self.w, country, doctrines)
            bonus = national.with_support(self.w, template, units)
            company = national.company_effects(self.w, template, bonus)
            mods = units.mods
            found = arsenal(self.w.c).combat(template, designs, lambda name, unit: bonus.get(name) or units.for_unit(name, unit))
            found["org"] = max(1.0, (found["org"] + mods["army_org"]) * (1 + mods["army_org_factor"]))
            found["hp"] *= 1 + mods["army_strength_factor"]
            found["fuel"] *= max(0.1, 1 + company["fuel_consumption_factor"] + mods["army_fuel_consumption_factor"])
            found["tracks"] = self.tracks_of(template, doctrines)
            found["company"] = company
            found["reliability"] = {i: min(1.0, x["stats"]["reliability"] * (1 + company["reliability_factor"])) for i, x in designs.items()}
            found.update(width=template["width"] or 2.0,
                         supply=(template["supply"] or 0.1) * max(0.1, 1 + company["supply_consumption_factor"] + mods["supply_consumption_factor"]),
                         speed=speed_of(self.w, template, designs, units),
                         recovery=recovery_of(self.w, template, units),
                         terrain=terrain_modifiers(self.w, template, self.geo, units),
                         manpower=template["manpower"], need=template["need"],
                         gear_value={i: n * max(0.1, float(designs[i]["stats"].get("build_cost_ic", 1.0) or 1.0)) if i in designs else n
                                     for i, n in template["need"].items()},
                         weight=sum(float(get(arsenal(self.w.c).units.get(n, []), "weight", 0) or 0)
                                    for n in template["battalions"] + template["support"]))
            self._stats[key] = (template, found)
        return found

    def team(self, tag):
        found = self._teams.get(tag)
        if found is None:
            found = self._teams[tag] = generals.team(self.w, self.w.countries[tag])
        return found

    def tracks_of(self, template, doctrines):
        """Share of a division's battalions that count for the mastery of each land doctrine track."""
        d = doctrine.doctrines(self.w.c)
        units = arsenal(self.w.c).units
        names = [n for n in template["battalions"] + template["support"] if n in units]
        out = {}
        for track, (categories, subunits, _) in d.members.items():
            hits = sum(1 for n in names if n in subunits or categories & set(values(get(units[n], "categories", []))))
            if hits and names:
                out[track] = hits / len(names)
        return out

    @staticmethod
    def fill(d, s):
        need = s["need"]
        if not need:
            return 1.0
        value = s.get("gear_value")                  # each item weighs its production cost (ASSUMED), not one per type
        if not value:
            return sum(min(1.0, d["held"].get(i, 0.0) / n) for i, n in need.items()) / len(need)
        return sum(min(1.0, d["held"].get(i, 0.0) / n) * value[i] for i, n in need.items()) / sum(value.values())

    def power(self, tag, d, attacking):
        s = self.stats(self.w.countries[tag], d["template"])
        return min(d["str"], self.fill(d, s)) * max(d["org"], 0.0) * (
            s["soft_attack"] + s["hard_attack"] + s["breakthrough" if attacking else "defense"])

    def destroy(self, tag, d, returned=0.0):
        country = self.w.countries[tag]
        s = self.stats(country, d["template"])
        self.casualties[tag] += s["manpower"] * d["str"] * (1 - returned)
        country.casualties += s["manpower"] * d["str"] * (1 - returned) * calibration.get(self.w, "pocket_loss_scale")
        country.losses["pocket"] += s["manpower"] * d["str"] * (1 - returned)
        country.divisions.remove(d)

    # ------------------------------------------------------------------ the day
    def active(self):
        """Countries at war, and those preparing one: tag -> set of enemies (real or expected)."""
        w = self.w
        out = {}
        for pair in w.wars:
            a, b = sorted(pair)
            if w.exists(a) and w.exists(b):
                out.setdefault(a, set()).add(b)
                out.setdefault(b, set()).add(a)
        for tag, country in w.countries.items():
            if not country.wargoals or not w.owned[tag]:
                continue
            for target in country.wargoals:
                if w.exists(target) and target not in out.get(tag, ()):
                    # its guarantors and allies would come too: their borders are guarded as well
                    for other in w.defenders_of(target, tag):
                        if w.exists(other):
                            out.setdefault(tag, set()).add(other)
                            out.setdefault(other, set()).add(tag)
        return {t: e for t, e in out.items() if not w.countries[t].capitulated}

    def day(self):
        w = self.w
        active = self.active()
        if w.date.toordinal() % 7 == 0:
            self._teams.clear()
        self.weather.day()
        self._control_map()
        self.disembark()
        where = {}                            # province -> [(tag, division)]
        for tag in sorted(w.countries):
            country = w.countries[tag]
            if country.divisions and (w.owned[tag] or tag in active):
                self.prepare(country)
                for d in country.divisions:
                    d["fighting"] = d["marching"] = False
                    if d["province"] is not None:
                        where.setdefault(d["province"], []).append((tag, d))
        fighters = {t: e for t, e in active.items() if any(w.at_war(t, x) for x in e)}
        if w.date.toordinal() % 3 == 0 or not self.ratios:
            self.supply_all(fighters, where)
        self.find_pockets(fighters)
        borders = self.borders()
        self.air.day(active, borders, where)
        if w.date.toordinal() % 7 == 3:
            self.reinforce_overseas(borders, where)
        if w.date.toordinal() % 7 == 5:
            self.amphibious(borders, where)
        self.orders(active, borders, where)
        self.attacks(fighters, borders, where)
        self.move(where)
        self.rest(active)
        doctrine.daily(w, self, {t for t in active if any(d.get("fighting") for d in w.countries[t].divisions)})
        fuel.daily(w, self)
        for tag in sorted(fighters):
            self.surrender(tag)

    # ------------------------------------------------------------------ the sea
    def closed_for(self, tag):
        """Canals and straits this country cannot pass."""
        enemies = self.w.enemies(tag)
        return self.sea.closed(lambda p: self.ctrl.get(p) in enemies) if enemies else frozenset()

    def piece_of(self, start, friends):
        """The connected friendly land around a province."""
        if start is None or self.ctrl.get(start) not in friends:
            return set()
        piece, queue = {start}, [start]
        while queue:
            p = queue.pop()
            for q in self.geo.near.get(p, ()):
                if q not in piece and self.ctrl.get(q) in friends:
                    piece.add(q)
                    queue.append(q)
        return piece

    def ports(self, provinces):
        """{province: naval base level} among these."""
        states, state_of = self.w.states, self.geo.state_of
        out = {}
        for i in {state_of[p] for p in provinces}:
            for p, buildings in states[i].province_buildings.items():
                level = buildings.get("naval_base", 0)
                if level and p in provinces and p in self.sea.coast:
                    out[p] = int(level)
        return out

    def free_convoys(self, tags):
        w = self.w
        tied = sum(d["sea"]["convoys"] for t in tags for d in w.countries[t].divisions if d.get("sea"))
        have = max(0.0, sum(w.countries[t].equipment["convoy"] for t in tags) - tied)
        enemies = set().union(*(w.enemies(t) for t in tags)) if tags else set()
        return have * navy.safety(w, tags, enemies) if enemies else have

    def convoys_for(self, tag, d):
        c = self.w.countries[tag]
        return max(1, math.ceil(self.stats(c, d["template"])["weight"] * max(0.1, 1 + total(self.w, c, "transport_capacity")["transport_capacity"])))

    def embark(self, tag, d, to):
        """Send a division by sea to the province `to`. False if there is no route or not enough convoys."""
        w = self.w
        country = w.countries[tag]
        friends = self.friends(tag)
        start = self.ports(self.piece_of(d["province"], friends))
        if not start:
            return False
        reach = self.sea.distances(to, self.closed_for(tag))
        routes = [(reach[p], p) for p in start if p in reach]
        need = self.convoys_for(tag, d)
        if not routes or self.free_convoys([tag]) < need:
            return False
        km, port = min(routes)
        speed = w.c.defines["NNavy"]["NAVAL_TRANSFER_BASE_SPEED"]
        days = km / speed / 24 + self.geo.distance(d["province"], port) / (30 * 24)    # road to the port
        d["sea"] = dict(to=to, back=port, convoys=need, arrive=w.date + dt.timedelta(days=max(1, round(days))))
        d.update(province=None, post=None, step=None, dug=0, plan=0.0, path=[])
        w.log(tag, "war", "embark", str(to), f"{round(km)} km, {need} convois")
        return True

    def land_at(self, tag, d, friends):
        """A division of the sea route that finds friendly land at its destination, or goes home."""
        trip = d.pop("sea")
        landing = next((p for p in (trip["to"], trip["back"]) if self.ctrl.get(p) in friends), None)
        if landing is None:
            self.destroy(tag, d)             # nowhere left to land
        else:
            d["province"] = landing

    def disembark(self):
        w = self.w
        for tag in sorted(w.countries):
            country = w.countries[tag]
            arriving = [d for d in country.divisions if d.get("sea") and d["sea"]["arrive"] <= w.date]
            if not arriving:
                continue
            friends = self.friends(tag)
            groups = {}
            for d in arriving:
                to = d["sea"]["to"]
                holder = self.ctrl.get(to)
                if to in self.geo.land and holder not in friends and holder is not None and w.at_war(tag, holder):
                    groups.setdefault(to, []).append(d)
                else:
                    self.land_at(tag, d, friends)
            for p, group in sorted(groups.items()):
                self.assault(tag, p, group, friends)

    def landing_scales(self):
        """What the files give a landing: the penalty, and the attack and defence scales (mean of low and high)."""
        n = self.w.c.defines["NNavy"]
        mid = lambda name, a, b: (n.get(f"AMPHIBIOUS_INVADE_{name}_LOW", a) + n.get(f"AMPHIBIOUS_INVADE_{name}_HIGH", b)) / 2
        return dict(penalty=n.get("AMPHIBIOUS_LANDING_PENALTY", -0.5), attack=mid("ATTACK", 0.2, 1.0),
                    defend=mid("DEFEND", 1.5, 1.0))

    def assault(self, tag, p, group, friends):
        """The divisions that reach the province `p` together fight what holds it for a day; the winner keeps it."""
        w = self.w
        country = w.countries[tag]
        trips = {id(d): d.pop("sea") for d in group}
        defenders = [(t, x) for t, c in sorted(w.countries.items()) if w.at_war(tag, t)
                     for x in c.divisions if x.get("province") == p and "org" in x]
        for d in group:
            d.update(province=None, plan=trips[id(d)].get("plan", 0.0))
        won = not defenders
        if defenders:
            self.battle(p, [(tag, d) for d in group], defenders, self.landing_scales())
            won = not any(x in w.countries[t].divisions and x["province"] == p for t, x in defenders)
            w.log(tag, "war", "landing_assault", str(p), "won" if won else "repulsed")
        landed = False
        for d in group:
            if d not in country.divisions:
                continue                          # destroyed in the battle
            d["step"] = None
            if won:
                d["province"], d["post"], landed = p, p, True
            elif self.ctrl.get(trips[id(d)]["back"]) in friends:
                d["province"] = trips[id(d)]["back"]          # the loser goes back to the port
            else:
                self.destroy(tag, d)
        if landed:
            self.take(p, tag)
            self.ctrl[p] = tag
            w.log(tag, "war", "landing", str(p))

    def naval_edge(self, tag, enemies):
        """Share of the surface power of both sides that this coalition holds (1 if nobody has any)."""
        w = self.w
        surface = lambda tags: sum(navy.power(w.countries[t].fleet)[0] for t in tags
                                   if t in w.countries and not w.countries[t].capitulated)
        mine, theirs = surface(self.coalition(tag)), surface(enemies)
        return mine / (mine + theirs) if mine + theirs > 0 else 1.0

    def amphibious(self, borders, where):
        """Every week, a country with the stronger fleet lands on enemy coasts: empty ones at once, defended ones by plan."""
        w = self.w
        for tag in sorted(w.countries):
            country = w.countries[tag]
            enemies = w.enemies(tag)
            if not enemies or not country.divisions or country.capitulated or not w.owned[tag]:
                continue
            if navy.safety(w, [tag], enemies) < LANDING_SAFETY or self.naval_edge(tag, enemies) < NAVAL_EDGE:
                continue
            if self.ai is not None and tag not in getattr(w, "human_tags", ()):
                wish = self.ai.strategy_values(country, "invade")       # below zero: no landing against this country
                enemies = {e for e in enemies if wish.get(e, 0) >= 0}
                if not enemies:
                    continue
            friends = self.friends(tag)
            main = self.piece_of(self.home(country), friends)
            ports = self.ports(main)
            if not ports:
                continue
            front = self.front_of(tag, enemies, borders)
            aimed = Counter(d["sea"]["to"] for d in country.divisions if d.get("sea"))
            targets = [p for p in self.sea.coast if self.ctrl.get(p) in enemies and p not in where and not aimed[p]
                       and navy.master(w, self.sea.zone_of_port(p)) not in enemies]
            home = self.home(country)
            spare = [d for d in country.divisions
                     if d["province"] in main and d["province"] not in front and d.get("post") not in front
                     and not d["fighting"] and d["str"] >= 0.5 and not d.get("sea")]
            spare.sort(key=lambda d: (self.geo.distance(d["province"], home), -d["org"]))
            if targets:
                targets.sort(key=lambda p: (-self.vp(p), self.geo.distance(p, home), p))
                # a beach-head takes several divisions at once, the best coast first
                for p, d in zip([q for q in targets[:LANDINGS * 4] for _ in range(BEACH_HEAD)], spare):
                    if self.embark(tag, d, p):
                        w.log(tag, "war", "landing_sent", str(p))
                        if sum(1 for x in country.divisions if x.get("sea") and x["sea"]["to"] in targets) >= LANDINGS:
                            break
            self.invade(tag, country, enemies, where, [d for d in spare if not d.get("sea")], home)

    def invade(self, tag, country, enemies, where, spare, home):
        """The plan to land on a defended coast: chosen when a trial day is favourable, sent when it is ready."""
        w = self.w
        n = w.c.defines["NNavy"]
        m = total(w, country, "naval_invasion_division_cap", "naval_invasion_prep_days", "naval_invasion_prep_speed", "invasion_preparation")
        if any(d.get("sea", {}).get("assault") for d in country.divisions):
            return                                # NAVAL_INVASION_PLAN_CAP: one at a time
        plan = self.invasions.get(tag)
        if plan and self.ctrl.get(plan["to"]) not in enemies:
            plan = self.invasions.pop(tag)
            plan = None
        if not spare or self.naval_edge(tag, enemies) < NAVAL_EDGE:
            return
        group = sorted(spare, key=lambda d: -d["str"] * d["org"])[:int(n.get("BASE_NAVAL_INVASION_DIVISION_CAP", 4) + m["naval_invasion_division_cap"])]
        landing = self.landing_scales()
        if plan is None:
            coast = sorted((p for p in self.sea.coast if self.ctrl.get(p) in enemies
                            and any(w.at_war(tag, t) for t, _ in where.get(p, ()))),
                           key=lambda p: (-self.vp(p), self.geo.distance(p, home), p))
            for p in coast[:3]:
                if self.favourable(tag, p, [(tag, d) for d in group], where, {}, landing):
                    wait = max(1.0, n.get("NAVAL_INVASION_PREPARE_DAYS", 60) + m["naval_invasion_prep_days"]) \
                        / max(0.1, 1 + m["naval_invasion_prep_speed"] + m["invasion_preparation"])
                    ready = w.date + dt.timedelta(days=int(wait))
                    self.invasions[tag] = dict(to=p, since=w.date, ready=ready)
                    w.log(tag, "war", "invasion_planned", str(p))
                    break
            return
        if w.date < plan["ready"] or self.free_convoys([tag]) < sum(self.convoys_for(tag, d) for d in group):
            return
        if not self.favourable(tag, plan["to"], [(tag, d) for d in group], where, {}, landing):
            return
        days = (w.date - plan["since"]).days
        bonus = min(self.military.get("PLANNING_MAX", 0.3), n.get("NAVAL_INVASION_PLANNING_BONUS_GAIN", 0.02) * days)
        sent = 0
        for d in group:
            if self.embark(tag, d, plan["to"]):
                d["sea"].update(assault=True, plan=bonus)
                sent += 1
        if sent:
            del self.invasions[tag]
            w.log(tag, "war", "invasion_sent", str(plan["to"]), f"{sent} divisions")

    def reinforce_overseas(self, borders, where):
        """Every week, divisions without a front post leave for the theatres that lack them (see ASSUMPTIONS)."""
        w = self.w
        for tag in sorted(w.countries):
            country = w.countries[tag]
            enemies = w.enemies(tag)
            if not enemies or not country.divisions or country.capitulated or not w.owned[tag]:
                continue
            front = self.front_of(tag, enemies, borders)
            if not front:
                continue
            friends = self.friends(tag)
            main = self.piece_of(self.home(country), friends)
            away = set(front) - main
            while away:
                piece = self.piece_of(away.pop(), friends)
                if not piece:
                    continue
                here_front = set(front) & piece
                away -= piece
                ports = self.ports(piece)
                if not ports:
                    continue
                facing = sum(1 for q in {q for p in here_front for q in front[p]}
                             for t, _ in where.get(q, ()) if t in enemies)
                have = sum(1 for d in country.divisions
                           if d["province"] in piece or (d.get("sea") and d["sea"]["to"] in piece))
                deficit = max(len(here_front), facing) - have
                if deficit <= 0:
                    continue
                port = max(ports, key=lambda p: (ports[p], -p))
                spare = [d for d in country.divisions
                         if d["province"] in main and d["province"] not in front and d.get("post") not in front
                         and not d["fighting"] and d["str"] >= 0.5]
                spare.sort(key=lambda d: (self.geo.distance(d["province"], self.home(country)), -d["org"]))
                for d in spare[:min(4, deficit)]:
                    if not self.embark(tag, d, port):
                        break

    # ------------------------------------------------------------------ supply
    def sea_share(self, group, friendly, capitals, demand):
        """province -> share of its sea-borne supply that arrives, for the demand cut off from every capital."""
        main = set()
        for home in capitals:
            if home not in main:
                main |= self.piece_of(home, {self.ctrl.get(p) for p in friendly})
        away = {p for p in demand if p not in main}
        if not away:
            return {}
        wanted = sum(demand[p] for p in away) * self.convoy_per_supply
        share = min(1.0, self.free_convoys(group) / wanted) if wanted > 0 else 1.0
        closed = self.closed_for(min(group))
        home_ports = self.ports(main)
        usable = {self.ctrl.get(p) for p in friendly}
        out = {}
        while away:
            p = away.pop()
            piece = self.piece_of(p, usable) or {p}
            linked = any(q in self.sea.distances(port, closed) for port in self.ports(piece) for q in home_ports)
            for q in (away | {p}) & piece:
                out[q] = share if linked else 0.0
            away -= piece
        return out

    def supply_all(self, fighters, where):
        w = self.w
        self.ratios = {}
        done = set()
        for tag in sorted(fighters):
            group = self.coalition(tag)
            if group in done:
                continue
            done.add(group)
            usable = set(group)
            for member in group:
                usable |= self.friends(member)
            friendly = {p for p, t in self.ctrl.items() if t in usable}
            demand = Counter()
            for member in sorted(group):
                country = w.countries[member]
                for d in country.divisions:
                    if d["province"] in friendly:
                        demand[d["province"]] += self.stats(country, d["template"])["supply"]
            if not demand:
                continue
            mrev = getattr(self, "_map_rev", 0)
            truck_band = int(sum(w.countries[m].equipment["motorized_equipment"] for m in group) // 50)   # trucks stretch supply
            sig = (mrev, frozenset(usable), tuple(sorted(demand.items())), truck_band)
            scache = getattr(self, "_supply_cache", None)
            if scache is None:
                scache = self._supply_cache = {}
            cached = scache.get(group)
            if cached is not None and cached[0] == sig:
                ratios = dict(cached[1])                    # land ratios only: air supply is applied again below, each day
                self._air_resupply(group, demand, ratios)
                for p, r in ratios.items():
                    self.ratios[group, p] = r
                self.supply_log[group] = (sum(demand.values()), sum(demand[p] * ratios[p] for p in demand))
                continue
            capitals = {}
            for member in sorted(group):
                home = self.home(w.countries[member])
                if home is not None:
                    eco = w.countries[member].eco or {}
                    capitals[home] = (self.d["CAPITAL_SUPPLY_BASE"]
                                      + self.d["CAPITAL_SUPPLY_CIVILIAN_FACTORIES"] * eco.get("civ", 0)
                                      + self.d["CAPITAL_SUPPLY_MILITARY_FACTORIES"] * eco.get("mil", 0)
                                      + self.d["CAPITAL_SUPPLY_DOCKYARDS"] * eco.get("dock", 0))
            near = self.around(set(demand), friendly, 7)
            ports, infra, cities, people = {}, {}, set(), {}
            feed = psi.literal(w, "supply.population", 1.0) * self.d.get("AVAILABLE_MANPOWER_STATE_SUPPLY", 0.18) / 1e6
            abroad = self.d.get("NON_CORE_MANPOWER_STATE_SUPPLY", 0.2)
            homes = {i for m in usable for i in w.owned[m]}
            for p in near:
                state = w.states[self.geo.state_of[p]]
                level = state.province_buildings.get(p, {}).get("naval_base", 0)
                if level:
                    ports[p] = int(level)
                infra[p] = min(5, state.buildings["infrastructure"])
                people[p] = feed * state.manpower * (1.0 if state.id in homes else abroad)
                if p in state.victory_points:
                    cities.add(p)
            reach = 1 + max(total(w, w.countries[m], "supply_node_range")["supply_node_range"] for m in group)
            network = supply.Network(self.geo, self.d, friendly, capitals, ports, reach)
            network.sources = {p: s for p, s in network.sources.items() if p in near}
            trucks = sum(w.countries[m].equipment["motorized_equipment"] for m in group)
            ratios, used = supply.distribute(self.geo, self.d, network, demand, infra, cities, trucks, people=people)
            share_of = sum(max(1, len(w.countries[m].divisions)) for m in group)
            for m in group:
                w.countries[m].truck_need = network.truck_wish * max(1, len(w.countries[m].divisions)) / share_of
            if used > 0 and trucks > 0:
                lost_trucks = min(trucks, supply.truck_attrition(used, days=3))
                for m in group:
                    have = w.countries[m].equipment["motorized_equipment"]
                    if have > 0:
                        w.countries[m].equipment["motorized_equipment"] = max(0.0, have - lost_trucks * (have / trucks))
            for p, share in self.sea_share(group, friendly, capitals, demand).items():
                if p in ratios:
                    local = min(1.0, self.d["SUPPLY_BASE_MULT"] * self.d["INFRA_TO_SUPPLY"] * infra.get(p, 0)
                                / demand[p]) if demand[p] > 0 else 1.0
                    local = min(local, ratios[p])
                    ratios[p] = local + (ratios[p] - local) * share
            scache[group] = (sig, dict(ratios))             # the land result, before any air delivery
            self._air_resupply(group, demand, ratios)
            for p, r in ratios.items():
                self.ratios[group, p] = r
            self.supply_log[group] = (sum(demand.values()), sum(demand[p] * ratios[p] for p in demand))

    def _air_resupply(self, group, demand, ratios):
        """Transport aircraft fill part of the shortfall (and burn fuel): done every day, never cached."""
        deficits = {p: demand[p] * (1.0 - ratios[p]) for p in demand if ratios[p] < 1.0 - 1e-9}
        for member in sorted(group):
            if not deficits:
                break
            delivered = self.air.deliver_supply(member, deficits, self.geo)
            for p, amount in delivered.items():
                if amount > 0 and demand[p] > 0:
                    ratios[p] = min(1.0, ratios[p] + amount / demand[p])
                    rem = demand[p] * (1.0 - ratios[p])
                    if rem <= 1e-9:
                        deficits.pop(p, None)
                    else:
                        deficits[p] = rem

    def around(self, start, allowed, steps):
        seen = set(start)
        edge = list(start)
        for _ in range(steps):
            edge = [q for p in edge for q in self.geo.near.get(p, ()) if q in allowed and q not in seen
                    and not seen.add(q)]
        return seen

    def supply_ratio(self, tag, p):
        ratio = self.ratios.get((self.coalition(tag), p), 1.0) * self.air.supply_factor(tag, p)
        if self.w.occupied:
            ratio *= 1 - occupation.penalty(self.w, p, tag, self.geo)
        e = self.weather.at(p)
        if e:
            ratio = min(1.0, ratio * max(0.0, 1 + e.get("supply_factor", 0.0)) / (1 + e.get("supply_consumption_factor", 0.0)))
        return ratio

    # ------------------------------------------------------------------ orders
    def borders(self):
        """holder -> {own province: set of neighbouring provinces held by someone else}."""
        if getattr(self, "_borders_cache", None) is not None and not getattr(self, "_borders_dirty", True):
            return self._borders_cache
        out = {}
        ctrl = self.ctrl
        for p, neighbours in self.geo.near.items():
            mine = ctrl.get(p)
            for q in neighbours:
                theirs = ctrl.get(q)
                if theirs != mine:
                    out.setdefault(mine, {}).setdefault(p, set()).add(q)
        self._borders_cache = out
        self._borders_dirty = False
        return out

    def front_of(self, tag, enemies, borders):
        """Provinces held by friends that touch an enemy of `tag`."""
        front = {}
        for friend in self.friends(tag):
            for p, others in borders.get(friend, {}).items():
                hostile = [q for q in others if self.ctrl.get(q) in enemies]
                if hostile:
                    front[p] = hostile
        return front

    def threats(self, tag, active, neighbours):
        """neighbour -> how much its border must be held (see ASSUMPTIONS)."""
        w = self.w
        country = w.countries[tag]
        at_war = w.enemies(tag)
        expected = active.get(tag, set())
        guarding = set()
        for other, c in w.countries.items():
            if other != tag and c.guarantees & neighbours:
                guarding |= {other} | w.allies(other)
        friends = self.friends(tag) | self.coalition(tag)
        out = {}
        for other in neighbours:
            if other in friends or other not in w.countries:
                continue
            if other in at_war:
                out[other] = 1.0
                continue
            if other in expected:
                level = 1.0
            elif other in guarding:
                level = 0.7
            elif other in country.pacts or w.countries[other].government == country.government:
                level = 0.1
            else:
                level = 0.35
            out[other] = level * (0.2 if at_war else 1.0)
        policy = (getattr(w, "defense_policy", None) or {}).get(tag) or {}
        floor = float(policy.get("neutral_threat_floor") or 0.0)
        if floor > 0.0 and at_war:
            for other in list(out):
                if other not in at_war and other not in country.pacts and w.countries[other].government != country.government:
                    if w.is_major(other) or out[other] >= 0.07:
                        out[other] = max(out[other], floor)
        return out

    def commanded_divisions(self, tag):
        """Divisions this country commands: own (unless deployed to overlord) plus subjects' deployed troops."""
        country = self.w.countries[tag]
        if (country.overlord and self.w.owned.get(country.overlord)
                and not self.w.countries[country.overlord].capitulated
                and subjects.rule(country, "units_deployed_to_overlord")):
            return []
        extra = [d for _, d in subjects.troops(self.w, tag)]
        return list(country.divisions) + extra

    def posts(self, tag, active, borders, where):
        """Give every division that can reach a border its province there."""
        w = self.w
        country = w.countries[tag]
        friends = self.friends(tag) if w.enemies(tag) else {tag} | country.access
        edges = {}                                  # own province -> neighbouring provinces of others
        for friend in friends:
            for p, others in borders.get(friend, {}).items():
                outside = [q for q in others if self.ctrl.get(q) not in friends]
                if outside:
                    edges[p] = outside
        threat = self.threats(tag, active, {self.ctrl.get(q) for others in edges.values() for q in others})
        states, state_of = w.states, self.geo.state_of
        weight = {}
        for p, others in edges.items():
            if states[state_of[p]].demilitarized:
                continue
            level = 0.0
            for other in {self.ctrl.get(q) for q in others}:
                if other in threat:
                    # only an enemy's troops draw more of ours; a neutral border gets a flat guard
                    strength = (sum(1 for q in others for t, _ in where.get(q, ()) if t == other)
                                if other in active.get(tag, ()) else 0)
                    level = max(level, threat[other] * (1 + strength))
            if level:
                weight[p] = level
        divisions = self.commanded_divisions(tag)
        free = {d["province"] for d in divisions if d["province"] is not None}
        while free:                                  # one connected piece of territory at a time
            start = free.pop()
            if self.ctrl.get(start) not in friends:
                continue
            piece, queue = {start}, [start]
            while queue:
                p = queue.pop()
                for q in self.geo.near.get(p, ()):
                    if q not in piece and self.ctrl.get(q) in friends:
                        piece.add(q)
                        queue.append(q)
            free -= piece
            group = [d for d in divisions if d["province"] in piece]
            policy = (getattr(w, "defense_policy", None) or {}).get(tag) or {}
            coastal_share = float(policy.get("coastal_garrison_share") or 0.0)
            land_weight = {p: x for p, x in weight.items() if p in piece}
            # Tactical maneuver / encirclement deployment adjustments (only during active war)
            tac = policy.get("tactical_doctrine")
            if tac == "elastic_trap" and active.get(tag) and len(land_weight) >= 6:
                cap_p = w.countries[tag].capital
                # Pick up to 2 low-VP non-capital frontline provinces flanked by >=2 friendly frontline shoulders as bait gaps
                bait_cands = [
                    p for p in land_weight
                    if p != cap_p and self.vp(p) == 0
                    and sum(1 for nb in self.geo.near.get(p, ()) if nb in land_weight) >= 2
                ]
                bait_cands.sort(key=lambda p: (land_weight[p], p))
                baited = set()
                for bp in bait_cands:
                    if len(baited) >= 2:
                        break
                    if any(nb in baited for nb in self.geo.near.get(bp, ())):
                        continue
                    baited.add(bp)
                    land_weight[bp] *= 0.15
                    for sh in self.geo.near.get(bp, ()):
                        if sh in land_weight and sh not in baited:
                            land_weight[sh] *= 2.2
            elif tac == "armored_pincers" and active.get(tag) and len(land_weight) >= 4:
                # Concentrate extra weight on the top 3 frontline provinces facing the most enemy-border neighbours
                pincer_cands = sorted(
                    land_weight,
                    key=lambda p: (-len(edges.get(p, ())), land_weight[p], p),
                )[:3]
                for pp in pincer_cands:
                    land_weight[pp] *= 1.7
            coastal_slots = []
            if coastal_share > 0.0 and group:
                coastal_cands = [
                    p for p in piece
                    if p in self.sea.coast and self.ctrl.get(p) == tag
                    and p not in land_weight and not states[state_of[p]].demilitarized
                ]
                coastal_cands.sort(key=lambda p: (
                    -self.vp(p),
                    -states[state_of[p]].province_buildings.get(p, {}).get("naval_base", 0),
                    p,
                ))
                n_coast = min(len(coastal_cands), max(0, int(round(coastal_share * len(group)))))
                if n_coast > 0:
                    coastal_slots = coastal_cands[:n_coast]
            slots = coastal_slots + self.slots(land_weight, len(group) - len(coastal_slots), piece, states)
            if not slots:
                for d in group:
                    d["post"] = None
                continue
            wanted = Counter(slots)
            rest = []
            for d in group:                          # first, those already standing where one is wanted
                if wanted[d["province"]] > 0:
                    wanted[d["province"]] -= 1
                    d["post"] = d["province"]
                else:
                    rest.append(d)
            others = []
            for d in rest:                           # then those already on their way
                if wanted[d.get("post")] > 0:
                    wanted[d["post"]] -= 1
                else:
                    d["post"] = None
                    others.append(d)
            open_ = list(wanted.elements())
            if not others or not open_:
                continue
            here = np.array([self.geo.centre[d["province"]] for d in others], dtype=float)
            there = np.array([self.geo.centre[p] for p in open_], dtype=float)
            cost = np.sqrt(((here[:, None, :] - there[None, :, :]) ** 2).sum(axis=2))
            rows, columns = linear_sum_assignment(cost)
            for i, j in zip(rows, columns):
                others[i]["post"] = open_[j]

    def slots(self, weight, count, piece, states):
        """`count` posts shared between border provinces, the surplus in the provinces behind them."""
        if not weight or not count:
            return []
        ranked = sorted(weight, key=lambda p: (-weight[p], p))
        number = {p: int(i < count) for i, p in enumerate(ranked)}      # first: nobody leaves a hole
        rest = count - sum(number.values())
        total_weight = sum(weight.values())
        share = {p: min(FRONT_CAP, count * x / total_weight) for p, x in weight.items()}
        while rest > 0:                          # then, one at a time, where the need is least covered
            open_ = [p for p in ranked if number[p] < FRONT_CAP]
            if not open_:
                break
            p = max(open_, key=lambda p: share[p] - number[p])
            number[p] += 1
            rest -= 1
        slots = [p for p in sorted(number) for _ in range(number[p])]
        seen, edge = set(weight), sorted(weight)
        while rest > 0 and edge:
            edge = sorted({q for p in edge for q in self.geo.near.get(p, ())
                           if q in piece and q not in seen and not states[self.geo.state_of[q]].demilitarized})
            seen.update(edge)
            for p in edge:
                take = min(REAR_CAP, rest, 1 + rest // max(1, len(edge)))
                slots += [p] * take
                rest -= take
        return slots

    def hole(self, tag, country, borders):
        """Is a province facing the enemy left with nobody in it and nobody coming?"""
        enemies = self.w.enemies(tag)
        if not enemies:
            return False
        divs = self.commanded_divisions(tag)
        covered = {d["province"] for d in divs} | {d.get("post") for d in divs}
        return any(p not in covered and any(self.ctrl.get(q) in enemies for q in others)
                   for p, others in borders.get(tag, {}).items())

    def plug(self, tag, country, borders):
        """An empty case facing the enemy takes a division from a doubled case next to it (or one further)."""
        enemies, friends = self.w.enemies(tag), self.friends(tag)
        divs = self.commanded_divisions(tag)
        present = {}
        for d in divs:
            present.setdefault(d["province"], []).append(d)
        coming = {d["step"] for d in divs if d["step"] is not None}
        for p, others in sorted(borders.get(tag, {}).items()):
            if p in present or p in coming or not any(self.ctrl.get(q) in enemies for q in others):
                continue
            near = [q for q in self.geo.near.get(p, ()) if self.ctrl.get(q) in friends]
            far = [(r, q) for q in near for r in self.geo.near.get(q, ()) if self.ctrl.get(r) in friends and r != p]
            for source, first in [(q, p) for q in sorted(near)] + sorted(far):
                spare = [d for d in present.get(source, ()) if d["step"] is None and d["org"] >= 0.3]
                if len(present.get(source, ())) >= 2 and spare:
                    d = max(spare, key=lambda d: d["org"])
                    present[source].remove(d)
                    d.update(step=first, moved=0.0, post=p, strategic=False, path=[] if first == p else [p])
                    coming.add(p)
                    break

    def orders(self, active, borders, where):
        """Every few days new posts; every day a step towards them."""
        w = self.w
        today = w.date.toordinal()
        for number, tag in enumerate(sorted(w.countries)):
            country = w.countries[tag]
            divs = self.commanded_divisions(tag)
            if not divs or country.capitulated or not w.owned[tag]:
                continue
            every = 3 if w.enemies(tag) else 7
            if (today + number) % every == 0 or tag not in self.planned or self.hole(tag, country, borders):
                self.planned.add(tag)
                self.posts(tag, active, borders, where)
            enemies = w.enemies(tag)
            if enemies:
                self.plug(tag, country, borders)
            waiting = {}                            # post -> divisions not there yet
            # a division attacking is still in its province
            here = Counter(d["province"] for d in divs
                           if d["step"] is None or self.ctrl.get(d["step"]) in enemies)
            for d in divs:
                post, p = d.get("post"), d["province"]
                if post is None or p == post or d["step"] is not None or d["org"] < 0.3:
                    continue
                if here[p] <= 1 and any(self.ctrl.get(q) in enemies for q in self.geo.near.get(p, ())):
                    continue                        # the last one in a front province stays
                here[p] -= 1
                waiting.setdefault(post, []).append(d)
            if not waiting:
                continue
            friends = self.friends(tag) if w.enemies(tag) else {tag} | country.access
            for post, group in waiting.items():
                left = {d["province"] for d in group}
                towards, depth = {}, {post: 0}
                queue = deque([post])
                while queue and left:
                    p = queue.popleft()
                    for q in self.geo.near.get(p, ()):
                        if q not in depth and self.ctrl.get(q) in friends:
                            depth[q] = depth[p] + 1
                            towards[q] = p
                            left.discard(q)
                            queue.append(q)
                for d in group:
                    p = d["province"]
                    if p in towards:
                        d["step"], d["moved"] = towards[p], 0.0
                        d["strategic"] = depth[p] > 3
                        path, q = [], towards[p]
                        while q != post:
                            q = towards[q]
                            path.append(q)
                        d["path"] = path

    # ------------------------------------------------------------------ battles
    def attacks(self, fighters, borders, where):
        w = self.w
        plans = {}                            # target -> [(tag, division)]
        busy = set()
        for tag in sorted(fighters, key=lambda t: (t not in w.aggressors, t)):
            country = w.countries[tag]
            enemies = {e for e in fighters[tag] if w.at_war(tag, e)}
            ready = {}
            held = {d["province"] for d in country.divisions}
            for d in country.divisions:
                post = d.get("post")
                if post is not None and post != d["province"] and post not in held:
                    continue                        # on its way to an empty case
                # half of the organisation its supply allows
                top = 1 - d.get("lack", 0.0) * (1 - self.military.get("SUPPLY_ORG_MAX_CAP", 0.35))
                if d["org"] >= 0.5 * top and d["str"] > 0.2 and id(d) not in busy:
                    ready.setdefault(d["province"], []).append(d)
            if not ready:
                continue
            targets = {}
            for p in ready:
                for q in self.geo.near.get(p, ()):
                    if self.ctrl.get(q) in enemies:
                        targets.setdefault(q, []).append(p)
            defence = {q: sum(self.power(t, d, False) for t, d in where.get(q, ()) if w.at_war(tag, t))
                       for q in targets}
            reach = {q: sum(self.power(tag, d, True) for p in ps for d in ready.get(p, ())) for q, ps in targets.items()}
            theirs, homes, pull = self.objectives(enemies)
            tac = ((getattr(w, "defense_policy", None) or {}).get(tag) or {}).get("tactical_doctrine")
            cut_mult = 3.5 if tac == "elastic_trap" else 2.5 if tac == "armored_pincers" else 1.0
            pull_mult = 2.5 if tac == "deep_infiltration" else 1.0
            value = {q: pull_mult * pull.get(q, 0.0) + cut_mult * self.cut_value(q, theirs, homes) for q in targets}
            # undefended provinces first, then where the attack is relatively strongest, weighted by the order of battle's
            # objectives (victory points, pockets to close); victory points break ties
            command = self.front_orders(tag, targets)
            # ASSUMED: troops that start from an ally's land keep to that ally's order to hold
            hosts = {self.ctrl.get(p) for ps in targets.values() for p in ps} - {tag, None}
            for host in sorted(hosts):
                theirs = self.front_orders(host, {q: ps for q, ps in targets.items() if any(self.ctrl.get(p) == host for p in ps)})
                for q, order in theirs.items():
                    if not order[0]:
                        command[q] = order
            targets = {q: ps for q, ps in targets.items() if command.get(q, (True, 1.0))[0]}
            order = sorted(targets, key=lambda q: (defence[q] > 0, -reach[q] / max(1.0, defence[q])
                                                   * (1 + OBJECTIVE_WEIGHT * value[q]), -self.vp(q), q))
            self.orders_of_battle[tag] = [(q, round(value[q], 3)) for q in order[:10]]
            for q in order:
                group = [d for p in targets[q] for d in ready.get(p, ()) if id(d) not in busy]
                if not group:
                    continue
                ours = sum(self.power(tag, d, True) for d in group) + sum(
                    self.power(t, d, True) for t, d in plans.get(q, ()))
                if defence[q] == 0:
                    # the exploitation goes to the fastest division that still has its fuel
                    d = max(group, key=lambda d: (0.0 if d.get("dry", 0.0) > 0.5
                                                  else self.stats(country, d["template"])["speed"], d["org"]))
                    if d["step"] != q:
                        d["step"], d["moved"], d["strategic"] = q, 0.0, False
                    d["goal"] = q
                    busy.add(id(d))
                    continue
                if ours < PRE_FILTER * defence[q]:
                    continue
                group = sorted(group, key=lambda d: -self.power(tag, d, True))
                limit = self.fit(tag, q, group)
                if not self.favourable(tag, q, [(tag, d) for d in group[:limit]], where, plans, boldness=command.get(q, (True, 1.0))[1]):
                    continue
                for d in group[:limit]:
                    plans.setdefault(q, []).append((tag, d))
                    d["goal"] = q
                    busy.add(id(d))
        for q in sorted(plans):
            attackers = [(t, d) for t, d in plans[q] if d in w.countries[t].divisions]
            defenders = [(t, d) for t, d in where.get(q, ()) if d in w.countries[t].divisions
                         and any(w.at_war(t, a) for a, _ in attackers)]
            if attackers and defenders:
                self.battle(q, attackers, defenders)
        for tag in fighters:
            for d in w.countries[tag].divisions:
                q = d.get("step")
                if q is None or id(d) in busy:
                    continue
                if any(w.at_war(tag, t) for t, x in where.get(q, ()) if x["province"] == q):
                    d["step"], d["moved"] = None, 0.0

    def front_orders(self, tag, targets):
        """{target: (attack allowed, factor on the exchange asked)} from the front_control entries of common/ai_strategy.

        An entry applies when the share of the front's targets it names reaches its `ratio`; the highest priority wins."""
        w = self.w
        if self.ai is None or not targets or tag in getattr(w, "human_tags", ()):
            return {}
        day = w.date.toordinal()
        cache = self.__dict__.setdefault("_front_entries", {})
        if cache.get(tag, (None,))[0] != day // 3:
            found = []
            for e in self.ai._entries(w.countries[tag]):
                if get(e, "type") == "front_control" and get(e, "ordertype", "front") == "front":
                    regions = {int(v) for k, v in items(e, "strategic_region")}
                    for _, name in items(e, "area"):
                        regions |= ai_areas().get(name, set())
                    found.append((num(get(e, "priority", 0)), {v for _, v in items(e, "tag")}, {int(v) for _, v in items(e, "state")}, regions,
                                  get(e, "state_trigger"), get(e, "country_trigger"), num(get(e, "ratio", 0)),
                                  get(e, "execute_order"), get(e, "execution_type", "balanced")))
            cache[tag] = (day // 3, sorted(found, key=lambda x: x[0]))
        entries = cache[tag][1]
        if not entries or tag not in w.countries:
            return {}
        out = {}
        state_of, region_of = self.geo.state_of, self.air.region_of
        for _, tags, states, regions, by_state, by_country, ratio, execute, kind in entries:
            hit = []
            for q in targets:
                i = state_of[q]
                holder = self.ctrl.get(q)
                if ((tags and holder in tags) or i in states or region_of.get(q) in regions
                        or (by_state and check(Ctx(w, w.countries[tag], this=w.states[i]), by_state) is True)
                        or (by_country and holder and check(Ctx(w, w.countries[holder]), by_country) is True)):
                    hit.append(q)
            if hit and len(hit) >= ratio * len(targets):
                for q in hit:                                # the later (higher) priority overwrites
                    out[q] = (execute != "no", EXECUTION.get(kind, 1.0))
        return out

    def fit(self, tag, q, group):
        """How many of these divisions fill the front of `q` and its reserves (WIDTHS times the province's width)."""
        terrain = self.geo.categories.get(self.geo.terrain[q], {})
        directions = len({d["province"] for d in group})
        room = WIDTHS * (terrain.get("width", 70) + terrain.get("extra", 35) * (directions - 1))
        used = 0.0
        for n, d in enumerate(group, 1):
            used += self.stats(self.w.countries[tag], d["template"])["width"]
            if used >= room:
                return max(1, min(12, n))
        return max(1, min(12, len(group)))

    def objectives(self, enemies):
        """(their side, their capitals, pull): how strongly each province of theirs draws the attack (cached 3 days)."""
        w = self.w
        key = (frozenset(enemies), w.date.toordinal() // 3)
        found = self._goals.get(key)
        if found is not None:
            return found
        if len(self._goals) > 60:
            self._goals.clear()
        theirs = set(enemies)
        for e in enemies:
            theirs |= self.friends(e)
        homes = {self.home(w.countries[e]) for e in theirs if e in w.countries and w.owned.get(e)} - {None}
        weight, pull = {}, {}
        for e in theirs:
            for i in w.owned.get(e, ()):
                for p, v in w.states[i].victory_points.items():
                    if p in self.geo.land and self.ctrl.get(p) in theirs:
                        weight[p] = max(weight.get(p, 0.0), min(1.0, 0.3 + v / 20.0))
        pull.update(weight)
        frontier, hops = list(weight), 0
        while frontier and hops < OBJECTIVE_DEPTH:
            hops += 1
            nxt = []
            for p in frontier:
                for q in self.geo.near.get(p, ()):
                    if q not in weight and self.ctrl.get(q) in theirs:
                        weight[q] = weight[p]
                        pull[q] = weight[p] / (1 + hops)
                        nxt.append(q)
            frontier = nxt
        found = self._goals[key] = (theirs, homes, pull)
        return found

    def cut_value(self, q, theirs, homes):
        """How much of the enemy would be cut off from his capitals and ports if `q` fell: 0 to 2."""
        best, seen = 0.0, {q}
        for n in self.geo.near.get(q, ()):
            if n in seen or self.ctrl.get(n) not in theirs:
                continue
            piece, queue, linked = {n}, [n], n in homes
            while queue and not linked and len(piece) <= CUT_LOOKAHEAD:
                p = queue.pop()
                for r in self.geo.near.get(p, ()):
                    if r != q and r not in piece and self.ctrl.get(r) in theirs:
                        piece.add(r)
                        queue.append(r)
                        linked = linked or r in homes
            seen |= piece
            if linked or len(piece) > CUT_LOOKAHEAD or self.ports(piece):
                continue
            points = sum(self.vp(r) for r in piece)
            best = max(best, min(1.0, len(piece) / 20.0) + min(1.0, points / 10.0))
        return best

    def find_pockets(self, fighters):
        """Each fighting coalition's provinces that no longer reach its capitals nor a port (see ASSUMPTIONS)."""
        w = self.w
        pkey = (getattr(self, "_map_rev", 0), frozenset(fighters))
        if getattr(self, "_pockets_key", None) != pkey:
            self.pockets = {}
            near_get = self.geo.near.get
            for tag in sorted(fighters):
                group = self.coalition(tag)
                if group in self.pockets:
                    continue
                usable = set(group)
                for member in group:
                    usable |= self.friends(member)
                homes = {self.home(w.countries[m]) for m in group if m in w.countries and w.owned.get(m)} - {None}
                self.pockets[group] = out = set()
                if not homes:
                    continue
                enemies = set().union(*(w.enemies(m) for m in group))
                mine = {p for p, t in self.ctrl.items() if t in usable}
                seen = set()
                for start in sorted(homes) + sorted(mine):
                    if start in seen or start not in mine:
                        continue
                    piece, queue = {start}, [start]
                    while queue:
                        p = queue.pop()
                        for q in near_get(p, ()):
                            if q in mine and q not in piece:
                                piece.add(q)
                                queue.append(q)
                    seen |= piece
                    if start in homes or piece & homes or len(piece) > POCKET_MAX:
                        continue
                    if any(self.ctrl.get(q) in enemies for p in piece for q in near_get(p, ())) and not self.ports(piece):
                        out |= piece
            self._pockets_key = pkey
        for tag in fighters:
            cut = self.pockets.get(self.coalition(tag), ())
            for d in w.countries[tag].divisions:
                d["pocket"] = d["province"] in cut

    def encircled(self, defenders, q):
        """Ids of the defenders that cannot get out: every neighbour of `q` is taken, or they stand in a pocket."""
        closed = all(self.ctrl.get(n) != self.ctrl.get(q) for n in self.geo.near.get(q, ()))
        return {id(d) for _, d in defenders if closed or d.get("pocket")}

    def air_support(self, q, a, b, attackers, defenders, consume):
        """Support aircraft of both sides join the battle: sharpen the arrays, return what must be strafed afterwards."""
        flown = []
        for mine, theirs, my_group, their_group in ((a, b, attackers, defenders), (b, a, defenders, attackers)):
            front = float(theirs[:, combat.WIDTH].sum())
            tags = [t for t, _ in my_group]
            planes, power = self.air.take_support(tags, q, front, consume)
            power *= max(0.0, 1 + self.weather.at(q).get("air_mission_efficiency", 0.0))
            if planes:
                bonus = 1 + self.military.get("AIR_SUPPORT_BASE", 0.25) * min(1.0, planes / max(1.0, self.air.room(q, front)))
                mine[:, combat.ATK_F] *= bonus
                mine[:, combat.DEF_F] *= bonus
                flown.append((planes, power, tags, theirs, their_group))
        return flown

    def strafe(self, flown, q, consume):
        for planes, power, tags, rows, group in flown:
            anti_air = sum(self.stats(self.w.countries[t], d["template"])["air_attack"] for t, d in group) / len(group)
            org, strength = self.air.strafe(planes, power, anti_air, rows[:, combat.HP])
            rows[:, combat.ORG] = np.maximum(0.0, rows[:, combat.ORG] - org)
            rows[:, combat.STR] = np.maximum(0.0, rows[:, combat.STR] - strength)
            if consume:
                self.air.ground_fire(tags, q, planes, anti_air)

    def favourable(self, tag, q, attackers, where, plans, landing=None, defenders=None, boldness=1.0):
        """Does one day of the battle, played on copies, leave the defence worse off than the attack?

        The support aircraft are counted, not used up; `landing` (see `landing_scales`) plays an amphibious assault."""
        w = self.w
        attackers = attackers + [x for x in plans.get(q, ()) if x not in attackers]
        if defenders is None:
            defenders = [(t, d) for t, d in where.get(q, ()) if w.at_war(tag, t)]
        a, a_full = self.array(attackers, q, True, set(), landing)
        b, b_full = self.array(defenders, q, False, self.encircled(defenders, q), landing)
        a0, b0 = float(a[:, combat.ORG].sum()), float(b[:, combat.ORG].sum())
        if a0 <= 0:
            return False
        if b0 <= 0:
            return True
        policy = (getattr(w, "defense_policy", None) or {}).get(tag) or {}
        min_ready = float(policy.get("min_attack_ready") or 0.0)
        if min_ready > 0.0 and attackers:
            avg_ready = sum(
                min(d["str"], self.fill(d, self.stats(w.countries[t], d["template"])))
                for t, d in attackers
            ) / len(attackers)
            if avg_ready < min_ready:
                return False
        terrain = self.geo.categories.get(self.geo.terrain[q], {})
        directions = len({d["province"] for _, d in attackers})
        width = terrain.get("width", 70) + terrain.get("extra", 35) * (directions - 1)
        self.use_tactics(q, attackers, defenders, a, b, a_full, b_full, float(width), count=False)
        a = a[np.argsort(-a[:, combat.ORG], kind="stable")]
        b = b[np.argsort(-b[:, combat.ORG], kind="stable")]
        flown = self.air_support(q, a, b, attackers, defenders, False)
        _, broken = self._combat_day(a, b, width, self.side_chances(a_full), self.side_chances(b_full))
        self.strafe(flown, q, False)
        lost_a = 1 - float(a[:, combat.ORG].sum()) / a0
        lost_b = 1 - float(b[:, combat.ORG].sum()) / b0
        exchange = policy.get("attack_exchange_ratio")
        exchange = float(exchange) if exchange is not None else EXCHANGE[tag in w.aggressors] * psi.literal(w, "ai.exchange", 1.0)
        exchange *= boldness
        spear_c = float(policy.get("spearhead_concentration") or (0.9 if policy.get("armor_spearhead") else 0.0))
        if spear_c > 0.05:
            has_armor = any(
                any(tok in bat for tok in ("armor", "tank", "motorized", "mechanized"))
                for t, d in attackers
                for bat in w.countries[t].templates.get(d["template"], {}).get("battalions", ())
            )
            if not has_armor:
                exchange = max(exchange, 1.0 + 1.8 * min(1.0, spear_c))
        return broken or lost_b >= exchange * max(lost_a, 1e-6)

    def vp(self, p):
        return self.w.states[self.geo.state_of[p]].victory_points.get(p, 0.0)

    def array(self, group, q, attacking, encircled, landing=None):
        w = self.w
        terrain = self.geo.categories.get(self.geo.terrain[q], {})
        state = w.states[self.geo.state_of[q]]
        night = self.combat_night
        fort = state.province_buildings.get(q, {}).get("bunker", 0)
        if landing:
            fort += state.province_buildings.get(q, {}).get("coastal_bunker", 0)
        ground = self.geo.terrain[q]
        out = np.zeros((len(group), combat.COLUMNS))
        full = []
        m = self.military
        for i, (tag, d) in enumerate(group):
            country = w.countries[tag]
            s = self.stats(country, d["template"])
            lack = d["lack"] if d["unsupplied"] >= 3 else 0.0
            org_max = s["org"] * (1 - lack * (1 - m.get("SUPPLY_ORG_MAX_CAP", 0.35)))
            effective = min(d["str"], self.fill(d, s))
            attack_stat = defense_stat = 1.0
            kind = s["terrain"]                   # what the battalions' files say of each ground
            here = kind.get(ground, {})
            weather = self.weather.at(q)
            staff = self.team(tag)
            nat = national.land(w, country)
            core = tag in state.cores
            veteran = national.experience_factor(m, d.get("experience", 0.0))
            attack_stat *= veteran * max(0.1, 1 + weather.get("army_attack_factor", 0.0) + nat["army_attack_factor"]
                                         + (nat["army_core_attack_factor"] if core else 0.0)
                                         + (generals.PER_LEVEL["offence"] * staff["attack"] + nat["offence"]
                                            + nat["land_night_attack"] * night if attacking else 0.0))
            defense_stat *= veteran * max(0.1, 1 + nat["army_defence_factor"] + (nat["army_core_defence_factor"] if core else 0.0)
                                          + (0.0 if attacking else generals.PER_LEVEL["defence"] * staff["defense"] + nat["defence"]))
            onto_fort = kind.get("fort", {}) if fort else {}
            if attacking:
                factor = 1 + terrain.get("attack", 0.0) + here.get("attack", 0.0) + onto_fort.get("attack", 0.0)
                river = self.geo.rivers.get((d["province"], q))
                if river:
                    factor += (m.get("RIVER_CROSSING_PENALTY_LARGE" if river == 2 else "RIVER_CROSSING_PENALTY", -0.3)
                               + kind.get("river", {}).get("attack", 0.0))
                factor += FORT * fort + d["plan"]
                if landing:
                    factor += landing["penalty"] + kind.get("amphibious", {}).get("attack", 0.0)
                    attack_stat *= landing["attack"]
                factor *= 1 + m.get("COMBAT_SUPPLY_LACK_ATTACKER_ATTACK", -0.25) * lack
                defense_stat *= ((1 + m.get("COMBAT_SUPPLY_LACK_ATTACKER_DEFEND", -0.65) * lack)
                                / (1 + m.get("COMBAT_SUPPLY_LACK_ATTACKER_ATTACK", -0.25) * lack))
            else:
                factor = 1 + m.get("DIG_IN_FACTOR", 0.02) * d["dug"]
                factor *= 1 + m.get("COMBAT_SUPPLY_LACK_DEFENDER_ATTACK", -0.35) * lack
                defense_stat *= max(0.1, 1 + here.get("defence", 0.0) + onto_fort.get("defence", 0.0)) * (landing["defend"] if landing else 1.0)
                defense_stat *= ((1 + m.get("COMBAT_SUPPLY_LACK_DEFENDER_DEFEND", -0.15) * lack)
                                / (1 + m.get("COMBAT_SUPPLY_LACK_DEFENDER_ATTACK", -0.35) * lack))
            if id(d) in encircled:
                factor *= 1 + m.get("ENCIRCLED_PENALTY", -0.3)
            factor = max(0.1, factor)
            # without fuel the motorised part of the division keeps only OUT_OF_FUEL_EQUIPMENT_MULT
            fuelled = 1 - d.get("dry", 0.0) * s["fuel_share"] * (1 - m.get("OUT_OF_FUEL_EQUIPMENT_MULT", 0.1))
            attack_stat *= fuelled
            defense_stat *= fuelled
            weight = self.air.pressure(tag, q, s["air_attack"])
            defense_stat *= 1 + m.get("ENEMY_AIR_SUPERIORITY_IMPACT", -0.35) * weight
            out[i] = (d["org"] * s["org"], org_max, effective, s["soft_attack"] * attack_stat, s["hard_attack"] * attack_stat,
                      s["defense"] * defense_stat,
                      s["breakthrough"] * defense_stat * max(0.1, 1 + weather.get("breakthrough_factor", 0.0) + nat["breakthrough_factor"]
                                                                     + nat["army_breakthrough_factor"]), s["armor"], s["piercing"],
                      s["hardness"], max(1.0, s["hp"]), s["width"], factor, factor)
            out[i, combat.ORG] = min(out[i, combat.ORG], org_max)
            full.append((country, s, effective))
        return out, full

    def battle(self, q, attackers, defenders, landing=None):
        if not attackers or not defenders:
            return                  # a side left or was destroyed before the day's battle (landings)
        self.battles += 1
        terrain = self.geo.categories.get(self.geo.terrain[q], {})
        directions = len({d["province"] for _, d in attackers})
        width = terrain.get("width", 70) + terrain.get("extra", 35) * (directions - 1)
        a, a_full = self.array(attackers, q, True, set(), landing)
        b, b_full = self.array(defenders, q, False, self.encircled(defenders, q), landing)
        self.use_tactics(q, attackers, defenders, a, b, a_full, b_full, float(width))
        a_order = np.argsort(-a[:, combat.ORG], kind="stable")
        b_order = np.argsort(-b[:, combat.ORG], kind="stable")
        a, b = a[a_order], b[b_order]
        flown = self.air_support(q, a, b, attackers, defenders, True)
        _, broken = self._combat_day(a, b, width, self.side_chances(a_full), self.side_chances(b_full))
        self.strafe(flown, q, True)
        lost_gear = []
        for array, order, group, full in ((a, a_order, attackers, a_full), (b, b_order, defenders, b_full)):
            gear = Counter()
            lost_gear.append(gear)
            for row, i in zip(array, order):
                tag, d = group[i]
                country, s, before = full[i]
                d["fighting"] = True
                d["contact"] = self.w.date.toordinal()
                d["org"] = max(0.0, row[combat.ORG] / s["org"])
                nat = national.land(self.w, country)
                national.gain(d, 24 * self.military.get("UNIT_EXPERIENCE_PER_COMBAT_HOUR", 0.0001)
                              * max(0.0, 1 + nat["experience_gain_army_unit_factor"]) + nat["experience_gain_army_unit"])
                if before > 0 and row[combat.STR] < before:
                    lost = min(d["str"], before - row[combat.STR])      # share of the full division
                    d["str"] = max(0.0, d["str"] - lost)
                    saved = min(self.military.get("MAX_CASUALTY_TRICKLEBACK", 0.95),
                                max(0.0, s["company"]["casualty_trickleback"] + nat["casualty_trickleback"]))
                    country.casualties += lost * s["manpower"] * (1 - saved) * calibration.get(self.w, "land_casualty_scale")
                    self.casualties[tag] += lost * s["manpower"]
                    other = (defenders if group is attackers else attackers)[0][0]
                    country.losses["attack" if group is attackers else "defence", other] += lost * s["manpower"] * (1 - saved)
                    share = lost * self.military.get("EQUIPMENT_COMBAT_LOSS_FACTOR", 0.7)
                    for item in d["held"]:
                        gear[item] += d["held"][item] * min(1.0, share)
                        d["held"][item] *= max(0.0, 1 - share)
        self.capture(attackers, a_full, lost_gear[1])
        self.capture(defenders, b_full, lost_gear[0])
        for tag, d in attackers:
            d["dug"], d["plan"] = 0, max(0.0, d["plan"] - 0.02)
            if d["step"] != q:
                d["step"], d["moved"], d["strategic"] = q, 0.0, False
        for tag, d in defenders:
            d["step"] = None
            if broken or d["org"] <= combat.RETREAT_ORG or d["str"] <= 0.05:
                self.retreat(tag, d, q, {x["province"] for _, x in attackers})
        for tag, d in attackers:
            if d["org"] <= combat.RETREAT_ORG:
                d["step"] = None
            if d["str"] <= 0.05 and d in self.w.countries[tag].divisions:
                self.destroy(tag, d)
        return broken

    def capture(self, group, full, gear):
        """Equipment picked up on the battlefield: the share given by maintenance companies and national modifiers."""
        if not gear or not group:
            return
        ratio = self.military.get("BASE_CAPTURE_EQUIPMENT_RATIO", 0.0)
        ratio += sum(s["company"]["equipment_capture_factor"] + national.land(self.w, c)["equipment_capture_factor"]
                     + national.land(self.w, c)["equipment_capture"] for c, s, _ in full) / len(full)
        if ratio > 0:
            for item, n in gear.items():
                for tag, _ in group:
                    self.w.countries[tag].equipment[item] += min(1.0, ratio) * n / len(group)

    def side_chances(self, full):
        """(reinforce chance added to the base, share of the damage on the first target) of one side."""
        n = max(1, len(full))
        m = self.military
        rate = focus = 0.0
        for country, s, _ in full:
            nat = national.land(self.w, country)
            initiative = s["company"]["initiative"] * (1 + nat["initiative_factor"])
            base = m.get("REINFORCE_CHANCE", 0.02)
            rate += (base * m.get("ARMY_INITIATIVE_REINFORCE_FACTOR", 0.25) * initiative + nat["land_reinforce_rate"]
                     + m.get("SPEED_REINFORCEMENT_BONUS", 0.01) * min(2.0, max(0.0, s["speed"] / 4.0 - 1)))
            focus += nat["coordination_bonus"]
        return rate / n, min(0.9, m.get("DAMAGE_SPLIT_ON_FIRST_TARGET", 0.35) + focus / n)

    def side_facts(self, attacking, group, rows, full, width, q):
        """What a tactic's trigger can look at for one side of a battle."""
        main = Counter(t for t, _ in group).most_common(1)[0][0]
        used = float(rows[:, combat.WIDTH].sum())
        support = sum(s["tracks"].get("combat_support", 0.0) for _, s, _ in full) / max(1, len(full))
        recon = initiative = 0.0
        for country, s, _ in full:
            nat = national.land(self.w, country)
            recon += s["company"]["recon"] * (1 + nat["recon_factor"]) / len(full)
            initiative += s["company"]["initiative"] * (1 + nat["initiative_factor"]) / len(full)
        facts = dict(attacker=attacking, hardness=float(rows[:, combat.HARDNESS].mean()), skill=self.team(main)["skill"],
                     advantage=0.0, artillery=support, frontage_full=used >= width, has_reserves=used > width,
                     terrain=self.geo.terrain.get(q), recon=recon, initiative=initiative)
        return facts, doctrine.effects(self.w, self.w.countries[main]).tactics

    def use_tactics(self, q, attackers, defenders, a, b, a_full, b_full, width, count=True):
        mine, mine_tactics = self.side_facts(True, attackers, a, a_full, width, q)
        theirs, their_tactics = self.side_facts(False, defenders, b, b_full, width, q)
        mine["advantage"] = mine["skill"] - theirs["skill"]
        theirs["advantage"] = theirs["skill"] - mine["skill"]
        # the side that scouts better picks its tactic as if led by RECON_SKILL_IMPACT more levels
        edge = self.military.get("RECON_SKILL_IMPACT", 5) * min(1.0, max(-1.0, mine["recon"] - theirs["recon"]))
        edge += psi.literal(self.w, "land.initiative_skill", 1.0) * (mine["initiative"] - theirs["initiative"])
        mine["advantage"] += edge
        theirs["advantage"] -= edge
        atk, dfn = tactics.expected(self.w.c, mine, theirs, mine_tactics, their_tactics)
        if count:
            self.tactic_effect[0] += atk
            self.tactic_effect[1] += dfn
            self.tactic_effect[2] += 1
        a[:, combat.SOFT] *= max(0.0, 1 + atk)
        a[:, combat.HARD] *= max(0.0, 1 + atk)
        b[:, combat.SOFT] *= max(0.0, 1 + dfn)
        b[:, combat.HARD] *= max(0.0, 1 + dfn)

    def retreat(self, tag, d, q, from_):
        friends = self.friends(tag)
        back = [p for p in self.geo.near.get(q, ()) if self.ctrl.get(p) in friends and p not in from_]
        if d["str"] <= 0.05 or not back:
            self.destroy(tag, d, 0.0 if back else self.military.get("ENCIRCLED_DISBAND_MANPOWER_FACTOR", 0.2))
            return
        d["province"] = max(back, key=lambda p: (len(self.geo.near.get(p, ())), self.vp(p), -p))
        d["step"], d["dug"], d["plan"] = None, 0, 0.0

    # ------------------------------------------------------------------ movement and rest
    def must_stay(self, tag, d, q, here, arrived):
        """Advancing into `q`: not with the last division of a threatened case, nor a third one."""
        if arrived[tag, q] >= ADVANCE_CAP:
            return True
        p = d["province"]
        enemies = self.w.enemies(tag)
        return here[tag, p] <= 1 and any(n != q and self.ctrl.get(n) in enemies for n in self.geo.near.get(p, ()))

    def move(self, where):
        w = self.w
        here = Counter((tag, d["province"]) for tag, c in w.countries.items() for d in c.divisions)
        arrived = Counter()
        for tag in sorted(w.countries):
            country = w.countries[tag]
            if not country.divisions:
                continue
            friends = None
            queue = list(country.divisions)
            budget = {}
            while queue:
                d = queue.pop(0)
                q = d.get("step")
                if q is None:
                    continue
                if friends is None:
                    friends = self.friends(tag)
                holder = self.ctrl.get(q)
                hostile = holder is not None and w.at_war(tag, holder)
                if holder not in friends and not hostile:
                    d["step"] = None
                    continue
                s = self.stats(country, d["template"])
                state = w.states[self.geo.state_of[q]]
                if d.get("strategic") and not hostile:
                    infra = min(5, state.buildings["infrastructure"]) / 5
                    rail = max(self.geo.rails.get(d["province"], {}).get(q, 0), 0) / 5
                    kmh = (self.military.get("STRATEGIC_SPEED_RAIL_BASE", 10) + 25 * rail if rail else
                           self.military.get("STRATEGIC_SPEED_INFRA_BASE", 5) + 10 * infra)
                else:
                    cost = self.geo.categories.get(self.geo.terrain[q], {}).get("cost", 1.0)
                    missing = 5 - min(5, state.buildings["infrastructure"])
                    kmh = s["speed"] / cost * max(0.2, 1 - 0.05 * missing)
                    kind = s["terrain"]
                    kmh *= max(0.1, 1 + kind.get(self.geo.terrain[q], {}).get("movement", 0.0))
                    river = self.geo.rivers.get((d["province"], q))
                    if river:
                        kmh *= max(0.1, 1 + self.military.get("RIVER_CROSSING_SPEED_PENALTY_LARGE" if river == 2
                                                               else "RIVER_CROSSING_SPEED_PENALTY", -0.25)
                                   + kind.get("river", {}).get("movement", 0.0))
                    d["marching"] = True
                    kmh *= max(0.1, 1 + self.weather.at(q).get("army_speed_factor", 0.0))
                    if w.occupied:
                        kmh *= 1 - occupation.penalty(w, d["province"], tag, self.geo)
                    kmh *= 1 - d.get("dry", 0.0) * (1 - self.military.get("OUT_OF_FUEL_SPEED_MULT", 0.4))
                    kmh *= 1 + self.military.get("OUT_OF_SUPPLY_SPEED", -0.8) * d["lack"]
                    if d["fighting"]:
                        kmh *= self.military.get("COMBAT_MOVEMENT_SPEED", 0.33)
                    kmh *= 1 + (self.military.get("ENEMY_AIR_SUPERIORITY_SPEED_IMPACT", -0.3)
                                * self.air.pressure(tag, d["province"], s["air_attack"]))
                if id(d) not in budget:              # a day of road, once; the rest carries over
                    budget[id(d)] = True
                    d["moved"] += max(0.2, kmh) * 24
                enemy_there = hostile and any(w.at_war(tag, t) and x["province"] == q for t, x in where.get(q, ()))
                if d["moved"] < self.geo.distance(d["province"], q) or enemy_there:
                    d["dug"] = 0
                    continue
                if hostile:
                    if self.must_stay(tag, d, q, here, arrived):
                        d["step"], d["moved"] = None, 0.0
                        continue
                    arrived[tag, q] += 1
                    d["post"] = q                    # it holds what it has taken
                here[tag, d["province"]] -= 1
                here[tag, q] += 1
                left = d["moved"] - self.geo.distance(d["province"], q)
                d["province"], d["step"], d["dug"], d["moved"] = q, None, 0, 0.0
                path = d.get("path")
                if not hostile and path and self.ctrl.get(path[0]) in friends:
                    d["step"], d["moved"], d["path"] = path[0], 0.0, path[1:]
                    if left > 0:                     # the day is not over: go on
                        d["moved"] = left
                        queue.append(d)
                    continue
                if hostile and self.ctrl.get(q) == holder:
                    self.take(q, tag)
                    d["org"] = max(0.0, d["org"] - self.military.get("ORG_LOSS_FACTOR_ON_CONQUER", 0.2))

    def rest(self, active):
        w = self.w
        for tag in sorted(active):
            country = w.countries[tag]
            at_war = bool(w.enemies(tag))
            free = None
            for d in list(country.divisions):
                if d.get("sea"):
                    continue
                if at_war:
                    ratio = self.supply_ratio(tag, d["province"])
                    d["lack"] = max(0.0, 1 - ratio)
                    d["unsupplied"] = d["unsupplied"] + 1 if d["lack"] > 0.01 else 0
                else:
                    d["lack"], d["unsupplied"] = 0.0, 0
                self.wear(tag, country, d, at_war)
                if at_war and 1 - d["lack"] < 0.35 and d["unsupplied"] >= 3:
                    severity = self.military.get("OUT_OF_SUPPLY_ATTRITION", 0.2) / 0.2 * min(
                        1.0, d["unsupplied"] / self.military.get("MAX_OUT_OF_SUPPLY_DAYS", 30))
                    e = self.weather.at(d["province"])
                    harsh = severity * (1 + e.get("winter_attrition", 0.0) + e.get("heat_attrition", 0.0) + e.get("attrition", 0.0))
                    self.consume(country, d, self.military.get("OUT_OF_SUPPLY_ATTRITION", 0.2) * harsh)
                    d["org"] = max(0.0, d["org"] - self.military.get("ATTRITION_DAMAGE_ORG", 0.08) * self.military.get("OUT_OF_SUPPLY_ATTRITION", 0.2) * harsh)
                if d["fighting"]:
                    continue
                s = self.stats(country, d["template"])
                cap = 1 - d["lack"] * (1 - self.military.get("SUPPLY_ORG_MAX_CAP", 0.35))
                gain = s["recovery"] * 24 / max(1.0, s["org"])
                gain *= 1 + self.military.get("OUT_OF_SUPPLY_MORALE", -0.2) * d["lack"]
                gain *= max(0.0, 1 + self.weather.at(d["province"]).get("local_org_regain", 0.0))
                d["org"] = min(cap, d["org"] + gain)
                if d["step"] is None:
                    plain = national.land(w, country)
                    deep = ((self.military.get("UNIT_DIGIN_CAP", 5) + s["company"]["entrenchment"] + plain["max_dig_in"])
                            * max(0.0, 1 + plain["max_dig_in_factor"]))
                    d["dug"] = min(deep, d["dug"] + max(0.0, (self.military.get("UNIT_DIGIN_SPEED", 1) + plain["dig_in_speed"])
                                                        * (1 + plain["dig_in_speed_factor"])))
                    if tag in w.aggressors or not at_war:
                        staff = self.team(tag)
                        d["plan"] = min(self.military.get("PLANNING_MAX", 0.3) * (1 + plain["max_planning_factor"]) + plain.get("max_planning", 0.0)
                                        + generals.PER_LEVEL["max_planning"] * staff["planning"],
                                        d["plan"] + self.military.get("PLANNING_GAIN", 0.02) * (
                                            1 + plain.get("planning_speed", 0.0) + generals.PER_LEVEL["planning_speed"] * staff["planning"]))
                if d["str"] < 1.0 and d["lack"] < 0.5 and s["manpower"]:
                    if free is None:
                        from .forces import manpower_free
                        free = manpower_free(w, country)
                    gain = min(0.05, 1.0 - d["str"], max(0.0, free) / s["manpower"])
                    national.dilute(d, gain / max(0.05, d["str"] + gain), self.military, s, national.land(w, country))
                    d["str"] += gain
                    free -= gain * s["manpower"]

    def wear(self, tag, country, d, at_war):
        """Attrition of equipment (terrain, weather, national modifiers) and peacetime exercises."""
        m = self.military
        s = self.stats(country, d["template"])
        nat = national.land(self.w, country)
        p = d["province"]
        rate = 0.0
        if at_war:
            e = self.weather.at(p)
            rate = (self.geo.categories.get(self.geo.terrain.get(p), {}).get("attrition", 0.0) + e.get("attrition", 0.0) + nat["attrition"]
                    + max(0.0, e.get("winter_attrition", 0.0) + nat["winter_attrition"]) * max(0.0, 1 + nat["winter_attrition_factor"])
                    + max(0.0, e.get("heat_attrition", 0.0) + nat["heat_attrition"]) * max(0.0, 1 + nat["heat_attrition_factor"]))
            if d.get("marching"):
                rate *= m.get("ATTRITION_WHILE_MOVING_FACTOR", 1.2)
        else:
            full = min(d["str"], self.fill(d, s)) >= 0.95
            top = (m.get("UNIT_EXP_LEVELS") or (0.1, 0.3, 0.75, 0.9))[int(m.get("TRAINING_MAX_LEVEL", 2)) - 1]
            share = psi.literal(self.w, "land.training_share", 0.5)
            if full and d.get("step") is None and d.get("experience", 0.0) < float(top):
                national.gain(d, share * m.get("UNIT_EXPERIENCE_PER_TRAINING_DAY", 0.0015) * max(0.0, 1 + nat["experience_gain_army_unit_factor"]),
                              float(top))
                rate = share * max(0.0, m.get("TRAINING_ATTRITION", 0.05) * (1 + nat["training_attrition"]))
        if rate > 0:
            self.consume(country, d, rate)

    def consume(self, country, d, rate):
        """Equipment lost in a day to an attrition of `rate` (NMilitary.ATTRITION_EQUIPMENT_LOSS_CHANCE per hour, less by reliability)."""
        m, s = self.military, self.stats(country, d["template"])
        if rate > 0:
            chance = 24 * m.get("ATTRITION_EQUIPMENT_LOSS_CHANCE", 0.005) * rate * psi.literal(self.w, "land.attrition_scale", 1.0)
            for item in d["held"]:
                d["held"][item] *= max(0.0, 1 - min(1.0, chance * max(0.05, 1 - s["reliability"].get(item, 0.8))))

    # ------------------------------------------------------------------ the end of a country
    def surrender_progress(self, tag):
        w = self.w
        total_vp = held = 0.0
        for i in w.owned[tag]:
            state = w.states[i]
            for p, v in state.victory_points.items():
                if p not in self.geo.land:
                    continue
                total_vp += v
                holder = self.ctrl.get(p) or state.controller
                if holder != tag and w.at_war(tag, holder):
                    held += v
        return held / total_vp if total_vp else 0.0

    def surrender_limit(self, tag):
        from . import operations
        country = self.w.countries[tag]
        limit = self.w.c.defines["NCountry"].get("BASE_SURRENDER_LIMIT", 0.8)
        m = total(self.w, country, "surrender_limit", "max_surrender_limit_offset")
        limit += m["surrender_limit"]
        low = max(0.0, (0.5 - war_support(self.w, country)) / 0.5)
        limit += -0.3 * low
        enemies = self.w.enemies(tag)
        if enemies:
            max_collab = max((operations.collaboration_bonus(self.w, e, tag) for e in enemies), default=0.0)
            if max_collab > 0.0:
                limit -= 0.3 * min(1.0, max_collab)
        return min(1.0 + min(0.0, m["max_surrender_limit_offset"]), max(0.2, limit))

    def surrender(self, tag):
        w = self.w
        country = w.countries[tag]
        if country.capitulated or not w.owned[tag]:
            return
        progress = self.surrender_progress(tag)
        if progress < self.surrender_limit(tag) or progress <= 0:
            return
        shares = Counter()
        for i in w.owned[tag]:
            for p, v in w.states[i].victory_points.items():
                holder = self.ctrl.get(p)
                if holder and w.at_war(tag, holder):
                    shares[holder] += v
        if not shares:
            return
        victor = sorted(shares.items(), key=lambda x: (-x[1], x[0]))[0][0]
        victor = w.countries[victor].overlord or victor          # a subject conquers for its master
        self.capitulate(tag, victor)

    def capitulate(self, tag, victor):
        w = self.w
        country = w.countries[tag]
        from . import peace
        shares = peace.contributions(w, tag, self.ctrl)        # war points, before the states change hands
        country.capitulated = True
        w.log(tag, "war", "capitulation", victor)
        for i in list(w.owned[tag]):
            state = w.states[i]
            if state.controller == tag or state.controller is None:
                w.set_controller(state, victor)
            for p in state.provinces:
                if self.held.get(p) == tag:
                    del self.held[p]
                if p in self.ctrl:
                    self.ctrl[p] = self.held.get(p) or state.controller
        self._borders_dirty = True
        for d in list(country.divisions):
            if "org" in d:
                self.destroy(tag, d, 1.0)
        country.divisions, country.training, country.lines = [], [], []
        self.on_capitulation(tag, victor)
        faction = w.faction_of(tag)
        if faction is None:
            peace.after_capitulation(self, tag, victor, shares)
        elif peace.faction_defeated(w, tag):
            losers = [m for m in faction.members
                      if w.owned.get(m) and (m == tag or w.countries[m].capitulated or w.at_war(victor, m))]
            winners = [victor] + [a for a in sorted(w.allies(victor)) if w.exists(a)]
            before = {i: (w.states[i].owner, w.states[i].controller) for l in losers for i in w.owned.get(l, ())}
            peace.global_peace_conference(w, losers, winners)
            changed = [i for i, (o, c) in before.items() if (w.states[i].owner, w.states[i].controller) != (o, c)]
            peace.sync(self, changed)
        self._peace(victor, tag)

    combat_night = combat.NIGHT_HOURS / 24

    def _combat_day(self, a, b, width, mine=(0.0, None), theirs=(0.0, None)):
        if not hasattr(self, "_combat_rng"):               # checkpoint written before this stream existed
            self._combat_rng = random.Random(self.w.settings.seed % (2 ** 31))
        combat.seed(self._combat_rng.getrandbits(31))
        if len(self.constants) < 17:                       # checkpoint written before the last constants existed
            self.constants = combat.constants(self.w)
        c = self.constants.copy()
        c[13], c[14] = mine[0], theirs[0]
        for at, side in ((15, mine), (16, theirs)):
            if side[1] is not None:
                c[at] = side[1]
        return combat.day(a, b, float(width), c)

    def _peace(self, victor, loser):
        """Wars end when nobody on the loser's side can still fight."""
        w = self.w
        side = {loser} | {e for e in w.enemies(victor)}
        if all(w.countries[t].capitulated or not w.owned[t] for t in side):
            for t in side:
                w.wars.discard(frozenset((victor, t)))
                w.war_dates.pop(frozenset((victor, t)), None)
            w.log(victor, "war", "peace", ", ".join(sorted(side)))
