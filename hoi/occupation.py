"""Occupation: resistance, compliance, garrisons and what an occupied state yields to its occupier.

Read from common/occupation_laws, common/resistance_compliance_modifiers and the NCountry defines (target,
growth, decay, compliance). The garrison, the sabotage and the yields are reduced to the formulas in ASSUMPTIONS.
"""
from collections import Counter

from clausewitz import items, get, values

from .content import each
from .identity_cache import cached

ASSUMPTIONS = [
    "occupation : deux cas, avec les mêmes règles : l'état est tenu par un pays en guerre avec son propriétaire (ou celui-ci a "
    "capitulé), ou bien son propriétaire n'y a pas de revendication nationale (colonie, territoire annexé) ; mise à jour "
    "hebdomadaire (taux de jour x 7)",
    "occupation : part des usines = 1 + non_core_controller.local_factories (-0,75) + compliance_effect (0,65 x obéissance) + loi + "
    "seuils ; de même pour les ressources (-0,65 ; 0,65). Vérifié au 1er janvier 1936 : 33 usines civiles pour FRA, 30 pour ENG, "
    "comme dans la partie enregistrée, avec INITIAL_HISTORY_COMPLIANCE = 70",
    "occupation : hommes recrutables d'un état non national = population x (0,02 + 0,18 x obéissance + non_core_manpower) x (taux de la "
    "loi + recruitable_population) x (1 + facteurs)",
    "occupation : les modificateurs de résistance des lois et des pays sont des points (une loi à -0,35 retire 35 points à l'objectif)",
    "occupation : garnison = SUPPRESSION_NEEDED_BY_RESISTANCE_POINT x résistance (bornée entre 10 et 50) x loi, en points de répression ; "
    "MEN_PER_SUPPRESSION hommes par point (un bataillon de cavalerie : 1000 hommes pour 2 points) ; une garnison pleine freine la "
    "croissance de la résistance de 80 %",
    "occupation : le sabotage immobilise la part SABOTAGE x (résistance / 100) des usines et ressources ; le jeu abîme des bâtiments au "
    "hasard ; la résistance >= 75 % ralentit l'occupant de moitié",
    "occupation : loi de départ « military_governor_occupation » en territoire ennemi, « foreign_civilian_oversight » dans ses propres "
    "états non nationaux ; l'IA du jeu choisit par ai_will_do, non lu ici",
]
DEFAULT_LAW = "military_governor_occupation"
COLONY_LAW = "foreign_civilian_oversight"
# names the strategies use -> names of common/occupation_laws
ALIASES = {"civilian_oversight": "foreign_civilian_oversight", "local_police_force": "local_police_force_garrison",
           "secret_police": "secret_police_oversight", "liberate_workers": "liberate_workers_occupation",
           "martial_law": "martial_law_occupation", "forced_labor": "forced_labor_occupation",
           "harsh_quotas": "harsh_quotas_occupation", "brutally_oppressive": "brutally_oppressive_occupation"}
MEN_PER_SUPPRESSION = 500.0   # ASSUMED: garrison template of cavalry battalions (1000 men, 2 points of suppression)
SABOTAGE = 0.5                # ASSUMED: share of the output stopped at 100 % resistance
WEEK = 7.0
NATIONAL = ("resistance_growth", "resistance_decay", "resistance_target", "resistance_activity", "required_garrison_factor",
            "resistance_damage_to_garrison", "compliance_growth", "compliance_gain", "non_core_manpower")
ON_OURS = ("resistance_growth_on_our_occupied_states", "resistance_target_on_our_occupied_states", "resistance_decay_on_our_occupied_states",
           "compliance_growth_on_our_occupied_states", "resistance_damage_to_garrison_on_our_occupied_states")


class Rules:
    def __init__(self, c):
        self.laws = {}
        for _, root in each("common", "occupation_laws", "*.txt"):
            for name, body in items(root):
                if isinstance(body, list):
                    self.laws[name] = {k: float(v) for k, v in items(get(body, "state_modifier", []))
                                       if not isinstance(v, list) and _number(v)}
        self.thresholds = []                # (threshold, kind, modifiers)
        for _, root in each("common", "resistance_compliance_modifiers", "*.txt"):
            for name, body in items(root):
                if isinstance(body, list) and get(body, "threshold") is not None:
                    kind = "resistance" if "resistance" in get(body, "type", "") else "compliance"
                    self.thresholds.append((float(get(body, "threshold")), kind, {
                        k: float(v) for k, v in items(get(body, "state_modifier", [])) if _number(v)}))
        d = {}
        for table in c.defines.values():
            d.update(table)
        self.d = d
        vp = d.get("RESISTANCE_TARGET_MODIFIER_STATE_VP", [0, 0.0, 5, 5.0, 20, 10.0, 50, 20.0])
        self.vp_table = list(zip(vp[0::2], vp[1::2]))

    def get(self, name, default):
        return float(self.d.get(name, default))


def _number(v):
    try:
        float(v)
        return True
    except (TypeError, ValueError):
        return False


_CACHE = {}


def rules(c):
    return cached(_CACHE, c, lambda: Rules(c))


def law_of(w, tag):
    law = w.countries[tag].occupation_law
    return ALIASES.get(law, law) or DEFAULT_LAW


def occupied(w, state):
    """The occupier of a state, or None."""
    if state.controller is None or state.controller == state.owner or state.owner is None:
        return None
    owner = w.countries.get(state.owner)
    if owner is None:
        return None
    if w.at_war(state.controller, state.owner) or owner.capitulated:
        return state.controller
    return None


def modifiers(r, law, rec):
    """Law and active thresholds added up for one occupied state."""
    out = Counter(r.laws.get(law, {}))
    for threshold, kind, mods in r.thresholds:
        if rec[kind[:3]] >= threshold:
            for k, v in mods.items():
                out[k] += v
    return out


def colony(state):
    """Its owner holds it without having a core on it."""
    return state.owner is not None and state.controller == state.owner and state.owner not in state.cores


def start(w):
    """Records of the states that are colonies on the first day (INITIAL_HISTORY_COMPLIANCE, or what the state's file says)."""
    if w.__dict__.get("occupation_started"):
        return
    w.occupation_started = True
    r = rules(w.c)
    for i, state in w.states.items():
        if colony(state) and i not in w.occupied:
            com = getattr(state, "history_compliance", None)
            w.occupied[i] = dict(res=r.get("INITIAL_HISTORY_RESISTANCE", 0.0), com=r.get("INITIAL_HISTORY_COMPLIANCE", 70.0) if com is None else com,
                                 by=state.owner, ratio=1.0, need=0.0, own=True)


def _law(w, rec):
    if rec.get("law"):
        return rec["law"]
    return COLONY_LAW if rec.get("own") else law_of(w, rec["by"])


def share(w, rec, field="local_factories", mods=None):
    """Part of the factories or resources of a state without core that its holder receives (0 to 1)."""
    r = rules(w.c)
    mods = modifiers(r, _law(w, rec), rec) if mods is None else mods
    base = {"local_factories": -0.75, "local_resources": -0.65}[field]
    out = 1 + base + 0.65 * rec["com"] / 100 + mods[field]
    from . import psi
    return max(0.0, min(1.0, out * (1 - psi.literal(w, "occupation.sabotage", 0.5) * rec["res"] / 100)))


def own_share(w, state, field="local_factories"):
    """Same for a state held by its owner: 1 at home, `share` in a colony or an annexed state."""
    if not colony(state):
        return 1.0
    start(w)
    rec = w.occupied.get(state.id)
    if rec is None:
        rec = dict(res=0.0, com=0.0, by=state.owner, own=True)
    return share(w, rec, field)


def recruits(w, state, conscription, factor, extra):
    """Men that the owner of a state without core can recruit there."""
    rec = w.occupied.get(state.id) or dict(res=0.0, com=0.0, by=state.owner, own=True)
    mods = modifiers(rules(w.c), _law(w, rec), rec)
    base = w.c.defines["NCountry"].get("LOCAL_MANPOWER_ACCESSIBLE_NON_CORE_FACTOR", 0.02)
    access = max(0.0, min(1.0, base + 0.18 * rec["com"] / 100 + extra))
    return state.manpower * access * max(0.0, conscription + mods["recruitable_population"]) * max(0.0, 1 + factor + mods["recruitable_population_factor"])


def weekly(w):
    start(w)
    r = rules(w.c)
    seen = {}
    for i, state in w.states.items():
        by, own = occupied(w, state), False
        if by is None and colony(state):
            by, own = state.owner, True
        rec = w.occupied.get(i)
        if by is None:
            if rec is not None:
                del w.occupied[i]
            continue
        if rec is None:
            rec = w.occupied[i] = dict(res=r.get("INITIAL_STATE_RESISTANCE", 1.0), com=r.get("INITIAL_STATE_COMPLIANCE", 0.0),
                                       by=by, ratio=0.0, need=0.0)
        elif rec["by"] != by:
            rec["com"] *= 1 + r.get("COMPLIANCE_FACTOR_ON_STATE_CONTROLLER_CHANGE", -0.5)
            rec["by"] = by
        rec["own"] = own
        seen.setdefault(by, []).append((i, state, rec))
    for by in {t for t, c in w.countries.items() if c.garrison and t not in seen}:
        w.countries[by].garrison = 0.0
        w.countries[by].occupation_yield = dict(civ=0.0, mil=0.0, dock=0.0, resources=Counter())
    w.occupied_by = {}
    for t, rows in seen.items():                       # foreign territory only: what the strategies and intelligence look at
        foreign = [i for i, _, rec in rows if not rec["own"]]
        if foreign:
            w.occupied_by[t] = foreign
    for by, rows in seen.items():
        _country(w, r, by, rows)


def _people(state, r):
    if state.manpower < r.get("RESISTANCE_POP_VERY_LOW_CUTOFF", 1000):
        return r.get("RESISTANCE_TARGET_MODIFIER_POP_VERY_LOW", -50.0)
    if state.manpower < r.get("RESISTANCE_POP_LOW_CUTOFF", 10000):
        return r.get("RESISTANCE_TARGET_MODIFIER_POP_LOW", -20.0)
    return 0.0


def _country(w, r, by, rows):
    from . import armies, operations, psi
    from .forces import manpower_free
    from .modifiers import stability, total as sum_of
    country = w.countries[by]
    nat = sum_of(w, country, *NATIONAL)
    ours = {}
    peace = not w.enemies(by)
    wanted, men = {}, psi.literal(w, "occupation.men_per_suppression", 500.0)
    for i, state, rec in rows:
        if not rec["own"]:
            collab = operations.collaboration_bonus(w, by, state.owner)
            if collab > 0:
                rec["com"] = max(rec["com"], min(100.0, collab * 100.0))
            if state.owner not in ours:
                ours[state.owner] = sum_of(w, w.countries[state.owner], *ON_OURS)
        mods = modifiers(r, _law(w, rec), rec)
        points = r.get("SUPPRESSION_NEEDED_BY_RESISTANCE_POINT", 0.75) * max(
            r.get("SUPPRESSION_NEEDED_LOWER_CAP", 10.0), min(r.get("SUPPRESSION_NEEDED_UPPER_CAP", 50.0), rec["res"]))
        wanted[i] = men * points * max(0.0, 1 + mods["required_garrison_factor"] + nat["required_garrison_factor"])
    total = sum(wanted.values())
    free = manpower_free(w, country) + country.garrison
    funded = min(total, max(0.0, free))
    country.garrison = funded
    ratio = funded / total if total else 1.0
    if total:                                           # rifles the garrisons lack count as missing men
        ratio *= armies.garrison_equipment_ratio(w, country, total / 10000.0)
    owner_stab = stability(w, country)
    civ = mil = dock = 0.0
    resources = Counter()
    none = dict.fromkeys(ON_OURS, 0.0)
    for i, state, rec in rows:
        mods = modifiers(r, _law(w, rec), rec)
        theirs = ours.get(state.owner, none) if not rec["own"] else none
        vp = sum(state.victory_points.values())
        target = r.get("RESISTANCE_TARGET_BASE", 35.0) + 100 * r.get("RESISTANCE_TARGET_MODIFIER_PER_STABILITY_LOSS", 0.2) * (1 - owner_stab)
        target += r.get("RESISTANCE_TARGET_MODIFIER_HAS_CLAIM", -5.0) if by in state.claims or by in state.cores else 0.0
        target += r.get("RESISTANCE_TARGET_MODIFIER_IS_AT_PEACE", -10.0) if peace else 0.0
        if not rec["own"] and w.countries[state.owner].capitulated:
            target += r.get("RESISTANCE_TARGET_MODIFIER_OCCUPIED_CAPITULATED", 10.0)
        bonus = 0.0
        for threshold, value in r.vp_table:
            if vp >= threshold:
                bonus = value
        target += bonus + _people(state, r)
        target += 100 * (mods["resistance_target"] + nat["resistance_target"] + theirs["resistance_target_on_our_occupied_states"])
        target = max(target, r.get("RESISTANCE_TARGET_MIN_CAP_FOR_NON_COMPLIANCE", 10.0))
        target += r.get("RESISTANCE_TARGET_MODIFIER_PER_COMPLIANCE", -0.5) * rec["com"]
        target = max(0.0, min(100.0, target + rec.get("bias", 0.0)))
        rec["ratio"], rec["need"] = ratio, wanted[i]
        if rec["res"] < target:
            growth = r.get("RESISTANCE_GROWTH_BASE", 0.2) * max(0.0, 1 + mods["resistance_growth"] + nat["resistance_growth"]
                                                               + theirs["resistance_growth_on_our_occupied_states"])
            rec["res"] = min(target, rec["res"] + WEEK * growth * (1 - 0.8 * ratio))
        else:
            decay = r.get("RESISTANCE_DECAY_BASE", 0.1) * max(0.1, 1 + mods["resistance_decay"] + nat["resistance_decay"]
                                                             + theirs["resistance_decay_on_our_occupied_states"]) * (1 + ratio)
            if rec["res"] < 10:
                decay *= 0.5
            elif rec["res"] < 20:
                decay *= 0.75
            rec["res"] = max(target, rec["res"] - WEEK * decay)
        if not mods["no_compliance_gain"]:
            growth = 1 + nat["compliance_growth"] + theirs["compliance_growth_on_our_occupied_states"]
            growth += r.get("COMPLIANCE_GROWTH_IS_AT_PEACE", 10.0) / 100 if peace else 0.0
            growth += r.get("COMPLIANCE_GROWTH_HAS_CLAIM", 5.0) / 100 if by in state.claims else 0.0
            gain = r.get("COMPLIANCE_GROWTH_BASE", 0.075) * growth + mods["compliance_gain"] + nat["compliance_gain"]
            gain += r.get("COMPLIANCE_DECAY_AT_MAX_COMPLIANCE", -0.083) * rec["com"] / 100
            rec["com"] = max(0.0, min(100.0, rec["com"] + WEEK * gain))
        if rec["res"] >= 25 and funded:
            lost = wanted[i] * ratio * r.get("GARRISON_MANPOWER_LOST_BY_ATTACK", 0.016) * WEEK * r.get("RESISTANCE_ACTIVITY_CHANCE_AT_MAX_RESISTANCE", 0.312) \
                * (rec["res"] / 100) * max(0.1, 1 + mods["resistance_damage_to_garrison"] + nat["resistance_damage_to_garrison"]
                                           + theirs["resistance_damage_to_garrison_on_our_occupied_states"]) * max(0.0, 1 + nat["resistance_activity"])
            country.casualties += lost
            armies.garrison_equipment_loss(w, country, lost)
        if rec["own"]:
            continue                                    # counted by industry.balance through own_share
        part = share(w, rec, "local_factories", mods)
        civ += (part * state.buildings["industrial_complex"])
        mil += (part * state.buildings["arms_factory"])
        dock += (part * state.buildings["dockyard"])
        take = share(w, rec, "local_resources", mods)
        for name, amount in state.resources.items():
            resources[name] += take * amount
    country.occupation_yield = dict(civ=civ, mil=mil, dock=dock, resources=resources)


def yields(w, tag):
    return w.countries[tag].occupation_yield


def penalty(w, p, tag, geo):
    """Share of speed and supply a division of `tag` loses in province p because of resistance ≥ 75 %."""
    rec = w.occupied.get(geo.state_of.get(p))
    return 0.5 if rec is not None and rec["by"] == tag and rec["res"] >= 75 else 0.0
