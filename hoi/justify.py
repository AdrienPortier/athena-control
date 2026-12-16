"""Justifying a war goal: duration, conditions, daily cost, the goal at the end.

Read from the files: common/wargoals (costs, `allowed`, expiry, threat), the NDiplomacy defines and the
justification modifiers. Anything else is listed in ASSUMPTIONS. The computer-controlled countries do not
justify on their own; this is the action a player policy (or a test) takes.
"""
import datetime as dt

from clausewitz import items, get

from .content import named
from .modifiers import total
from .script import Ctx, check

ASSUMPTIONS = [
    "justification : durée de base en jours = generate_base_cost + generate_per_state_cost par état visé "
    "(200 à 250 jours pour prendre un état, ce qui concorde avec le souvenir du joueur ; non vérifié en jeu)",
    "justification : durée × (1 − 0,5 × tension), × 0,25 contre une grande puissance en guerre, × 1,5 par autre "
    "pays déjà visé ou en guerre, × (1 + modificateurs de durée), 10 jours au moins",
    "justification : 0,2 pouvoir politique par jour, qui ne bloque pas l'avancement à zéro ; tension du type de "
    "but ajoutée à la fin (la part liée à la production n'est pas simulée)",
]

_TYPES = {}


def types():
    if not _TYPES:
        _TYPES.update(named(("common", "wargoals", "*.txt"), "wargoal_types"))
    return _TYPES


def refusal(w, attacker, target, kind="take_state"):
    """Why this justification cannot start, or None."""
    body = types().get(kind)
    if body is None or get(body, "generate_base_cost") is None:
        return "ce type de but ne se justifie pas"
    if not w.exists(attacker) or not w.exists(target) or attacker == target:
        return "pays inexistant"
    c = w.countries[attacker]
    if c.overlord:
        return "un satellite ne justifie pas"
    if w.at_war(attacker, target) or target in w.allies(attacker) or target in c.pacts \
            or w.countries[target].overlord == attacker:
        return "guerre, alliance, pacte ou satellite avec la cible"
    if target in c.justifying or target in c.wargoals:
        return "but déjà obtenu ou en cours"
    if c.government == "democratic" and target not in w.aggressors:
        return "une démocratie ne vise qu'un pays qui a créé de la tension"
    allowed = get(body, "allowed", [])
    if allowed and check(Ctx(w, c), allowed) is not True:
        return "bloc `allowed` du type non rempli"
    from . import specials
    return specials.tension_gate(w, attacker, "declare_war")


def days(w, attacker, target, kind="take_state", states=()):
    d = w.c.defines["NDiplomacy"]
    body = types()[kind]
    base = float(get(body, "generate_base_cost", 0))
    if get(body, "take_states") is not None:
        base += float(get(body, "generate_per_state_cost", 0)) * max(1, len(states))
    c, other = w.countries[attacker], w.countries[target]
    factor = 1 + d["WARGOAL_WORLD_TENSION_REDUCTION"] * w.tension / 100.0
    if w.is_major(target) and w.enemies(target):
        factor *= 1 + d["WARGOAL_VERSUS_MAJOR_AT_WAR_REDUCTION"]
    others = (set(c.justifying) | set(w.enemies(attacker))) - {target}
    factor *= d["WARGOAL_PER_JUSTIFY_AND_WAR_COST_FACTOR"] ** len(others)
    mine = total(w, c, "justify_war_goal_time", "justify_war_goal_when_in_major_war_time")
    extra = mine["justify_war_goal_time"] + total(w, other, "enemy_justify_war_goal_time")["enemy_justify_war_goal_time"]
    if any(w.is_major(t) for t in w.enemies(attacker)):
        extra += mine["justify_war_goal_when_in_major_war_time"]
    minimum = d["MIN_WARGOAL_JUSTIFY_COST"] / d["BASE_GENERATE_WARGOAL_DAILY_PP"]
    return int(round(max(minimum, base * factor * max(0.0, 1 + extra))))


def start(w, attacker, target, kind="take_state", states=()):
    """Number of days it will take, or None if it is refused (the reason goes to the journal)."""
    why = refusal(w, attacker, target, kind)
    if why:
        w.log(attacker, "diplomacy", "justify_refused", target, why)
        return None
    length = days(w, attacker, target, kind, states)
    w.countries[attacker].justifying[target] = dict(type=kind, states=list(states),
                                                    ready=w.date + dt.timedelta(days=length))
    w.log(attacker, "diplomacy", "justify", target, f"{kind}, {length} jours, tension {w.tension:.0f}")
    return length


def daily(w):
    cost = w.c.defines["NDiplomacy"]["BASE_GENERATE_WARGOAL_DAILY_PP"]
    for tag, c in w.countries.items():
        for target, job in list(c.justifying.items()):
            if not w.exists(tag) or not w.exists(target):
                del c.justifying[target]
                continue
            c.political_power = max(0.0, c.political_power - cost)
            if w.date < job["ready"]:
                continue
            del c.justifying[target]
            body = types()[job["type"]]
            expire = int(float(get(body, "expire", 0)))
            c.wargoals[target] = dict(justified=True, type=job["type"], states=job["states"],
                                      expires=w.date + dt.timedelta(days=expire) if expire else None)
            w.add_tension(float(get(body, "threat", 0)) * w.tension_scale(), f"{tag} justifies against {target}")
            w.log(tag, "diplomacy", "wargoal", target, job["type"])
