"""Lend-lease: equipment and resources sent from one country to another, with convoys, delays and losses (lot 8.3).

Read from the files (1.20.1.0):
- NProduction LEND_LEASE_DELIVERY_TOTAL_DAYS = 30 : days between two deliveries of an agreement;
- NCountry CONVOY_LENDLEASE_RANGE_FACTOR = 1 : range factor of the convoy need;
- NAI MINIMUM_MONTHLY_LEND_LEASE_EQUIPMENT = 10, LENDLEASE_FRACTION_OF_STOCKPILE = 0.25 : what the AI offers at least
  and at most;
- common/units/equipment : `lend_lease_cost` of a piece (space it takes in a convoy);
- common/ideologies and common/ideas/usa.txt : `lend_lease_tension` (specials.tension_gate) ;
- common/ai_strategy : `send_lend_lease_desire` (Ai.strategy_values) says whom a country wants to supply.
The instant transfer of hoi/majors.py (`send_lend_lease`) stays for scripts; `weekly` here replaces its automatic part.
"""
import datetime as dt
import math
from collections import Counter

from .arsenal import arsenal
from . import specials

ASSUMPTIONS = [
    "convois : une livraison par mer immobilise ceil(coût de transport x quantité x CONVOY_LENDLEASE_RANGE_FACTOR / "
    "20) convois de l'expéditeur jusqu'à l'arrivée ; par terre, aucun convoi (le jeu ne donne pas la formule exacte)",
    "délai : 10 jours par terre, 25 jours par mer ; à l'arrivée par mer, la part `navy.safety` de la cargaison arrive, "
    "le reste et la même part des convois sont perdus",
    "ressources : un accord de ressources livre chaque mois la quantité offerte par l'expéditeur (eco[\"offered\"]) ; "
    "`resource_flow` la donne aux importations du receveur pendant 30 jours, `resource_outflow` la retire de l'offre",
    "porte : `specials.tension_gate(expéditeur, \"lend_lease\")` ; un pays capitulé ne livre ni ne reçoit, ni deux pays en guerre",
    "non branché : gain de score de guerre des défines WAR_SCORE_LEND_LEASE_*, expérience de terrain du matériel prêté, "
    "priorité de convoi RESOURCE_LENDLEASE_PRIORITY, exigences d'acceptation du receveur",
]

CONVOY_COST_PER_CONVOY = 20.0
LAND_DAYS = 10
SEA_DAYS = 25


def state(w):
    return w.__dict__.setdefault("lendlease", dict(offers={}, transit=[], flow=[], sent=Counter(), received=Counter()))


def define(w, name, default):
    for block in w.c.defines.values():
        if name in block:
            return block[name]
    return default


def period(w):
    return int(define(w, "LEND_LEASE_DELIVERY_TOTAL_DAYS", 30))


def unit_cost(w, item):
    """Space of one piece in a convoy (`lend_lease_cost`, 1 for an unknown item)."""
    return float(arsenal(w.c).raw(item).get("lend_lease_cost", 1.0) or 1.0)


def convoys_needed(w, item, amount):
    return int(math.ceil(unit_cost(w, item) * amount * define(w, "CONVOY_LENDLEASE_RANGE_FACTOR", 1.0)
                         / CONVOY_COST_PER_CONVOY))


def by_land(w, sender, receiver):
    from . import industry
    return receiver in industry.by_land(w, w.countries[sender])


def committed(w, tag):
    return sum(s["convoys"] for s in state(w)["transit"] if s["sender"] == tag)


def free_convoys(w, tag):
    c = w.countries[tag]
    tied = sum(d["sea"]["convoys"] for d in c.divisions if d.get("sea"))
    return max(0.0, c.equipment["convoy"] - tied - committed(w, tag))


def refusal(w, sender, receiver):
    if sender == receiver or not w.exists(sender) or not w.exists(receiver):
        return "pays absent"
    if w.at_war(sender, receiver):
        return "en guerre"
    if w.countries[sender].capitulated or w.countries[receiver].capitulated:
        return "pays capitulé"
    return specials.tension_gate(w, sender, "lend_lease")


def offer(w, sender, receiver, item, monthly, resource=False):
    """Standing agreement: `monthly` pieces (or resource units) of `item` every month. None if made, else the reason."""
    why = refusal(w, sender, receiver)
    if why:
        w.log(sender, "diplomacy", "lend_lease_refused", receiver, why)
        return why
    if monthly <= 0:
        return "quantité nulle"
    st = state(w)
    st["offers"][(sender, receiver, item, bool(resource))] = dict(monthly=float(monthly), next=w.date)
    w.countries[sender].lend_lease.add(receiver)
    w.log(sender, "diplomacy", "lend_lease_offer", receiver, f"{item}:{monthly:g}/mois")
    return None


def cancel(w, sender, receiver, item=None):
    st = state(w)
    for key in [k for k in st["offers"] if k[0] == sender and k[1] == receiver and item in (None, k[2])]:
        del st["offers"][key]
    if not any(k[0] == sender and k[1] == receiver for k in st["offers"]):
        w.countries[sender].lend_lease.discard(receiver)


def _launch(w, sender, receiver, item, amount, resource):
    """Take `amount` from the sender and put it on the road; returns what was launched."""
    s, st = w.countries[sender], state(w)
    if resource:
        eco = s.eco or {}
        amount = min(amount, eco.get("offered", {}).get(item, 0.0))
    else:
        amount = min(amount, s.equipment.get(item, 0.0))
    if amount <= 0:
        return 0.0
    land = by_land(w, sender, receiver)
    convoys = 0 if land else convoys_needed(w, item, amount)
    if convoys and convoys > free_convoys(w, sender):
        amount = amount * free_convoys(w, sender) / convoys
        convoys = int(math.floor(free_convoys(w, sender)))
        if amount < 1:
            return 0.0
    if not resource:
        s.equipment[item] -= amount
        if s.equipment[item] <= 0:
            s.equipment.pop(item, None)
    st["transit"].append(dict(sender=sender, receiver=receiver, item=item, amount=amount, convoys=convoys,
                              resource=resource, eta=w.date + dt.timedelta(days=LAND_DAYS if land else SEA_DAYS)))
    st["sent"][(sender, item)] += amount
    return amount


def _safety(w, sender, receiver):
    from . import navy
    enemies = (w.enemies(sender) | w.enemies(receiver)) - {sender, receiver}
    return navy.safety(w, [sender, receiver], enemies) if enemies else 1.0


def _arrive(w, s):
    c = w.countries.get(s["receiver"])
    sender = w.countries.get(s["sender"])
    got = s["amount"]
    if s["convoys"]:
        safe = _safety(w, s["sender"], s["receiver"])
        got *= safe
        if sender is not None:
            sender.equipment["convoy"] = max(0.0, sender.equipment["convoy"] - s["convoys"] * (1 - safe))
    if c is None or c.capitulated or not w.exists(s["receiver"]):
        return
    if s["resource"]:
        state(w)["flow"].append(dict(tag=s["receiver"], item=s["item"], amount=got, until=w.date + dt.timedelta(days=period(w))))
    else:
        c.equipment[s["item"]] += got
    state(w)["received"][(s["receiver"], s["item"])] += got
    w.log(s["sender"], "diplomacy", "lend_lease_arrived", s["receiver"], f"{s['item']}:{got:.0f}")


def resource_flow(w, tag):
    """Resources `tag` receives now by lend-lease (add to its imports)."""
    out = Counter()
    for f in state(w)["flow"]:
        if f["tag"] == tag and f["until"] > w.date:
            out[f["item"]] += f["amount"]
    return out


def resource_outflow(w, tag):
    """Resources `tag` gives now by lend-lease (take from its offer)."""
    out = Counter()
    for s in state(w)["transit"]:
        if s["sender"] == tag and s["resource"]:
            out[s["item"]] += s["amount"]
    return out


def _need(country):
    """Equipment the divisions of `country` lack, by archetype."""
    deficit = Counter()
    for d in country.divisions:
        tmpl = country.templates.get(d.get("template"))
        if tmpl:
            for item, need in tmpl.get("need", {}).items():
                deficit[item] += max(0.0, need - d.get("held", {}).get(item, 0.0))
    return deficit


def auto_offers(w, ai=None, senders=None):
    """The AI proposes: to allies and subjects at war with a deficit, and to whom `send_lend_lease_desire` favours."""
    minimum = define(w, "MINIMUM_MONTHLY_LEND_LEASE_EQUIPMENT", 10)
    share = define(w, "LENDLEASE_FRACTION_OF_STOCKPILE", 0.25)
    for sender in sorted(senders if senders is not None else [t for t in w.countries if w.is_major(t)]):
        if not w.exists(sender) or w.countries[sender].capitulated or specials.tension_gate(w, sender, "lend_lease"):
            continue
        s = w.countries[sender]
        wanted = {}
        if ai is not None:
            wanted = {t: v for t, v in ai.strategy_values(s, "send_lend_lease_desire").items() if v > 0}
        for t in set(w.allies(sender)) | set(w.subjects(sender)):
            wanted.setdefault(t, 1.0)
        for receiver in sorted(wanted):
            if wanted[receiver] <= 0 or receiver not in w.countries or refusal(w, sender, receiver) or not w.enemies(receiver):
                continue
            for item, lack in _need(w.countries[receiver]).most_common(3):
                amount = min(lack, share * s.equipment.get(item, 0.0))
                if amount >= minimum and (sender, receiver, item, False) not in state(w)["offers"]:
                    offer(w, sender, receiver, item, amount)


def weekly(w, ai=None):
    """Call once a week: arrivals, then the deliveries that fall due, then (monthly) the AI's new offers."""
    st = state(w)
    for s in [s for s in st["transit"] if s["eta"] <= w.date]:
        st["transit"].remove(s)
        _arrive(w, s)
    st["flow"] = [f for f in st["flow"] if f["until"] > w.date]
    for key, o in sorted(st["offers"].items()):
        sender, receiver, item, resource = key
        if o["next"] > w.date:
            continue
        if refusal(w, sender, receiver):
            del st["offers"][key]
            w.countries[sender].lend_lease.discard(receiver)
            continue
        if _launch(w, sender, receiver, item, o["monthly"], resource) > 0:
            o["next"] = w.date + dt.timedelta(days=period(w))
        else:
            o["next"] = w.date + dt.timedelta(days=7)
    if w.date.day <= 7:
        auto_offers(w, ai)
