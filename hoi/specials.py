"""Systems peculiar to the United States and the Soviet Union, and the German road to the eastern war (lot 8.3).

Read from the files (1.20.1.0):
- common/ideologies : `modifiers` of each ideology group carry `generate_wargoal_tension`, `join_faction_tension`,
  `lend_lease_tension`, `send_volunteers_tension`, `guarantee_tension`: the world tension (0 to 1) that the country's
  government wants before it takes the action. Ideas add to them (common/ideas/usa.txt : USA_neutrality_act +0.25 /
  +0.5 / +0.5, USA_limited_intervention -0.25 / -0.35 / -0.2, USA_lend_lease_act_* lend_lease_tension -1).
- common/decisions/USA.txt : the mandate against a country needs war support > 0.4, the congress triggers
  (common/scripted_triggers/MTG_congress_scripted_triggers.txt) and, on the target, the flag USA_intervention_strikes > 2.
- common/scripted_effects/SOV_scripted_effects.txt and events/NSB_*: the paranoia and purge system is script; the
  generic interpreter already runs it (no unknown effect, events queued), so this module only reads it.
- common/national_focus/germany.txt : GER_war_with_the_ussr, and common/decisions/GER.txt : GER_barbarossa_mission.
"""
from clausewitz import items, get

from .content import each
from .script import Ctx, check

ASSUMPTIONS = [
    "tension requise : base de l'idéologie + idées et décisions (modifiers.total), jamais négative ; l'action est "
    "permise si `tension mondiale / 100` la dépasse ou l'égale. Le jeu n'en dit pas plus que le nom du modificateur",
    "les décisions des États-Unis (mandat d'intervention, grèves d'intervention) sont jouées par l'interpréteur "
    "générique ; `usa_status` ne fait que lire leurs conditions",
    "purges soviétiques : scripts NSB exécutés par l'interpréteur (variable SOV_paranoia, seuils 25 et 75 de l'état "
    "initial) ; `ussr_status` lit seulement le niveau",
    "Barbarossa : la mission GER_barbarossa_mission exige Moscou, Leningrad, Kiev et Stalingrad (États 219, 195, 202, "
    "217) tenus par l'Allemagne, un allié ou la Finlande de cooperation_with_germany",
]

ACTIONS = {
    "join_faction": "join_faction_tension",
    "lend_lease": "lend_lease_tension",
    "send_volunteers": "send_volunteers_tension",
    "guarantee": "guarantee_tension",
    "declare_war": "generate_wargoal_tension",
}
BARBAROSSA_STATES = {"MOSCOW": 219, "LENINGRAD": 195, "KIEV": 202, "STALINGRAD": 217}

_BASE = {}


def ideology_base():
    """ideology group -> {modifier: value}, from the `modifiers` and `hidden_modifier` blocks of the groups."""
    if not _BASE:
        for _, root in each("common", "ideologies", "*.txt"):
            for _, block in items(root, "ideologies"):
                for group, body in items(block):
                    if not isinstance(body, list):
                        continue
                    mods = _BASE.setdefault(group, {})
                    for _, mblock in items(body, "modifiers"):
                        for k, v in items(mblock):
                            if isinstance(v, list) and k == "hidden_modifier":
                                for hk, hv in items(v):
                                    mods[hk] = mods.get(hk, 0.0) + _num(hv)
                            else:
                                mods[k] = mods.get(k, 0.0) + _num(v)
    return _BASE


def _num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return 0.0


def required_tension(w, tag, action):
    """World tension, 0 to 1, the government of `tag` wants before `action` (see ACTIONS)."""
    from . import modifiers
    name = ACTIONS[action]
    c = w.countries[tag]
    base = ideology_base().get(c.government, {}).get(name, 0.0)
    return max(0.0, base + modifiers.total(w, c, name)[name])


def tension_gate(w, tag, action):
    """None if `tag` may take `action` at the current world tension, else the reason."""
    need = required_tension(w, tag, action)
    if w.tension / 100.0 + 1e-9 >= need:
        return None
    return f"tension mondiale {w.tension / 100:.2f} < {need:.2f} requise pour {action}"


# ---------------------------------------------------------------------------------------------------- United States
def usa_status(w, target=None):
    """What stands between the US and a war: the tension gates, the congress, the strikes against `target`."""
    c = w.countries.get("USA")
    if c is None or not w.exists("USA"):
        return None
    ctx = Ctx(w, c)
    out = dict(
        government=c.government,
        laws=sorted(i for i in c.ideas if i.startswith(("USA_neutrality", "USA_limited", "USA_lend_lease"))),
        required={a: round(required_tension(w, "USA", a), 3) for a in ACTIONS},
        tension=round(w.tension / 100.0, 3),
        war_support=round(c.war_support, 3),
    )
    out["congress"] = {n: check(ctx, [(n, "=", "yes")]) for n in
                       ("congress_low_support_trigger", "congress_medium_support_trigger", "congress_high_support_trigger")}
    if target and target in w.countries:
        strikes = w.countries[target].flags.get("USA_intervention_strikes", 0)
        strikes = strikes if isinstance(strikes, (int, float)) and not isinstance(strikes, bool) else int(bool(strikes))
        out["strikes"] = strikes
        needed = ("low" if target in w.aggressors else "medium" if w.has_war(target) else "high")
        out["congress_needed"] = needed
        out["mandate_possible"] = bool(
            strikes > 2 and c.war_support > 0.4 and out["congress"][f"congress_{needed}_support_trigger"] is True
            and not w.at_war("USA", target))
    return out


# ---------------------------------------------------------------------------------------------------- Soviet Union
def paranoia(w):
    c = w.countries.get("SOV")
    if c is None:
        return None
    v = c.variables
    value = float(v.get("SOV_paranoia", 0.0))
    low, high = float(v.get("SOV_paranoia_lower_threshold", 25.0)), float(v.get("SOV_paranoia_higher_threshold", 75.0))
    return dict(value=value, level="high" if value >= high else "medium" if value >= low else "low")


def ussr_status(w):
    c = w.countries.get("SOV")
    if c is None or not w.exists("SOV"):
        return None
    return dict(paranoia=paranoia(w), active=bool(c.flags.get("SOV_paranoia_system_active_flag")),
                at_war_with=sorted(w.enemies("SOV")), politicised_army="SOV_politicized_military" in c.ideas,
                laws=sorted(i for i in c.ideas if w.c.ideas.get(i, (None,))[0] in ("economy", "mobilization_laws", "trade_laws")))


# ---------------------------------------------------------------------------------------------------- Germany v. USSR
def chain_to_ussr(w, tag="GER", goal="GER_war_with_the_ussr"):
    """Focuses still to complete before `goal` (prerequisites, one per group, the cheapest), in order, with the days."""
    from . import focus as focuses
    c = w.countries[tag]
    focs = w.c.trees.get(c.tree, {}).get("focuses", {})
    if goal not in focs:
        return None
    order, seen = [], set()

    def visit(name):
        if name in seen or name in c.done:
            return
        seen.add(name)
        for group in focuses.groups(focs[name], "prerequisite"):
            if group and not any(x in c.done for x in group):
                visit(min(group, key=lambda x: float(get(focs[x], "cost", "10") or 10) if x in focs else 99))
        order.append(name)

    visit(goal)
    days = sum(focuses.duration(w, c, n) for n in order if n in focs)
    return order, days


def barbarossa_ready(w, tag="GER"):
    """States of Moscow, Leningrad, Kiev and Stalingrad not yet held by `tag`, an ally or the German-aligned Finland."""
    held = {tag} | w.allies(tag) | set(w.subjects(tag))
    fin = w.countries.get("FIN")
    if fin is not None and "FIN_cooperation_with_germany" in fin.done:
        held.add("FIN")
    return [n for n, i in BARBAROSSA_STATES.items() if w.states[i].controller not in held]


def germany_ussr(w, tag="GER"):
    """Where Germany stands against `war_with_the_ussr`: chain, availability, wargoal, mission."""
    c = w.countries[tag]
    chain = chain_to_ussr(w, tag)
    focs = w.c.trees.get(c.tree, {}).get("focuses", {})
    body = focs.get("GER_war_with_the_ussr")
    excluded = [x for k, v in items(body or []) if k == "mutually_exclusive" for _, x in items(v, "focus") if x in c.done]
    return dict(done="GER_war_with_the_ussr" in c.done, chain=None if chain is None else chain[0],
                days=None if chain is None else round(chain[1], 1), blocked_by=excluded,
                is_subject=bool(c.overlord), wargoal="SOV" in c.wargoals, at_war=w.at_war(tag, "SOV"),
                missing_for_mission=barbarossa_ready(w, tag))
