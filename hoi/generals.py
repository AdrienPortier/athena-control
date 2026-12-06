"""Army commanders: the skills of the characters a country has recruited, and what they give the armies.

Read from common/characters (corps commanders and field marshals: skill, attack, defence, planning and
logistics levels, traits), common/unit_leader (what each level gives, what each trait adds to the levels).
"""
import math

from clausewitz import items, get, values

from .content import each

ASSUMPTIONS = [
    "généraux : le jeu confie chaque armée à un chef choisi par le joueur ou l'IA ; le simulateur prend la "
    "moyenne des meilleurs chefs recrutés (un par 12 divisions, les places sans chef comptent pour 0 niveau), "
    "chefs et maréchaux confondus, comme un seul état-major du pays",
    "généraux : seuls les niveaux comptent (offensive +2,5 %, défensive +2,5 %, planification +5 % de vitesse et "
    "+2 % de plafond, logistique −2,5 % de consommation par niveau) ; les effets propres aux traits ne sont pas lus, "
    "seuls les niveaux qu'ils ajoutent le sont ; pas d'expérience ni de promotion des chefs en cours de partie",
]
PER_LEVEL = {"offence": 0.025, "defence": 0.025, "planning_speed": 0.05, "max_planning": 0.02, "supply": -0.025}
DIVISIONS_PER_LEADER = 12
STATS = ("attack", "defense", "planning", "logistics")


class Generals:
    def __init__(self, c):
        self.leaders = {}
        trait_levels = {}
        for _, root in each("common", "unit_leader", "00_traits.txt"):
            for _, body in items(root):
                for name, b in items(body):
                    if isinstance(b, list):
                        trait_levels[name] = {s: int(float(get(b, f"{s}_skill", 0))) for s in STATS}
        for _, root in each("common", "characters", "*.txt"):
            for k, body in items(root):
                if k != "characters":
                    continue
                for name, b in items(body):
                    if not isinstance(b, list):
                        continue
                    for kind in ("field_marshal", "corps_commander"):
                        block = get(b, kind)
                        if not block:
                            continue
                        level = {s: int(float(get(block, f"{s}_skill", 1))) for s in STATS}
                        for trait in values(get(block, "traits", [])):
                            for s, v in trait_levels.get(trait, {}).items():
                                level[s] += v
                        level = {s: max(1, min(10, v)) for s, v in level.items()}
                        level["skill"] = int(float(get(block, "skill", 1)))
                        level["kind"] = kind
                        self.leaders[name] = level


_CACHE = {}


def generals(c):
    found = _CACHE.get(id(c))
    if found is None:
        found = _CACHE[id(c)] = Generals(c)
    return found


def team(w, country):
    """Average levels of the staff a country can field: attack, defense, planning, logistics, skill."""
    g = generals(w.c).leaders
    mine = [g[n] for n in country.characters if n in g and n not in country.dead_characters]
    places = max(1, math.ceil(len(country.divisions) / DIVISIONS_PER_LEADER))
    mine.sort(key=lambda x: -(x["attack"] + x["defense"] + x["planning"] + x["logistics"]))
    chosen = mine[:places]
    out = {s: sum(x[s] for x in chosen) / places for s in STATS + ("skill",)}
    return out
