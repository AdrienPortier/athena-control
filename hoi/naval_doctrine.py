"""Naval doctrines: grand doctrine, subdoctrines on four tracks, mastery and its rewards (lot 7).

Read from common/doctrines: the three grand doctrines of the `naval` folder (effects, tracks, milestones), every
subdoctrine of subdoctrines/sea (activation effects, five rewards, track), the four tracks of
tracks/sea_doctrine_tracks.txt (equipment that feeds the mastery, multiplier); the cost, the mastery needed for a
reward and the monthly cap come from NDoctrines. The naval state lives in `country.doctrine["sea"]`.
What the files do not give is in ASSUMPTIONS.
"""
from collections import Counter

from clausewitz import items, get, values

from . import doctrine
from .arsenal import arsenal
from .content import each
from .doctrine import NOT_EFFECTS, _first

ASSUMPTIONS = [
    "doctrine navale : l'expérience navale (country.xp['navy']) vient de hoi/navy.py ; la maîtrise d'une piste "
    "gagne MAX_MONTHLY_MASTERY_GAIN × min(1, effectifs des navires de la piste × multiplicateur / "
    "BASE_MASTERY_GAIN_TARGET_MANPOWER), au dixième hors combat naval ou guerre de course (TRAINING_MASTERY_GAIN_FACTOR)",
    "doctrine navale : les récompenses et jalons suivent NDoctrines ; les blocs `modifier` internes sont ajoutés aux "
    "modificateurs simples du pays ; seuls les modificateurs lus par hoi/navy.py agissent en mer",
    "doctrine navale : même règle d'achat hebdomadaire que la doctrine aérienne (grande doctrine, puis pistes dans "
    "l'ordre, sous-doctrine de plus fort ai_will_do payable avec country.xp['navy'])",
]
FOLDER = "naval"
ARCH_TYPE = {
    "ship_hull_heavy": "capital_ship",
    "ship_hull_carrier": "carrier",
    "ship_hull_cruiser": "screen_ship",
    "ship_hull_light": "screen_ship",
    "ship_hull_submarine": "submarine",
}
FALLBACK_MP = {
    "capital_ship": 6000.0,
    "carrier": 4000.0,
    "screen_ship": 400.0,
    "submarine": 200.0,
}


class Effects(doctrine.Effects):
    """Country and hull-category modifiers of naval doctrines, flattening nested `modifier` blocks."""

    def add(self, block):
        rest = []
        for k, v in items(block):
            if k == "modifier" and isinstance(v, list):
                self.add(v)
            else:
                rest.append((k, "=", v))
        if rest:
            super().add(rest)


class Doctrines:
    """Definitions of naval grand doctrines, subdoctrines, and tracks read from common/doctrines."""

    def __init__(self, c):
        self.grand, self.subs, self.tracks = {}, {}, {}
        for _, root in each("common", "doctrines", "grand_doctrines", "sea_grand_doctrines.txt"):
            for name, body in items(root):
                if isinstance(body, list) and get(body, "folder") == FOLDER:
                    self.grand[name] = body
        for _, root in each("common", "doctrines", "subdoctrines", "sea", "*.txt"):
            for name, body in items(root):
                if isinstance(body, list):
                    self.subs[name] = body
        for _, root in each("common", "doctrines", "tracks", "sea_doctrine_tracks.txt"):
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
    """Cached naval doctrine definitions for Content `c`."""
    found = _CACHE.get(id(c))
    if found is None:
        found = _CACHE[id(c)] = Doctrines(c)
    return found


def state(country):
    """The sea part of the country's doctrine state (created on first use)."""
    return country.doctrine.setdefault("sea", dict(grand=None, subs={}, mastery=Counter(), rev=0, cache=None))


def effects(w, country):
    """What the country's naval doctrines give today; recomputed when they or the mastery changed."""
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
    """Sum of the plain modifier `name` given by the country's naval doctrines."""
    return effects(w, country).plain.get(name, 0.0)


def set_grand(country, name):
    """Assign the country's naval grand doctrine and invalidate its effect cache."""
    s = state(country)
    s["grand"] = name
    s["rev"] += 1


def set_sub(w, country, name):
    """Assign a naval subdoctrine to its track and invalidate the effect cache."""
    track = doctrines(w.c).track_of.get(name)
    if track is None:
        return False
    s = state(country)
    s["subs"][track] = name
    s["rev"] += 1
    return True


def add_mastery(w, country, name, amount):
    """Add mastery points to subdoctrine `name` and invalidate the effect cache."""
    s = state(country)
    s["mastery"][name] += amount
    s["rev"] += 1


def cost(w, country, base):
    """XP cost of a naval doctrine after `naval_doctrine_cost_factor` and active `reductions`."""
    from .modifiers import total
    name = "naval_doctrine_cost_factor"
    cut = sum(r["amount"] for r in state(country).get("reductions", ()) if r["uses"] > 0)
    return base * max(0.1, 1 + total(w, country, name)[name] - cut)


def spend_reductions(country):
    """Consume one use of each active naval doctrine cost reduction."""
    s = state(country)
    kept = []
    for r in s.get("reductions", ()):
        if r["uses"] > 0:
            r["uses"] -= 1
        if r["uses"] > 0:
            kept.append(r)
    if "reductions" in s:
        s["reductions"] = kept


def _ship_types_and_manpower(w, hull):
    from .navy import hulls
    a = arsenal(w.c)
    body = a.equipment.get(hull)
    raw_type = get(body, "type") if body is not None else None
    if raw_type is None and body is not None:
        arch = get(body, "archetype")
        if arch and arch in a.equipment:
            raw_type = get(a.equipment[arch], "type")
    if isinstance(raw_type, list):
        ship_types = set(values(raw_type))
    elif raw_type:
        ship_types = {raw_type}
    else:
        arch = hulls().stat.get(hull, (0, 0, hull))[2]
        mapped = ARCH_TYPE.get(arch)
        ship_types = {mapped} if mapped else set()
    mp = a.raw(hull).get("manpower") if body is not None else None
    if mp is None:
        mp = max((FALLBACK_MP.get(t, 0.0) for t in ship_types), default=0.0)
    return ship_types, float(mp)


def mastery_gain(w, country, engaged):
    """Mastery each track with a naval subdoctrine gains in one day."""
    d = doctrines(w.c)
    s = state(country)
    if not s["subs"]:
        return {}
    out = {}
    fleet = [(hull, n, *_ship_types_and_manpower(w, hull)) for hull, n in country.fleet.items() if n > 0]
    for track, sub in s["subs"].items():
        types, multiplier = d.members.get(track, (set(), 1.0))
        men = sum(n * mp for _, n, ship_types, mp in fleet if ship_types & types)
        boost = 1 + sum(b["bonus"] for b in s.get("bonuses", ())
                        if b["track"] in (None, track) and (b["until"] is None or b["until"] >= w.date))
        out[sub] = d.monthly / 30.0 * min(1.0, men * multiplier / d.target) * (1.0 if engaged else d.training) * max(0.0, boost)
    return out


def weekly(w, engaged=()):
    """One week: mastery gain (7 * daily), bonus expiry pruning, and weekly naval doctrine purchases."""
    d = doctrines(w.c)
    from .script import Ctx, weight
    for tag in sorted(w.countries):
        country = w.countries[tag]
        if country.capitulated or not w.owned.get(tag):
            continue
        s = state(country)
        if s.get("bonuses"):
            s["bonuses"] = [b for b in s["bonuses"] if b["until"] is None or b["until"] >= w.date]
        if any(n > 0 for n in country.fleet.values()):
            for sub, gain in mastery_gain(w, country, tag in engaged).items():
                if gain > 0:
                    before = s["mastery"][sub]
                    s["mastery"][sub] += 7.0 * gain
                    total = 0.0
                    for need in d.mastery_needed.get(sub, []):
                        total += need
                        if before < total <= s["mastery"][sub]:
                            s["rev"] += 1
        _buy(w, country, d, Ctx(w, country), weight)


def _buy(w, country, d, ctx, weight):
    s = state(country)
    xp = country.xp["navy"]
    pref = (getattr(w, "doctrine_policy", None) or {}).get(country.tag, {}).get("sea")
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
            country.xp["navy"] -= price
            spend_reductions(country)
            set_grand(country, best)
        return
    grand_body = d.grand.get(s["grand"])
    if grand_body is None:
        return
    for track in values(get(grand_body, "tracks", [])):
        if track in s["subs"]:
            continue
        candidates = [n for n, t in d.track_of.items() if t == track and n not in s["subs"].values()]
        scored = sorted(((weight(ctx, get(d.subs[n], "ai_will_do", 1.0), 1.0), n) for n in candidates), reverse=True)
        scored = [x for x in scored if x[0] > 0]
        if not scored:
            continue
        best = scored[0][1]
        price = cost(w, country, float(get(d.subs[best], "xp_cost", 100)))
        if country.xp["navy"] >= price:
            country.xp["navy"] -= price
            spend_reductions(country)
            set_sub(w, country, best)
        return                                # one purchase per week, in track order
