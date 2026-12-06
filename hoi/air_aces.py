"""Air aces (common/aces) and the player's air orders.

Aces: `common/aces/00_aces.txt` lists modifier sets by wing type with a relative chance; NAir defines give the chance
to earn one (ACE_EARN_CHANCE_*), to lose one (ACE_DEATH_*) and the bonus scaling by wing size (ACE_WING_SIZE*).
Simplifications (noted in ASSUMPTIONS): aces belong to the country and to an airframe type, not to a named wing;
the earn roll is made twice per call as the define says, once per engagement of a wing, not per kill.

Air orders: a minimal dict on `Player.air_orders`, pushed to the world with `set_orders` and read by `air.py`
(`aces`, naval strikes) and `carriers.py`:
  carrier_stance  0..4, index of CARRIER_OFFENSIVE_STANCE_SORTIE_RATIO (share of carrier sorties on offence)
  naval_targets   list of tags the naval bombers may strike (None: every enemy)
  ace_item        airframe whose wings receive the aces (None: each airframe gets the aces of its own type)
"""
import os

import gamedata as g
from clausewitz import items, get, values, parse_file

ASSUMPTIONS = (
    "aces : propriété du pays et du type d'avion (pas d'escadre nommée) ; tirage d'obtention deux fois par engagement "
    "d'une escadre (ACE_EARN_CHANCE_BASE + PLANES_MULT x avions, en %), décès à ACE_DEATH_CHANCE_BASE + PLANES_MULT x "
    "pertes ; bonus majoré par ACE_WING_SIZE / taille de l'escadre, plafonné à ACE_WING_SIZE_MAX_BONUS ; effets lus "
    "dans common/aces",
    "ordres aériens du joueur : posture des porte-avions, cibles autorisées des torpilleurs, escadres qui reçoivent les as",
)
ORDER_KEYS = {"carrier_stance", "naval_targets", "ace_item"}
# ace modifier -> statistic of `air.plane`
STAT_OF = {"air_attack_factor": "air_attack", "air_agility_factor": "air_agility",
           "air_maximum_speed_factor": "maximum_speed", "air_range_factor": "air_range",
           "air_strategic_bomber_bombing_factor": "air_bombing", "ground_attack_factor": "air_ground_attack",
           "naval_strike_targetting_factor": "naval_strike_targetting"}
_TYPES = []


def types():
    """[(name, wing types, chance, effects)] of common/aces."""
    if not _TYPES:
        body = get(parse_file(g.path("common", "aces", "00_aces.txt")), "modifiers", [])
        for name, b in items(body):
            if isinstance(b, list):
                effect = {k: float(v) for k, v in items(get(b, "effect", [])) if not isinstance(v, list)}
                kinds = get(b, "type", [])
                kinds = set(values(kinds)) if isinstance(kinds, list) else {kinds}
                _TYPES.append((name, kinds, float(get(b, "chance", 0.0)), effect))
    return _TYPES


def wing_type(item, role=None):
    """Ace wing type of an airframe: fighter, strategic_bomber, cas, tactical_bomber, naval_bomber or None."""
    if "naval_bomber" in item:
        return "naval_bomber"
    return {"fighter": "fighter", "strategic": "strategic_bomber", "cas": "cas", "tactical": "tactical_bomber"}.get(
        role or "", None)


def _define(w, key, default):
    return float(w.c.defines.get("NAir", {}).get(key, w.c.defines.get("NMilitary", {}).get(key, default)))


def roster(w, tag):
    """List of aces of the country: dicts(kind, wing)."""
    return w.__dict__.setdefault("air_aces", {}).setdefault(tag, [])


def earn(w, tag, wing, planes, rolls=2):
    """Maybe a new ace for a wing type after an engagement of `planes` aircraft; returns the ace or None."""
    options = [t for t in types() if wing in t[1]]
    if not options or planes <= 0:
        return None
    chance = (_define(w, "ACE_EARN_CHANCE_BASE", 0.01) + _define(w, "ACE_EARN_CHANCE_PLANES_MULT", 0.005) * planes) / 100.0
    for _ in range(rolls):
        if w.rng.random() < min(1.0, chance):
            x = w.rng.random() * sum(o[2] for o in options)
            for name, _, c, _ in options:
                x -= c
                if x <= 0:
                    break
            ace = dict(kind=name, wing=wing)
            roster(w, tag).append(ace)
            return ace
    return None


def lose(w, tag, wing, planes_lost):
    """Aces of the wing type die with probability ACE_DEATH_CHANCE_BASE % + PLANES_MULT per aircraft lost."""
    if planes_lost <= 0:
        return 0
    p = (_define(w, "ACE_DEATH_CHANCE_BASE", 0.005) / 100.0
         + _define(w, "ACE_DEATH_CHANCE_PLANES_MULT", 0.001) * planes_lost / 100.0) * planes_lost
    dead = 0
    for ace in list(roster(w, tag)):
        if ace["wing"] == wing and w.rng.random() < min(1.0, p):
            roster(w, tag).remove(ace)
            dead += 1
    return dead


def bonus(w, tag, item, wing, wing_size):
    """{statistic: factor} the aces give to the wing of `item`; small wings gain more (ACE_WING_SIZE)."""
    aces = [a for a in w.__dict__.get("air_aces", {}).get(tag, ()) if a["wing"] == wing]
    ordered = orders(w, tag).get("ace_item")
    if not aces or (ordered is not None and ordered != item):
        return {}
    scale = min(_define(w, "ACE_WING_SIZE_MAX_BONUS", 2.0), _define(w, "ACE_WING_SIZE", 100.0) / max(1.0, wing_size))
    table = {t[0]: t[3] for t in types()}
    out = {}
    for a in aces:
        for key, v in table.get(a["kind"], {}).items():
            stat = STAT_OF.get(key)
            if stat:
                out[stat] = out.get(stat, 0.0) + v * scale
    return out


def apply(w, tag, item, wing, wing_size, stats):
    """Statistics with the aces' factors multiplied in (a copy)."""
    out = dict(stats)
    for stat, f in bonus(w, tag, item, wing, wing_size).items():
        if stat in out:
            out[stat] *= max(0.1, 1.0 + f)
    return out


# ------------------------------------------------------------------ orders
def check(orders):
    """Validated copy of an `air_orders` dict (ValueError on an unknown key or a bad value)."""
    orders = dict(orders or {})
    unknown = set(orders) - ORDER_KEYS
    if unknown:
        raise ValueError(f"unknown air orders: {sorted(unknown)}")
    stance = orders.get("carrier_stance")
    if stance is not None and (isinstance(stance, bool) or not isinstance(stance, int) or not 0 <= stance <= 4):
        raise ValueError("carrier_stance must be an integer from 0 to 4")
    targets = orders.get("naval_targets")
    if targets is not None:
        if isinstance(targets, str) or not all(isinstance(t, str) for t in targets):
            raise ValueError("naval_targets must be a list of country tags")
        orders["naval_targets"] = sorted(set(targets))
    item = orders.get("ace_item")
    if item is not None and not isinstance(item, str):
        raise ValueError("ace_item must be an airframe name")
    return orders


def set_orders(w, tag, orders):
    w.__dict__.setdefault("air_orders", {})[tag] = check(orders)


def orders(w, tag):
    return w.__dict__.get("air_orders", {}).get(tag, {})
