"""Supply hubs and railways built by a country (buildings supply_node and rail_way).

The costs and caps come from common/buildings. Where the game's AI places them is not in the files: see ASSUMPTIONS.
"""
from collections import Counter

ASSUMPTIONS = [
    "dépôts et voies ferrées : l'IA en guerre ravitaille la province où la demande non servie est la plus forte ; elle relève "
    "les rails du dépôt voisin s'il en existe un à moins de HUB_SPACING provinces, sinon elle construit un dépôt et la voie qui "
    "le relie au réseau ; un seul de ces chantiers à la fois par pays, la voie d'abord (CONSTRUCTION_PRIO_RAILWAY)",
]
KINDS = ("rail_way", "supply_node")
HUB_SPACING = 3        # ASSUMED: provinces between two hubs
HUNGER = 0.4           # ASSUMED: lack of supply from which a division calls for a new line
TRACKS_PER_CALL = 4    # ASSUMED: links of railway under construction at once


def _geo(w):
    from .effects_economy import local_geography
    return local_geography(w)


def rail_level(w, a, b):
    return _geo(w).rails.get(a, {}).get(b, 0)


def finish(w, project):
    """The railway link gains a level, or the hub opens."""
    geo, p = _geo(w), project["province"]
    if project["kind"] == "supply_node":
        geo.hubs[p] = 1
    else:
        q = project["to"]
        level = min(5, geo.rails.get(p, {}).get(q, 0) + 1)
        geo.rails.setdefault(p, {})[q] = level
        geo.rails.setdefault(q, {})[p] = level
    theatre = getattr(w, "theatre", None)
    if theatre is not None:
        theatre._map_rev = getattr(theatre, "_map_rev", 0) + 1


def wanted(w, country, queued):
    """(state, kind, province[, other end]) of the next supply project, or None."""
    from . import psi
    theatre = getattr(w, "theatre", None)
    if theatre is None or not getattr(theatre, "ctrl", None):
        return None
    busy = [p for p in queued if p["kind"] in KINDS]
    if any(p["kind"] == "supply_node" for p in busy) or len(busy) >= TRACKS_PER_CALL:
        return None
    hungry = Counter()
    for d in country.divisions:
        p = d.get("province")
        if d.get("lack", 0.0) > HUNGER and not d.get("sea") and p is not None and theatre.ctrl.get(p) == country.tag:
            hungry[p] += d["lack"]
    if not hungry or sum(hungry.values()) < psi.literal(w, "supply.hub_call", 2.0):
        return None
    geo = _geo(w)
    target = min(hungry, key=lambda p: (-hungry[p], p))
    mine = {p for p, t in theatre.ctrl.items() if t == country.tag and not w.states[geo.state_of[p]].demilitarized}
    if target not in mine:
        return None
    linked = _linked(w, country, geo, theatre, mine)
    if not linked:
        return None
    near, steps = _walk(geo, target, mine, lambda p: p in geo.hubs and p in linked, HUB_SPACING)
    if near is not None:                              # a hub is there: its line carries too little
        links = _line(geo, near, linked)
        weak = [(geo.rails[a][b], a, b) for a, b in links if geo.rails[a][b] < 5]
        goal = min((x[0] for x in weak), default=None)
        todo = [(a, b) for level, a, b in weak if level == goal]
        hub = None
    else:
        end, path = _walk(geo, target, mine, lambda p: p in linked, 40)
        if end is None:
            return None
        todo = [(a, b) for a, b in zip(path, path[1:]) if not geo.rails.get(a, {}).get(b)]
        hub = target
    started = {frozenset((p["province"], p["to"])) for p in busy if "to" in p}
    for a, b in reversed(todo):
        if frozenset((a, b)) not in started:
            return geo.state_of[a], "rail_way", a, b
    if hub is not None and not busy and hub not in geo.hubs:
        return geo.state_of[hub], "supply_node", hub
    return None


def _linked(w, country, geo, theatre, mine):
    """Own provinces joined by rail to the capital or to one of its ports: {province: province towards the source}."""
    start = []
    home = theatre.home(country)
    if home in mine:
        start.append(home)
    for i in sorted(w.controlled[country.tag]):
        for p, buildings in w.states[i].province_buildings.items():
            if buildings.get("naval_base", 0) > 0 and p in mine:
                start.append(p)
    came = {p: None for p in start}
    queue = list(came)
    for p in queue:
        for q in sorted(geo.rails.get(p, {})):
            if q in mine and q not in came and geo.rails[p][q] > 0:
                came[q] = p
                queue.append(q)
    return came


def _line(geo, p, linked):
    out = []
    while linked.get(p) is not None:
        out.append((p, linked[p]))
        p = linked[p]
    return out


def _walk(geo, start, allowed, found, steps):
    """Nearest province that satisfies `found`, and the path from `start` to it."""
    came, edge = {start: None}, [start]
    for n in range(steps + 1):
        for p in edge:
            if found(p):
                path, x = [], p
                while x is not None:
                    path.append(x)
                    x = came[x]
                return p, path[::-1]
        step = []
        for p in edge:
            for q in geo.near.get(p, ()):
                if q in allowed and q not in came:
                    came[q] = p
                    step.append(q)
        edge = step
    return None, []
