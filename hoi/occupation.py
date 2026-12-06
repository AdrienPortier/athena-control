"""Occupation: resistance, compliance, garrisons and what an occupied state yields to its occupier.

Read from common/occupation_laws, common/resistance_compliance_modifiers and the NCountry defines (target,
growth, decay, compliance). The garrison, the sabotage and the yields are reduced to the formulas in ASSUMPTIONS.
"""
from collections import Counter

from clausewitz import items, get, values

from .content import each

ASSUMPTIONS = [
    "occupation : un état est occupé quand son contrôleur est en guerre avec son propriétaire ou que celui-ci a "
    "capitulé ; la mise à jour est hebdomadaire (taux de jour × 7)",
    "occupation : l'objectif de résistance suit les constantes (base, stabilité de l'occupant, compliance, "
    "points de victoire, capitulation, paix, revendication) puis la loi ; la compliance monte de la base plus le "
    "gain de la loi et décroît avec sa valeur",
    "occupation : la garnison est de la main-d'œuvre mise de côté par l'occupant (10 000 hommes par division "
    "équivalente, (0,5 + points de victoire / 40, au plus 4) par état, modifiée par la loi et la compliance) ; "
    "les équipements de garnison, les modèles de garnison et leur renfort ne sont pas simulés ; une garnison "
    "pleine freine la résistance de 80 %",
    "occupation : usines et ressources d'un état occupé = parts « local_factories » et « local_resources » de la "
    "loi et des seuils de compliance (0 sans loi qui en donne), réduites de moitié à 100 % de résistance ; "
    "le sabotage n'abîme pas de bâtiment ; la résistance ≥ 75 % ralentit l'occupant de moitié et lui coûte "
    "la moitié de son ravitaillement local",
    "occupation : loi de départ de tous les pays « military_governor_occupation » ; l'IA du jeu choisit par "
    "ai_will_do, non lu ici",
]
DEFAULT_LAW = "military_governor_occupation"
MEN_PER_DIVISION = 10000.0
WEEK = 7.0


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
    found = _CACHE.get(id(c))
    if found is None:
        found = _CACHE[id(c)] = Rules(c)
    return found


def law_of(w, tag):
    return w.countries[tag].occupation_law or DEFAULT_LAW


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


def weekly(w):
    r = rules(w.c)
    seen = {}
    for i, state in w.states.items():
        by = occupied(w, state)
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
        seen.setdefault(by, []).append((i, state, rec))
    for by in [t for t in list(w.occupied_by) if t not in seen]:
        w.countries[by].garrison = 0.0
        del w.occupied_by[by]
    w.occupied_by = {t: [i for i, _, _ in rows] for t, rows in seen.items()}
    for by, rows in seen.items():
        _country(w, r, by, rows)


def _country(w, r, by, rows):
    from . import armies, operations
    from .forces import manpower_free
    from .modifiers import stability
    country = w.countries[by]
    law = law_of(w, by)
    peace = not w.enemies(by)
    wanted = {}
    for i, state, rec in rows:
        collab = operations.collaboration_bonus(w, by, state.owner)
        if collab > 0:
            rec["com"] = max(rec["com"], min(100.0, collab * 100.0))
        mods = modifiers(r, law, rec)
        vp = sum(state.victory_points.values())
        wanted[i] = max(0.0, min(4.0, 0.5 + vp / 40.0) * (1 + mods["required_garrison_factor"]))
    total = sum(wanted.values()) * MEN_PER_DIVISION
    free = manpower_free(w, country) + country.garrison
    funded = min(total, max(0.0, free) * 0.5)
    country.garrison = funded
    ratio = funded / total if total else 1.0
    owner_stab = stability(w, country)
    civ = mil = 0.0
    resources = Counter()
    for i, state, rec in rows:
        mods = modifiers(r, law, rec)
        vp = sum(state.victory_points.values())
        target = r.get("RESISTANCE_TARGET_BASE", 35.0) + 0.2 * 100 * (1 - owner_stab)
        target += r.get("RESISTANCE_TARGET_MODIFIER_PER_COMPLIANCE", -0.5) * rec["com"]
        target += r.get("RESISTANCE_TARGET_MODIFIER_HAS_CLAIM", -5.0) if by in state.claims or by in state.cores else 0.0
        target += r.get("RESISTANCE_TARGET_MODIFIER_IS_AT_PEACE", -10.0) if peace else 0.0
        target += r.get("RESISTANCE_TARGET_MODIFIER_OCCUPIED_CAPITULATED", 10.0) if w.countries[state.owner].capitulated else 0.0
        for threshold, value in r.vp_table:
            if vp >= threshold:
                bonus = value
        target += bonus
        target = max(0.0, min(100.0, target * (1 + mods["resistance_target"]) + rec.get("bias", 0.0)))
        rec["ratio"], rec["need"] = ratio, wanted[i]
        if rec["res"] < target:
            rec["res"] = min(target, rec["res"] + WEEK * r.get("RESISTANCE_GROWTH_BASE", 0.2) * (1 - 0.8 * ratio))
        else:
            decay = r.get("RESISTANCE_DECAY_BASE", 0.1) * (1 + mods["resistance_decay"]) * (1 + ratio)
            if rec["res"] < 10:
                decay *= 0.5
            elif rec["res"] < 20:
                decay *= 0.75
            rec["res"] = max(target, rec["res"] - WEEK * decay)
        if not mods["no_compliance_gain"]:
            gain = r.get("COMPLIANCE_GROWTH_BASE", 0.075) + mods["compliance_gain"]
            gain += r.get("COMPLIANCE_DECAY_AT_MAX_COMPLIANCE", -0.083) * rec["com"] / 100
            rec["com"] = max(0.0, min(100.0, rec["com"] + WEEK * gain))
        if rec["res"] >= 50 and funded:
            lost = funded * rec["need"] / max(1e-9, sum(wanted.values())) * r.get("GARRISON_MANPOWER_LOST_BY_ATTACK", 0.016) \
                * (rec["res"] / 100) * max(0.1, 1 + mods["resistance_damage_to_garrison"])
            country.casualties += lost
            armies.garrison_equipment_loss(w, country, lost)
        share = max(0.0, mods["local_factories"]) * (1 - 0.5 * rec["res"] / 100)
        civ += share * state.buildings["industrial_complex"]
        mil += share * state.buildings["arms_factory"]
        take = max(0.0, mods["local_resources"]) * (1 - 0.5 * rec["res"] / 100)
        for name, amount in state.resources.items():
            resources[name] += take * amount
    country.occupation_yield = dict(civ=civ, mil=mil, resources=resources)


def yields(w, tag):
    return w.countries[tag].occupation_yield


def penalty(w, p, tag, geo):
    """Share of speed and supply a division of `tag` loses in province p because of resistance ≥ 75 %."""
    rec = w.occupied.get(geo.state_of.get(p))
    return 0.5 if rec is not None and rec["by"] == tag and rec["res"] >= 75 else 0.0
