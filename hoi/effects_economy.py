"""Script effects and conditions of the economy and of technology (lots 3 and 4 of INTERPRETEUR.md).

Equipment trade: add_equipment_subsidy, create_production_license, add_cic, give_market_access, add_equipment_bonus,
set_equipment_fraction. Research: technology sharing groups, breakthroughs, special projects, military industrial
organisations (mio:XXX scopes). Infrastructure: build_railway, can_build_railway. Conditions on factories, resource
rights, doctrines, design and stockpiles. Variables: set_variable_to_random and its aliases. What these read of the
simulator, and what they do not, is in ASSUMPTIONS.
"""
import heapq

import gamedata as g
from clausewitz import items, get, values

from .arsenal import arsenal, num, STATS
from .content import each
from .script import DEFERRED, COSMETIC, effect, trigger, compare, value, tag_of, state_of, check, run
from .effects import country_effect
from .triggers import country_trigger
from .world import Country
from .identity_cache import cached

ASSUMPTIONS = [
    "subventions (add_equipment_subsidy) et banque de CIC (add_cic) : enregistrées sur le pays ; le simulateur "
    "n'achète pas d'équipement à l'étranger, donc elles ne livrent rien (aucune création d'équipement)",
    "licence de production : le receveur peut construire le modèle donné (variante nommée du donneur, sinon sa "
    "variante la plus récente de l'archétype, sinon le meilleur modèle de ses techs) quand il n'a pas mieux ; "
    "cost_factor est noté et non appliqué (le paiement se fait en CIC, non simulé)",
    "accès au marché : l'effet est réciproque ; has_market_access_with vaut vrai pour un accès donné, une même "
    "faction ou une relation suzerain-sujet ; le commerce du simulateur ne dépend pas de cet accès",
    "bonus d'équipement : tous appliqués tout de suite (instant ignoré), en facteur sur la statistique de l'archétype "
    "ou du modèle nommé ; seules les statistiques de combat de arsenal.STATS et build_cost_ic comptent ; les lignes "
    "de production existantes gardent leur coût",
    "set_equipment_fraction : multiplie le stock (terre, air) ; la perte ou le gain du stock est inscrit dans "
    "script_gain pour garder la conservation des équipements ; les divisions gardent ce qu'elles tiennent",
    "partage technologique : un pays membre (groupe de common/technology_sharing, condition `available` vraie) reçoit "
    "à l'ouverture d'une recherche research_sharing_per_country_bonus (+ modify_tech_sharing_bonus et modificateurs "
    "du pays) par autre membre qui a déjà la technologie, dans les catégories du groupe, plafonné à "
    "MAX_TECH_SHARING_BONUS ; le meilleur groupe seul compte ; les groupes `is_faction_sharing` ne sont pas déduits "
    "de la faction",
    "percées : le progrès de chaque spécialisation s'additionne (constante `sp_breakthrough_progress.*` lue dans "
    "common/script_constants) et chaque unité entière donne un point ; le simulateur ne simule pas les projets, les "
    "points ne servent qu'aux conditions et sont notés",
    "projets spéciaux : complete_special_project marque le projet, lance ses country_effects, et ajoute une pseudo "
    "technologie `sp:<projet>` qui active enable_equipments (modules et sous-unités ignorés) ; la recherche des projets "
    "n'est pas simulée ; add_project_progress / add_special_project_progress : aucune occurrence dans les fichiers, "
    "non branchés",
    "organisations militaro-industrielles : enregistrées sur le pays au premier effet reçu (taille 0, fonds 0) ; les "
    "fonds montent la taille quand ils dépassent FUNDS_FOR_SIZE_UP + FUNDS_FOR_SIZE_UP_LEVEL_FACTOR x taille^"
    "FUNDS_FOR_SIZE_UP_LEVEL_POW (forme supposée) ; complete_mio_trait ajoute une taille ; une organisation "
    "enregistrée donne à la recherche de ses catégories DESIGN_TEAM_RESEARCH_BONUS + son bonus de recherche (trait "
    "initial, traits terminés, add_mio_research_bonus) à l'ouverture d'une recherche ; le reste (politiques, tâches, "
    "fabricants) n'est pas simulé ; every_military_industrial_organization ne parcourt que les organisations "
    "enregistrées",
    "rails : un effet build_railway modifie une copie de la géographie propre au monde (`local_geography`), jamais la "
    "carte partagée ; le chemin suit `path`, sinon le plus court entre provinces (ou entre les nœuds des états) en "
    "préférant les voies existantes ; le niveau monte de `level` par lien, au plus 5 ; la guerre doit lire "
    "local_geography(w) pour que les rails comptent (Theatre.geo est remplacé s'il existe)",
    "conditions : political_power_growth reprend la formule de Engine._politics ; stockpile_ratio = stock / besoins des "
    "divisions et de l'entraînement ; has_resources_in_collection ne connaît que les opérateurs faction_members et "
    "country_and_all_subjects ; has_doctrine connaît les doctrines terrestres et aériennes (marine non simulée) ; "
    "has_mastery_level = nombre de récompenses atteintes (`=` lu comme ≥) ; can_construct_building = place dans l'état "
    "et bâtiment débloqué, sans le coût ; has_design_based_on = la variante ou le modèle de l'archétype est constructible",
]

_CACHE = {}


def _cached(key, c, build):
    return cached(_CACHE, c, build, key)


def _flatten(block, prefix, out):
    for k, v in items(block):
        if isinstance(v, list):
            _flatten(v, prefix + k + ".", out)
        else:
            try:
                out[prefix + k] = float(v)
            except (TypeError, ValueError):
                pass


def constant(c, token):
    """Number of a script constant written `group.sub.key` or `constant:group.sub.key` (common/script_constants), or None."""
    if isinstance(token, str) and token.startswith("constant:"):
        token = token[9:]

    def build():
        out = {}
        for _, root in each("common", "script_constants", "*.txt"):
            _flatten(root, "", out)
        return out
    return _cached("constants", c, build).get(token)


def _num(ctx, token, default=0.0):
    if isinstance(token, str) and ("." in token or token.startswith("constant:")):
        found = constant(ctx.w.c, token)
        if found is not None:
            return found
        if token.startswith("constant:"):
            return default
    return value(ctx, token, default)


def _argument(ctx, v, *names):
    """Number of a value given plainly or in a block under one of `names`."""
    if isinstance(v, list):
        for n in names:
            if get(v, n) is not None:
                return _num(ctx, get(v, n), 0.0)
        return 0.0
    return _num(ctx, v, 0.0)


# ------------------------------------------------------------------ equipment trade and bonuses
@country_effect("add_equipment_subsidy")
def _subsidy(ctx, c, v):
    if isinstance(v, list):
        c.subsidies.append(dict(cic=_argument(ctx, v, "cic"), equipment=get(v, "equipment_type"),
                                sellers=values(get(v, "seller_tags", [])), trigger=get(v, "seller_trigger")))


@country_effect("add_cic")
def _add_cic(ctx, c, v):
    c.cic_bank = max(0.0, c.cic_bank + _num(ctx, v, 0.0))


@country_effect("give_market_access")
def _market_access(ctx, c, v):
    tag = tag_of(ctx, v)
    if tag and tag != c.tag and tag in ctx.w.countries:
        c.market_access.add(tag)
        ctx.w.countries[tag].market_access.add(c.tag)


@country_trigger("has_market_access_with")
def _has_market_access(ctx, c, op, v):
    tag = tag_of(ctx, v)
    if tag is None or tag not in ctx.w.countries:
        return False
    if tag == c.tag or tag in c.market_access:
        return True
    other = ctx.w.countries[tag]
    return bool(c.overlord == tag or other.overlord == c.tag or (c.faction and c.faction == other.faction))


def _latest_variant(c, a, item):
    for name in reversed(list(c.variants)):
        v = c.variants[name]
        if not v["obsolete"] and a.archetype(v["model"]) == item:
            return v["model"], v["modules"]
    return a.best_model(item, c.techs), None


@country_effect("create_production_license")
def _license(ctx, c, v):
    if not isinstance(v, list):
        return
    target = tag_of(ctx, get(v, "target"))
    equipment = get(v, "equipment", [])
    kind = get(equipment, "type")
    if target not in ctx.w.countries or kind is None:
        return
    a = arsenal(ctx.w.c)
    named = c.variants.get(get(equipment, "version_name"))
    if named:
        model, modules = named["model"], named["modules"]
    elif kind in a.equipment and get(a.equipment[kind], "is_archetype") != "yes":
        model, modules = kind, None
    else:
        model, modules = _latest_variant(c, a, a.archetype(kind))
    if model not in a.equipment:
        ctx.w.errors["create_production_license unknown model"] += 1
        return
    receiver = ctx.w.countries[target]
    receiver.licenses.append(dict(model=model, modules=modules, granter=c.tag, cost_factor=_argument(ctx, get(v, "cost_factor", 1.0))))
    receiver.design_cache.clear()


@country_effect("add_equipment_bonus")
def _equipment_bonus(ctx, c, v):
    block = get(v, "bonus", [])
    bonus = {}
    for key, body in items(block):
        if isinstance(body, list):
            bonus[key] = {k: num(x) for k, x in items(body) if not isinstance(x, list) and k != "instant"}
    if bonus:
        c.equipment_bonuses.append(dict(name=get(v, "name"), bonus=bonus))
        c.design_cache.clear()


def _year(a, model):
    return num(get(a.equipment.get(model, []), "year", 0))


def adjust_design(w, c, item, found):
    """`forces.design` with the country's licences and equipment bonuses; never changes the shared designs."""
    a = arsenal(w.c)
    key = (item, id(found), len(c.licenses), len(c.equipment_bonuses))
    cached = c.design_cache.get(key)
    if cached is not None:
        return cached[0]
    best = None
    for lic in c.licenses:
        if a.archetype(lic["model"]) == item and (best is None or _year(a, lic["model"]) > _year(a, best["model"])):
            best = lic
    if best is not None and (found is None or (_year(a, best["model"]) > _year(a, found["model"])
                                              and best["model"] != found["model"])):
        found = a.design(best["model"], best["modules"])
    out = found
    if found is not None and c.equipment_bonuses:
        add = {}
        for entry in c.equipment_bonuses:
            for name, stats in entry["bonus"].items():
                if name in (item, found["model"], a.archetype(found["model"])):
                    for stat, x in stats.items():
                        add[stat] = add.get(stat, 0.0) + x
        if add:
            stats = dict(found["stats"])
            for stat in STATS:
                if stat in add:
                    stats[stat] *= 1 + add[stat]
            out = dict(found, stats=stats, ic=found["ic"] * max(0.0, 1 + add.get("build_cost_ic", 0.0)))
    c.design_cache[key] = (out,)
    return out


@country_effect("set_equipment_fraction")
def _equipment_fraction(ctx, c, v):
    factor = max(0.0, _num(ctx, v, 1.0))
    for item in list(c.equipment):
        new = c.equipment[item] * factor
        if item != "convoy":
            c.script_gain[item] += new - c.equipment[item]
        c.equipment[item] = new
    for item in list(c.air):
        c.air[item] *= factor


# ------------------------------------------------------------------ technology sharing
def groups(c):
    def build():
        out = {}
        for _, root in each("common", "technology_sharing", "*.txt"):
            for _, body in items(root, "technology_sharing_group"):
                ident = get(body, "id")
                if ident:
                    out[ident] = dict(per=num(get(body, "research_sharing_per_country_bonus", 0.0)),
                                      categories=set(values(get(body, "categories", []))),
                                      available=get(body, "available"), faction=get(body, "is_faction_sharing") == "yes")
        return out
    return _cached("groups", c, build)


@country_effect("add_to_tech_sharing_group")
def _join_group(ctx, c, v):
    c.tech_groups.add(v)


@country_effect("remove_from_tech_sharing_group")
def _leave_group(ctx, c, v):
    c.tech_groups.discard(v)


@country_effect("modify_tech_sharing_bonus")
def _modify_sharing(ctx, c, v):
    if isinstance(v, list) and get(v, "id"):
        c.tech_share_bonus[get(v, "id")] += _num(ctx, get(v, "bonus", 0.0), 0.0)


@country_trigger("is_in_tech_sharing_group")
def _in_group(ctx, c, op, v):
    return v in c.tech_groups


@country_trigger("num_tech_sharing_groups")
def _num_groups(ctx, c, op, v):
    return compare(float(len(c.tech_groups)), op, value(ctx, v))


def sharing_bonus(w, c, name, body):
    """Research bonus from the other members of the technology sharing groups that already have `name`."""
    if not c.tech_groups:
        return 0.0
    from .script import Ctx
    from .modifiers import total
    known = groups(w.c)
    categories = set()
    for _, block in items(body, "categories"):
        categories.update(values(block))
    cap = w.c.defines.get("NTechnology", {}).get("MAX_TECH_SHARING_BONUS", 0.5)
    mods = None
    best = 0.0
    for ident in c.tech_groups:
        group = known.get(ident)
        if group is None or (group["categories"] and not group["categories"] & categories):
            continue
        members = [o for t, o in w.countries.items() if t != c.tag and ident in o.tech_groups and name in o.techs]
        if not members:
            continue
        if isinstance(group["available"], list) and check(Ctx(w, c), group["available"]) is not True:
            continue
        members = [o for o in members if not isinstance(group["available"], list)
                   or check(Ctx(w, o), group["available"]) is True]
        if mods is None:
            mods = total(w, c, "research_sharing_per_country_bonus", "research_sharing_per_country_bonus_factor")
        per = (group["per"] + c.tech_share_bonus[ident] + mods["research_sharing_per_country_bonus"]) * (
            1 + mods["research_sharing_per_country_bonus_factor"])
        best = max(best, min(cap, max(0.0, per) * len(members)))
    return best


# ------------------------------------------------------------------ breakthroughs
SPECIALIZATIONS = ("specialization_land", "specialization_air", "specialization_naval", "specialization_nuclear",
                   "specialization_rocket", "specialization_radar")


def _specializations(v):
    name = get(v, "specialization") if isinstance(v, list) else None
    return list(SPECIALIZATIONS) if name in (None, "all") else [name]


@country_effect("add_breakthrough_progress")
def _breakthrough_progress(ctx, c, v):
    amount = _argument(ctx, v, "value")
    for spec in _specializations(v):
        total_ = c.breakthrough[spec] + amount
        whole = int(total_ // 1)
        c.breakthrough[spec] = total_ - whole
        c.breakthrough_points[spec] = max(0, c.breakthrough_points[spec] + whole)


@country_effect("add_breakthrough_points")
def _breakthrough_points(ctx, c, v):
    amount = int(_argument(ctx, v, "value"))
    for spec in _specializations(v):
        c.breakthrough_points[spec] = max(0, c.breakthrough_points[spec] + amount)


# ------------------------------------------------------------------ special projects
def projects(c):
    def build():
        out = {}
        for _, root in each("common", "special_projects", "projects", "*.txt"):
            for name, body in items(root):
                if isinstance(body, list):
                    out[name] = body
        return out
    return _cached("projects", c, build)


def _project_name(ctx, token):
    if isinstance(token, list):
        token = get(token, "project")
    if not isinstance(token, str):
        return None
    if token.startswith("sp:"):
        return token[3:]
    from .script import raw_variable
    found = raw_variable(ctx, token[4:] if token.startswith("var:") else token)
    return found[3:] if isinstance(found, str) and found.startswith("sp:") else (found if isinstance(found, str) else token)


@country_effect("complete_special_project")
def _complete_project(ctx, c, v):
    name = _project_name(ctx, v)
    body = projects(ctx.w.c).get(name)
    if body is None or name in c.projects:
        return
    c.projects.add(name)
    output = get(body, "project_output", [])
    a = arsenal(ctx.w.c)
    enabled = [x for _, block in items(output, "enable_equipments") for x in values(block)]
    pseudo = "sp:" + name
    a.enables[pseudo] = enabled
    c.techs.add(pseudo)
    c.tech_mods = None
    c.design_cache.clear()
    effects = get(output, "country_effects")
    if isinstance(effects, list):
        run(ctx.into(c), effects)
    ctx.w.log(c.tag, "research", "special_project", name)


@country_trigger("is_special_project_completed")
def _project_done(ctx, c, op, v):
    return _project_name(ctx, v) in c.projects


# ------------------------------------------------------------------ military industrial organisations
class Mio:
    """Scope of one organisation of a country; its data lives in country.mios once an effect touches it."""

    def __init__(self, country, name):
        self.country, self.name = country, name
        self.variables, self.arrays, self.dynamic = {}, {}, {}

    def data(self, create=True):
        found = self.country.mios.get(self.name)
        if found is None and create:
            found = self.country.mios[self.name] = dict(size=0, funds=0.0, research=0.0, capacity=0.0,
                                                        traits=set(), flags={})
        return found


def organisations(c):
    def build():
        out = {}
        for _, root in each("common", "military_industrial_organization", "organizations", "*.txt"):
            for name, body in items(root):
                if isinstance(body, list):
                    out[name] = body
        return out
    return _cached("organisations", c, build)


def _mio_field(c, name, key):
    """Block of the first organisation (itself, then what it includes) that has `key`."""
    seen = set()
    while name in organisations(c) and name not in seen:
        seen.add(name)
        body = organisations(c)[name]
        if get(body, key) is not None:
            return body
        name = get(body, "include")
    return None


def mio_research_bonus(w, mio_name, data):
    """Bonus of an organisation's design team: base + initial trait + completed traits + effects."""
    c = w.c
    d = c.defines.get("NIndustrialOrganisation", {})
    out = d.get("DESIGN_TEAM_RESEARCH_BONUS", 0.05) + data["research"]
    initial = _mio_field(c, mio_name, "initial_trait")
    if initial is not None:
        out += num(get(get(get(initial, "initial_trait"), "organization_modifier", []),
                       "military_industrial_organization_research_bonus", 0.0))
    name, seen = mio_name, set()
    while data["traits"] and name in organisations(c) and name not in seen:      # its own traits, then the included ones
        seen.add(name)
        body = organisations(c)[name]
        for _, block in items(body, "trait"):
            if get(block, "token") in data["traits"]:
                out += num(get(get(block, "organization_modifier", []), "military_industrial_organization_research_bonus", 0.0))
        name = get(body, "include")
    return max(0.0, out)


def mio_bonus(w, c, body):
    if not c.mios:
        return 0.0
    categories = set()
    for _, block in items(body, "categories"):
        categories.update(values(block))
    best = 0.0
    for name, data in c.mios.items():
        found = _mio_field(w.c, name, "research_categories")
        if found is None or not set(values(get(found, "research_categories"))) & categories:
            continue
        best = max(best, mio_research_bonus(w, name, data))
    return best


def research_bonus(w, c, name, body):
    """Added to the bonus of a research when it starts (research.start)."""
    return sharing_bonus(w, c, name, body) + mio_bonus(w, c, body)


def _funds_needed(w, size):
    d = w.c.defines.get("NIndustrialOrganisation", {})
    return (d.get("FUNDS_FOR_SIZE_UP", 700.0) + d.get("FUNDS_FOR_SIZE_UP_LEVEL_FACTOR", 100.0)
            * size ** d.get("FUNDS_FOR_SIZE_UP_LEVEL_POW", 1.8))


def _mio_effect(name):
    def register(f):
        def wrapped(ctx, v):
            mio = ctx.this
            if isinstance(mio, Mio):
                f(ctx, mio, mio.data(), v)
        effect(name)(wrapped)
        return f
    return register


@_mio_effect("add_mio_size")
def _mio_size(ctx, mio, data, v):
    data["size"] += max(0, int(_num(ctx, v, 0.0)))


@_mio_effect("add_mio_funds")
def _mio_funds(ctx, mio, data, v):
    data["funds"] = max(0.0, data["funds"] + _num(ctx, v, 0.0))
    while data["funds"] >= _funds_needed(ctx.w, data["size"]):
        data["funds"] -= _funds_needed(ctx.w, data["size"])
        data["size"] += 1


@_mio_effect("add_mio_research_bonus")
def _mio_research(ctx, mio, data, v):
    data["research"] += _num(ctx, v, 0.0)


@_mio_effect("add_mio_task_capacity")
def _mio_capacity(ctx, mio, data, v):
    data["capacity"] = max(0.0, data["capacity"] + _num(ctx, v, 0.0))


@_mio_effect("complete_mio_trait")
def _mio_trait(ctx, mio, data, v):
    token = get(v, "trait") if isinstance(v, list) else v
    if token is not None and token not in data["traits"]:
        data["traits"].add(token)
        data["size"] += 1


@_mio_effect("set_mio_flag")
def _mio_flag(ctx, mio, data, v):
    name = get(v, "flag") if isinstance(v, list) else v
    data["flags"][name] = _num(ctx, get(v, "value", 1), 1.0) if isinstance(v, list) else 1.0


def _mio_trigger(*names):
    def register(f):
        def wrapped(ctx, op, v):
            mio = ctx.this
            if not isinstance(mio, Mio):
                return None
            return f(ctx, mio, mio.data(False) or dict(size=0, funds=0.0, research=0.0, capacity=0.0, traits=set(),
                                                       flags={}), op, v)
        trigger(*names)(wrapped)
        return f
    return register


@_mio_trigger("has_mio_size")
def _t_mio_size(ctx, mio, data, op, v):
    return compare(float(data["size"]), op, value(ctx, v))


@_mio_trigger("has_mio_flag")
def _t_mio_flag(ctx, mio, data, op, v):
    name = get(v, "flag") if isinstance(v, list) else v
    return name in data["flags"]


@_mio_trigger("has_mio_number_of_completed_traits")
def _t_mio_traits(ctx, mio, data, op, v):
    return compare(float(len(data["traits"])), op, value(ctx, v))


@_mio_trigger("has_mio_trait", "is_mio_trait_completed")
def _t_mio_has_trait(ctx, mio, data, op, v):
    return (get(v, "trait") if isinstance(v, list) else v) in data["traits"]


def _into_mio(name):
    def scope(ctx, v):
        c = ctx.country
        if c is not None and isinstance(v, list):
            run(ctx.into(Mio(c, name)), v)

    def test(ctx, op, v):
        c = ctx.country
        if c is None or not isinstance(v, list):
            return None
        return check(ctx.into(Mio(c, name)), v)
    return scope, test


def _register_scopes():
    """`mio:NAME = { ... }` for every organisation of the installation (a regular expression keeps this fast)."""
    import re
    pattern = re.compile(r"^([A-Za-z][A-Za-z0-9_]*)\s*=\s*\{", re.M)
    for path in g.files("common", "military_industrial_organization", "organizations", "*.txt"):
        with open(path, encoding="utf-8-sig", errors="replace") as f:
            for name in pattern.findall(re.sub(r"#.*", "", f.read())):
                scope, test = _into_mio(name)
                effect("mio:" + name)(scope)
                trigger("mio:" + name)(test)


_register_scopes()


@effect("every_military_industrial_organization")
def _every_mio(ctx, v):
    c = ctx.country
    if c is None or not isinstance(v, list):
        return
    limit = get(v, "limit")
    body = [x for x in v if x[0] != "limit"]
    for name in sorted(c.mios):
        inner = ctx.into(Mio(c, name))
        if limit is None or check(inner, limit) is True:
            run(inner, body)


COSMETIC.update(("unlock_mio_policy_tooltip", "unlock_mio_trait_tooltip"))


# ------------------------------------------------------------------ railways
def local_geography(w):
    """The geography with this world's railways: a copy that shares everything but `rails`."""
    import copy
    from .geography import geography
    local = getattr(w, "_local_geography", None)
    if local is None:
        base = geography(w.c)
        local = copy.copy(base)
        local.rails = {p: dict(x) for p, x in base.rails.items()}
        local.hubs = dict(base.hubs) if isinstance(base.hubs, dict) else {p: 1 for p in base.hubs}
        w._local_geography = local
        theatre = getattr(w, "theatre", None)
        if theatre is not None and getattr(theatre, "geo", None) is base:
            theatre.geo = local
    return local


def _node(geo, state):
    """Province of a state where a railway begins: capital, then supply hub, then the largest victory point."""
    land = [p for p in state.provinces if p in geo.land]
    if not land:
        return None
    hubs = [p for p in land if p in geo.hubs]
    points = sorted(land, key=lambda p: -state.victory_points.get(p, 0.0))
    if state.victory_points and points and state.victory_points.get(points[0], 0) > 0 and not hubs:
        return points[0]
    if hubs:
        return max(hubs, key=lambda p: (geo.hubs[p], state.victory_points.get(p, 0.0), -p))
    return land[0]


def _province(ctx, geo, token, state_wanted):
    x = value(ctx, token)
    if x is None:
        return None
    if state_wanted:
        state = ctx.w.states.get(int(x))
        return _node(geo, state) if state else None
    p = int(x)
    return p if p in geo.land else None


def railway_path(ctx, v, geo=None):
    """Provinces a railway effect or condition runs along, or [] when none can be found."""
    if not isinstance(v, list):
        return []
    from .geography import geography
    geo = geo or geography(ctx.w.c)
    w, country = ctx.w, ctx.country
    allowed = lambda p: True
    if get(v, "build_only_on_allied") == "yes" and country is not None:
        friends = {country.tag} | w.allies(country.tag) | set(w.subjects(country.tag))
        if country.overlord:
            friends.add(country.overlord)
        allowed = lambda p: w.states[geo.state_of[p]].controller in friends
    fallback = get(v, "fallback") == "yes"
    listed = [int(x) for x in values(get(v, "path", [])) if str(x).isdigit()]
    if listed and all(p in geo.land for p in listed):
        return listed
    if listed and not fallback:
        return []
    start = goal = None
    if get(v, "start_province") is not None and get(v, "target_province") is not None:
        start, goal = (_province(ctx, geo, get(v, k), False) for k in ("start_province", "target_province"))
        if (start is None or goal is None) and not fallback:
            return []
    if (start is None or goal is None) and get(v, "start_state") is not None:
        s, t = state_of(ctx, get(v, "start_state")), state_of(ctx, get(v, "target_state"))
        start, goal = (_node(geo, x) if x else None for x in (s, t))
    if start is None or goal is None:
        return []
    if start == goal:
        return [start]
    best, came = {start: 0.0}, {}
    queue = [(0.0, start)]
    while queue:
        cost, p = heapq.heappop(queue)
        if p == goal:
            break
        if cost > best[p]:
            continue
        for q in set(geo.near.get(p, ())) | set(geo.rails.get(p, ())):
            if q not in geo.land or (q != goal and not allowed(q)):
                continue
            step = geo.distance(p, q) * (0.5 if q in geo.rails.get(p, {}) else 1.0)
            if cost + step < best.get(q, 1e18):
                best[q], came[q] = cost + step, p
                heapq.heappush(queue, (cost + step, q))
    if goal not in came:
        return []
    out = [goal]
    while out[-1] != start:
        out.append(came[out[-1]])
    return out[::-1]


@effect("build_railway")
def _build_railway(ctx, v):
    path = railway_path(ctx, v)
    if len(path) < 2:
        ctx.w.errors["build_railway without a path"] += 1
        return
    geo = local_geography(ctx.w)
    level = int(_num(ctx, get(v, "level", 1), 1.0))
    for a, b in zip(path, path[1:]):
        new = max(0, min(5, geo.rails.get(a, {}).get(b, 0) + level))
        geo.rails.setdefault(a, {})[b] = new
        geo.rails.setdefault(b, {})[a] = new


@trigger("can_build_railway")
def _can_build_railway(ctx, op, v):
    from .geography import geography
    return len(railway_path(ctx, v, getattr(ctx.w, "_local_geography", None) or geography(ctx.w.c))) >= 2


# ------------------------------------------------------------------ conditions on factories and buildings
def _factory_levels(w, states):
    from .world import FACTORY
    return float(sum(w.states[i].buildings[k] for i in states for k in FACTORY))


@country_trigger("num_of_owned_factories")
def _owned_factories(ctx, c, op, v):
    return compare(_factory_levels(ctx.w, ctx.w.owned[c.tag]), op, value(ctx, v))


@country_trigger("num_of_controlled_factories")
def _controlled_factories(ctx, c, op, v):
    return compare(_factory_levels(ctx.w, ctx.w.controlled[c.tag]), op, value(ctx, v))


@country_trigger("num_researched_technologies")
def _researched(ctx, c, op, v):
    return compare(float(sum(1 for t in c.techs if not t.startswith("sp:"))), op, value(ctx, v))


@trigger("can_construct_building")
def _can_construct(ctx, op, v):
    from . import industry
    state = ctx.state
    root = ctx.root if isinstance(ctx.root, Country) else ctx.country
    if state is None or root is None or not isinstance(v, str):
        return None
    if v not in ctx.w.c.buildings:
        return False
    queued = [p for p in root.construction if p["state"] == state.id]
    return industry.room(ctx.w, root, state, v, queued)


@trigger("has_resources_rights")
def _resource_rights(ctx, op, v):
    if not isinstance(v, list):
        return None
    state = state_of(ctx, get(v, "state")) if get(v, "state") is not None else ctx.state
    receiver = tag_of(ctx, get(v, "receiver")) if get(v, "receiver") is not None else (
        ctx.country.tag if ctx.country is not None and ctx.state is None else None)
    if state is None or receiver is None:
        return None
    wanted = values(get(v, "resources", [])) or list(state.resources)
    return bool(wanted) and bool(state.resources) and all(state.rights.get(r) == receiver for r in wanted)


def _resource_amount(w, c, resource, extracted=False, buildings=False):
    from . import industry
    if buildings:
        return sum(per * sum(max(0, w.states[i].buildings[kind] - w.states[i].damage[kind]) for i in w.controlled[c.tag])
                   for (kind, name), per in industry.building_resources(w, c).items() if name == resource)
    eco = c.eco
    if eco is None:
        return float(sum(w.states[i].resources.get(resource, 0.0) for i in w.controlled[c.tag]))
    if extracted:
        return float(eco["kept"][resource] + eco["offered"][resource])
    return float(eco["kept"][resource] + eco["imports"][resource] - eco["needed"][resource])


@country_trigger("has_resources_in_collection")
def _resources_in_collection(ctx, c, op, v):
    if not isinstance(v, list):
        return None
    collection = get(v, "collection", [])
    if not isinstance(collection, list):
        return None
    operators = set(values(get(collection, "operators", [])))
    w = ctx.w
    members = {c.tag}
    for o in operators:
        if o == "faction_members":
            faction = w.faction_of(c.tag)
            members |= set(faction.members) if faction else set()
        elif o == "country_and_all_subjects":
            members |= set(w.subjects(c.tag))
        else:
            return None
    wanted = next(((o, x) for k, o, x in v if k == "amount"), None)
    resource = get(v, "resource")
    if wanted is None or resource is None:
        return None
    total_ = sum(_resource_amount(w, w.countries[t], resource, get(v, "extracted") == "yes", get(v, "buildings") == "yes")
                 for t in members if t in w.countries)
    return compare(total_, wanted[0], value(ctx, wanted[1]))


@country_trigger("has_design_based_on")
def _design_based_on(ctx, c, op, v):
    from . import forces
    a = arsenal(ctx.w.c)
    item = a.archetype(v)
    if any(not x["obsolete"] and a.archetype(x["model"]) == item for x in c.variants.values()):
        return True
    return forces.design(ctx.w, c, item) is not None


@country_trigger("stockpile_ratio")
def _stockpile_ratio(ctx, c, op, v):
    if not isinstance(v, list):
        return None
    item = get(v, "archetype")
    ratio = next(((o, x) for k, o, x in v if k == "ratio"), None)
    if item is None or ratio is None:
        return None
    used = sum(c.templates[d["template"]]["need"].get(item, 0.0) for d in c.divisions + c.training
               if d["template"] in c.templates)
    stock = c.equipment[item] + c.air[item]
    return compare(stock / used if used > 0 else (100.0 if stock > 0 else 0.0), ratio[0], value(ctx, ratio[1]))


@country_trigger("fuel_ratio", "has_fuel_ratio")
def _fuel_ratio(ctx, c, op, v):
    from . import fuel
    if isinstance(v, list):
        ratio = next(((o, x) for k, o, x in v if k == "ratio"), None)
        if ratio is None:
            return None
        op, v = ratio
    capacity = fuel.capacity(ctx.w, c)
    return compare(fuel.stock(ctx.w, c) / capacity if capacity > 0 else 0.0, op, value(ctx, v))


@country_trigger("political_power_growth")
def _pp_growth(ctx, c, op, v):
    from . import modifiers, industry
    d = ctx.w.c.defines["NCountry"]
    m = modifiers.total(ctx.w, c, "political_power_gain", "political_power_factor", "political_power_cost")
    gain = (d.get("BASE_POLITICAL_POWER_INCREASE", 2.0) + m["political_power_gain"]) * (
        1 + m["political_power_factor"]) - m["political_power_cost"]
    s = modifiers.stability(ctx.w, c)
    gain *= 1 + (industry.static("stability_good_modifier").get("political_power_factor", 0) * max(0, s - 0.5) * 2
                 + industry.static("stability_bad_modifier").get("political_power_factor", 0) * max(0, 0.5 - s) * 2)
    return compare(max(0.0, gain), op, value(ctx, v))


# ------------------------------------------------------------------ doctrines (read only)
def _doctrines_of(c):
    state = c.doctrine
    air = state.get("air", {})
    sea = state.get("sea", {})
    names = (set(state["grand"].values()) | set(state["subs"].values())
             | set(air.get("subs", {}).values()) | set(sea.get("subs", {}).values()))
    if air.get("grand") is not None:
        names.add(air["grand"])
    if sea.get("grand") is not None:
        names.add(sea["grand"])
    return names


@country_trigger("has_doctrine")
def _has_doctrine(ctx, c, op, v):
    return v in _doctrines_of(c)


@country_trigger("has_grand_doctrine")
def _has_grand(ctx, c, op, v):
    return (v in set(c.doctrine["grand"].values())
            or v == c.doctrine.get("air", {}).get("grand")
            or v == c.doctrine.get("sea", {}).get("grand"))


@country_trigger("has_subdoctrine_in_track")
def _has_sub_in_track(ctx, c, op, v):
    return (v in c.doctrine["subs"]
            or v in c.doctrine.get("air", {}).get("subs", {})
            or v in c.doctrine.get("sea", {}).get("subs", {}))


@country_trigger("has_mastery_level")
def _mastery_level(ctx, c, op, v):
    from . import air_doctrine, doctrine, naval_doctrine
    if not isinstance(v, list):
        return None
    sub = get(v, "sub_doctrine")
    wanted = next(((o, x) for k, o, x in v if k == "amount"), None)
    if sub is None or wanted is None:
        return None
    definitions = doctrine.doctrines(ctx.w.c)
    mastery = c.doctrine["mastery"]
    if sub in air_doctrine.doctrines(ctx.w.c).subs:
        definitions = air_doctrine.doctrines(ctx.w.c)
        mastery = c.doctrine.get("air", {}).get("mastery", {})
    elif sub in naval_doctrine.doctrines(ctx.w.c).subs:
        definitions = naval_doctrine.doctrines(ctx.w.c)
        mastery = c.doctrine.get("sea", {}).get("mastery", {})
    level, spent = 0, 0.0
    for need in definitions.mastery_needed.get(sub, []):
        spent += need
        if mastery.get(sub, 0.0) >= spent:
            level += 1
    return compare(float(level), ">=" if wanted[0] == "=" else wanted[0], value(ctx, wanted[1]))


# ------------------------------------------------------------------ random variables
def _random_variable(ctx, v, temp):
    name = get(v, "var") if isinstance(v, list) else v
    if not isinstance(name, str):
        return
    low = value(ctx, get(v, "min", 0.0), 0.0) if isinstance(v, list) else 0.0
    high = value(ctx, get(v, "max", 1.0), 1.0) if isinstance(v, list) else 1.0
    drawn = low + ctx.w.rng.random() * (high - low)
    if isinstance(v, list) and get(v, "integer") == "yes":
        drawn = float(int(drawn // 1))
    if temp:
        ctx.temps[name] = drawn
    else:
        from .script import variable_slot
        container, key = variable_slot(ctx, name)
        container[key] = drawn


effect("set_variable_to_random", "randomize_variable")(lambda ctx, v: _random_variable(ctx, v, False))
effect("set_temp_variable_to_random", "randomize_temp_variable")(lambda ctx, v: _random_variable(ctx, v, True))


for _name in ("add_equipment_subsidy", "create_production_license", "add_to_tech_sharing_group",
              "remove_from_tech_sharing_group", "modify_tech_sharing_bonus", "is_in_tech_sharing_group",
              "add_breakthrough_progress", "add_breakthrough_points", "build_railway", "add_cic",
              "set_equipment_fraction", "add_equipment_bonus", "give_market_access", "add_mio_size", "add_mio_funds",
              "add_mio_research_bonus", "add_mio_task_capacity", "complete_mio_trait", "set_mio_flag",
              "has_mio_flag", "unlock_mio_policy_tooltip", "unlock_mio_trait_tooltip",
              "every_military_industrial_organization", "complete_special_project", "is_special_project_completed",
              "political_power_growth", "can_construct_building", "has_resources_in_collection",
              "has_design_based_on", "has_doctrine", "has_grand_doctrine", "stockpile_ratio", "fuel_ratio",
              "has_fuel_ratio"):
    DEFERRED.pop(_name, None)
