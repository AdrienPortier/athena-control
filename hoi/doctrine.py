"""Land doctrines: grand doctrine, subdoctrines on four tracks, mastery and its rewards.

Read from common/doctrines: every grand doctrine (effects, tracks, milestones), every subdoctrine
(activation effects, five rewards, track) and the track definitions; the cost, the mastery needed for a
reward and the monthly cap come from the defines. What the files do not give is in ASSUMPTIONS.
Only the land folder acts on the ground; air and sea doctrines are kept in the country's state.
"""
from collections import Counter

from clausewitz import items, get, values

from .content import each

ASSUMPTIONS = [
    "doctrine : l'expérience de l'armée vient de l'entraînement (0,4 par jour pour 20 divisions ou plus, "
    "proportionnel en dessous) et double quand le pays se bat ; le jeu la tire d'exercices et de combats que "
    "le simulateur ne détaille pas",
    "doctrine : la maîtrise d'une piste gagne MAX_MONTHLY_MASTERY_GAIN × min(1, effectifs des unités de la piste "
    "× multiplicateur / BASE_MASTERY_GAIN_TARGET_MANPOWER), au dixième hors combat (TRAINING_MASTERY_GAIN_FACTOR) ; "
    "chaque récompense demande DEFAULT_REWARD_MASTERY, dans l'ordre ; la jalon d'une piste vient quand ses "
    "cinq récompenses sont acquises",
    "doctrine : l'IA achète d'abord la grande doctrine, puis remplit les pistes dans l'ordre de la doctrine avec "
    "la sous-doctrine de plus fort ai_will_do qu'elle peut payer ; le joueur suit la même règle (optimisation "
    "des choix en fin de projet)",
    "doctrine : seuls les effets lus par le simulateur agissent (statistiques de bataillon, vitesse, planification, "
    "récupération, tactiques) ; les autres sont comptés dans Effects.ignored",
]

NOT_EFFECTS = {"name", "description", "icon", "xp_cost", "xp_type", "available", "visible", "ai_will_do", "rewards",
               "track", "tracks", "reward_gfx", "mastery", "allow_in_multiple_tracks", "xor", "effect", "folder",
               "milestones", "ai_will_do"}
# country modifiers the ground war reads (everything else is listed as ignored)
USED = {"planning_speed", "max_planning", "army_speed_factor", "org_loss_when_moving", "land_reinforce_rate",
        "max_dig_in_factor", "enemy_army_bonus_air_superiority_factor", "planning_decay_rate_factor",
        "supply_consumption_factor", "out_of_supply_factor", "land_doctrine_cost_factor"}
UNIT_STATS = {"soft_attack", "hard_attack", "defense", "breakthrough", "max_organisation", "default_morale",
              "air_attack", "max_strength", "maximum_speed", "armor_value", "ap_attack", "hardness"}


class Effects:
    def __init__(self):
        self.plain = Counter()
        self.unit = {}                       # category or sub-unit -> Counter(stat -> value)
        self.tactics = set()
        self.ignored = Counter()

    def add(self, block):
        for k, v in items(block):
            if k in ("effect", "equipment_bonus", "equipment", "mastery"):
                continue
            if k == "enable_tactic":
                self.tactics.add(v)
            elif isinstance(v, list):
                row = self.unit.setdefault(k, Counter())
                for stat, x in items(v):
                    try:
                        row[stat] += float(x)
                    except (TypeError, ValueError):
                        self.ignored[stat] += 1
            else:
                try:
                    self.plain[k] += float(v)
                except (TypeError, ValueError):
                    self.ignored[k] += 1

    def for_unit(self, name, unit):
        """Statistics added to one battalion: its own name, then every category it belongs to."""
        keys = [name] + values(get(unit, "categories", []))
        out = Counter()
        for k in keys:
            for stat, x in self.unit.get(k, {}).items():
                out[stat] += x
        return out


class Doctrines:
    def __init__(self, c):
        self.grand, self.subs, self.tracks = {}, {}, {}
        for _, root in each("common", "doctrines", "grand_doctrines", "*.txt"):
            for name, body in items(root):
                if isinstance(body, list):
                    self.grand[name] = body
        for _, root in each("common", "doctrines", "subdoctrines", "land", "*.txt"):
            for name, body in items(root):
                if isinstance(body, list) and not name.endswith("_no_lar"):      # La Résistance is installed
                    self.subs[name] = body
        for _, root in each("common", "doctrines", "tracks", "land_doctrine_tracks.txt"):
            for name, body in items(root):
                self.tracks[name] = body
        d = c.defines["NDoctrines"] if "NDoctrines" in c.defines else {}
        self.reward = float(d.get("DEFAULT_REWARD_MASTERY", 100.0))
        self.monthly = float(d.get("MAX_MONTHLY_MASTERY_GAIN", 40.0))
        self.target = float(d.get("BASE_MASTERY_GAIN_TARGET_MANPOWER", 100000.0))
        self.training = float(d.get("TRAINING_MASTERY_GAIN_FACTOR", 0.1))
        self.land = {n for n, b in self.grand.items() if get(b, "folder") == "land"}
        self.track_of = {n: _first(get(b, "track")) for n, b in self.subs.items()}
        self.rewards = {n: [x for _, x in items(get(b, "rewards", []))] for n, b in self.subs.items()}
        self.mastery_needed = {n: [self._need(x) for x in r] for n, r in self.rewards.items()}
        self.members = {}            # track -> (categories, sub-units, multiplier)
        for t, body in self.tracks.items():
            m = get(body, "mastery", [])
            self.members[t] = (set(values(get(m, "categories", []))), set(values(get(m, "sub_units", []))),
                               float(get(m, "multiplier", 1.0)))

    def _need(self, block):
        found = get(block, "mastery")
        return float(found) if found is not None and not isinstance(found, list) else self.reward


def _first(x):
    if isinstance(x, list):
        return x[0] if x else None
    return x


_CACHE = {}


def doctrines(c):
    found = _CACHE.get(id(c))
    if found is None:
        found = _CACHE[id(c)] = Doctrines(c)
    return found


def fresh():
    return dict(grand={}, subs={}, mastery=Counter(), rev=0, cache=None)


def effects(w, country):
    """What the country's doctrines give today; recomputed when its doctrines or mastery changed."""
    state = country.doctrine
    if state["cache"] is not None and state["cache"][0] == state["rev"]:
        return state["cache"][1]
    d = doctrines(w.c)
    out = Effects()
    name = state["grand"].get("land")
    done_tracks = []
    if name in d.grand:
        body = d.grand[name]
        out.add([x for x in body if x[0] not in NOT_EFFECTS])
        done = []
        for track, sub in state["subs"].items():
            needed = d.mastery_needed.get(sub, [])
            if needed and state["mastery"][sub] >= sum(needed):
                done.append(track)
        order = list(values(get(body, "tracks", [])))
        marks = list(values(get(body, "milestones", [])))
        for track in done:
            if track in order and order.index(track) < len(marks):
                out.add(marks[order.index(track)])
                done_tracks.append(track)
    for track, sub in state["subs"].items():
        body = d.subs.get(sub)
        if body is None:
            continue
        out.add([x for x in body if x[0] not in NOT_EFFECTS])
        level = state["mastery"][sub]
        spent = 0.0
        for need, block in zip(d.mastery_needed[sub], d.rewards[sub]):
            spent += need
            if level >= spent:
                out.add(block)
    out.milestones = done_tracks
    state["cache"] = (state["rev"], out)
    return out


def set_grand(country, name):
    state = country.doctrine
    folder = "land"
    state["grand"][folder] = name
    state["rev"] += 1


def set_sub(w, country, name):
    d = doctrines(w.c)
    track = d.track_of.get(name)
    if track is None:
        return False
    country.doctrine["subs"][track] = name
    country.doctrine["rev"] += 1
    return True


def add_mastery(w, country, name, amount):
    country.doctrine["mastery"][name] += amount
    country.doctrine["rev"] += 1


def cost(w, country, base):
    from .modifiers import total
    cut = sum(r["amount"] for r in country.doctrine.get("reductions", ()) if r["uses"] > 0)
    return base * max(0.1, 1 + total(w, country, "land_doctrine_cost_factor")["land_doctrine_cost_factor"] - cut)


def spend_reductions(country):
    for r in country.doctrine.get("reductions", ()):
        if r["uses"] > 0:
            r["uses"] -= 1


def daily(w, theatre, fighting):
    """One day: experience, mastery, and what the countries buy with it. `fighting`: tags whose divisions fought."""
    d = doctrines(w.c)
    from .script import Ctx, weight
    day = w.date.toordinal()
    for tag in sorted(w.countries):
        country = w.countries[tag]
        if not country.divisions or country.capitulated:
            continue
        state = country.doctrine
        war = tag in fighting
        xp_rate = 0.8 if war else 0.02
        country.xp["army"] = min(500.0, country.xp["army"] + xp_rate * min(1.0, len(country.divisions) / 20))
        # mastery of the tracks that have a subdoctrine
        for track, sub in state["subs"].items():
            categories, units, multiplier = d.members.get(track, (set(), set(), 1.0))
            men = 0.0
            for div in country.divisions:
                s = theatre.stats(country, div["template"])
                if s.get("tracks", {}).get(track):
                    men += s["manpower"] * div.get("str", 1.0) * s["tracks"][track]
            boost = 1 + sum(b["bonus"] for b in state.get("bonuses", ()) if b["track"] in (None, track) and (b["until"] is None or b["until"] >= w.date))
            gain = d.monthly / 30.0 * min(1.0, men * multiplier / d.target) * (1.0 if war else d.training) * boost
            if gain > 0:
                before = int(state["mastery"][sub] // 1)
                state["mastery"][sub] += gain
                if any(before < t <= state["mastery"][sub] for t in _marks(d, sub)):
                    state["rev"] += 1
        if (day + len(tag)) % 7:
            continue
        _buy(w, country, d, Ctx(w, country), weight)


def _marks(d, sub):
    total = 0.0
    for need in d.mastery_needed.get(sub, []):
        total += need
        yield total


def _buy(w, country, d, ctx, weight):
    state = country.doctrine
    xp = country.xp["army"]
    pref = (getattr(w, "doctrine_policy", None) or {}).get(country.tag, {}).get("land")
    if "land" not in state["grand"] or (pref in d.land and state["grand"].get("land") != pref):
        options = sorted(d.land)
        if not options:
            return
        if pref in options:
            best, ok = pref, True
        else:
            scored = sorted(((weight(ctx, get(d.grand[n], "ai_will_do", 1.0), 1.0), n) for n in options), reverse=True)
            best, ok = scored[0][1], scored[0][0] > 0
        price = cost(w, country, float(get(d.grand[best], "xp_cost", 100)))
        if xp >= price and ok:
            country.xp["army"] -= price
            spend_reductions(country)
            set_grand(country, best)
        return
    order = list(values(get(d.grand[state["grand"]["land"]], "tracks", [])))
    for track in order:
        if track in state["subs"]:
            continue
        candidates = [n for n, t in d.track_of.items() if t == track and n not in state["subs"].values()]
        scored = sorted(((weight(ctx, get(d.subs[n], "ai_will_do", 1.0), 1.0), n) for n in candidates), reverse=True)
        scored = [x for x in scored if x[0] > 0]
        if not scored:
            continue
        best = scored[0][1]
        price = cost(w, country, float(get(d.subs[best], "xp_cost", 100)))
        if country.xp["army"] >= price:
            country.xp["army"] -= price
            spend_reductions(country)
            set_sub(w, country, best)
        return                                # one purchase per week, in track order
