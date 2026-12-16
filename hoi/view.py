"""What one country can see of the others: the only thing a player's reaction rules may read.

`snapshot` returns plain data, with no reference to the world. The thresholds are the NIntel defines;
what is public without intelligence and how the ranges are drawn are in ASSUMPTIONS.
"""
from types import MappingProxyType

from . import script                          # noqa: F401  loaded first, modifiers depends on it
from .modifiers import total

KINDS = ("civilian", "army", "navy", "air")

ASSUMPTIONS = [
    "renseignement : la base chiffrement/décryptage (15 × (1 + décryptage) / (1 + chiffrement), nulle sans "
    "décryptage) est complétée par les réseaux, améliorations, événements et décryptages de hoi/intel.py ; "
    "radars, reconnaissance et combats comme sources de renseignement restent absents",
    "publics sans renseignement : tension, guerres, factions, garanties, pactes, satellites, gouvernements, "
    "popularité des partis, capitulations, buts de guerre visant l'observateur",
    "fourchettes (usines, divisions, stocks) : demi-largeur proportionnelle, maximale au seuil bas et nulle au "
    "seuil haut",
]


def intel(w, observer, target):
    """Cipher-only base (0-1), used by hoi.intel.level to compose the full intelligence level."""
    m = total(w, w.countries[observer], "decryption", "decryption_factor")
    t = total(w, w.countries[target], "encryption", "encryption_factor", "civilian_intel_to_others", "army_intel_to_others",
              "navy_intel_to_others", "airforce_intel_to_others")
    mine = (1 + m["decryption"]) * (1 + m["decryption_factor"]) - 1
    theirs = (1 + t["encryption"]) * (1 + t["encryption_factor"]) - 1
    public = [t[k + "_intel_to_others"] for k in ("civilian", "army", "navy", "airforce")]     # points given by the trade law
    d = w.c.defines["NIntel"]
    factors = d.get("ENCRYPTION_DECRYPTION_INTEL_FACTORS") or [15.0] * 4   # arrays are not read: file value
    ratio = (1 + mine) / (1 + theirs) if mine > 0 else 0.0
    return {kind: max(0.0, min(1.0, (f * ratio + p) / 100.0)) for kind, f, p in zip(KINDS, factors, public)}


def _range(value, level, low, high, width):
    """None below `low`, the exact value from `high` on, a range in between."""
    if level < low:
        return None
    half = 0.0 if level >= high else width * (high - level) / (high - low) / 2
    return (value * (1 - half), value * (1 + half))


def _foreign(w, observer, tag, levels):
    d = w.c.defines["NIntel"]
    c = w.countries[tag]
    civ, army, nav = levels["civilian"], levels["army"], levels["navy"]
    ranged = lambda value, level, head: _range(
        value, level, d[head + "_INTEL_MIN"], d[head + "_INTEL_MAX"], d[head + "_INTEL_RANGE_AT_LOWEST_INTEL"])
    total_ships = float(sum(v for v in c.fleet.values() if v > 0))
    nav_min = float(d.get("NAVY_SHIP_COUNT_RANGE_INTEL_MIN", 0.15))
    nav_max = float(d.get("NAVY_SHIP_COUNT_RANGE_INTEL_MAX", 0.70))
    nav_rng = float(d.get("NAVY_SHIP_COUNT_RANGE_INTEL_RANGE_AT_LOWEST_INTEL", 0.60))
    out = dict(
        government=c.government, popularity=dict(c.popularity), overlord=c.overlord, capitulated=c.capitulated,
        ideas=frozenset(c.ideas), guarantees=frozenset(c.guarantees), pacts=frozenset(c.pacts),
        wargoal_on_me=observer in c.wargoals, justifying_on_me=observer in c.justifying,
        intel=dict(levels),
        factories=_range(w.factories(tag), civ, d["CIVILIAN_PRODUCTION_RANGE_INTEL_MIN"],
                         d["CIVILIAN_PRODUCTION_RANGE_INTEL_MAX"],
                         d["CIVILIAN_PRODUCTION_INTEL_RANGE_AT_LOWEST_INTEL"]),
        divisions=_range(len(c.divisions), army, d["ARMY_ARMY_COUNT_RANGE_INTEL_MIN"],
                         d["ARMY_ARMY_COUNT_RANGE_INTEL_MAX"],
                         d["ARMY_ARMY_COUNT_RANGE_INTEL_RANGE_AT_LOWEST_INTEL"]),
        ships=_range(total_ships, nav, nav_min, nav_max, nav_rng),
        stockpile={k: ranged(v, army, "ARMY_STOCKPILE_COUNT") for k, v in c.equipment.items()}
        if army >= d["ARMY_STOCKPILE_COUNT_INTEL_MIN"] else None,
        focuses=frozenset(c.done) if civ >= d["CIVILIAN_INTEL_NEEDED_TO_SHOW_FOCUS_TREE"] else None,
        current_focus=c.focus if civ >= d["CIVILIAN_INTEL_NEEDED_TO_SHOW_CURRENT_FOCUS"] else None,
    )
    return MappingProxyType(out)


def snapshot(w, observer, levels=None):
    """What `observer` knows today. `levels`: tag -> {kind: level} to replace the computed intelligence."""
    from . import intel as intelligence

    levels = levels or {}
    countries = {}
    for tag in w.countries:
        if tag == observer or not w.exists(tag):
            continue
        known = dict(intelligence.level(w, observer, tag), **levels.get(tag, {}))
        countries[tag] = _foreign(w, observer, tag, known)
    me = w.countries[observer]
    return MappingProxyType(dict(
        date=w.date, tension=w.tension,
        wars=frozenset(frozenset(pair) for pair in w.wars),
        factions=MappingProxyType({f.id: (f.leader, tuple(f.members)) for f in w.factions.values()}),
        countries=MappingProxyType(countries),
        me=MappingProxyType(dict(
            tag=observer, factories=w.factories(observer), political_power=me.political_power,
            stability=me.stability, war_support=me.war_support, focuses=frozenset(me.done), current_focus=me.focus,
            ideas=frozenset(me.ideas), divisions=len(me.divisions), stockpile=dict(me.equipment),
            wargoals=frozenset(me.wargoals))),
    ))
