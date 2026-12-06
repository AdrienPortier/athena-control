"""Special projects, scientists, rockets and nuclear weapons (lot 7.6).

Read from the files: `common/special_projects/projects` (specialization, prototype_time, complexity,
breakthrough_cost, resource_cost, special_project_parent, allowed, available, project_output, generic and unique
prototype rewards), `common/special_projects/prototype_rewards`, `common/script_constants/special_project_constants.txt`
(sp_time, sp_complexity, sp_progress, sp_scientist_xp_gain...), `common/scientist_traits`, the defines NProject and
NRaids/NCountry (nuclear), `common/buildings` (facilities by specialization, country_modifiers of reactors, rocket
sites) and the characters' `scientist` roles (`common/characters`).

State lives in `w.sp` (plain dict, pickle-safe, created on first use):
    active   tag -> {facility state id -> project record}
    manual   tags whose projects the policy starts itself (the others are started by `ai_start`)
    nukes    tag -> Counter(nuclear_bomb | thermonuclear_bomb -> stock, fractional)
    dropped  list of strikes
    modules  tag -> set of equipment modules unlocked by a project
    design   tag -> add_design_template_bonus entries (name, equipment, uses, cost_factor)
A scientist is a character (`characters.chars(w)`); its role is `ch.scientist` (skills, xp, traits, injured_until).

Engine hooks (not wired here): `weekly(w)`; see the report of the lot.
"""
import re
from collections import Counter

import gamedata as g
from clausewitz import get, items, parse_file, values

from . import characters as C
from .arsenal import arsenal, num
from .content import each
from .script import Ctx, check, run, weight

ASSUMPTIONS = [
    "projet : un projet démarre sur une installation libre (bâtiment `<spécialisation>_facility` d'un état possédé et "
    "contrôlé, un projet par installation) avec un scientifique libre de niveau >= 1 dans la spécialisation ; "
    "`breakthrough_cost` est payé en points de percée au démarrage ; `special_project_parent` : tous les parents "
    "terminés ; `allowed` / `available` (FROM = le pays) : seul `non` bloque, `inconnu` laisse passer ; "
    "`visible` et les restrictions de DLC des récompenses ne sont pas lues",
    "avancement : une itération dure prototype_time / vitesse jours ; vitesse = 1 + modificateur de niveau du "
    "scientifique principal (SCIENTIST_SKILL_LEVEL_SPEED_MODIFIER) + modificateurs de ses traits "
    "(special_project_speed_factor, sp_tag_*_speed_factor, specialization_*_speed_factor) + modificateurs du pays "
    "(mêmes noms, plus `<projet>_speed_factor` et les country_modifiers des bâtiments de réacteur) ; multipliée par le "
    "ravitaillement (NEEDED_SUPPLY_FOR_FULL_SPEED_PROJECT, plancher MINIMUM_PROJECT_SPEED_FACTOR_FROM_SUPPLY) et par la "
    "pénurie de ressources (plancher MINIMUM_..._RESOURCE_SHORTAGE) ; scientifique blessé : facteur "
    "SCIENTIST_INJURED_FACTOR ; les scientifiques de soutien étrangers (AMOUNT_OF_SUPPORTIVE_SCIENTISTS) ne sont pas "
    "simulés",
    "itération : progrès tiré uniformément dans [min, max] de `complexity` (DEFAULT_COMPLEXITY = 100 sans elle), "
    "plafond PROTOTYPE_PHASE_MAX_PROGRESS = 100 ; avant le gain, une récompense est tirée parmi les récompenses "
    "génériques et uniques dont le seuil (min <= progrès < max) contient le progrès, qui ne sont pas fire_only_once déjà "
    "tirées, dont `allowed` est vrai et dont le poids est > 0, avec un poids `empty_reward_weight` (défaut "
    "DEFAULT_EMPTY_REWARD_WEIGHT) pour aucune ; force_reward_if_available prime ; l'option jouée est celle "
    "choisie par le joueur (`choose`), sinon `default = yes`, sinon la première",
    "sorties : country_effects (ROOT = FROM = le pays ; FROM = { add_project_progress_ratio } vise le projet), "
    "scientist_effects (portée = scientifique principal, var:scientist), facility_state_effects (portée = état de "
    "l'installation) et equipment_bonus (bonus d'équipement du pays) sont exécutés ; unit_bonus, "
    "enable_equipment_modules et enable_subunits sont notés dans w.sp['modules'] sans effet ; l'achèvement lance "
    "complete_special_project (équipements activés, pseudo-technologie `sp:<projet>`, country_effects) puis les "
    "scientist_effects, donne DEFAULT_PROJECT_COMPLETION_SCIENTIST_EXPERIENCE_GAIN d'expérience au scientifique "
    "principal et libère l'installation",
    "recherche de base : une installation libre avec un scientifique libre de niveau >= 1 fait de la recherche de base : "
    "(BREAKTHROUGH_DAILY_TECHNOLOGY_GAIN + BREAKTHROUGH_DAILY_SCIENTIST_SKILL_GAIN x niveau + rocket_site x "
    "BREAKTHROUGH_DAILY_ROCKET_SITE_GAIN (air) ou réacteurs x BREAKTHROUGH_DAILY_NUCLEAR_REACTOR_GAIN (nucléaire)) / 10000 "
    "points de percée par jour et SCIENTIST_BASIC_RESEARCH_DAILY_XP_GAIN d'expérience ; le bonus technologique "
    "(BASIC_RESEARCH_TECHNOLOGY_BONUS_FACTOR) est fourni par `basic_research_bonus` sans être lu par research.py",
    "scientifiques : la vitesse vaut SCIENTIST_SKILL_LEVEL_SPEED_MODIFIER[niveau] (niveau 0 : -100 %) ; l'expérience d'une spécialisation "
    "monte d'un niveau quand elle atteint SCIENTIST_SKILL_LEVEL_THRESHOLDS[niveau] (le surplus est conservé) ; "
    "scientist_xp_gain_factor des traits multiplie les gains ; un scientifique recruté par script (recruit_character, "
    "generate_scientist_character) est libre ; recruter (`recruit_scientist`) coûte RECRUIT_SCIENTIST_COST selon le "
    "nombre de scientifiques libres, donne un niveau 1 et un trait avec la probabilité "
    "RECRUIT_SCIENTIST_ONE_TRAIT_CHANCE (les autres niveaux initiaux ne sont pas dans les fichiers)",
    "installation perdue : si l'état n'est plus possédé et contrôlé par le pays, le projet est suspendu ; la capture "
    "(PROJECT_LOSS_FACTOR_ON_CAPTURE, PROJECT_CAPTURE_GAIN_RATIO...) n'est pas simulée ; le raid "
    "raid_reduce_project_progress_ratio retire ratio x 100 points",
    "bonus de modèle (add_design_template_bonus) : enregistré par pays avec ses utilisations et son cost_factor ; "
    "`use_design_bonus` le consomme, la conception du simulateur ne l'appelle pas encore",
    "bombes : stock par pays (add_nuclear_bombs, add_nukes) ; production quotidienne = nuclear_production x (1 + "
    "nuclear_production_factor + réacteurs) / NUCLEAR_BOMB_PRODUCTION_SCALE (idem thermonucléaire) ; launch_nuke "
    "consomme une bombe seulement avec use_nuke = yes ; dégâts lus dans les defines : force des divisions de l'état "
    "réduite d'une part tirée dans [NUCLEAR_BOMB_MIN_DAMAGE_PERCENT, MAX] (thermonucléaire : THERMONUCLEAR_...), soutien "
    "de guerre du contrôleur réduit de NUCLEAR_BOMB_DROP_WAR_SUPPORT_EFFECT_MAX_INFRA x infrastructure/5 x "
    "min(1, points de victoire / ..._MAX_VP) ; bâtiments, population et retombées ne sont décrits par aucun fichier "
    "(les retombées fallout_atomic viennent des raids) : non modélisés ; drapeau global first_nuke_dropped et variable "
    "global.nukecountry fixés par on_nuke_drop",
    "fusées : la capacité de lancement d'un pays vaut ROCKETSITE_CAPACITY_MULT x niveaux de rocket_site intacts ; une "
    "salve consomme des guided_missile_equipment_* du stock (min(stock, capacité, demande)) ; dégâts = missiles x "
    "air_bombing x AIR_WING_BOMB_DAMAGE_FACTOR répartis comme les bombes stratégiques de air.py (usines, chantiers, "
    "bases, défense aérienne), la perte de production alimentant bombing_week (soutien de guerre) ; la portée "
    "(air_range) et l'interception ne sont pas simulées",
]

DEFAULT_THRESHOLDS = (100.0, 100.0, 300.0, 700.0, 1500.0)
DEFAULT_LEVEL_SPEED = (-1.0, -0.05, 0.05, 0.1, 0.15, 0.25)
DEFAULT_RECRUIT_COST = (25.0, 50.0, 75.0, 100.0)
FACILITY = {"specialization_nuclear": "nuclear_facility", "specialization_air": "air_facility",
            "specialization_land": "land_facility", "specialization_naval": "naval_facility"}
NUKE_KINDS = ("nuclear_bomb", "thermonuclear_bomb")
CHOOSE = None          # hook: CHOOSE(w, country, record, reward_name, option_tokens) -> token (the player's choice)
SUPPLY_OF_STATE = None  # hook: SUPPLY_OF_STATE(w, state) -> supply available in the facility province
UNIT_DAMAGE = None     # hook: UNIT_DAMAGE(w, state_ids, fraction) -> called by launch_nuke for the units of a war layer

_CACHE = {}


# ------------------------------------------------------------------ what the files say
def _cached(key, c, build):
    found = _CACHE.get((key, id(c)))
    if found is None:
        found = _CACHE[(key, id(c))] = build()
    return found


def _flatten(block, prefix, out):
    for k, v in items(block):
        if isinstance(v, list):
            _flatten(v, prefix + k + ".", out)
        else:
            try:
                out[prefix + k] = float(v)
            except (TypeError, ValueError):
                pass


def consts(c):
    """`group.sub.key` -> number of the special project constants (sp_time.prototype.medium, sp_complexity.large.min...)."""
    def build():
        out = {}
        try:
            _flatten(parse_file(g.path("common", "script_constants", "special_project_constants.txt")), "", out)
        except OSError:
            pass
        return out
    return _cached("consts", c, build)


def constant(c, token, default=None):
    if isinstance(token, (int, float)):
        return float(token)
    if isinstance(token, str):
        token = token[9:] if token.startswith("constant:") else token
        found = consts(c).get(token)
        if found is not None:
            return found
        try:
            return float(token)
        except ValueError:
            pass
    return default


def _lua_array(name, fallback):
    def build():
        try:
            with open(g.path("common", "defines", "00_defines.lua"), encoding="utf-8", errors="replace") as f:
                text = f.read()
        except OSError:
            return tuple(fallback)
        m = re.search(r"\b" + name + r"\s*=\s*\{(.*?)\}", text, re.S)
        if not m:
            return tuple(fallback)
        body = re.sub(r"--[^\n]*", "", m.group(1))
        found = [float(x) for x in re.findall(r"-?\d+(?:\.\d+)?", body)]
        return tuple(found) or tuple(fallback)
    return _cached("lua:" + name, None, build)


def define(w, name, default):
    for block in ("NProject", "NRaids", "NCountry", "NAir"):
        found = w.c.defines.get(block, {}).get(name)
        if found is not None:
            return found
    return default


def thresholds():
    return _lua_array("SCIENTIST_SKILL_LEVEL_THRESHOLDS", DEFAULT_THRESHOLDS)


def level_speed():
    return _lua_array("SCIENTIST_SKILL_LEVEL_SPEED_MODIFIER", DEFAULT_LEVEL_SPEED)


def recruit_costs():
    return _lua_array("RECRUIT_SCIENTIST_COST", DEFAULT_RECRUIT_COST)


def max_level():
    return len(thresholds())


def reward_defs(c):
    """Generic prototype rewards by name."""
    def build():
        out = {}
        for _, root in each("common", "special_projects", "prototype_rewards", "*.txt"):
            for name, body in items(root):
                if isinstance(body, list):
                    out[name] = body
        return out
    return _cached("rewards", c, build)


def trait_defs(c):
    """scientist trait -> dict(modifier, specialization)."""
    def build():
        out = {}
        for _, root in each("common", "scientist_traits", "*.txt"):
            for name, body in items(root):
                if isinstance(body, list) and name.startswith("scientist_trait"):
                    mods = {}
                    for k, v in items(get(body, "modifier", [])):
                        try:
                            mods[k] = float(v)
                        except (TypeError, ValueError):
                            pass
                    out[name] = dict(modifier=mods, specialization=list(values(get(body, "specialization", []))),
                                     available=get(body, "available"))
        return out
    return _cached("traits", c, build)


def project_defs(c):
    """project id -> dict(id, spec, time, complexity, breakthrough_cost, resources, parents, tags, ...)."""
    def build():
        from . import effects_economy
        out = {}
        for name, body in effects_economy.projects(c).items():
            cost = {}
            for k, v in items(get(body, "breakthrough_cost", [])):
                try:
                    cost[k] = float(v)
                except (TypeError, ValueError):
                    pass
            need = {}
            for k, v in items(get(get(body, "resource_cost", []), "resources", [])):
                try:
                    need[k] = float(v)
                except (TypeError, ValueError):
                    pass
            cx = get(body, "complexity")
            lo, hi = (constant(c, f"{cx}.min"), constant(c, f"{cx}.max")) if cx else (None, None)
            parents = get(body, "special_project_parent", [])
            tags = get(body, "project_tags", [])
            unique = {k: v for k, v in items(get(body, "unique_prototype_rewards", [])) if isinstance(v, list)}
            out[name] = dict(
                id=name, body=body, spec=get(body, "specialization"),
                time=constant(c, get(body, "prototype_time"), 60.0) or 60.0,
                complexity=(lo, hi) if lo is not None and hi is not None else None,
                breakthrough_cost=cost, resources=need,
                parents=list(values(parents)) if isinstance(parents, list) else ([parents] if parents else []),
                tags=list(values(tags)) if isinstance(tags, list) else ([tags] if tags else []),
                allowed=get(body, "allowed"), available=get(body, "available"),
                output=get(body, "project_output", []),
                generic=list(values(get(body, "generic_prototype_rewards", []))), unique=unique,
                empty_weight=get(body, "empty_reward_weight"))
        return out
    return _cached("projects", c, build)


def facility_building(spec):
    return FACILITY.get(spec)


# ------------------------------------------------------------------ state
def state(w):
    s = getattr(w, "sp", None)
    if s is None:
        s = w.sp = dict(active={}, manual=set(), nukes={}, dropped=[], modules={}, design={})
    return s


def active(w, tag):
    return state(w)["active"].setdefault(tag, {})


def set_manual(w, tag, manual=True):
    (state(w)["manual"].add if manual else state(w)["manual"].discard)(tag)


def nukes(w, tag):
    return state(w)["nukes"].setdefault(tag, Counter())


def add_design_bonus(w, tag, name, equipment, uses=1, cost_factor=1.0):
    """add_design_template_bonus: a design with one of `equipment` costs `cost_factor` of its design time, `uses` times."""
    state(w)["design"].setdefault(tag, []).append(dict(name=name, equipment=list(equipment), uses=int(uses),
                                                        cost_factor=float(cost_factor)))


def design_bonus(w, tag, equipment):
    """Cost factor of the next design of `equipment` (the first matching bonus is used up by `use_design_bonus`)."""
    for b in state(w)["design"].get(tag, []):
        if equipment in b["equipment"] and b["uses"] > 0:
            return b["cost_factor"]
    return 1.0


def use_design_bonus(w, tag, equipment):
    for b in state(w)["design"].get(tag, []):
        if equipment in b["equipment"] and b["uses"] > 0:
            b["uses"] -= 1
            return b["cost_factor"]
    return 1.0


def add_nukes(w, tag, amount, kind="nuclear_bomb"):
    n = nukes(w, tag)
    n[kind] = max(0.0, n[kind] + amount)


# ------------------------------------------------------------------ scientists
def role(w, ch):
    """The scientist role of a character (read from the files on first use), or None."""
    if ch is None:
        return None
    found = getattr(ch, "scientist", None)
    if found is not None or getattr(ch, "scientist_loaded", False):
        return found
    ch.scientist_loaded = True
    body = C.defs().bodies.get(ch.name)
    if body is None:
        return None
    blocks = [body]
    for _, inst in items(body, "instance"):
        allowed = get(inst, "allowed")
        if not isinstance(allowed, list) or check(Ctx(w, next(iter(w.countries))), allowed) is not False:
            blocks.append(inst)
            break
    for block in blocks:
        for _, b in items(block, "scientist"):
            ch.scientist = dict(
                skills={k: int(num(v, 0)) for k, v in items(get(b, "skills", []))}, xp=Counter(),
                traits=list(values(get(b, "traits", []))), injured_until=None, retired=False)
            return ch.scientist
    return None


def scientists(w, c):
    """Scientists recruited by the country, alive and not retired."""
    out = []
    for ch in C.members(w, c):
        r = role(w, ch)
        if r is not None and not r["retired"]:
            out.append(ch)
    return out


def level(w, ch, spec=None):
    r = role(w, ch)
    if r is None:
        return 0
    if spec is None:
        return max(r["skills"].values(), default=0)
    return r["skills"].get(spec, 0)


def trait_modifier(w, ch, name):
    r = role(w, ch)
    if r is None:
        return 0.0
    defs_ = trait_defs(w.c)
    return sum(defs_.get(t, {}).get("modifier", {}).get(name, 0.0) for t in r["traits"])


def add_xp(w, ch, spec, amount):
    """Experience in a specialization (traits scale it); levels are gained at the thresholds."""
    r = role(w, ch)
    if r is None or amount <= 0:
        return
    amount *= max(0.0, 1.0 + trait_modifier(w, ch, "scientist_xp_gain_factor"))
    table = thresholds()
    r["xp"][spec] += amount
    lvl = r["skills"].get(spec, 0)
    while lvl < len(table) and r["xp"][spec] >= table[lvl]:
        r["xp"][spec] -= table[lvl]
        lvl += 1
    r["skills"][spec] = lvl
    if lvl >= len(table):
        r["xp"][spec] = 0.0


def add_level(w, ch, spec, n):
    r = role(w, ch)
    if r is None:
        return
    r["skills"][spec] = max(0, min(len(thresholds()), r["skills"].get(spec, 0) + int(n)))


def generate(w, c, skills=None, traits=(), name=None):
    """A scientist made by a script (generate_scientist_character): recruited, free."""
    name = name or C.fresh_name(w, c.tag, "scientist")
    ch = C.synthetic(w, name, c.tag)
    C.recruit(w, c, ch)
    ch.scientist_loaded = True
    ch.scientist = dict(skills=dict(skills or {}), xp=Counter(), traits=list(traits), injured_until=None, retired=False)
    return ch


def free_scientists(w, c):
    busy = {rec["scientist"] for rec in active(w, c.tag).values()}
    return [ch for ch in scientists(w, c) if ch.name not in busy]


def recruit_cost(w, c):
    costs = recruit_costs()
    return costs[min(len(free_scientists(w, c)), len(costs) - 1)]


def recruit(w, tag, spec):
    """Hire a generic scientist for political power (the ai_strategy `recruit_scientist`); returns it or None."""
    c = w.countries.get(tag)
    if c is None or spec not in FACILITY:
        return None
    cost = recruit_cost(w, c)
    if c.political_power < cost:
        return None
    c.political_power -= cost
    traits = []
    if w.rng.random() < define(w, "RECRUIT_SCIENTIST_ONE_TRAIT_CHANCE", 0.35):
        fits = sorted(t for t, d in trait_defs(w.c).items() if not d["specialization"] or spec in d["specialization"])
        if fits:
            traits = [w.rng.choice(fits)]
    return generate(w, c, {spec: 1}, traits)


def injure(w, ch, days):
    r = role(w, ch)
    if r is not None:
        import datetime as dt
        r["injured_until"] = w.date + dt.timedelta(days=int(days))


def injured(w, ch):
    r = role(w, ch)
    return bool(r and r["injured_until"] is not None and w.date < r["injured_until"])


# ------------------------------------------------------------------ facilities
def facilities(w, tag, spec):
    """States of the country holding a facility of the specialization (owned and controlled, level >= 1)."""
    building = facility_building(spec)
    if building is None:
        return []
    return sorted(i for i in w.owned.get(tag, ()) if i in w.controlled.get(tag, ())
                  and w.states[i].buildings[building] - w.states[i].damage[building] >= 1)


def free_facilities(w, c, spec):
    used = set(active(w, c.tag))
    return [i for i in facilities(w, c.tag, spec) if i not in used]


def _province_of(w, state_id):
    s = w.states[state_id]
    return s.provinces[0] if s.provinces else None


# ------------------------------------------------------------------ scripts
def context(w, c, rec=None, scientist=None):
    temps = {}
    if rec is not None:
        temps["__sp"] = rec
        ch = scientist or C.char(w, rec["scientist"])
        temps["__sp_sci"] = ch
        temps["__sp_state"] = w.states.get(rec["state"])
    return Ctx(w, c, froms=(c,), temps=temps)


def _bonus_names(p):
    return ["special_project_speed_factor", "special_project_prototype_speed_factor", f"{p['spec']}_speed_factor",
            f"{p['id']}_speed_factor"] + [f"{t}_speed_factor" for t in p["tags"]]


def building_modifiers(w, tag, names):
    """Sum of the `country_modifiers` of buildings (reactors...) over their levels in owned, controlled states."""
    wanted = set(names)
    out = Counter()
    for kind, body in w.c.buildings.items():
        mods = get(get(body, "country_modifiers", []), "modifiers", [])
        found = {k: v for k, v in items(mods) if k in wanted and not isinstance(v, list)}
        if not found:
            continue
        levels = sum(max(0.0, w.states[i].buildings[kind] - w.states[i].damage[kind])
                     for i in w.owned.get(tag, ()) if i in w.controlled.get(tag, ()))
        if levels:
            for k, v in found.items():
                out[k] += float(v) * levels
    return out


def speed_factor(w, c, rec):
    """Speed multiplier of a project (1 = prototype_time days per iteration)."""
    p = project_defs(w.c)[rec["project"]]
    ch = C.char(w, rec["scientist"])
    names = _bonus_names(p)
    lvl = level(w, ch, p["spec"])
    table = level_speed()
    bonus = table[min(lvl, len(table) - 1)]
    bonus += sum(trait_modifier(w, ch, n) for n in names)
    from .modifiers import total
    bonus += sum(total(w, c, *names).values())
    bonus += sum(building_modifiers(w, c.tag, names).values())
    speed = max(0.0, 1.0 + bonus)
    if injured(w, ch):
        speed *= define(w, "SCIENTIST_INJURED_FACTOR", 0.0)
    return speed * supply_factor(w, rec) * resource_factor(w, c, p)


def supply_factor(w, rec):
    if SUPPLY_OF_STATE is None:
        return 1.0
    have = SUPPLY_OF_STATE(w, w.states[rec["state"]])
    need = define(w, "NEEDED_SUPPLY_FOR_FULL_SPEED_PROJECT", 3.0)
    return max(define(w, "MINIMUM_PROJECT_SPEED_FACTOR_FROM_SUPPLY", 0.2), min(1.0, have / need if need else 1.0))


def resource_factor(w, c, p):
    eco = c.eco
    if eco is None or not p["resources"]:
        return 1.0
    pool = eco["kept"] + eco["imports"]
    worst = min((min(1.0, pool[k] / n) for k, n in p["resources"].items() if n > 0), default=1.0)
    return max(define(w, "MINIMUM_PROJECT_SPEED_FACTOR_FROM_RESOURCE_SHORTAGE", 0.2), worst)


def max_progress(w):
    return float(define(w, "PROTOTYPE_PHASE_MAX_PROGRESS", 100.0))


def can_start(w, tag, project_id, state_id=None, scientist=None):
    """(True, "") when the project can start now, else (False, reason)."""
    c = w.countries.get(tag)
    p = project_defs(w.c).get(project_id)
    if c is None or p is None:
        return False, "unknown"
    if project_id in c.projects:
        return False, "done"
    if any(r["project"] == project_id for r in active(w, tag).values()):
        return False, "running"
    if any(parent not in c.projects for parent in p["parents"]):
        return False, "parent"
    if isinstance(p["allowed"], list) and check(Ctx(w, c), p["allowed"]) is False:
        return False, "allowed"
    if isinstance(p["available"], list) and check(Ctx(w, c, froms=(c,)), p["available"]) is False:
        return False, "available"
    for spec, cost in p["breakthrough_cost"].items():
        if c.breakthrough_points[spec] < cost:
            return False, "breakthrough"
    free = free_facilities(w, c, p["spec"])
    if state_id is not None and state_id not in free:
        return False, "facility"
    if not free:
        return False, "facility"
    names = {ch.name: ch for ch in free_scientists(w, c) if level(w, ch, p["spec"]) >= 1}
    if scientist is not None and scientist not in names:
        return False, "scientist"
    if not names:
        return False, "scientist"
    return True, ""


def best_scientist(w, c, spec, exclude=()):
    options = [ch for ch in free_scientists(w, c) if level(w, ch, spec) >= 1 and ch.name not in exclude]
    return max(options, key=lambda ch: (level(w, ch, spec), ch.name), default=None)


def start(w, tag, project_id, state_id=None, scientist=None):
    """Start a project; returns its record or None (see `can_start`)."""
    ok, _ = can_start(w, tag, project_id, state_id, scientist)
    if not ok:
        return None
    c = w.countries[tag]
    p = project_defs(w.c)[project_id]
    for spec, cost in p["breakthrough_cost"].items():
        c.breakthrough_points[spec] -= int(cost)
    where = state_id if state_id is not None else free_facilities(w, c, p["spec"])[0]
    ch = C.char(w, scientist) if scientist else best_scientist(w, c, p["spec"])
    rec = dict(project=project_id, tag=tag, spec=p["spec"], state=where, scientist=ch.name, progress=0.0, iter=0.0,
               fired=[], flags=[], started=w.date, iterations=0, halted=False)
    active(w, tag)[where] = rec
    w.log(tag, "research", "special_project_start", project_id)
    return rec


def stop(w, tag, project_id):
    for where, rec in list(active(w, tag).items()):
        if rec["project"] == project_id:
            del active(w, tag)[where]
            return True
    return False


def ai_choices(w, c):
    """Startable projects ranked by their ai_will_do (FROM = ROOT = the country)."""
    out = []
    for pid, p in project_defs(w.c).items():
        if can_start(w, c.tag, pid)[0]:
            ai = get(p["body"], "ai_will_do")
            out.append((weight(Ctx(w, c, froms=(c,)), ai, 1.0) if isinstance(ai, list) else 1.0, pid))
    return [pid for wt, pid in sorted(out, key=lambda x: (-x[0], x[1])) if wt > 0]


def ai_start(w, tag):
    """The standard AI: start the best-ranked project on every free facility while scientists and points allow."""
    c = w.countries[tag]
    started = []
    for pid in ai_choices(w, c):
        if start(w, tag, pid) is not None:
            started.append(pid)
    return started


# ------------------------------------------------------------------ rewards and iterations
def _threshold_ok(reward, progress):
    t = get(reward, "threshold")
    if not isinstance(t, list):
        return True
    lo, hi = num(get(t, "min"), 0.0), num(get(t, "max"), 1e9)
    return lo <= progress < hi


def eligible_rewards(w, c, rec):
    """[(name, body, weight)] of the rewards that can fire at the current progress."""
    p = project_defs(w.c)[rec["project"]]
    pool = []
    for name in p["generic"]:
        body = reward_defs(w.c).get(name)
        if body is not None:
            pool.append((name, body))
    pool += list(p["unique"].items())
    ctx = context(w, c, rec)
    out = []
    for name, body in pool:
        if get(body, "fire_only_once") == "yes" and name in rec["fired"]:
            continue
        if not _threshold_ok(body, rec["progress"]):
            continue
        allowed = get(body, "allowed")
        if isinstance(allowed, list) and check(ctx, allowed) is False:
            continue
        wt_block = get(body, "weight")
        base = define(w, "ITERATION_REWARD_DEFAULT_WEIGHT", 1.0)
        wt = weight(ctx, wt_block, base) if wt_block is not None else base
        if wt > 0:
            out.append((name, body, wt))
    return out


def draw_reward(w, c, rec):
    """(name, body) of the reward drawn for this iteration, or None for no reward."""
    found = eligible_rewards(w, c, rec)
    forced = [x for x in found if get(x[1], "force_reward_if_available") == "yes"]
    if forced:
        found = forced
        empty = 0.0
    else:
        p = project_defs(w.c)[rec["project"]]
        eb = p["empty_weight"]
        default = define(w, "DEFAULT_EMPTY_REWARD_WEIGHT", 1.0)
        empty = weight(context(w, c, rec), eb, default) if isinstance(eb, list) else default
    total_weight = sum(x[2] for x in found) + max(0.0, empty)
    if total_weight <= 0:
        return None
    r = w.rng.random() * total_weight
    for name, body, wt in found:
        r -= wt
        if r < 0:
            return name, body
    return None


def _choose_option(w, c, rec, name, body):
    options = [b for _, b in items(body, "option")]
    if not options:
        return None
    tokens = [get(b, "token") for b in options]
    if CHOOSE is not None and rec["tag"] in state(w)["manual"]:
        want = CHOOSE(w, c, rec, name, tokens)
        for b in options:
            if get(b, "token") == want:
                return b
    for b in options:
        if get(b, "default") == "yes":
            return b
    return options[0]


def apply_output(w, c, rec, output):
    """Run an `iteration_output` or `project_output` block."""
    if not isinstance(output, list):
        return
    ctx = context(w, c, rec)
    for k, v in items(output):
        if not isinstance(v, list):
            continue
        if k == "country_effects":
            run(ctx.into(c), v)
        elif k == "scientist_effects":
            ch = ctx.temps.get("__sp_sci")
            if ch is not None:
                run(ctx.into(ch), v)
        elif k == "facility_state_effects":
            st = ctx.temps.get("__sp_state")
            if st is not None:
                run(ctx.into(st), v)
        elif k == "equipment_bonus":
            _equipment_bonus(w, c, rec, v)
        elif k in ("enable_equipment_modules", "enable_subunits", "unit_bonus"):
            state(w)["modules"].setdefault(c.tag, set()).update(
                x for x in (values(v) if k != "unit_bonus" else [kk for kk, _ in items(v)]) if isinstance(x, str))


def _equipment_bonus(w, c, rec, block):
    bonus = {}
    for key, body in items(block):
        if isinstance(body, list):
            bonus[key] = {k: num(x) for k, x in items(body) if not isinstance(x, list)}
    if bonus:
        c.equipment_bonuses.append(dict(name=get(block, "name") or rec["project"], bonus=bonus))
        c.design_cache.clear()


def add_progress(w, rec, points):
    rec["progress"] = max(0.0, min(max_progress(w), rec["progress"] + points))


def iterate(w, c, rec):
    """One prototype iteration: reward drawn at the current progress, progress gained, project completed at 100."""
    p = project_defs(w.c)[rec["project"]]
    drawn = draw_reward(w, c, rec)
    lo, hi = p["complexity"] or (define(w, "DEFAULT_COMPLEXITY", 100.0),) * 2
    gain = w.rng.uniform(lo, hi) if hi > lo else lo
    rec["iterations"] += 1
    if drawn is not None:
        name, body = drawn
        if get(body, "fire_only_once") == "yes":
            rec["fired"].append(name)
        option = _choose_option(w, c, rec, name, body)
        if option is not None:
            w.log(c.tag, "research", "sp_reward", f"{rec['project']}:{name}:{get(option, 'token')}")
            apply_output(w, c, rec, get(option, "iteration_output"))
    add_progress(w, rec, gain)
    if rec["progress"] >= max_progress(w) - 1e-9:
        complete(w, c, rec)
        return True
    return False


def complete(w, c, rec):
    """The project is finished: outputs applied, scientist rewarded, facility and scientist freed."""
    from .script import EFFECTS
    pid = rec["project"]
    p = project_defs(w.c)[pid]
    active(w, c.tag).pop(rec["state"], None)
    if pid not in c.projects:
        EFFECTS["complete_special_project"](Ctx(w, c), "sp:" + pid)     # equipments, pseudo-tech, country_effects
    output = p["output"]
    ctx = context(w, c, rec)
    for k, v in items(output):
        if isinstance(v, list) and k == "scientist_effects" and ctx.temps.get("__sp_sci") is not None:
            run(ctx.into(ctx.temps["__sp_sci"]), v)
        elif isinstance(v, list) and k == "equipment_bonus":
            _equipment_bonus(w, c, rec, v)
        elif isinstance(v, list) and k in ("enable_equipment_modules", "enable_subunits", "unit_bonus"):
            apply_output(w, c, rec, [(k, "=", v)])
    ch = ctx.temps.get("__sp_sci")
    if ch is not None:
        add_xp(w, ch, p["spec"], define(w, "DEFAULT_PROJECT_COMPLETION_SCIENTIST_EXPERIENCE_GAIN", 192.0))
    w.log(c.tag, "research", "special_project_done", pid)


# ------------------------------------------------------------------ days
def advance(w, c, days=1.0):
    """Advance the active projects of a country by `days` days."""
    for where, rec in list(active(w, c.tag).items()):
        if where not in w.owned.get(c.tag, ()) or where not in w.controlled.get(c.tag, ()):
            rec["halted"] = True
            continue
        rec["halted"] = False
        p = project_defs(w.c)[rec["project"]]
        left = float(days)
        while left > 1e-9 and rec["project"] not in c.projects and active(w, c.tag).get(where) is rec:
            speed = speed_factor(w, c, rec)
            if speed <= 0:
                break
            need = (1.0 - rec["iter"]) * p["time"] / speed
            if need > left:
                rec["iter"] += left * speed / p["time"]
                break
            left -= need
            rec["iter"] = 0.0
            iterate(w, c, rec)


def basic_research(w, c, days=1.0):
    """Free facilities with a free scientist produce breakthrough progress and experience."""
    busy = set(r["scientist"] for r in active(w, c.tag).values())
    daily_base = define(w, "BREAKTHROUGH_DAILY_TECHNOLOGY_GAIN", 12.0)
    per_skill = define(w, "BREAKTHROUGH_DAILY_SCIENTIST_SKILL_GAIN", 5.0)
    xp = define(w, "SCIENTIST_BASIC_RESEARCH_DAILY_XP_GAIN", 0.28)
    gained = []
    for spec in FACILITY:
        places = free_facilities(w, c, spec)
        if not places:
            continue
        pool = [ch for ch in scientists(w, c) if ch.name not in busy and level(w, ch, spec) >= 1 and not injured(w, ch)]
        pool.sort(key=lambda ch: (-level(w, ch, spec), ch.name))
        extra = 0.0
        if spec == "specialization_air":
            extra = sum(w.states[i].buildings["rocket_site"] for i in w.owned.get(c.tag, ())) \
                * define(w, "BREAKTHROUGH_DAILY_ROCKET_SITE_GAIN", 1.0)
        elif spec == "specialization_nuclear":
            extra = sum(w.states[i].buildings[k] for i in w.owned.get(c.tag, ())
                        for k in ("nuclear_reactor", "nuclear_reactor_heavy_water", "commercial_nuclear_reactor")) \
                * define(w, "BREAKTHROUGH_DAILY_NUCLEAR_REACTOR_GAIN", 1.0)
        for _ in places:
            if not pool:
                break
            ch = pool.pop(0)
            busy.add(ch.name)
            daily = (daily_base + per_skill * level(w, ch, spec) + extra) / 10000.0
            c.breakthrough[spec] += daily * days
            whole = int(c.breakthrough[spec] // 1)
            if whole:
                c.breakthrough[spec] -= whole
                c.breakthrough_points[spec] += whole
            add_xp(w, ch, spec, xp * days)
            gained.append((spec, ch.name))
    return gained


def basic_research_bonus(w, c, tech_specs):
    """Research bonus of matching scientists doing basic research (BASIC_RESEARCH_TECHNOLOGY_BONUS_FACTOR per level,
    each further scientist weighted by the diminishing return factor); `tech_specs` = specializations of the tech."""
    factor = define(w, "BASIC_RESEARCH_TECHNOLOGY_BONUS_FACTOR", 0.02)
    dim = define(w, "BASIC_RESEARCH_TECHNOLOGY_BONUS_DIMINISHING_RETURN_FACTOR", 0.5)
    out, k = 0.0, 1.0
    for ch in sorted(scientists(w, c), key=lambda ch: -max((level(w, ch, s) for s in tech_specs), default=0)):
        lvl = max((level(w, ch, s) for s in tech_specs), default=0)
        if lvl >= 1:
            out += factor * lvl * k
            k *= dim
    return out


# ------------------------------------------------------------------ nuclear weapons
def production_per_day(w, c):
    """(nuclear bombs, thermonuclear bombs) made per day."""
    from .modifiers import total
    m = total(w, c, "nuclear_production", "nuclear_production_factor", "thermonuclear_production",
              "thermonuclear_production_factor")
    b = building_modifiers(w, c.tag, ("nuclear_production_factor", "thermonuclear_production_factor"))
    scale = define(w, "NUCLEAR_BOMB_PRODUCTION_SCALE", 2555.0)
    tscale = define(w, "THERMONUCLEAR_BOMB_PRODUCTION_SCALE", 2555.0)
    return (max(0.0, m["nuclear_production"]) * max(0.0, 1 + m["nuclear_production_factor"]
                                                    + b["nuclear_production_factor"]) / scale,
            max(0.0, m["thermonuclear_production"]) * max(0.0, 1 + m["thermonuclear_production_factor"]
                                                          + b["thermonuclear_production_factor"]) / tscale)


def produce_nukes(w, c, days=1.0):
    if "nukes" not in c.techs and "sp_nuclear_bomb" not in c.projects:
        return
    n, t = production_per_day(w, c)
    add_nukes(w, c.tag, n * days, "nuclear_bomb")
    add_nukes(w, c.tag, t * days, "thermonuclear_bomb")


def _state_of(w, province=None, state_id=None):
    if state_id is not None:
        return w.states.get(int(state_id))
    from .geography import geography
    sid = geography(w.c).state_of.get(int(province)) if province is not None else None
    return w.states.get(sid)


def launch_nuke(w, tag, state_id=None, province=None, use_nuke=False, nuke_type="nuclear_bomb"):
    """A nuclear strike on a state; returns a report dict (or None when impossible)."""
    c = w.countries.get(tag)
    target = _state_of(w, province, state_id)
    if c is None or target is None:
        return None
    kind = nuke_type if nuke_type in NUKE_KINDS else "nuclear_bomb"
    stock = nukes(w, tag)
    if use_nuke:
        if stock[kind] < 1.0:
            return None
        stock[kind] -= 1.0
    thermo = kind == "thermonuclear_bomb"
    prefix = "THERMONUCLEAR" if thermo else "NUCLEAR"
    lo = define(w, f"{prefix}_BOMB_MIN_DAMAGE_PERCENT", 0.6 if thermo else 0.1)
    hi = define(w, f"{prefix}_BOMB_MAX_DAMAGE_PERCENT", 0.9)
    fraction = w.rng.uniform(lo, hi)
    hit = 0
    for country in w.countries.values():
        for d in country.divisions:
            if _state_of(w, province=d.get("province")) is target:
                d["str"] = d.get("str", 1.0) * (1.0 - fraction)
                hit += 1
    if UNIT_DAMAGE is not None:
        UNIT_DAMAGE(w, [target.id], fraction)
    victim = target.controller or target.owner
    infra = min(1.0, target.buildings["infrastructure"] / 5.0)
    vp = sum(target.victory_points.values())
    vp_max = max(1.0, define(w, f"{prefix}_BOMB_DROP_WAR_SUPPORT_EFFECT_MAX_VP", 3.0))
    loss = define(w, f"{prefix}_BOMB_DROP_WAR_SUPPORT_EFFECT_MAX_INFRA", 0.2) * infra * min(1.0, vp / vp_max)
    if victim in w.countries:
        w.countries[victim].war_support = max(0.0, w.countries[victim].war_support - loss)
    first = "first_nuke_dropped" not in w.global_flags
    w.global_flags["first_nuke_dropped"] = (1, w.date)
    w.variables["nukecountry"] = tag
    report = dict(date=w.date, tag=tag, state=target.id, kind=kind, damage=fraction, divisions=hit, war_support=loss,
                  victim=victim, first=first)
    state(w)["dropped"].append(report)
    w.log(tag, "war", "nuke", f"{kind}@{target.id}")
    for block in w.c.on_actions.get("on_nuke_drop", []):
        for _, effects in items(block, "effect"):
            run(Ctx(w, c, froms=(target,)), effects)
    return report


# ------------------------------------------------------------------ rockets
def rocket_capacity(w, tag):
    mult = define(w, "ROCKETSITE_CAPACITY_MULT", 100.0)
    return mult * sum(max(0.0, w.states[i].buildings["rocket_site"] - w.states[i].damage["rocket_site"])
                      for i in w.owned.get(tag, ()) if i in w.controlled.get(tag, ()))


def missiles(w, c):
    """{equipment name: stock} of the guided missiles of the country."""
    return {k: v for pool in (c.air, c.equipment) for k, v in pool.items() if k.startswith("guided_missile_equipment")
            and v > 0}


def rocket_barrage(w, tag, state_id, wanted=None):
    """Fire missiles at a state; returns dict(fired, points, broken) or None when nothing can fly."""
    c = w.countries.get(tag)
    target = w.states.get(state_id)
    if c is None or target is None:
        return None
    stock = missiles(w, c)
    room = rocket_capacity(w, tag)
    left = float(wanted) if wanted is not None else float("inf")
    left = min(left, room)
    fired, points = 0.0, 0.0
    a = arsenal(w.c)
    factor = define(w, "AIR_WING_BOMB_DAMAGE_FACTOR", 2)
    for name in sorted(stock, reverse=True):
        n = min(stock[name], left)
        if n <= 0:
            continue
        pool = c.air if c.air.get(name, 0) > 0 else c.equipment
        pool[name] -= n
        left -= n
        fired += n
        points += n * num(get(a.equipment.get(name, []), "air_bombing"), 0.0) * factor
    if fired <= 0:
        return None
    spots = [(k, target.buildings[k] - target.damage[k]) for k in
             ("arms_factory", "industrial_complex", "dockyard", "air_base", "anti_air_building")]
    spots = [x for x in spots if x[1] > 0]
    total_ = sum(x[1] for x in spots)
    broken = 0.0
    if total_:
        victim = w.countries.get(target.controller)
        for kind, lvl in spots:
            body = w.c.buildings.get(kind, [])
            aa = target.buildings["anti_air_building"] - target.damage["anti_air_building"]
            dealt = (points * lvl / total_ * num(get(body, "damage_factor", 1), 1.0)
                     * max(0.0, 1 + define(w, "AA_INDUSTRY_AIR_DAMAGE_FACTOR", -0.12) * aa))
            hit = min(lvl, dealt / num(get(body, "base_cost"), 10800))
            target.damage[kind] += hit
            broken += hit
            if victim is not None:
                victim.bombing_week += dealt
    w.log(tag, "war", "rocket_barrage", f"{target.id}:{fired:.0f}")
    return dict(fired=fired, points=points, broken=broken)


# ------------------------------------------------------------------ the week
def weekly(w, days=7.0):
    """Weekly cycle for every existing country with a facility, a scientist, a project or a bomb."""
    s = state(w)
    for tag in sorted(w.countries):
        c = w.countries[tag]
        if not w.owned.get(tag):
            continue
        if tag not in s["manual"] and _has_facility(w, tag):
            ai_start(w, tag)
        if s["active"].get(tag):
            advance(w, c, days)
        basic_research(w, c, days)
        produce_nukes(w, c, days)


def _has_facility(w, tag):
    return any(facilities(w, tag, spec) for spec in FACILITY)


def describe(w, tag):
    """Active projects of a country: [(project, progress, speed, scientist, state)] for dashboards and the player."""
    c = w.countries[tag]
    return [(r["project"], r["progress"], speed_factor(w, c, r), r["scientist"], r["state"])
            for r in active(w, tag).values()]
