"""Armies: starting orders of battle, designs, manpower, equipment, training and reinforcement.

Read from the files: templates, divisions and their equipment, production lines, battalion
needs, manpower and training days, conscription laws. Every rule that is not is in ASSUMPTIONS.
Movement and combat of these divisions are handled by hoi.war.
"""
import datetime as dt
import math
from collections import Counter

import gamedata as g
from clausewitz import items, get, values

from .arsenal import arsenal, num
from .content import load
from .modifiers import total
from .script import Ctx, DEFERRED, effect, trigger, run, value, compare, tag_of
from .triggers import country_trigger
from .effects import country_effect

ASSUMPTIONS = [
    "un matériel de n'importe quel modèle remplit le besoin de son archétype ; les statistiques sont "
    "celles du meilleur modèle connu ou du dernier plan non obsolète",
    "l'entraînement d'une division dure le temps du bataillon le plus long, et prend son équipement au départ",
    "l'IA ne lance une division que si le stock couvre la moitié de son besoin, au plus une division en "
    "entraînement par 3 usines militaires (au moins 2), en suivant les proportions de modèles de 1936",
    "force terrestre d'un pays = somme des attaques, défense et percée de ses divisions, au prorata de "
    "leur équipement (sert aux conditions de rapport de force)",
]
DEPLOY_EXPERIENCE = 0.1       # UNIT_EXP_LEVELS[DEPLOY_TRAINING_MAX_LEVEL - 1]: a division deployed after full training
WAITING_RECRUITS = 6     # ASSUMED: divisions that may train at once without half of their equipment
TRAINING_MIN_STOCK = 0.5

_OOB = {}


def oob_file(name):
    if name not in _OOB:
        found = g.files("history", "units", f"{name}.txt")
        _OOB[name] = load(found[0]) if found else None
    return _OOB[name]


def load_oob(w, country, name):
    """One history/units file: templates, deployed divisions, air wings, starting production."""
    block = oob_file(name)
    if block is None:
        w.errors["missing order of battle"] += 1
        return
    a = arsenal(w.c)
    for k, v in items(block):
        if k == "division_template":
            _template(w, country, v)
    for _, units in items(block, "units"):
        for k, v in items(units):
            if k != "division":
                continue
            template = country.templates.get(get(v, "division_template"))
            if template is None:
                continue
            fill = num(get(v, "start_equipment_factor", 1.0), 1.0)
            held = {item: need * fill for item, need in template["need"].items()}
            country.divisions.append(dict(template=get(v, "division_template"), province=int(num(get(v, "location", 0))),
                                          held=held, experience=num(get(v, "start_experience_factor", 0.0))))
    for _, wings in items(block, "air_wings"):
        for _, base in items(wings):
            if not isinstance(base, list):
                continue
            for model, wing in items(base):
                if isinstance(wing, list) and get(wing, "amount") is not None:
                    country.air[a.archetype(model)] += num(get(wing, "amount"))
    for _, units in items(block, "units"):                      # starting ships: one hull per `ship` entry
        for k, fleet in items(units):
            if k != "fleet":
                continue
            for _, force in items(fleet, "task_force"):
                for _, ship in items(force, "ship"):
                    for hull, eq in items(get(ship, "equipment", [])):
                        country.fleet[hull] += num(get(eq, "amount", 1), 1.0)
    ctx = Ctx(w, country)
    for _, effects in items(block, "instant_effect"):
        run(ctx, effects)


def _template(w, country, block):
    name = get(block, "name")
    if name is None:
        return
    battalions = [n for n, _ in items(get(block, "regiments", []))]
    support = [n for n, _ in items(get(block, "support", []))]
    country.templates[name] = arsenal(w.c).template(battalions, support)


# ------------------------------------------------------------------ script effects
@country_effect("set_oob", "set_air_oob", "set_naval_oob", "oob")
def _set_oob(ctx, c, v):
    if v not in c.oobs:
        c.oobs.append(v)


@country_effect("load_oob")
def _load_oob(ctx, c, v):
    load_oob(ctx.w, c, v if isinstance(v, str) else get(v, "name"))


@country_effect("division_template")
def _division_template(ctx, c, v):
    _template(ctx.w, c, v)


@country_effect("create_equipment_variant")
def _variant(ctx, c, v):
    name, model = get(v, "name"), get(v, "type")
    if name is None or model is None:
        return
    modules = {slot: m for slot, m in items(get(v, "modules", [])) if m != "empty"}
    c.variants[name] = dict(model=model, modules=modules, obsolete=get(v, "obsolete") == "yes")


@country_effect("add_equipment_production")
def _add_production(ctx, c, v):
    equipment = get(v, "equipment", [])
    model = get(equipment, "type")
    if model is None:
        return
    a = arsenal(ctx.w.c)
    variant = c.variants.get(get(equipment, "version_name"))
    naval = model in a.naval or a.archetype(model) in a.naval
    (c.dock_lines if naval else c.lines).append(dict(item=a.archetype(model), model=model,
                        modules=variant["modules"] if variant else None,
                        factories=int(num(get(v, "requested_factories", 1), 1)),
                        efficiency=num(get(v, "efficiency", 10), 10) / 100.0,
                        progress=0.0))


@country_effect("add_equipment_to_stockpile")
def _add_stock(ctx, c, v):
    c.equipment[arsenal(ctx.w.c).archetype(get(v, "type"))] += value(ctx, get(v, "amount"), 0)


for _name in ("load_oob", "division_template", "create_equipment_variant", "add_equipment_production",
              "add_equipment_to_stockpile"):
    DEFERRED.pop(_name, None)


# ------------------------------------------------------------------ designs
def design(w, country, item):
    """The piece this country builds for an archetype today (licences and equipment bonuses included)."""
    found = _design(w, country, item)
    if country.licenses or country.equipment_bonuses:
        from .effects_economy import adjust_design
        found = adjust_design(w, country, item, found)
    return found


def _design(w, country, item):
    """The piece this country builds for an archetype today, or None if it cannot build it."""
    a = arsenal(w.c)
    for name in reversed(list(country.variants)):
        v = country.variants[name]
        if not v["obsolete"] and a.archetype(v["model"]) == item:
            return a.design(v["model"], v["modules"])
    model = a.best_model(item, country.techs)
    enabled = any(model in a.enables.get(t, ()) for t in country.techs)
    return a.design(model) if enabled else None


def designs_for(w, country, template):
    """archetype -> design for every need of a template (oldest model if none is enabled)."""
    a = arsenal(w.c)
    out = {}
    for item in template["need"]:
        out[item] = design(w, country, item) or a.design(a.best_model(item, country.techs))
    return out


# ------------------------------------------------------------------ manpower
def recruitable(w, country):
    from . import occupation
    occupation.start(w)
    m = total(w, country, "conscription", "conscription_factor", "non_core_manpower")
    rate = max(0.0, m["conscription"]) * max(0.0, 1 + m["conscription_factor"])
    home = abroad = 0.0
    for i in w.owned[country.tag]:
        state = w.states[i]
        if country.tag in state.cores:
            home += state.manpower
        elif state.controller == country.tag:
            abroad += occupation.recruits(w, state, m["conscription"], m["conscription_factor"], m["non_core_manpower"])
    return home * rate + abroad


def crews(w, country):
    """Men serving on the ships and in the air wings: they come out of the same pool as the army."""
    return _men(w, country, country.fleet.items()) + _men(w, country, country.air.items(), True)


def _men(w, country, rows, air=False):
    a = arsenal(w.c)
    out = 0.0
    for name, n in rows:
        if n > 0:
            men = num(a.raw(name).get("manpower"))
            if not men and air:
                men = num(a.raw(a.best_model(name, country.techs)).get("manpower"), 20.0) or 20.0
            out += n * men
    return out


def in_army(w, country):
    return sum(country.templates[d["template"]]["manpower"] * d.get("str", 1.0) for d in country.divisions
               if d["template"] in country.templates)


def in_training(w, country):
    return sum(country.templates[d["template"]]["manpower"] for d in country.training)


def manpower_free(w, country):
    from . import subjects
    called = recruitable(w, country)
    if country.mobilized is not None:
        called = min(called, country.mobilized)
    return (called + subjects.manpower_share(w, country.tag) + country.manpower_added - country.casualties - in_army(w, country) - crews(w, country)
            - in_training(w, country) - country.garrison)


# ------------------------------------------------------------------ training and reinforcement
def deficit(country):
    """archetype -> pieces missing in the deployed divisions."""
    out = Counter()
    for d in country.divisions:
        template = country.templates.get(d["template"])
        if template is None:
            continue
        for item, need in template["need"].items():
            missing = need - d["held"].get(item, 0.0)
            if missing > 0:
                out[item] += missing
    return out


def reinforce(w, country):
    """Divisions in contact are served first, then the others in their order."""
    for d in sorted(country.divisions, key=lambda d: not (d.get("fighting") or w.date.toordinal() - d.get("contact", -99) < 14)):
        template = country.templates.get(d["template"])
        if template is None:
            continue
        for item, need in template["need"].items():
            have = d["held"].get(item, 0.0)
            if have < need and country.equipment[item] >= 1:
                moved = min(need - have, country.equipment[item])
                d["held"][item] = have + moved
                country.equipment[item] -= moved
    for d in country.training:                           # recruits are equipped with what the field leaves
        for item, need in country.templates[d["template"]]["need"].items():
            moved = min(max(0.0, need - d["held"].get(item, 0.0)), max(0.0, country.equipment[item]))
            d["held"][item] = d["held"].get(item, 0.0) + moved
            country.equipment[item] -= moved


def field_strength(country):
    """Share of their equipment the deployed divisions hold (mean over the items, then over the divisions)."""
    total_, n = 0.0, 0
    for d in country.divisions:
        need = country.templates.get(d["template"], {}).get("need")
        if need:
            total_ += sum(min(1.0, d["held"].get(i, 0.0) / x) for i, x in need.items()) / len(need)
            n += 1
    return total_ / n if n else 1.0


def can_train(w, country, name):
    template = country.templates.get(name)
    if template is None or not template["need"]:
        return False
    if manpower_free(w, country) < template["manpower"]:
        return False
    if all(country.equipment[item] >= TRAINING_MIN_STOCK * need for item, need in template["need"].items()):
        return True
    from . import psi
    # recruits train without their equipment as long as the field army is equipped well enough (NAI.MIN_FIELD_STRENGTH_TO_BUILD_UNITS)
    waiting = sum(1 for d in country.training if field_gap(country, d) > 0.5)
    return waiting < WAITING_RECRUITS and field_strength(country) >= psi.literal(w, "ai.field_strength", 0.7)


def field_gap(country, d):
    need = country.templates[d["template"]]["need"]
    return 1 - sum(min(1.0, d["held"].get(i, 0.0) / x) for i, x in need.items()) / len(need) if need else 0.0


def start_training(w, country, name):
    template = country.templates[name]
    held = {}
    for item, need in template["need"].items():
        taken = min(need, max(0.0, country.equipment[item]))
        held[item] = taken
        country.equipment[item] -= taken
    factor = total(w, country, "training_time_factor")["training_time_factor"]
    days = max(1, int(template["training_days"] * (1 + factor)))
    country.training.append(dict(template=name, held=held, ready=w.date + dt.timedelta(days=days)))
    w.log(country.tag, "army", "train", name)


def training_mix(country):
    """Proportions of the templates in the starting army (kept as the AI's build mix)."""
    if country.mix is None:
        country.mix = Counter(d["template"] for d in country.divisions)
    return country.mix


def weekly(w, country, chooser):
    reinforce(w, country)
    for _ in range(3):
        name = chooser.choose_training(w, country)
        if not name or not can_train(w, country, name):
            break
        start_training(w, country, name)


def daily(w, country):
    if not country.training:
        return
    keep = []
    for d in country.training:
        if d["ready"] <= w.date:
            country.divisions.append(dict(template=d["template"], province=0, held=d["held"], experience=DEPLOY_EXPERIENCE))
            w.log(country.tag, "army", "deploy", d["template"])
        else:
            keep.append(d)
    country.training = keep


def mobilize(w, country):
    """A higher recruitment law calls men up gradually: BASE_MOBILIZATION_SPEED % of the population a day, times the speed modifiers."""
    from . import psi
    from .industry import static
    from .modifiers import war_support
    wanted = recruitable(w, country)
    if country.mobilized is None or country.mobilized >= wanted:
        country.mobilized = wanted
    else:
        ws = war_support(w, country)
        side, weight = ("good", (ws - 0.5) / 0.5) if ws >= 0.5 else ("bad", (0.5 - ws) / 0.5)
        fast = 1 + total(w, country, "mobilization_speed")["mobilization_speed"] \
            + weight * static(f"war_support_{side}_modifier").get("mobilization_speed", 0.0)
        people = sum(w.states[i].manpower for i in w.owned[country.tag])
        rate = psi.literal(w, "politics.mobilization_speed", 0.01) / 100
        country.mobilized = min(wanted, country.mobilized + people * rate * max(0.0, fast))
    if w.date.toordinal() % 7 == 0:
        m = total(w, country, "weekly_manpower", "monthly_population")
        country.manpower_added += m["weekly_manpower"]
        if w.date.day <= 7 and m["monthly_population"]:
            for i in w.owned[country.tag]:
                if country.tag in w.states[i].cores:
                    w.states[i].manpower += int(w.states[i].manpower * m["monthly_population"] * NATURAL_GROWTH)


NATURAL_GROWTH = 0.001          # ASSUMED: monthly growth of the population that `monthly_population` multiplies


# ------------------------------------------------------------------ strength and script conditions
def strength(w, tag):
    country = w.countries.get(tag)
    if country is None or not w.owned[tag]:
        return 0.0
    cached = country.strength_cache
    if cached and (w.date - cached[0]).days < 7:
        return cached[1]
    a = arsenal(w.c)
    per_template = {}
    out = 0.0
    for d in country.divisions:
        template = country.templates.get(d["template"])
        if template is None or not template["need"]:
            continue
        power = per_template.get(d["template"])
        if power is None:
            s = a.combat(template, designs_for(w, country, template))
            power = per_template[d["template"]] = s["soft_attack"] + s["hard_attack"] + s["defense"] + s["breakthrough"]
        fill = sum(min(1.0, d["held"].get(i, 0.0) / n) for i, n in template["need"].items()) / len(template["need"])
        out += power * fill
    country.strength_cache = (w.date, out)
    return out


def side(w, tag):
    faction = w.faction_of(tag)
    return set(faction.members) if faction else {tag}


def battalions(w, tag):
    c = w.countries[tag]
    return sum(len(c.templates[d["template"]]["battalions"]) for d in c.divisions if d["template"] in c.templates)


def army_variable(w, c, base, kind):
    """The game's read-only variables on armies, fleets and stocks (documentation/dynamic_variables_documentation.md), None when unknown.
    The Anschluss is one use: 50 (thousands) of num_equipment_in_armies_k@infantry_equipment."""
    a = arsenal(w.c)
    templates = [c.templates[d["template"]] for d in c.divisions if d["template"] in c.templates] if base.startswith("num_batt") else ()
    if base in ("num_equipment_in_armies", "num_equipment_in_armies_k"):
        item = a.archetype(kind)
        return sum(d["held"].get(item, 0.0) for d in c.divisions) / (1000.0 if base.endswith("_k") else 1.0)
    if base == "num_equipment":
        return float(c.equipment.get(a.archetype(kind), 0.0))
    if base in ("num_armies", "num_divisions"):
        return float(len(c.divisions))
    if base == "num_battalions":
        return float(battalions(w, c.tag))
    if base == "num_battalions_with_type":
        return float(sum(list(t["battalions"]).count(kind) for t in templates))
    if base == "num_deployed_planes":
        return float(sum(c.air.values()))
    if base == "num_deployed_planes_with_type":
        return float(sum(n for name, n in c.air.items() if a.archetype(name) == a.archetype(kind)))
    if base == "num_ships":
        return float(sum(c.fleet.values()))
    if base == "num_core_states":
        return float(sum(c.tag in s.cores for s in w.states.values()))
    if base == "deployed_army_manpower_k":
        return in_army(w, c) / 1000
    if base in ("max_manpower_k", "max_manpower"):
        return recruitable(w, c) / (1000 if base.endswith("_k") else 1)
    if base in ("manpower_k", "max_available_manpower_k"):
        return manpower_free(w, c) / 1000
    return None


def sized(f):
    """`name > N` or `name = { size > N }` against the current country."""
    def run_(ctx, c, op, v):
        if not isinstance(v, list):
            return compare(float(f(ctx.w, c)), op, value(ctx, v))
        for k, o, x in v:
            if k == "size":
                return compare(float(f(ctx.w, c)), o, value(ctx, x))
        return None
    return run_


country_trigger("has_army_manpower")(sized(in_army))
country_trigger("num_divisions", "has_army_size")(sized(lambda w, c: len(c.divisions)))
country_trigger("num_battalions")(sized(lambda w, c: battalions(w, c.tag)))


def ratio(ours, theirs):
    def run_(ctx, c, op, v):
        if get(v, "tag") is None:
            return None
        other = tag_of(ctx, get(v, "tag"))
        if other is None:
            return False
        for k, o, x in v:
            if k == "ratio":
                a = sum(strength(ctx.w, t) for t in ours(ctx.w, c.tag))
                b = sum(strength(ctx.w, t) for t in theirs(ctx.w, other))
                return compare(a / b if b else 1000.0, o, value(ctx, x))
        return None
    return run_


def balance(ctx, mine, theirs):
    a = sum(strength(ctx.w, t) for t in mine)
    b = sum(strength(ctx.w, t) for t in theirs)
    return a / b if b else 1000.0


country_trigger("strength_ratio", "fighting_army_strength_ratio")(ratio(lambda w, t: {t}, lambda w, t: {t}))
country_trigger("alliance_strength_ratio")(
    lambda ctx, c, op, v: compare(balance(ctx, side(ctx.w, c.tag), ctx.w.enemies(c.tag)), op, value(ctx, v)))
country_trigger("enemies_strength_ratio")(
    lambda ctx, c, op, v: compare(balance(ctx, ctx.w.enemies(c.tag), side(ctx.w, c.tag)), op, value(ctx, v)))


@country_trigger("has_manpower")
def _has_manpower(ctx, c, op, v):
    return compare(float(manpower_free(ctx.w, c)), op, value(ctx, v))


@country_trigger("has_equipment")
def _has_equipment(ctx, c, op, v):
    a = arsenal(ctx.w.c)
    for k, o, x in v:
        return compare(float(c.equipment[a.archetype(k)]), o, value(ctx, x))
    return None


@country_trigger("manpower_per_military_factory")
def _per_factory(ctx, c, op, v):
    mils = ctx.w.factories(c.tag, ("arms_factory",))
    return compare(manpower_free(ctx.w, c) / max(1, mils), op, value(ctx, v))


@country_trigger("amount_research_slots", "num_research_slots")
def _slots(ctx, c, op, v):
    return compare(float(c.research_slots), op, value(ctx, v))


@country_trigger("is_researching_technology")
def _researching(ctx, c, op, v):
    return any(slot["tech"] == v for slot in c.research)


@country_trigger("num_of_available_military_factories")
def _free_mils(ctx, c, op, v):
    used = sum(line["factories"] for line in c.lines)
    return compare(float(max(0, ctx.w.factories(c.tag, ("arms_factory",)) - used)), op, value(ctx, v))


@country_trigger("num_of_available_civilian_factories")
def _available_civs(ctx, c, op, v):
    from .industry import free_civs
    return compare(float(free_civs(ctx.w, c)), op, value(ctx, v))


for _name in ("manpower_per_military_factory", "amount_research_slots", "num_research_slots",
              "is_researching_technology", "num_of_available_military_factories",
              "num_of_available_civilian_factories", "has_army_manpower", "has_army_size", "num_divisions", "num_battalions", "strength_ratio",
              "fighting_army_strength_ratio", "alliance_strength_ratio", "enemies_strength_ratio"):
    DEFERRED.pop(_name, None)
