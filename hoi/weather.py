"""Weather and seasons: a phenomenon, a temperature, snow on the ground and ground water per strategic region.

Read from common/weather.txt (terrain modifiers, mud and snow gain and melt, durations), from the weather block of
every map/strategicregions file (twelve periods: temperature range and the weight of each phenomenon) and from
common/modifiers/00_static_modifiers.txt (what rain, snow, mud, cold and heat do). The formulas the files do not
give are in ASSUMPTIONS.
"""
import random

from clausewitz import items, get, values

from .content import each

ASSUMPTIONS = [
    "météo : une phénomène par région stratégique tiré selon les poids de la période du mois, pour une durée tirée "
    "dans l'intervalle du fichier (plus souvent la plus courte) ; la pluie devient de la neige sous 1 °C de la période "
    "et la neige de la pluie au-dessus ; température : marche aléatoire de ±2 °C par jour bornée à la période",
    "météo : la boue vient de l'eau au sol (gain par pluie, séchage selon la température, gel sous −1 °C), seuil de "
    "5 ; terrain et infrastructure déplacent le seuil comme les fichiers le disent ; la neige au sol gagne 1 par jour de "
    "neige, 5 de blizzard, fond de 0,1 % à 90 % par jour entre 0 et 12 °C ; moyen de 20 à 40, haut au-delà",
    "météo : l'attrition d'hiver, de chaleur et de boue multiplie la perte quotidienne par manque de ravitaillement ; "
    "les effets aériens (efficacité des missions) s'appliquent à l'appui au sol ; détection, accidents, marine et "
    "porte-avions ne sont pas lus",
]
PHENOMENA = ("no_phenomenon", "rain_light", "rain_heavy", "snow", "blizzard", "sandstorm")
WATER_FLOOR = 5.0                      # water_gain_min of weather.txt: below it there is no mud
SNOW_MEDIUM, SNOW_HIGH = 20.0, 40.0


def _lerp(x, a, b, ya, yb):
    if b == a:
        return ya
    t = max(0.0, min(1.0, (x - a) / (b - a)))
    return ya + t * (yb - ya)


class Weather:
    def __init__(self, theatre):
        self.t = theatre
        self.w = theatre.w
        self.rng = random.Random(self.w.settings.seed * 7919 + 1)
        self.region_of = theatre.air.region_of
        self.periods = {}                  # region -> {month: dict}
        settings = {}
        terrain = {}
        for _, root in each("common", "weather.txt"):
            settings = get(root, "settings", [])
            terrain = get(root, "terrain_modifiers", [])
        self.mud = get(settings, "mud", [])
        self.snowing = get(settings, "snowing", [])
        self.temp_limits = {k: [float(x) for x in values(get(get(settings, "temperature", []), k, []))]
                            for k in ("weather_extreme_cold", "weather_very_cold", "weather_very_hot",
                                      "weather_extreme_hot")}
        self.duration = {k: [int(float(x)) for x in values(v)] for k, v in items(get(settings, "duration", []))}
        self.terrain = {}                  # phenomenon -> terrain -> chance increase
        for name, body in items(terrain):
            self.terrain[name] = {get(t, "type").strip('"'): float(get(t, "value")) for _, t in items(body, "terrain")}
        self.static = {}
        for _, root in each("common", "modifiers", "00_static_modifiers.txt"):
            for name, body in items(root):
                if name.startswith("weather_") or name == "flooded":
                    self.static[name] = {k: float(v) for k, v in items(body) if not isinstance(v, list)}
        for _, root in each("map", "strategicregions", "*.txt"):
            for _, block in items(root, "strategic_region"):
                region = int(float(get(block, "id")))
                months = {}
                for _, period in items(get(block, "weather", []), "period"):
                    start = str(next(iter(values(get(period, "between")))))
                    month = int(start.split(".")[1]) if "." in start else 0
                    months[month] = dict(
                        temp=[float(x) for x in values(get(period, "temperature", []))] or [0.0, 10.0],
                        weights={n: float(get(period, n, 0.0)) for n in PHENOMENA})
                if months:
                    self.periods[region] = months
        self.state = {r: dict(phen="no_phenomenon", left=0, temp=None, snow=0.0, water=0.0) for r in self.periods}
        self.today = {}
        self.day_stamp = None

    def day(self):
        month = self.w.date.month - 1
        self.today = {}
        for region, s in self.state.items():
            period = self.periods[region].get(month) or next(iter(self.periods[region].values()))
            lo, hi = period["temp"][0], period["temp"][-1]
            s["temp"] = (lo + hi) / 2 if s["temp"] is None else max(lo, min(hi, s["temp"] + self.rng.uniform(-2.0, 2.0)))
            s["left"] -= 1
            if s["left"] <= 0:
                names = list(period["weights"])
                weights = [period["weights"][n] for n in names]
                s["phen"] = self.rng.choices(names, weights)[0] if sum(weights) > 0 else "no_phenomenon"
                a, b = self.duration.get(s["phen"], [5, 12])
                s["left"] = min(self.rng.randint(a, b), self.rng.randint(a, b))
            if s["phen"] in ("snow", "blizzard") and s["temp"] > 1.0:
                s["phen"] = "rain_light"
            gain = {"rain_light": 0.5, "rain_heavy": 1.8}.get(s["phen"], 0.0)
            s["water"] = min(200.0, s["water"] + gain)
            dry = _lerp(s["temp"], 2.0, 38.0, 0.0005, 0.4)
            s["water"] *= 1 - dry
            if s["temp"] < -1.0:
                s["water"] = 0.0
            if s["phen"] == "snow":
                s["snow"] = min(80.0, s["snow"] + 1.0)
            elif s["phen"] == "blizzard":
                s["snow"] = min(80.0, s["snow"] + 5.0)
            else:
                s["snow"] *= 1 - _lerp(s["temp"], 0.0, 12.0, 0.001, 0.9)

    def at(self, p):
        """Modifiers weather puts on province p today."""
        found = self.today.get(p)
        if found is not None:
            return found
        out = {}
        region = self.region_of.get(p)
        s = self.state.get(region)
        if s is not None and s["temp"] is not None:
            geo = self.t.geo
            category = geo.terrain.get(p)
            names = []
            if s["phen"] != "no_phenomenon":
                names.append("weather_" + s["phen"])
            infra = min(5, self.w.states[geo.state_of[p]].buildings["infrastructure"]) if p in geo.state_of else 0
            wet = s["water"] * (1 + self.terrain.get("mud", {}).get(category, 0.0)) * (1 - 0.8 * infra / 5)
            if wet >= WATER_FLOOR and s["temp"] >= -1.0:
                names.append("weather_mud")
            t = s["temp"] + self.terrain.get("temperature", {}).get(category, 0.0)
            for key in ("weather_extreme_cold", "weather_very_cold", "weather_very_hot", "weather_extreme_hot"):
                lo, hi = self.temp_limits[key][0], self.temp_limits[key][1]
                if lo <= t < hi:
                    names.append(key)
            if s["snow"] >= SNOW_HIGH:
                names.append("weather_ground_snow_high")
            elif s["snow"] >= SNOW_MEDIUM:
                names.append("weather_ground_snow_medium")
            for n in names:
                for k, v in self.static.get(n, {}).items():
                    out[k] = out.get(k, 0.0) + v
        self.today[p] = out
        return out
