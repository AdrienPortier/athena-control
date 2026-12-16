"""The intelligence agency: agency and upgrades, operatives, intelligence networks, intel levels, exile, collaboration.

Read from the game files: common/intelligence_agencies, common/intelligence_agency_upgrades (branches, levels and their
modifiers), the NOperatives and NIntel defines (network gain per operative per day, decay, base strength target,
coverage factor, per-kind network maxima, decay of the event pool). The state of a country lives in `country.intel`
(created on first use, see `state`). `weekly(w)` makes intelligence grow; `level` and `estimate` tell what an observer
sees of a target: this is the basis of the asymmetric information of the project (hoi/view.py reads the same thresholds).
What the files do not give is in ASSUMPTIONS.
"""
import datetime as dt
import zlib
from collections import Counter

import gamedata as g
from clausewitz import parse_file, items, get

KINDS = ("civilian", "army", "navy", "air")
# Arrays of the NIntel defines are not read by the define loader: values copied from 00_defines.lua (v1.20.1.0)
NETWORK_MAX = (20.0, 20.0, 25.0, 15.0)            # INTEL_NETWORK_MAX_{CIVILIAN,ARMY,NAVY,AIRFORCE}_INTEL
STATIC_NETWORK_CAP = (30.0, 30.0, 40.0, 30.0)     # STATIC_INTEL_SOURCE_INTEL_NETWORK_MAXIMUMS
CYPHER_CAP = 0.6                                  # STATIC_INTEL_SOURCE_BROKEN_CYPHER_MAXIMUMS (60)
EVENT_CAP = 0.4                                   # DYNAMIC_INTEL_SOURCE_EVENT_MAXIMUMS (40)
EVENT_DECAY = 0.985                               # per day
FACTOR_KEY = dict(civilian="civilian_intel_factor", army="army_intel_factor", navy="navy_intel_factor",
                  air="airforce_intel_factor")
TARGET_KEY = dict(civilian_intel="civilian", army_intel="army", navy_intel="navy", airforce_intel="air",
                  air_intel="air")

ASSUMPTIONS = [
    "agence : create_intelligence_agency la fonde sur-le-champ (le jeu demande 30 jours et 5 usines, non débités) ; "
    "le premier agent se recrute 30 jours après (AGENCY_OPERATIVE_RECRUITMENT_TIME), les suivants à chaque libre place ; "
    "places = 1 + 1 par 5 améliorations (plafond MAX_OPERATIVE_SLOT_FROM_AGENCY_UPGRADES) + new_operative_slot_bonus",
    "améliorations : lues dans intelligence_agency_upgrades.txt ; niveaux accordés sans coût ni délai par "
    "upgrade_intelligence_agency / has_done_agency_upgrade ; l'IA fonde son agence puis l'améliore au rythme de NOperatives (5 usines civiles, 30 jours), le poids ai_will_do d'abord",
    "réseaux : un agent en mission « bâtir un réseau » ajoute OPERATIVE_BASE_INTEL_NETWORK_GAIN (0,4) par jour, les "
    "suivants sur la même cible comptent 0,5^k ; la force vise 90 - 10 × contre-espionnage de la cible + 15 par agent, "
    "retombe à -1,75/jour sans agent ; couverture nationale = force/100 (le jeu la calcule par état, ici un seul chiffre par cible)",
    "cibles : sans ordre explicite (`assign`), `plan` classe les missions comme le jeu (scorer "
    "operative_mission_build_intel_network_scorer : base 100 pour ennemis, ennemis des alliés, voisins et majeures, "
    "0 si capitulé, +100 si la cible a un casus belli contre nous, +200 si guerre ou casus belli/justification de "
    "notre côté ; stratégie GER_operation_strats : gouvernement collaborateur 1200 et réseau 1000 sur un pays "
    "occupé) ; ASSUMÉ : +150 de front pour un ennemi voisin, +800 de réseau sur un pays que l'on occupe, "
    "contre-espionnage chez soi 1,5 × (100 + armées/10, au plus 50), extirpation de la résistance 10 × résistance "
    "moyenne des états occupés ; chaque agent suivant sur le même objet compte 0,5^k ; poids du joueur ensuite",
    "détection : un agent en réseau sur une cible dont la couverture ≥ 0,02 et la force ≥ 10 risque, par heure, "
    "(couverture + 0,1 × force + 3 × couverture) × (1 + 2 × défense de la cible) × 0,01 / 1000 (défines "
    "INTEL_NETWORK_*_TO_DETECTION_CHANCE_FACTOR, DETECTION_GLOBAL_FACTOR ; la lecture « par heure » et la forme du "
    "multiplicateur de défense sont ASSUMÉES) ; tirage déterministe (hachage agent, semaine) ; détecté : 60 % "
    "capturé (mort après OPERATIVE_CAPTURE_DURATION_IN_DAYS = 270 jours sans libération), 40 % caché 7 à 120 jours "
    "(MIN/MAX_DAYS_FORCED_INTO_HIDING) ; la répartition 60/40 est ASSUMÉE",
    "expérience : gain quotidien des défines (réseau 1, contre-espionnage 0,112, extirpation 0,068) ; grade = 1 + "
    "xp/100 (au plus 5, seuil ASSUMÉ), +10 % de gain de réseau par grade au-dessus de 1",
    "contre-espionnage : un agent en mission « counter » chez lui apporte OPERATIVE_BASE_INTEL_AGENCY_DEFENSE (1,0, "
    "empilement 0,5) à la défense ; extirpation : efficacité 1,0 par agent (empilement 0,5) retire autant de points "
    "de résistance par semaine aux états occupés (ASSUMÉ) ; opération « gouvernement collaborateur » lancée seule "
    "quand le réseau sur l'occupé ≥ 50 et deux agents sont libres ; le sauvetage d'agents n'est pas lancé seul",
    "niveau de renseignement (0 à 1) = réseau (maximum par genre × min(1, 2 × couverture), plafonné à 30/30/40/30, "
    "× (1 + améliorations de département)) + décryptage (cypher, jusqu'à 0,6) + réserve d'événements (add_intel, "
    "décroît de 0,985 par jour, plafonnée à 0,4) + niveau issu du chiffrement des modificateurs (hoi/view.intel), "
    "borné à 1 ; la marine suppose une base navale couverte ; radars, reconnaissance, combats et agents capturés manquent",
    "estimate : l'erreur est la demi-largeur de hoi/view (maximale au seuil bas du renseignement, nulle au seuil haut) "
    "tirée uniformément et fixée par (observateur, cible, semaine) ; sous le seuil bas la valeur est inconnue (None)",
    "exil : become_exiled_in place le pays chez l'hôte avec sa légitimité ; la légitimité ne dérive pas ; "
    "aucune règle de gouvernement en exil n'est simulée au-delà des conditions et de l'état",
    "collaboration : valeur 0-1 par cible, bornée, qui ne bouge que par add_collaboration (la résistance ne la lit pas encore)",
    "add_intel : les points du script (sur 100) alimentent la réserve d'événements ; add_decryption ajoute le ratio "
    "au cypher de la cible ; network_strength_add ajoute des points de force (borné 0-100)",
]

_UPGRADES = None


def upgrades():
    """name -> dict(branch, levels=[modifiers dict per level])."""
    global _UPGRADES
    if _UPGRADES is None:
        out = {}
        tree = parse_file(g.path("common", "intelligence_agency_upgrades", "intelligence_agency_upgrades.txt"))
        for branch, _, body in tree:
            if not isinstance(body, list):
                continue
            for name, _, ub in body:
                if not isinstance(ub, list):
                    continue
                levels = []
                for k, _, lb in ub:
                    if k == "level" and isinstance(lb, list):
                        mods = {}
                        for mk, mv in items(get(lb, "modifier", [])):
                            try:
                                mods[mk] = float(mv)
                            except (TypeError, ValueError):
                                mods[mk] = 1.0
                        levels.append(mods)
                try:
                    weight = float(get(get(ub, "ai_will_do", []), "factor", 1))
                except (TypeError, ValueError):
                    weight = 1.0
                out[name] = dict(branch=branch, levels=levels, weight=weight)
        _UPGRADES = out
    return _UPGRADES


class Operative:
    """An agent; `scope` marks it as an operative for script scopes."""

    _next = 0

    def __init__(self, owner, nationality=None, name=None, traits=()):
        Operative._next += 1
        self.id = Operative._next
        self.owner = owner
        self.nationality = nationality or owner
        self.name = name
        self.traits = set(traits)
        self.target = None            # country tag of the mission
        self.mission = "build"        # build (intel network), counter (counter-intelligence), root_out (resistance)
        self.auto = False             # target chosen by intel.plan (re-evaluated), not by assign
        self.hidden_until = None      # date until which a detected agent is forced into hiding
        self.captured_on = None
        self.rank = 1
        self.status = "free"          # free, captured, dead
        self.captured_by = None
        self.turned_by = None
        self.harm = 0.0               # 0-100
        self.xp = 0.0
        self.variables = {}
        self.flags = {}

    @property
    def active(self):
        return self.status == "free" and self.turned_by is None and self.hidden_until is None

    def __repr__(self):
        return "Operative(%s,%s,%s)" % (self.owner, self.id, self.status)


def state(c):
    """Intelligence state of a country, created on first use."""
    s = getattr(c, "intel", None)
    if s is None:
        s = dict(agency=None, operatives=[], network={}, levels={}, event=Counter(), cypher={}, collaboration={},
                 legitimacy=0.0, exile_in=None, orders={}, since_recruit=None)
        c.intel = s
    return s


def has_agency(c):
    return state(c)["agency"] is not None


def create_agency(w, c, name=None, icon=None):
    s = state(c)
    if s["agency"] is None:
        s["agency"] = dict(name=name, icon=icon, upgrades=Counter(), since=w.date)
    elif name:
        s["agency"]["name"] = name


def upgrade_level(c, name):
    a = state(c)["agency"]
    return a["upgrades"][name] if a else 0


def agency_civs(c):
    """Civilian factories held by the founding or the upgrade under way."""
    s = getattr(c, "intel", None)
    return s.get("work", {}).get("civs", 0) if s else 0


def ai_agency(w, c):
    """The AI founds its agency, then upgrades it at the pace of NOperatives (25 civilian factories, 6 more per upgrade done)."""
    from .modifiers import total
    d = w.c.defines["NOperatives"]
    s = state(c)
    work = s.get("work")
    if work:
        if w.date < work["until"]:
            return
        if work["what"] is None:
            create_agency(w, c)
        else:
            add_upgrade(c, work["what"])
        s["work"] = {}
    civ = w.factories(c.tag, ("industrial_complex",))
    if civ < d.get("AGENCY_AI_BASE_NUM_FACTORIES", 25) + upgrade_count(c) * d.get("AGENCY_AI_PER_UPGRADE_FACTORIES", 6):
        return
    slow = max(0.1, 1 + total(w, c, "agency_upgrade_time")["agency_upgrade_time"])
    if s["agency"] is None:
        what, days = None, d.get("AGENCY_CREATION_DAYS", 30)
    else:
        left = [(-u["weight"], n) for n, u in upgrades().items() if s["agency"]["upgrades"][n] < len(u["levels"])]
        if not left:
            return
        what, days = min(left)[1], d.get("AGENCY_UPGRADE_DAYS", 30)
    s["work"] = dict(what=what, until=w.date + dt.timedelta(days=int(days * slow)), civs=int(d.get("AGENCY_CREATION_FACTORIES", 5)))


def add_upgrade(c, name, levels=1):
    """Give `levels` more levels of an upgrade (capped at the levels of the file); False when not possible."""
    a = state(c)["agency"]
    known = upgrades().get(name)
    if a is None or known is None:
        return False
    a["upgrades"][name] = min(len(known["levels"]), a["upgrades"][name] + levels)
    return True


def upgrade_count(c):
    a = state(c)["agency"]
    return sum(a["upgrades"].values()) if a else 0


def modifier(c, key):
    """Sum of a modifier over the upgrade levels done."""
    a = state(c)["agency"]
    if not a:
        return 0.0
    total = 0.0
    for name, done in a["upgrades"].items():
        for mods in upgrades()[name]["levels"][:done]:
            total += mods.get(key, 0.0)
    return total


COUNTER_AGENT_DEFENSE = 1.0     # OPERATIVE_BASE_INTEL_AGENCY_DEFENSE
COUNTER_STACKING = 0.5          # COUNTER_INTELLIGENCE_STACKING_FACTOR
XP_PER_RANK = 100.0             # ASSUMED threshold
DAILY_XP = dict(build=1.0, counter=0.112, root_out=0.068)
CAPTURE_DAYS = 270              # OPERATIVE_CAPTURE_DURATION_IN_DAYS
HIDING_DAYS = (7, 120)          # OPERATIVE_MIN/MAX_DAYS_FORCED_INTO_HIDING
CAPTURE_SHARE = 0.6             # ASSUMED share of detections that end in capture (the rest: hiding)
DEFAULT_WEIGHTS = dict(base=1.0, war=1.0, front=1.0, occupied=1.0, resistance=1.0, counter=1.0, operations=1.0)


def _skill(o):
    return 1.0 + 0.1 * (o.rank - 1)


def counter_intelligence(c, w=None):
    """Defence of a country: agency upgrades plus its own agents on the counter-intelligence mission."""
    team = sorted((_skill(o) for o in operatives(c, True) if o.mission == "counter" and o.target == c.tag), reverse=True)
    return modifier(c, "intelligence_agency_defense") + sum(
        COUNTER_AGENT_DEFENSE * v * COUNTER_STACKING ** k for k, v in enumerate(team))


def slots(w, c):
    d = w.c.defines["NOperatives"]
    n = upgrade_count(c) // int(d["AGENCY_UPGRADE_PER_OPERATIVE_SLOT"])
    from .modifiers import total
    n_nat = int(total(w, c, "operative_slot")["operative_slot"])
    return 1 + n_nat + min(int(d["MAX_OPERATIVE_SLOT_FROM_AGENCY_UPGRADES"]), n) + int(modifier(c, "new_operative_slot_bonus"))


def operatives(c, active_only=False):
    return [o for o in state(c)["operatives"] if o.status != "dead" and (o.active or not active_only)]


def create_operative(w, c, nationality=None, name=None, traits=()):
    o = Operative(c.tag, nationality, name, traits)
    state(c)["operatives"].append(o)
    return o


def assign(c, operative, target, mission="build"):
    """Explicit order: the agent keeps it until another `assign` (the planner never moves it)."""
    operative.target = target
    operative.mission = mission
    operative.auto = False


def network_strength(c, target):
    return state(c)["network"].get(target, 0.0)


def coverage(c, target):
    return min(1.0, network_strength(c, target) / 100.0)


def add_network(c, target, points):
    n = state(c)["network"]
    n[target] = max(0.0, min(100.0, n.get(target, 0.0) + points))


def add_event_intel(c, target, kind, points):
    """Points out of 100, put in the event pool of `kind` (None: every kind)."""
    pool = state(c)["event"]
    for k in ([kind] if kind else KINDS):
        pool[(target, k)] = min(EVENT_CAP, pool[(target, k)] + points / 100.0)


def add_cypher(c, target, ratio):
    s = state(c)["cypher"]
    s[target] = max(0.0, min(1.0, s.get(target, 0.0) + ratio))


def add_collaboration(c, target, v):
    s = state(c)["collaboration"]
    s[target] = max(0.0, min(1.0, s.get(target, 0.0) + v))


def collaboration(c, target):
    return state(c)["collaboration"].get(target, 0.0)


# ------------------------------------------------------------------ exile
def exile_in(c):
    return state(c)["exile_in"]


def become_exiled(c, host, legitimacy=None):
    s = state(c)
    s["exile_in"] = host
    if legitimacy is not None:
        s["legitimacy"] = max(0.0, min(100.0, legitimacy))


def hosts_exile(w, host, exile):
    return exile in w.countries and state(w.countries[exile])["exile_in"] == host


def add_legitimacy(c, v):
    s = state(c)
    s["legitimacy"] = max(0.0, min(100.0, s["legitimacy"] + v))


# ------------------------------------------------------------------ levels
def _levels(c, target):
    return state(c)["levels"].get(target) or (0.0,) * 4


def level(w, observer, target):
    """kind -> intelligence level (0-1) that `observer` holds on `target`."""
    if observer == target:
        return {k: 1.0 for k in KINDS}
    base = _levels(w.countries[observer], target)
    try:
        from . import view
        cipher = view.intel(w, observer, target)
    except Exception:                            # a world without modifiers (synthetic tests)
        cipher = {k: 0.0 for k in KINDS}
    return {k: min(1.0, b + cipher[k]) for k, b in zip(KINDS, base)}


def _recompute(w, c, target):
    s = state(c)
    d = w.c.defines["NIntel"]
    cov = min(1.0, coverage(c, target) * float(d.get("INTEL_NETWORK_NATIONAL_COVERAGE_FACTOR", 2.0)))
    out = []
    for i, kind in enumerate(KINDS):
        net = min(STATIC_NETWORK_CAP[i], NETWORK_MAX[i] * cov * (1.0 + modifier(c, FACTOR_KEY[kind]))) / 100.0
        out.append(min(1.0, net + min(CYPHER_CAP, s["cypher"].get(target, 0.0) * CYPHER_CAP)
                       + min(EVENT_CAP, s["event"].get((target, kind), 0.0))))
    s["levels"][target] = tuple(out)


def _targets_of(w, c):
    """Fallback ranking: enemies first, then the largest industries outside the alliance."""
    allies = w.allies(c.tag)
    rest = [t for t in w.countries if t != c.tag and w.exists(t) and t not in allies]
    return sorted(rest, key=lambda t: (t not in w.enemies(c.tag), -w.factories(t), t))


def occupation_facts(w, tag):
    """Countries whose states `tag` occupies: owner -> (states, mean resistance), read from the occupation records."""
    rows = {}
    for i, rec in (getattr(w, "occupied", None) or {}).items():
        if rec.get("by") == tag and not rec.get("own") and i in w.states and w.states[i].owner:
            rows.setdefault(w.states[i].owner, []).append(rec.get("res", 0.0))
    return {o: (len(v), sum(v) / len(v)) for o, v in rows.items()}


def plan(w, c, weights=None):
    """Scored missions [(score, mission, target)] for `c`, best first; `weights` scale the groups of DEFAULT_WEIGHTS.

    Build-network scores follow operative_mission_build_intel_network_scorer; the rest is in ASSUMPTIONS.
    """
    W = dict(DEFAULT_WEIGHTS, **(weights or {}))
    tag = c.tag
    allies = w.allies(tag)
    enemies = w.enemies(tag)
    candidates = set(enemies) | set(w.neighbours(tag))
    for a in allies:
        candidates |= w.enemies(a)
    candidates |= {t for t in w.countries if w.exists(t) and w.is_major(t)}
    candidates -= allies | {tag}
    front = set(w.neighbours(tag)) & enemies
    occupied = occupation_facts(w, tag)
    out = {}
    for t in candidates:
        if t not in w.countries or not w.exists(t):
            continue
        tc = w.countries[t]
        sc = 100.0 * W["base"]
        if tc.capitulated:
            sc = 0.0
        else:
            if tag in tc.wargoals:
                sc += 100.0 * W["war"]
            if t in enemies or t in c.wargoals or t in c.justifying:
                sc += 200.0 * W["war"]
            if t in front:
                sc += 150.0 * W["front"]
        if sc > 0:
            out[("build", t)] = sc + w.factories(t) * 1e-4
    for t, (n, res) in occupied.items():
        if t in w.countries and collaboration(c, t) < 1.0:
            out[("build", t)] = out.get(("build", t), 0.0) + 800.0 * W["occupied"]
    out[("counter", tag)] = 1.5 * (100.0 + min(50.0, len(c.divisions) / 10.0)) * W["counter"]
    if occupied:
        n = sum(k for k, _ in occupied.values())
        mean = sum(k * r for k, r in occupied.values()) / n
        out[("root_out", tag)] = 10.0 * mean * W["resistance"]
    rows = [(v, m, t) for (m, t), v in out.items() if v > 0]
    rows.sort(key=lambda r: (-r[0], r[1], r[2]))
    return rows


def _assign_auto(w, c, free):
    """Give a mission to the agents without an explicit order: greedy on the score halved per extra agent."""
    weights = getattr(w, "intel_weights", {}).get(c.tag)
    held = Counter((o.mission, o.target) for o in free if o.target and not o.auto and o.target in w.countries)
    movable = [o for o in free if o.auto or o.target is None or o.target not in w.countries or not w.exists(o.target)]
    if not movable:
        return
    rows = plan(w, c, weights)
    if not rows:
        return
    base = {(m, t): v for v, m, t in rows}
    used = Counter(held)
    slots = []
    for _ in movable:
        best = max(base, key=lambda k: (base[k] * 0.5 ** used[k], k))
        slots.append(best)
        used[best] += 1
    pool = list(movable)
    left = []
    for sl in slots:                                   # keep an agent where it already is
        mine = next((o for o in pool if (o.mission, o.target) == sl), None)
        if mine is None:
            left.append(sl)
        else:
            pool.remove(mine)
    for o, sl in zip(pool, left):
        o.mission, o.target = sl
    for o in movable:
        o.auto = True


def _draw(w, o, tag):
    week = w.date.isocalendar()[:2]
    return (zlib.crc32(("%s|%s|%s|%s" % (o.owner, o.id, week, tag)).encode()) % 100001) / 100000.0


def detection_chance(w, c, t, strength):
    """Weekly chance that an agent building a network on `t` is detected (0 below the thresholds of the defines)."""
    d = w.c.defines["NOperatives"]
    cov = min(1.0, strength / 100.0)
    if cov < float(d["INTEL_NETWORK_MIN_NATIONAL_COVERAGE_FOR_DETECTION"]) or \
            strength < float(d["INTEL_NETWORK_MIN_SUB_NETWORK_STRENGTH_FOR_DETECTION"]):
        return 0.0
    score = (cov * float(d["INTEL_NETWORK_NATIONAL_COVERAGE_TO_DETECTION_CHANCE_FACTOR"])
             + strength * float(d["INTEL_NETWORK_SUB_NETWORK_STRENGTH_TO_DETECTION_CHANCE_FACTOR"])
             + cov * float(d["INTEL_NETWORK_SUB_NETWORK_NATIONAL_COVERAGE_TO_DETECTION_CHANCE_FACTOR"]))
    mult = 1.0 + float(d["INTEL_NETWORK_INTELLIGENCE_AGENCY_DEFENSE_TO_DETECTION_FACTOR"]) * counter_intelligence(
        w.countries[t])
    per_hour = min(1.0, score * mult * float(d["INTEL_NETWORK_DETECTION_GLOBAL_FACTOR"]) / 1000.0)
    return 1.0 - (1.0 - per_hour) ** 168


def _busy_ids(w):
    st = getattr(w, "operations", None) or {}
    return {i for rec in st.get("operations", []) for i in rec["operative_ids"]}


def _outcomes(w, c, o):
    """Detection, capture, death, hiding, promotion for one agent on a build mission (deterministic draws)."""
    t = o.target
    p = detection_chance(w, c, t, network_strength(c, t))
    if p > 0 and _draw(w, o, "detect") < p:
        if _draw(w, o, "fate") < CAPTURE_SHARE:
            o.status, o.captured_by, o.captured_on = "captured", t, w.date
        else:
            lo, hi = HIDING_DAYS
            o.hidden_until = w.date + dt.timedelta(days=int(lo + _draw(w, o, "hide") * (hi - lo)))
        w.log(c.tag, "intel", "operative_detected", "%s:%s" % (t, o.status))


def _promote(o, days=7.0):
    o.xp += DAILY_XP.get(o.mission, 0.0) * days
    o.rank = 1 + min(4, int(o.xp // XP_PER_RANK))


def _upkeep(w, c):
    """Captured agents die after OPERATIVE_CAPTURE_DURATION_IN_DAYS, hidden ones come back."""
    for o in state(c)["operatives"]:
        if o.status == "captured":
            if o.captured_on is None:
                o.captured_on = w.date
            elif (w.date - o.captured_on).days >= CAPTURE_DAYS:
                o.status = "dead"
        if o.hidden_until is not None and w.date >= o.hidden_until:
            o.hidden_until = None


def _start_operations(w, c):
    """Agents also serve the agency operations: a collaboration government on a country we occupy."""
    try:
        from . import operations
    except ImportError:
        return
    weights = getattr(w, "intel_weights", {}).get(c.tag) or {}
    if weights.get("operations", 1.0) <= 0:
        return
    running = {(r["tag"], r["target"], r["op_id"]) for r in (getattr(w, "operations", None) or {}).get("operations", [])}
    for t in occupation_facts(w, c.tag):
        if collaboration(c, t) < 1.0 and (c.tag, t, "operation_collaboration_government") not in running \
                and network_strength(c, t) >= 50.0:
            operations.start_operation(w, c.tag, t, "operation_collaboration_government")


def weekly(w):
    d = w.c.defines["NOperatives"]
    gain = float(d["OPERATIVE_BASE_INTEL_NETWORK_GAIN"]) * 7
    stack = float(d["INTEL_NETWORK_OPERATIVE_GAIN_STACKING_FACTOR"])
    out_of_range = float(d["INTEL_NETWORK_GAIN_RATE_ON_OUT_OF_RANGE"]) * 7
    above = float(d["INTEL_NETWORK_STRENGTH_DECAY_WHEN_ABOVE_TARGET"]) * 7
    base_t = float(d["INTEL_NETWORK_BASE_STRENGTH_TARGET_COUNTERINTELLIGENCE_OFFSET"])
    ci_f = float(d["INTEL_NETWORK_BASE_STRENGTH_TARGET_COUNTERINTELLIGENCE_FACTOR"])
    per_op = float(d["INTEL_NETWORK_STRENGTH_TARGET_OFFSET_PER_OPERATIVE"])
    wait = int(d["AGENCY_OPERATIVE_RECRUITMENT_TIME"])
    players = getattr(w, "human_tags", ())
    for tag, c in w.countries.items():
        if (tag not in players or has_agency(c)) and w.exists(tag) and not c.capitulated and len(w.owned[tag]) > 3:
            ai_agency(w, c)
        s = getattr(c, "intel", None)
        if s is None or not w.exists(tag):
            continue
        a = s["agency"]
        if a is not None:
            if (w.date - a["since"]).days >= wait and len(operatives(c)) < slots(w, c):
                create_operative(w, c)
            _upkeep(w, c)
            busy = _busy_ids(w)
            free = [o for o in operatives(c, True) if o.id not in busy]
            _assign_auto(w, c, free)
            work = {}
            rooting = []
            for o in free:
                if o.target is None or o.target not in w.countries or not w.exists(o.target):
                    continue
                if o.mission == "build" and o.target != c.tag:
                    work.setdefault(o.target, []).append(o)
                elif o.mission == "root_out":
                    rooting.append(o)
                _promote(o)
            for t, team in work.items():
                cur = s["network"].get(t, 0.0)
                cap = max(0.0, min(100.0, base_t + ci_f * counter_intelligence(w.countries[t]) + per_op * len(team)))
                if cur < cap:
                    skilled = sorted((_skill(o) for o in team), reverse=True)
                    cur = min(cap, cur + gain * sum(v * stack ** k for k, v in enumerate(skilled)))
                else:
                    cur = max(cap, cur + above)
                s["network"][t] = cur
                for o in team:
                    _outcomes(w, c, o)
            if rooting:
                eff = sum(_skill(o) * 0.5 ** k for k, o in enumerate(rooting))
                for i, rec in (getattr(w, "occupied", None) or {}).items():
                    if rec.get("by") == c.tag:
                        rec["res"] = max(0.0, rec["res"] - eff)
            _start_operations(w, c)
        for t in list(s["network"]):
            if a is None or not any(o.target == t for o in operatives(c, True)):
                s["network"][t] = max(0.0, s["network"][t] + out_of_range)
        for key in list(s["event"]):
            s["event"][key] *= EVENT_DECAY ** 7
            if s["event"][key] < 1e-4:
                del s["event"][key]
        known = set(s["network"]) | set(s["cypher"]) | {t for t, _ in s["event"]} | set(s["levels"])
        for t in known:
            _recompute(w, c, t)


# ------------------------------------------------------------------ what the observer sees
def _noise(w, observer, target, tag):
    week = w.date.isocalendar()[:2]
    h = zlib.crc32(("%s|%s|%s|%s" % (observer, target, week, tag)).encode())
    return (h % 100001) / 50000.0 - 1.0            # uniform in [-1, 1]


def estimate(w, observer, target):
    """What `observer` sees of `target`: levels and, per figure, (estimate, low, high) or None when unknown.

    Figures: `divisions`, `factories`. The thresholds and widths are the NIntel defines read by hoi/view.
    """
    from . import view
    lv = level(w, observer, target)
    d = w.c.defines["NIntel"]
    out = dict(level=lv, observer=observer, target=target)
    t = w.countries[target]
    for name, true, kind, head, wide in (
            ("factories", w.factories(target), "civilian", "CIVILIAN_PRODUCTION_RANGE_INTEL",
             "CIVILIAN_PRODUCTION_INTEL_RANGE_AT_LOWEST_INTEL"),
            ("divisions", len(t.divisions), "army", "ARMY_ARMY_COUNT_RANGE_INTEL",
             "ARMY_ARMY_COUNT_RANGE_INTEL_RANGE_AT_LOWEST_INTEL")):
        low, high, width = d[head + "_MIN"], d[head + "_MAX"], d[wide]
        r = view._range(true, lv[kind], low, high, width)
        if r is None:
            out[name] = None
            continue
        half = (r[1] - r[0]) / 2.0
        out[name] = (max(0.0, true + half * _noise(w, observer, target, name)), r[0], r[1])
    return out
