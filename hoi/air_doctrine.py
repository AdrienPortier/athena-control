"""Air doctrines: grand doctrine, subdoctrines on four tracks, mastery and its rewards (lot 5, model of doctrine.py).

Read from common/doctrines: the three grand doctrines of the `air` folder (effects, tracks, milestones), every
subdoctrine of subdoctrines/air (activation effects, five rewards, track), the four tracks of
tracks/air_doctrine_track.txt (equipment that feeds the mastery, multiplier); the cost, the mastery needed for a
reward and the monthly cap come from NDoctrines. hoi/doctrine.py is limited to the land folder and is not touched:
the air state lives in `country.doctrine["air"]`. What the files do not give is in ASSUMPTIONS.
Effects are plain country modifiers (`air_mission_efficiency`...) and category blocks
(`category_fighter = { air_agility = 0.1 }`): `bonus` and `unit_bonus` give them to hoi/air.py.
"""
from collections import Counter

from clausewitz import items, get, values

from .content import each
from .doctrine import Effects, NOT_EFFECTS, _first

ASSUMPTIONS = [
    "doctrine aérienne : l'expérience de l'air (country.xp['air']) vient de l'entraînement et des missions des "
    "escadres (hoi/air.py) ; la maîtrise d'une piste gagne MAX_MONTHLY_MASTERY_GAIN × min(1, effectifs des avions de "
    "la piste × multiplicateur / BASE_MASTERY_GAIN_TARGET_MANPOWER), au dixième hors mission ; un avion compte pour "
    "20 hommes (le `manpower` des fiches d'avions)",
    "doctrine aérienne : les blocs `category_*` sont des facteurs (1 + valeur) sur la statistique de l'avion de la "
    "catégorie ; les modificateurs simples sont additionnés avec ceux des idées et des technologies",
    "doctrine aérienne : même règle d'achat que la doctrine terrestre (grande doctrine, puis pistes dans l'ordre, "
    "sous-doctrine de plus fort ai_will_do payable), une fois par semaine",
]
FOLDER = "air"
MEN_PER_PLANE = 20.0           # `manpower` of the aircraft files (fighter, bombers)
# aircraft archetype -> equipment types of the track definitions, and the `category_*` block that counts for it
TYPES = {
    "small_plane_airframe": ("fighter", "category_fighter"),
    "jet_fighter_equipment": ("fighter", "category_fighter"),
    "small_plane_cas_airframe": ("cas", "category_cas"),
    "small_plane_naval_bomber_airframe": ("naval_bomber", "category_nav_bomber"),
    "small_plane_suicide_airframe": ("suicide", "category_cas"),
    "medium_plane_airframe": ("tactical_bomber", "category_tac_bomber"),
    "jet_tac_bomber_equipment": ("tactical_bomber", "category_tac_bomber"),
    "medium_plane_fighter_airframe": ("heavy_fighter", "category_heavy_fighter"),
    "medium_plane_scout_plane_airframe": ("scout_plane", "category_scout_plane"),
    "large_plane_airframe": ("strategic_bomber", "category_strat_bomber"),
    "jet_strat_bomber_equipment": ("strategic_bomber", "category_strat_bomber"),
    "strat_bomber_intercontinental_equipment": ("strategic_bomber", "category_strat_bomber"),
    "large_plane_maritime_patrol_plane_airframe": ("maritime_patrol_plane", "category_maritime_patrol_bomber"),
    "cv_small_plane_airframe": ("fighter", "category_carrier_fighter"),
    "cv_small_plane_cas_airframe": ("cas", "category_carrier_cas"),
    "cv_small_plane_naval_bomber_airframe": ("naval_bomber", "category_carrier_nav_bomber"),
}
STATS = ("air_attack", "air_defence", "air_agility", "air_range", "maximum_speed", "air_ground_attack",
         "air_bombing", "naval_strike_attack", "naval_strike_targetting")


class Doctrines:
    def __init__(self, c):
        self.grand, self.subs, self.tracks = {}, {}, {}
        for _, root in each("common", "doctrines", "grand_doctrines", "air_grand_doctrines.txt"):
            for name, body in items(root):
                if isinstance(body, list) and get(body, "folder") == FOLDER:
                    self.grand[name] = body
        for _, root in each("common", "doctrines", "subdoctrines", "air", "*.txt"):
            for name, body in items(root):
                if isinstance(body, list):
                    self.subs[name] = body
        for _, root in each("common", "doctrines", "tracks", "air_doctrine_track.txt"):
            for name, body in items(root):
                if isinstance(body, list):
                    self.tracks[name] = body
        d = c.defines["NDoctrines"] if "NDoctrines" in c.defines else {}
        self.reward = float(d.get("DEFAULT_REWARD_MASTERY", 100.0))
        self.monthly = float(d.get("MAX_MONTHLY_MASTERY_GAIN", 40.0))
        self.target = float(d.get("BASE_MASTERY_GAIN_TARGET_MANPOWER", 100000.0))
        self.training = float(d.get("TRAINING_MASTERY_GAIN_FACTOR", 0.1))
        self.track_of = {n: _first(get(b, "track")) for n, b in self.subs.items()}
        self.rewards = {n: [x for _, x in items(get(b, "rewards", []))] for n, b in self.subs.items()}
        self.mastery_needed = {n: [self._need(x) for x in r] for n, r in self.rewards.items()}
        self.members = {}            # track -> (equipment types, multiplier)
        for t, body in self.tracks.items():
            m = get(body, "mastery", [])
            self.members[t] = (set(values(get(m, "equipment", []))), float(get(m, "multiplier", 1.0)))

    def _need(self, block):
        found = get(block, "mastery")
        return float(found) if found is not None and not isinstance(found, list) else self.reward


_CACHE = {}


def doctrines(c):
    found = _CACHE.get(id(c))
    if found is None:
        found = _CACHE[id(c)] = Doctrines(c)
    return found


def state(country):
    """The air part of the country's doctrine state (created on first use)."""
    return country.doctrine.setdefault("air", dict(grand=None, subs={}, mastery=Counter(), rev=0, cache=None))


def effects(w, country):
    """What the country's air doctrines give today; recomputed when they or the mastery changed."""
    s = state(country)
    if s["cache"] is not None and s["cache"][0] == s["rev"]:
        return s["cache"][1]
    d = doctrines(w.c)
    out = Effects()
    out.milestones = []
    name = s["grand"]
    if name in d.grand:
        body = d.grand[name]
        out.add([x for x in body if x[0] not in NOT_EFFECTS])
        done = [t for t, sub in s["subs"].items()
                if d.mastery_needed.get(sub) and s["mastery"][sub] >= sum(d.mastery_needed[sub])]
        order = list(values(get(body, "tracks", [])))
        marks = list(values(get(body, "milestones", [])))
        for track in done:
            if track in order and order.index(track) < len(marks):
                out.add(marks[order.index(track)])
                out.milestones.append(track)
    for track, sub in s["subs"].items():
        body = d.subs.get(sub)
        if body is None:
            continue
        out.add([x for x in body if x[0] not in NOT_EFFECTS])
        spent = 0.0
        for need, block in zip(d.mastery_needed[sub], d.rewards[sub]):
            spent += need
            if s["mastery"][sub] >= spent:
                out.add(block)
    s["cache"] = (s["rev"], out)
    return out


def bonus(w, country, name):
    """Sum of the plain modifier `name` given by the country's air doctrines."""
    return effects(w, country).plain.get(name, 0.0)


def category_of(item):
    found = TYPES.get(item)
    return found[1] if found else None


def unit_bonus(w, country, item, stat):
    """Factor to add to `stat` of the aircraft `item` (e.g. `air_agility` of `category_fighter`)."""
    cat = category_of(item)
    if cat is None:
        return 0.0
    return effects(w, country).unit.get(cat, {}).get(stat, 0.0)


def set_grand(country, name):
    s = state(country)
    s["grand"] = name
    s["rev"] += 1


def set_sub(w, country, name):
    track = doctrines(w.c).track_of.get(name)
    if track is None:
        return False
    s = state(country)
    s["subs"][track] = name
    s["rev"] += 1
    return True


def cost(w, country, base):
    from .modifiers import total
    name = "air_doctrine_cost_factor"
    cut = sum(r["amount"] for r in state(country).get("reductions", ()) if r["uses"] > 0)
    return base * max(0.1, 1 + total(w, country, name)[name] - cut)


def spend_reductions(country):
    s = state(country)
    kept = []
    for r in s.get("reductions", ()):
        if r["uses"] > 0:
            r["uses"] -= 1
        if r["uses"] > 0:
            kept.append(r)
    if "reductions" in s:
        s["reductions"] = kept


def mastery_gain(w, country, flew):
    """Mastery each track with a subdoctrine gains in one day."""
    d = doctrines(w.c)
    s = state(country)
    if not s["subs"]:
        return {}
    out = {}
    for track, sub in s["subs"].items():
        types, multiplier = d.members.get(track, (set(), 1.0))
        men = sum(n * MEN_PER_PLANE for item, n in country.air.items() if TYPES.get(item, ("",))[0] in types)
        boost = 1 + sum(b["bonus"] for b in s.get("bonuses", ())
                        if b["track"] in (None, track) and (b["until"] is None or b["until"] >= w.date))
        out[sub] = d.monthly / 30.0 * min(1.0, men * multiplier / d.target) * (1.0 if flew else d.training) * max(0.0, boost)
    return out


def daily(w, flying):
    """One day: mastery, and each week what the countries buy with their air experience.

    `flying`: tags whose aircraft flew a mission today (mastery at full rate; training counts a tenth)."""
    d = doctrines(w.c)
    from .script import Ctx, weight
    day = w.date.toordinal()
    for tag in sorted(w.countries):
        country = w.countries[tag]
        if country.capitulated or not any(n >= 1 for n in country.air.values()):
            continue
        s = state(country)
        if s.get("bonuses"):
            s["bonuses"] = [b for b in s["bonuses"] if b["until"] is None or b["until"] >= w.date]
        for sub, gain in mastery_gain(w, country, tag in flying).items():
            if gain > 0:
                before = s["mastery"][sub]
                s["mastery"][sub] += gain
                total = 0.0
                for need in d.mastery_needed.get(sub, []):
                    total += need
                    if before < total <= s["mastery"][sub]:
                        s["rev"] += 1
        if (day + len(tag)) % 7 == 0:
            _buy(w, country, d, Ctx(w, country), weight)


def _buy(w, country, d, ctx, weight):
    s = state(country)
    xp = country.xp["air"]
    pref = (getattr(w, "doctrine_policy", None) or {}).get(country.tag, {}).get("air")
    if s["grand"] is None or (pref in d.grand and s["grand"] != pref):
        if pref in d.grand:
            best = pref
        else:
            scored = sorted(((weight(ctx, get(b, "ai_will_do", 1.0), 1.0), n) for n, b in d.grand.items()), reverse=True)
            if not scored or scored[0][0] <= 0:
                return
            best = scored[0][1]
        price = cost(w, country, float(get(d.grand[best], "xp_cost", 100)))
        if xp >= price:
            country.xp["air"] -= price
            spend_reductions(country)
            set_grand(country, best)
        return
    for track in values(get(d.grand[s["grand"]], "tracks", [])):
        if track in s["subs"]:
            continue
        candidates = [n for n, t in d.track_of.items() if t == track and n not in s["subs"].values()]
        scored = sorted(((weight(ctx, get(d.subs[n], "ai_will_do", 1.0), 1.0), n) for n in candidates), reverse=True)
        scored = [x for x in scored if x[0] > 0]
        if not scored:
            continue
        best = scored[0][1]
        price = cost(w, country, float(get(d.subs[best], "xp_cost", 100)))
        if country.xp["air"] >= price:
            country.xp["air"] -= price
            spend_reductions(country)
            set_sub(w, country, best)
        return                                # one purchase per week, in track order
