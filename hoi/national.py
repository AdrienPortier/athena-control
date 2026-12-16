"""Ce qu'un pays apporte à ses divisions : technologies, esprits, conseillers, compagnies de soutien, expérience.

Lu dans common/technologies (blocs par bataillon ou catégorie), common/units (champs des compagnies de soutien,
`battalion_mult`) et dans les modificateurs nationaux (modifiers.total). Les valeurs viennent des fichiers ; la façon
dont le moteur du jeu les combine n'y est pas écrite : voir ASSUMPTIONS et les entrées `land.*` de hoi/psi.py.
"""
import re
from collections import Counter

from clausewitz import items, get, values

from . import psi
from .arsenal import arsenal, num
from .doctrine import Effects
from .identity_cache import cached

ASSUMPTIONS = [
    "bonus nationaux : les facteurs de même nature s'additionnent entre eux (idées, technologies, conseillers), puis "
    "multiplient la statistique, séparément du terrain et de la préparation",
    "bonus nationaux : army_attack_factor porte sur l'attaque souple et dure, army_defence_factor sur la défense, "
    "army_breakthrough_factor et breakthrough_factor sur la percée ; les variantes *_core_* valent sur ses propres états",
    "bataillons : army_<type>_attack_factor porte sur les bataillons de la catégorie GROUPS ci-dessous",
    "compagnies de soutien : leurs bonus de terrain s'ajoutent en entier à la moyenne des bataillons de ligne ; "
    "`battalion_mult` avec `add = yes` ajoute des points à chaque bataillon visé, sinon c'est un facteur",
    "expérience : niveau = nombre de seuils UNIT_EXP_LEVELS atteints ; attaque et défense x (1 + EXPERIENCE_COMBAT_FACTOR x "
    "(niveau - ARMY_EXP_BASE_LEVEL)), soit -25 % à +75 % ; les recrues diluent l'expérience au prorata des hommes remplacés",
    "expérience : en paix, une part TRAINING_SHARE des divisions complètes s'entraîne jusqu'au niveau TRAINING_MAX_LEVEL ; "
    "l'usure de matériel de l'exercice suit la règle d'attrition",
    "attrition : part de matériel perdue par jour = attrition x 24 x ATTRITION_EQUIPMENT_LOSS_CHANCE x (1 - fiabilité, au moins 5 %), "
    "x ATTRITION_WHILE_MOVING_FACTOR en marche ; attrition = terrain, météo (acclimatation exclue) et modificateurs nationaux",
    "reconnaissance et initiative : elles ajoutent RECON_SKILL_IMPACT et INITIATIVE_SKILL niveaux de chef par point dans le "
    "choix des tactiques ; l'initiative augmente aussi la chance d'entrée des réserves",
    "hôpital : `casualty_trickleback` rend cette part des hommes perdus ; `experience_loss_factor` réduit la dilution",
]
TRAINING_SHARE = 0.5          # ASSUMED: share of the full-strength divisions that exercise in peacetime
INITIATIVE_SKILL = 1.0        # ASSUMED: leader levels one point of initiative is worth in the choice of tactics

# army_<key>_attack_factor / _defence_factor / _speed_factor -> battalions concerned (category or battalion name)
GROUPS = {
    "army_infantry": ("category_light_infantry", "category_cavalry"), "army_armor": ("category_all_armor",),
    "army_artillery": ("category_artillery",), "motorized": ("motorized",), "mechanized": ("mechanized",),
    "cavalry": ("category_cavalry",), "special_forces": ("category_special_forces",), "mountaineers": ("category_mountaineers",),
    "marines": ("category_marines",), "paratrooper": ("category_paratroopers", "paratrooper"), "rocket": ("category_rocket_artillery",),
    "rangers": ("category_rangers",), "militia": ("militia",),
}
FIELDS = {"attack": ("soft_attack", "hard_attack"), "defence": ("defense",), "breakthrough": ("breakthrough",),
          "max_org": ("org_factor",), "speed": ("maximum_speed",)}
SUB_UNIT = re.compile(r"^modifier_army_sub_unit_(.+)_(attack|defence|breakthrough|max_org|speed)_factor$")

LAND = (
    "army_attack_factor", "army_defence_factor", "offence", "defence", "army_breakthrough_factor", "breakthrough_factor",
    "army_core_attack_factor", "army_core_defence_factor", "army_org", "army_org_factor", "army_morale", "army_morale_factor",
    "army_strength_factor", "army_speed_factor", "army_armor_speed_factor", "army_attack_speed_factor", "attack_bonus_against",
    "defense_bonus_against", "land_night_attack", "dig_in_speed", "dig_in_speed_factor", "max_dig_in", "max_dig_in_factor",
    "planning_speed", "max_planning", "max_planning_factor", "supply_consumption_factor", "army_fuel_consumption_factor",
    "attrition", "winter_attrition", "winter_attrition_factor", "heat_attrition", "heat_attrition_factor",
    "out_of_supply_factor", "org_loss_when_moving", "experience_gain_army_unit", "experience_gain_army_unit_factor",
    "experience_loss_factor", "training_attrition", "land_reinforce_rate", "initiative_factor", "recon_factor", "recon_factor_while_entrenched",
    "coordination_bonus", "army_org_regain", "casualty_trickleback", "equipment_capture_factor", "equipment_capture",
    "terrain_penalty_reduction", "river_crossing_factor", "amphibious_invasion", "amphibious_invasion_defence",
    "cas_damage_reduction", "army_bonus_air_superiority_factor", "enemy_army_bonus_air_superiority_factor", "rail_gun_bombardment_factor",
    "land_equipment_upgrade_xp_cost", "special_forces_cap", "special_forces_min",
    "army_leader_start_attack_level", "army_leader_start_defense_level",
)
GROUP_NAMES = tuple(f"{g}_{f}_factor" for g in GROUPS for f in ("attack", "defence", "speed"))


# ------------------------------------------------------------------ what the modifiers of the day say
def _sub_unit_names(w):
    """Every modifier_army_sub_unit_* name written in the ideas, dynamic modifiers and traits read by the simulator."""
    found = getattr(w.c, "_sub_unit_modifiers", None)
    if found is None:
        names = set()
        pools = [get(b, "modifier", []) for _, b in w.c.ideas.values()] + list(w.c.dynamic_modifiers.values())
        for body in pools:
            if isinstance(body, list):
                names.update(k for k, _ in items(body) if isinstance(k, str) and SUB_UNIT.match(k))
        found = w.c._sub_unit_modifiers = tuple(sorted(names))
    return found


def land(w, country):
    """{modifier: value} of the day for this country; `key` identifies the part that changes a division's statistics."""
    cache = w.__dict__.setdefault("national_cache", {})
    hit = cache.get(country.tag)
    if hit is not None and hit[0] == w.date:
        return hit[1]
    from .modifiers import total
    from .doctrine import effects
    found = total(w, country, *LAND, *GROUP_NAMES, *_sub_unit_names(w))
    for k, v in effects(w, country).plain.items():        # the doctrines' own country modifiers
        if k in found:
            found[k] += v
    scale = psi.literal(w, "land.national_bonus", 1.0)
    if scale != 1.0:
        found = {k: v * scale for k, v in found.items()}
    found["key"] = tuple((k, round(v, 5)) for k, v in found.items() if v and k in _STATIC_KEYS(w))
    cache[country.tag] = (w.date, found)
    return found


def _STATIC_KEYS(w):
    found = getattr(w.c, "_national_static", None)
    if found is None:
        found = w.c._national_static = frozenset(
            GROUP_NAMES + _sub_unit_names(w) + ("army_org", "army_org_factor", "army_morale", "army_morale_factor", "army_strength_factor",
                                                 "army_speed_factor", "army_armor_speed_factor", "supply_consumption_factor", "army_org_regain",
                                                 "army_fuel_consumption_factor"))
    return found


# ------------------------------------------------------------------ battalions
_TECH = {}


def _tech_blocks(c):
    """technology -> blocks whose name is a battalion or a category of battalions."""
    def build():
        units = arsenal(c).units
        known = set(units) | {k for b in units.values() for k in values(get(b, "categories", []))}
        out = {}
        for name, body in c.technologies.items():
            rows = [x for x in body if isinstance(x[2], list) and x[0] in known]
            if rows:
                out[name] = rows
        return out
    return cached(_TECH, c, build)


class Units:
    """Bonuses of one country's battalions: doctrines, technologies and national modifiers added up."""

    def __init__(self, w, country, doctrines):
        self.doctrines = doctrines
        self.tech = Effects()
        self.ground = {}                     # battalion or category -> {terrain: Counter(attack, defence, movement)}
        self.mult = []                       # battalion_mult blocks the technologies add to a support company
        blocks = _tech_blocks(w.c)
        for t in sorted(country.techs):
            for key, _, body in blocks.get(t, ()):
                self.tech.add([(key, "=", [x for x in body if not isinstance(x[2], list)])])
                for k, v in items(body):
                    if k == "battalion_mult":
                        self.mult.append((key, v))
                    elif isinstance(v, list):
                        row = self.ground.setdefault(key, {}).setdefault(k, Counter())
                        for f, x in items(v):
                            row[f] += num(x)
        self.own = {}                        # battalion or category -> Counter(stat)
        self.mods = m = land(w, country)
        for g, keys in GROUPS.items():
            for field in ("attack", "defence", "speed"):
                self._add(keys, field, m.get(f"{g}_{field}_factor", 0.0))
        for name in _sub_unit_names(w):
            u, field = SUB_UNIT.match(name).groups()
            self._add((u,), field, m.get(name, 0.0))
        self.memo = {}

    def _add(self, keys, field, v):
        if v:
            for k in keys:
                row = self.own.setdefault(k, Counter())
                for stat in FIELDS[field]:
                    row[stat] += v

    @staticmethod
    def keys(name, unit):
        return [name] + values(get(unit, "categories", []))

    def for_unit(self, name, unit):
        found = self.memo.get(name)
        if found is None:
            found = Counter(self.doctrines.for_unit(name, unit))
            for k, v in self.tech.for_unit(name, unit).items():
                found[k] += v
            seen = set()                     # a battalion in two groups of the same modifier receives it once
            for k in self.keys(name, unit):
                row = self.own.get(k)
                if row is not None and id(row) not in seen:
                    seen.add(id(row))
                    for stat, v in row.items():
                        found[stat] += v
            self.memo[name] = found
        return found

    def for_ground(self, name, unit):
        out = {}
        for k in self.keys(name, unit):
            for terrain, row in self.ground.get(k, {}).items():
                into = out.setdefault(terrain, Counter())
                for f, v in row.items():
                    into[f] += v
        return out


def with_support(w, template, units):
    """{battalion: Counter(stat -> bonus)}: `battalion_mult` of the support companies, ready for arsenal.combat."""
    all_units = arsenal(w.c).units
    blocks = []
    for s in template["support"] + template["battalions"]:
        unit = all_units.get(s)
        if unit is None:
            continue
        blocks += [v for _, v in items(unit, "battalion_mult")]
        mine = set(units.keys(s, unit))
        blocks += [v for key, v in units.mult if key in mine]
    out = {}
    for name in set(template["battalions"] + template["support"]):
        unit = all_units.get(name)
        if unit is None:
            continue
        found = Counter(units.for_unit(name, unit))
        cats = set(values(get(unit, "categories", []))) | {name}
        for b in blocks:
            if get(b, "category") in cats or get(b, "unit") in cats:
                points = get(b, "add") == "yes"
                for k, v in items(b):
                    if k not in ("category", "unit", "add") and not isinstance(v, list):
                        x = num(v)
                        if k in ("max_strength", "max_organisation") and not points:
                            x *= num(get(unit, k, 0))          # these two are read as points, the others as factors
                        found[k] += x
        out[name] = found
    return out


def company_effects(w, template, bonus):
    """Fields of the files that act on the whole division: recon, entrenchment, hospital, logistics, maintenance, signals."""
    units = arsenal(w.c).units
    out = Counter()
    line = [n for n in template["battalions"] if n in units]
    for name in [n for n in template["battalions"] + template["support"] if n in units]:
        extra = bonus.get(name, {})
        for k in ("recon", "entrenchment", "initiative", "casualty_trickleback", "experience_loss_factor", "reliability_factor",
                  "equipment_capture_factor", "supply_consumption_factor", "fuel_consumption_factor", "suppression_factor"):
            out[k] += num(get(units[name], k, 0)) + extra.get(k, 0.0)
        out["suppression"] += num(get(units[name], "suppression", 0)) * (1 + extra.get("suppression", 0.0))
    out["special"] = sum(get(units[n], "special_forces") == "yes" for n in line)
    return out


# ------------------------------------------------------------------ experience
def level(military, experience):
    """0 green, 1 trained, 2 regular, 3 seasoned, 4 veteran."""
    steps = military.get("UNIT_EXP_LEVELS") or (0.1, 0.3, 0.75, 0.9)
    return sum(1 for x in steps if experience >= float(x) - 1e-9)


def experience_factor(military, experience):
    return 1 + military.get("EXPERIENCE_COMBAT_FACTOR", 0.25) * (level(military, experience) - military.get("ARMY_EXP_BASE_LEVEL", 1))


def gain(d, amount, cap=1.0):
    now = d.get("experience", 0.0)
    if now < cap:
        d["experience"] = min(cap, now + max(0.0, amount))


def dilute(d, replaced, military, stats, mods):
    """`replaced`: share of the division's men who are recruits."""
    keep = military.get("EXPERIENCE_LOSS_FACTOR", 1.0) * max(0.0, 1 + stats["company"]["experience_loss_factor"]
                                                             + mods.get("experience_loss_factor", 0.0))
    d["experience"] = max(0.0, d.get("experience", 0.0) * (1 - min(1.0, replaced * keep)))
