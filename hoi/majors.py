"""Diplomatic and military chains for major powers (lot 8.3).

Provides:
- `can_send_volunteers(w, sender, receiver)`
- `send_volunteers(w, sender, receiver, max_divs=2)`
- `send_lend_lease(w, sender, receiver, item, amount)`
- `send_attache(w, sender, receiver)`
- `weekly_majors(w)`
"""
import math

MAJORS = ("SOV", "USA", "JAP", "GER", "ENG", "FRA", "ITA")
DEFAULT_VOLUNTEER_DIVS_REQUIRED = 30
ATTACHE_PP_COST = 50.0
ATTACHE_ARMY_XP = 5.0
ATTACHE_AIR_XP = 5.0
WEEKLY_ATTACHE_ARMY_XP = 1.0
WEEKLY_ATTACHE_AIR_XP = 1.0
LEND_LEASE_SURPLUS_FLOOR = 2000.0
LEND_LEASE_STOCK_TARGET = 500.0
LEND_LEASE_WEEKLY_CAP = 500.0


def _ndiplomacy(w):
    return w.c.defines.get("NDiplomacy", {})


def _land_provinces(w, tag):
    provs = []
    for sid in sorted(w.controlled.get(tag, ())):
        state = w.states.get(sid)
        if state is None:
            continue
        land = [p for p in state.provinces if w.c.provinces.get(p, (0, 0, 0, "land"))[3] == "land"]
        provs.extend(land or state.provinces)
    return provs


def can_send_volunteers(w, sender, receiver):
    """Return True if `sender` can send volunteer divisions to `receiver`."""
    if sender == receiver or not w.exists(sender) or not w.exists(receiver):
        return False
    if w.at_war(sender, receiver):
        return False
    c_sender = w.countries[sender]
    c_receiver = w.countries[receiver]
    if c_sender.capitulated or c_receiver.capitulated:
        return False
    if not w.enemies(receiver):
        return False
    from . import specials
    if specials.tension_gate(w, sender, "send_volunteers"):
        return False
    req = int(float(_ndiplomacy(w).get("VOLUNTEERS_DIVISIONS_REQUIRED", DEFAULT_VOLUNTEER_DIVS_REQUIRED)))
    if len(c_sender.divisions) < req:
        return False
    if receiver in c_sender.volunteers:
        return False
    if any(d.get("volunteer_from") == sender for d in c_receiver.divisions):
        return False
    return True


def send_volunteers(w, sender, receiver, max_divs=2):
    """Transfer up to `max_divs` divisions from `sender` to `receiver` as volunteers."""
    if max_divs <= 0 or not can_send_volunteers(w, sender, receiver):
        return 0
    c_sender = w.countries[sender]
    c_receiver = w.countries[receiver]
    count = min(int(max_divs), len(c_sender.divisions))
    if count <= 0:
        return 0
    provs = _land_provinces(w, receiver)
    moved = []
    for idx in range(count):
        div = c_sender.divisions.pop()
        div["volunteer_from"] = sender
        if provs:
            div["province"] = provs[idx % len(provs)]
        tname = div.get("template")
        if tname and tname in c_sender.templates and tname not in c_receiver.templates:
            c_receiver.templates[tname] = dict(c_sender.templates[tname])
        c_receiver.divisions.append(div)
        moved.append(div)
    c_sender.volunteers.add(receiver)
    w.log(sender, "diplomacy", "volunteers", receiver, f"{len(moved)} divisions")
    return len(moved)


def send_lend_lease(w, sender, receiver, item, amount):
    """Transfer exact `amount` of `item` equipment from `sender` to `receiver`."""
    if sender == receiver or not w.exists(sender) or not w.exists(receiver):
        return False
    if w.at_war(sender, receiver):
        return False
    if not isinstance(amount, (int, float)) or isinstance(amount, bool) or not math.isfinite(amount) or amount <= 0:
        return False
    c_sender = w.countries[sender]
    c_receiver = w.countries[receiver]
    if c_sender.capitulated or c_receiver.capitulated:
        return False
    if c_sender.equipment.get(item, 0.0) < amount:
        return False
    c_sender.equipment[item] -= amount
    if c_sender.equipment[item] <= 0:
        c_sender.equipment.pop(item, None)
    c_receiver.equipment[item] += amount
    c_sender.lend_lease.add(receiver)
    w.log(sender, "diplomacy", "lend_lease", receiver, f"{item}:{amount}")
    return True


def send_attache(w, sender, receiver):
    """Send a military attache from `sender` to `receiver` (costs 50 PP, grants war XP)."""
    if sender == receiver or not w.exists(sender) or not w.exists(receiver):
        return False
    if w.at_war(sender, receiver):
        return False
    c_sender = w.countries[sender]
    c_receiver = w.countries[receiver]
    if c_sender.capitulated or c_sender.political_power < ATTACHE_PP_COST:
        return False
    attaches = w.__dict__.setdefault("attaches", {})
    if (sender, receiver) in attaches:
        return False
    c_sender.political_power -= ATTACHE_PP_COST
    attaches[(sender, receiver)] = w.date
    if w.enemies(receiver):
        c_sender.xp["army"] += ATTACHE_ARMY_XP
        c_sender.xp["air"] += ATTACHE_AIR_XP
    w.log(sender, "diplomacy", "attache", receiver)
    return True


def _infantry_deficit(country):
    deficit = 0.0
    for d in country.divisions:
        tmpl = country.templates.get(d.get("template"))
        if tmpl:
            need = tmpl.get("need", {}).get("infantry_equipment", 0.0)
            held = d.get("held", {}).get("infantry_equipment", 0.0)
            if need > held:
                deficit += need - held
    stock = country.equipment.get("infantry_equipment", 0.0)
    if stock < LEND_LEASE_STOCK_TARGET:
        deficit = max(deficit, LEND_LEASE_STOCK_TARGET - stock)
    return deficit


def weekly_majors(w):
    """Run automated weekly checks for majors: attache XP sharing and allied lend-lease."""
    attaches = w.__dict__.get("attaches", {})
    for pair in list(attaches):
        sender, receiver = pair
        if (not w.exists(sender) or not w.exists(receiver)
                or w.at_war(sender, receiver) or w.countries[sender].capitulated):
            attaches.pop(pair, None)
            continue
        if w.enemies(receiver):
            w.countries[sender].xp["army"] += WEEKLY_ATTACHE_ARMY_XP
            w.countries[sender].xp["air"] += WEEKLY_ATTACHE_AIR_XP

    return                      # allied lend-lease is now run monthly with convoys and delays by hoi/lendlease.py

    for sender in MAJORS:
        if not w.exists(sender):
            continue
        c_sender = w.countries[sender]
        if c_sender.capitulated:
            continue
        surplus = c_sender.equipment.get("infantry_equipment", 0.0) - LEND_LEASE_SURPLUS_FLOOR
        if surplus <= 0:
            continue
        partners = set(w.allies(sender)) | set(w.subjects(sender))
        if c_sender.overlord:
            partners.add(c_sender.overlord)
        for receiver in sorted(partners):
            if surplus <= 0:
                break
            if not w.exists(receiver) or not w.enemies(receiver):
                continue
            deficit = _infantry_deficit(w.countries[receiver])
            if deficit <= 0:
                continue
            batch = min(surplus, deficit, LEND_LEASE_WEEKLY_CAP)
            if batch > 0 and send_lend_lease(w, sender, receiver, "infantry_equipment", batch):
                surplus -= batch
