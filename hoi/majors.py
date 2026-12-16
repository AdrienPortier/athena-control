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
    from .modifiers import total
    req = int(float(_ndiplomacy(w).get("VOLUNTEERS_DIVISIONS_REQUIRED", DEFAULT_VOLUNTEER_DIVS_REQUIRED))
              + total(w, c_sender, "send_volunteer_divisions_required")["send_volunteer_divisions_required"])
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
    w.notices.append(("on_send_volunteers", sender, receiver, None))
    return len(moved)


def volunteer_limit(w, sender, receiver):
    """Divisions the sender may have in the receiver's service: by the target's provinces and by its own army (NDiplomacy)."""
    from .modifiers import total
    d = _ndiplomacy(w)
    c = w.countries[sender]
    army = len(c.divisions)
    provinces = sum(len(w.states[i].provinces) for i in w.owned[receiver])
    m = total(w, c, "send_volunteer_size", "send_volunteer_factor")
    n = min(d.get("VOLUNTEERS_PER_TARGET_PROVINCE", 0.05) * provinces, d.get("VOLUNTEERS_PER_COUNTRY_ARMY", 0.05) * army)
    n = n * (1 + m["send_volunteer_factor"]) + m["send_volunteer_size"]
    return int(min(n, d.get("MAX_VOLUNTEER_ARMY_FRACTION", 0.25) * army))


def weekly_volunteers(w, ai, players=()):
    """The AI sends volunteers where `send_volunteers_desire` asks for it, and they come home when the war is over.

    ASSUMED: an AI sends all its limit at once; volunteers fight under the receiver's command and bring 95 % of their equipment back."""
    keep = _ndiplomacy(w).get("VOLUNTEERS_RETURN_EQUIPMENT", 0.95)
    for tag, c in w.countries.items():
        guests = [d for d in c.divisions if d.get("volunteer_from")]
        if not guests:
            continue
        over = not w.enemies(tag) or c.capitulated or not w.owned.get(tag)
        for d in guests:
            home = d["volunteer_from"]
            if over or w.at_war(home, tag):
                c.divisions.remove(d)
                if w.exists(home):
                    d.pop("volunteer_from")
                    d["province"] = 0
                    d["held"] = {k: v * keep for k, v in d["held"].items()}
                    w.countries[home].divisions.append(d)
                    w.countries[home].volunteers.discard(tag)
    fighting = [t for t in w.countries if w.exists(t) and w.enemies(t)]
    if not fighting:
        return
    for tag, c in list(w.countries.items()):
        if tag in players or not w.exists(tag) or c.capitulated or len(c.divisions) < 10:
            continue
        wish = ai.strategy_values(c, "send_volunteers_desire")
        for target in sorted((t for t in fighting if wish.get(t, 0) > 0), key=lambda t: (-wish[t], t)):
            n = volunteer_limit(w, tag, target)
            if n > 0:
                send_volunteers(w, tag, target, n)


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
