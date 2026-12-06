"""Carrier air groups: deck capacity, embarked cv_* aircraft, their naval strikes, and their loss with the ship.

Read from the game: carrier_size of each hull (common/units/equipment/ship_hull_*.txt) times
NNavy.CARRIER_SIZE_STAT_INCREMENT (10 aircraft per point); CARRIER_OFFENSIVE_STANCE_SORTIE_RATIO (share of deck
sorties on offence by stance); NAVAL_STRIKE_CARRIER_MULTIPLIER is NOT applied (the game's damage scale differs from
this model; carrier aircraft instead join without the external-plane cap of NAVAL_COMBAT_EXTERNAL_PLANES_*).
Aircraft above the deck capacity stay ashore and do not strike. When carriers sink, the aircraft embarked on them
(average per carrier) go down with them.
"""
import os
from collections import Counter

import gamedata as g
from clausewitz import items, get, parse_file

from . import air_aces, naval_doctrine

ASSUMPTIONS = (
    "porte-avions : capacité = carrier_size x CARRIER_SIZE_STAT_INCREMENT par coque ; avions cv_* embarqués au prorata de "
    "la capacité ; frappe navale des cv_*_naval_bomber (touches = avions x sorties x posture offensive x "
    "naval_strike_targetting x 0,03) hors plafond des avions externes ; NAVAL_STRIKE_CARRIER_MULTIPLIER non appliqué ; "
    "avions embarqués perdus avec chaque porte-avions coulé ; sous-marins porte-avions ignorés",
)
CV_BOMBER = "cv_small_plane_naval_bomber_airframe"
CV_ITEMS = ("cv_small_plane_airframe", "cv_small_plane_cas_airframe", CV_BOMBER)
DEFAULT_STANCE = 2
_SIZE = {}


def _module_sizes():
    """module category -> carrier_size of its module (ship_deck_space 2, big_ship_deck_space 3, escort 1)."""
    out = {}
    body = parse_file(g.path("common", "units", "equipment", "modules", "00_ship_modules.txt"))
    for _, mods in items(body):
        if not isinstance(mods, list):
            continue
        for name, m in items(mods):
            if isinstance(m, list):
                size = get(get(m, "add_stats", []), "carrier_size")
                if size is not None:
                    out[get(m, "category", name)] = float(size)
    return out


def carrier_sizes():
    """hull -> carrier_size of the standard fit: its fixed deck slots filled with the deck module the slot allows
    (the hull's own slot, or the archetype's when it inherits); mid-slot decks and submarine carriers are ignored."""
    if not _SIZE:
        raw = {}
        folder = g.path("common", "units", "equipment")
        for f in sorted(os.listdir(folder)):
            if f.startswith("ship_hull_") and f.endswith(".txt"):
                for k, b in items(get(parse_file(os.path.join(folder, f)), "equipments", [])):
                    if isinstance(b, list):
                        raw[k] = b
        mod = _module_sizes()

        def slots(b, depth=0):
            ms = get(b, "module_slots", [])
            if not isinstance(ms, list):
                return None
            return {k: v for k, v in items(ms) if k.startswith("fixed_ship_deck_slot")}

        for k, b in raw.items():
            arch = raw.get(get(b, "archetype"), [])
            own, parent = slots(b) or {}, slots(arch) or {}
            if get(b, "module_slots") == "inherit":
                own = dict(parent)
            size = 0.0
            for slot, v in own.items():
                v = parent.get(slot, v) if v in ("inherit",) else v
                if not isinstance(v, list):
                    continue
                allowed = [x for _, x in items(v, "allowed_module_categories")]
                cats = set(allowed[0]) if allowed and isinstance(allowed[0], list) else set()
                cats = {x[2] if isinstance(x, tuple) else x for x in cats}
                for cat in ("ship_deck_space", "ship_escort_deck_space"):
                    if cat in cats:
                        size += mod.get(cat, 0.0)
                        break
            _SIZE[k] = size
    return _SIZE


def _define(w, key, default):
    return float(w.c.defines.get("NNavy", {}).get(key, default))


def capacity(w, country, fleet=None):
    """Aircraft the decks of the fleet hold."""
    sizes = carrier_sizes()
    inc = _define(w, "CARRIER_SIZE_STAT_INCREMENT", 10.0)
    return sum(max(0.0, n) * sizes.get(h, 0.0) * inc for h, n in (country.fleet if fleet is None else fleet).items())


def carriers(country):
    sizes = carrier_sizes()
    return sum(max(0.0, n) for h, n in country.fleet.items() if sizes.get(h, 0.0) > 0)


def embarked(w, country):
    """{cv item: aircraft on the decks}: the stock scaled down to the deck capacity."""
    stock = {i: max(0.0, float(country.air.get(i, 0.0))) for i in CV_ITEMS}
    total = sum(stock.values())
    cap = capacity(w, country)
    if total <= 0 or cap <= 0:
        return {i: 0.0 for i in CV_ITEMS}
    k = min(1.0, cap / total)
    return {i: n * k for i, n in stock.items()}


def stance_share(w, tag):
    """Share of the deck sorties flown on offence (player order `carrier_stance`)."""
    ratios = w.c.defines.get("NNavy", {}).get("CARRIER_OFFENSIVE_STANCE_SORTIE_RATIO", [0.0, 0.25, 0.5, 0.75, 1.0])
    ratios = list(ratios.values()) if isinstance(ratios, dict) else list(ratios)
    stance = air_aces.orders(w, tag).get("carrier_stance")
    return float(ratios[DEFAULT_STANCE if stance is None else stance])


def on_sunk(w, country, hull, sunk):
    """`sunk` ships of `hull` go down: the aircraft embarked on that many carriers are lost; returns the number."""
    size = carrier_sizes().get(hull, 0.0)
    n_car = carriers(country)
    if size <= 0 or sunk <= 0 or n_car <= 0:
        return 0.0
    on_deck = embarked(w, country)
    total = sum(on_deck.values())
    if total <= 0:
        return 0.0
    share = min(1.0, min(sunk, n_car) / n_car)
    gone = 0.0
    for item, n in on_deck.items():
        lost = min(float(country.air.get(item, 0.0)), n * share)
        if lost > 0:
            country.air[item] -= lost
            gone += lost
    st = w.__dict__.setdefault("carrier_state", dict(lost=Counter()))
    st["lost"][country.tag] += gone
    return gone


def strike(w, tag, days=7.0, reach=1.0, enemies=None, apply=False):
    """Hulls and convoys the embarked naval bombers of `tag` sink in `days` days; same return shape as
    `air.naval_strikes` (planes, engaged, hits, damage, planes_lost, hulls, convoys, victims)."""
    from . import air
    d = w.c.defines["NAir"]
    country = w.countries[tag]
    out = dict(planes=0.0, engaged=0.0, hits=0.0, damage=0.0, planes_lost=0.0, hulls=Counter(), convoys=0.0, victims={})
    n = embarked(w, country).get(CV_BOMBER, 0.0)
    out["planes"] = n
    foes = w.enemies(tag) if enemies is None else set(enemies)
    allowed = air_aces.orders(w, tag).get("naval_targets")
    if allowed is not None:
        foes = set(foes) & set(allowed)
    if n < 1 or not foes or reach <= 0:
        return out
    stats = air.plane(w, country, CV_BOMBER, "naval_bomber")
    stats = air_aces.apply(w, tag, CV_BOMBER, "naval_bomber", country.air.get(CV_BOMBER, 0.0), stats)
    hp, convoy_hp = air.hull_strength(), 60.0
    arch = air._navy_hulls().stat
    targets = []
    for t in sorted(foes):
        c = w.countries.get(t)
        if c is None:
            continue
        for hull, count in c.fleet.items():
            if count > 0 and hp.get(hull, 0) > 0 and arch.get(hull, (0, 0, hull))[2] != "ship_hull_submarine":
                targets.append((t, hull, count, count * hp[hull]))
        if c.equipment["convoy"] > 0:
            targets.append((t, None, c.equipment["convoy"], c.equipment["convoy"] * convoy_hp))
    total = sum(x[3] for x in targets)
    if total <= 0:
        return out
    sortie = max(0.1, 1.0 + naval_doctrine.bonus(w, country, "sortie_efficiency"))
    engaged = n * min(1.0, reach) * stance_share(w, tag)
    chance = min(1.0, stats["naval_strike_targetting"] * d.get("NAVAL_STRIKE_TARGETTING_TO_AMOUNT", 0.3) / 10.0)
    hits = engaged * air.SORTIES * sortie * days * chance
    damage = hits * stats["naval_strike_attack"] * d.get("NAVAL_STRIKE_DAMAGE_TO_STR", 1.0)
    spill = d.get("CONVOY_SINKING_SPILLOVER", 0.5)
    for t, hull, count, points in targets:
        share = damage * points / total
        v = out["victims"].setdefault(t, dict(hulls=Counter(), convoys=0.0))
        if hull is None:
            sunk = min(count, share / convoy_hp * spill)
            v["convoys"] += sunk
            out["convoys"] += sunk
        else:
            sunk = min(count, share / hp[hull])
            v["hulls"][hull] += sunk
            out["hulls"][hull] += sunk
    ships = sum(x[2] for x in targets if x[1] is not None)
    guard = ships / (ships + engaged / 10.0) if ships else 0.0
    chance_hit = d.get("ANTI_AIR_PLANE_DAMAGE_CHANCE", 0.1) * guard
    downed = max(1.0, 0.5 * d.get("ANTI_AIR_PLANE_DAMAGE_FACTOR", 0.8) * guard * engaged / max(1.0, stats["air_defence"]))
    lost = min(engaged, chance_hit * downed * air.SORTIES * days)
    out.update(engaged=engaged, hits=hits, damage=damage, planes_lost=lost)
    if apply:
        country.air[CV_BOMBER] = max(0.0, country.air.get(CV_BOMBER, 0.0) - lost)
        air_aces.lose(w, tag, "naval_bomber", lost)
        air_aces.earn(w, tag, "naval_bomber", engaged)
        for t, v in out["victims"].items():
            c = w.countries[t]
            for hull, k in v["hulls"].items():
                on_sunk(w, c, hull, k)               # carriers hit by carriers take their wing down
                c.fleet[hull] = max(0.0, c.fleet[hull] - k)
            c.equipment["convoy"] = max(0.0, c.equipment["convoy"] - v["convoys"])
    return out


def weekly(w, foes):
    """Carrier strikes of every country at war with a fleet-owning enemy (`foes`: tag -> enemy tags with fleets)."""
    done = {}
    for tag in sorted(foes):
        c = w.countries[tag]
        if not foes[tag] or c.capitulated:
            continue
        done[tag] = strike(w, tag, enemies=foes[tag], apply=True)
    return done
