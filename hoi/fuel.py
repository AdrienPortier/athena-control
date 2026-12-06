"""Fuel: stockpile, capacity, what flows in, what the army burns, and what lacking it costs.

Read from the files: BASE_FUEL_*, STARTING_FUEL_RATIO, ARMY_*_FUEL_MULT, ARMY_FUEL_COST_MULT,
OUT_OF_FUEL_*, AUTO_IMPORT_FUEL_TOPPING_START_RATIO, the buildings that add capacity or fuel, the
`fuel_consumption` of equipment and modules.
"""
import math

from clausewitz import items, get


ASSUMPTIONS = [
    "carburant : un bataillon brûle par heure la `fuel_consumption` de chaque type d'équipement dont il a besoin "
    "(sans la multiplier par la quantité), fois ARMY_FUEL_COST_MULT ; en marche et au combat, les deux "
    "s'additionnent ; rien à l'arrêt, en mer ou en transport stratégique ; l'entraînement n'en brûle pas encore",
    "le carburant est une réserve nationale : pas de débit par le ravitaillement ; faute de réserve, la part non "
    "servie réduit la vitesse (OUT_OF_FUEL_SPEED_MULT) et la part d'attaque et de défense venant d'unités à "
    "moteur (OUT_OF_FUEL_EQUIPMENT_MULT)",
    "sous la moitié de la réserve (seuil lu), un pays importe en plus le pétrole qui couvre sa consommation du jour, "
    "avec les usines civiles qui restent après les autres ressources",
    "la marine ne consomme pas encore",
]

_BUILDINGS = {}


def _building(w, name):
    """(capacity in units, fuel per hour) that one level adds."""
    found = _BUILDINGS.get(name)
    if found is None:
        capacity = gain = 0.0
        for _, block in items(w.c.buildings.get(name, []), "country_modifiers"):
            body = get(block, "modifiers", [])
            capacity += float(get(body, "max_fuel_building", 0) or 0) * 1000
            gain += float(get(body, "fuel_gain_from_states", 0) or 0)
        found = _BUILDINGS[name] = (capacity, gain)
    return found


def _from_states(w, tag):
    capacity = gain = 0.0
    for i in w.owned[tag] & w.controlled[tag]:
        for name, level in w.states[i].buildings.items():
            if level:
                c, g = _building(w, name)
                capacity += c * level
                gain += g * level
    return capacity, gain


def total(w, country, *names):
    from .modifiers import total as sum_of      # imported late: the script effects import this module
    return sum_of(w, country, *names)


def capacity(w, country):
    base = w.c.defines["NCountry"]["BASE_FUEL_CAPACITY"]
    mods = total(w, country, "max_fuel_factor")
    return (base + _from_states(w, country.tag)[0]) * max(0.0, 1 + mods["max_fuel_factor"])


def gain_per_day(w, country):
    d = w.c.defines["NCountry"]
    eco = country.eco or {}
    spare = 0.0
    if eco:
        spare = max(0.0, eco["kept"]["oil"] + eco["imports"]["oil"] - eco["needed"]["oil"])
    mods = total(w, country, "fuel_gain_factor", "fuel_gain_factor_from_states")
    refined = _from_states(w, country.tag)[1] * max(0.0, 1 + mods["fuel_gain_factor_from_states"])
    hourly = d["BASE_FUEL_GAIN"] + d["BASE_FUEL_GAIN_PER_OIL"] * spare + refined
    return 24 * hourly * max(0.0, 1 + mods["fuel_gain_factor"])


def stock(w, country):
    if country.fuel is None:
        country.fuel = w.c.defines["NCountry"]["STARTING_FUEL_RATIO"] * capacity(w, country)
    return country.fuel


def oil_wanted(w, country):
    """Oil to import on top of what the lines need, to refill the reserve."""
    d = w.c.defines
    start = d["NTrade"]["AUTO_IMPORT_FUEL_TOPPING_START_RATIO"]
    if not country.fuel_burn or stock(w, country) >= start * capacity(w, country):
        return 0
    short = country.fuel_burn / 24 - d["NCountry"]["BASE_FUEL_GAIN"]
    return max(0, math.ceil(short / d["NCountry"]["BASE_FUEL_GAIN_PER_OIL"]))


def burn(military, stats, division):
    """What one division burns today."""
    if not stats["fuel"] or division.get("sea"):
        return 0.0
    mult = 0.0
    if division.get("marching"):
        mult += military.get("ARMY_MOVEMENT_FUEL_MULT", 1.0)
    if division.get("fighting"):
        mult += military.get("ARMY_COMBAT_FUEL_MULT", 1.0)
    return stats["fuel"] * 24 * mult * military.get("ARMY_FUEL_COST_MULT", 0.5)


def daily(w, theatre):
    """Fill the reserves, serve the divisions; `dry` is the share of its fuel a division did not get."""
    for tag, country in w.countries.items():
        if not w.owned[tag]:
            continue
        reserve = min(capacity(w, country), stock(w, country) + gain_per_day(w, country))
        wanted = 0.0
        thirsty = []
        for d in country.divisions:
            if "org" not in d:
                continue
            stats = theatre.stats(country, d["template"])
            amount = burn(theatre.military, stats, d)
            if amount:
                wanted += amount
                thirsty.append(d)
            else:
                d["dry"] = 0.0 if reserve > 0 or not stats["fuel"] else d.get("dry", 0.0)
        lack = max(0.0, 1 - reserve / wanted) if wanted else 0.0
        for d in thirsty:
            d["dry"] = lack
        country.fuel_burn = wanted + theatre.air.fuel_used.get(tag, 0.0)
        country.fuel = max(0.0, reserve - wanted)
