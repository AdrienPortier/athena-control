"""Factions: who may join, who may declare, who calls whom into a war.

Read from the files: the faction templates and rules (common/factions), the call and join desires (NAI
defines) and the AI strategies `alliance`, `dont_join_wars_with`, `diplo_action_desire` and
`diplo_action_acceptance`. How the engine combines them is in ASSUMPTIONS.
"""
from clausewitz import items, get, values

from .content import named
from .script import Ctx, check, tag_of
from . import subjects

ASSUMPTIONS = [
    "factions : les règles d'entrée valent pour les demandes et invitations, pas pour les effets des scripts "
    "(focus, événements), qui les ignorent comme le dit la documentation du dossier",
    "appel à la guerre : entre membres d'une même faction, revu chaque semaine ; désir = bases des défines "
    "`CALL_ALLY_*` + stratégies, appel à partir de `DIPLOMATIC_ACTION_PROPOSE_SCORE` ; la part « guerre perdue » "
    "des défines n'est pas calculée",
    "l'allié appelé accepte, sauf stratégie `dont_join_wars_with` ou acceptation négative ; un membre peut aussi "
    "demander de lui-même à entrer, avec les défines `JOIN_ALLY_*`",
    "une démocratie ne suit pas la guerre offensive d'un allié, sauf contre un pays qui a lui-même créé de la "
    "tension",
    "la paix d'un pays vaut pour ses satellites ; on n'est pas rappelé contre un pays avec qui on a fait la paix, "
    "ni contre un pays capitulé",
    "un pays qui devient satellite quitte sa faction et entre dans celle de son suzerain",
    "satellites : le niveau d'autonomie interdit de déclarer la guerre (`can_not_declare_war`) ; un satellite qui "
    "peut refuser l'appel (`can_decline_call_to_war`) ne suit que les guerres défensives de son suzerain "
    "(hoi/subjects.py)",
    "une IA n'invite dans sa faction que si les deux pays ont une stratégie `alliance` d'au moins ce même seuil "
    "et que les règles d'entrée l'acceptent ; elle ne crée pas de faction ainsi",
]

_RULES, _TEMPLATES = {}, {}


def rules():
    if not _RULES:
        _RULES.update(named(("common", "factions", "rules", "*.txt")))
    return _RULES


def templates():
    if not _TEMPLATES:
        _TEMPLATES.update(named(("common", "factions", "templates", "*.txt")))
    return _TEMPLATES


def default_rules(template):
    body = templates().get(template)
    return [] if body is None else list(values(get(body, "default_rules", [])))


def broken_rule(w, faction, kind, scope, other):
    """Name of the first rule of this type the faction has and whose trigger fails, or None."""
    for name in faction.rules:
        body = rules().get(name)
        if body is None or get(body, "type") != kind:
            continue
        trigger = get(body, "trigger")
        # a condition that cannot be evaluated blocks, as everywhere in the simulator
        if trigger and check(Ctx(w, scope, froms=(other,)), trigger) is not True:
            return name
    return None


def join_refusal(w, tag, leader):
    """Why `tag` may not ask to join (or be invited into) the faction of `leader`, or None."""
    faction = w.faction_of(leader)
    if faction is None:
        return "pas de faction"
    c = w.countries[tag]
    if c.faction:
        return "déjà dans une faction"
    for who in (tag, faction.leader):
        if check(Ctx(w, w.countries[who]), [("has_rule", "=", "can_join_factions")]) is not True:
            return "can_join_factions"
    if any(w.at_war(tag, m) for m in faction.members):
        return "en guerre avec un membre"
    return broken_rule(w, faction, "joining_rules", c, faction.leader)


def may_declare(w, attacker, target):
    if not subjects.can_declare_war(w, attacker):
        return False
    faction = w.faction_of(attacker)
    return faction is None or broken_rule(w, faction, "war_declaration_rules", w.countries[attacker], target) is None


def _diplo(ai, country, kind, action, other):
    return ai.strategy_values(country, f"{kind}:{action}").get(other, 0.0)


def refuses(ai, joiner, caller, enemy):
    """Strategy that keeps `joiner` out of this war of `caller`, or None."""
    country = ai.w.countries[joiner]
    if (country.government == "democratic" and caller in ai.w.aggressors and enemy not in ai.w.aggressors):
        return "démocratie, guerre offensive"
    for kind, action in (("diplo_action_acceptance", "call_allies"), ("diplo_action_desire", "join_allies")):
        if _diplo(ai, country, kind, action, caller) < 0:
            return f"{kind} {action}"
    if (caller, enemy) in ai.dont_join(country) or (caller, None) in ai.dont_join(country):
        return "dont_join_wars_with"
    return None


def _strength(w, tags):
    return (sum(w.factories(t) for t in tags), sum(len(w.countries[t].divisions) for t in tags))


def desire(w, ai, caller, joiner, joining=False):
    """Desire of `caller` to call `joiner` (or, `joining`, of `joiner` to join `caller`)."""
    d = w.c.defines["NAI"]
    who = w.countries[joiner if joining else caller]
    head = "JOIN_ALLY" if joining else "CALL_ALLY"
    ideology = {"democratic": "DEMOCRATIC", "neutrality": "NEUTRAL", "fascism": "FASCIST",
                "communism": "COMMUNIST"}.get(who.government)
    score = d[f"{head}_BASE_DESIRE"] + (d[f"{head}_{ideology}_DESIRE"] if ideology else 0)
    if not joining:
        if w.countries[joiner].overlord == caller:
            score += d["CALL_ALLY_OVERLORD_INVITE_PUPPET"]
        enemies = w.enemies(caller)
        if enemies & w.neighbours(joiner):
            score += d["CALL_ALLY_JOINER_HAS_ENEMY_NEIGHBOR"]
        months = max(((w.date - w.war_dates[frozenset((caller, e))]).days for e in enemies), default=0) / 30
        score += d["CALL_ALLY_WAR_LENGTH_NR_MONTHS"] * int(months)
        mine, theirs = _strength(w, [caller]), _strength(w, enemies)
        for kind, a, b in zip(("INDUSTRY", "ARMY"), mine, theirs):
            threshold = d[f"CALL_ALLY_RELATIVE_{kind}_STRENGTH_THRESHOLD"]
            ratio = a / b if b else threshold
            if ratio < threshold:
                score += d[f"CALL_ALLY_RELATIVE_{kind}_STRENGTH_MAX"] * (1 - ratio / threshold)
    action = "join_allies" if joining else "call_allies"
    return score + _diplo(ai, who, "diplo_action_desire", action, caller if joining else joiner)


def call(w, caller, joiner, cause="appel", enemies=None):
    """`joiner` enters the wars of `caller` (only against `enemies` if given). Returns the enemies taken on."""
    taken = []
    for enemy in sorted(w.enemies(caller)) if enemies is None else enemies:
        if enemy == joiner or w.at_war(joiner, enemy) or enemy in w.allies(joiner):
            continue
        offensive = caller in w.aggressors
        for side in [joiner] + [s for s in w.subjects(joiner) if subjects.follows_call(w, s, caller)]:
            w.add_war(side, enemy, cause=f"{cause} {caller}")
        if offensive and w.at_war(joiner, enemy):
            w.aggressors.add(joiner)
        taken.append(enemy)
    return taken


def weekly(w, ai, humans=()):
    """Calls to arms and requests to join inside each faction. `humans` decide for themselves."""
    threshold = w.c.defines["NAI"]["DIPLOMATIC_ACTION_PROPOSE_SCORE"]
    for faction in list(w.factions.values()):
        for caller in list(faction.members):
            if not w.exists(caller) or not w.enemies(caller):
                continue
            for joiner in list(faction.members):
                other = w.countries[joiner]
                if (joiner == caller or joiner in humans or not w.exists(joiner) or other.capitulated
                        or w.at_war(joiner, caller)):
                    continue
                missing = [e for e in sorted(w.enemies(caller)) if e != joiner and not w.at_war(joiner, e)
                           and e not in w.allies(joiner) and not w.countries[e].capitulated
                           and frozenset((joiner, e)) not in w.peaces and refuses(ai, joiner, caller, e) is None]
                if not missing:
                    continue
                asked = None
                if caller not in humans and broken_rule(w, faction, "call_to_war_rules",
                                                        w.countries[caller], joiner) is None:
                    score = desire(w, ai, caller, joiner)
                    if score >= threshold:
                        asked = ("appel", score)
                if asked is None:
                    score = desire(w, ai, caller, joiner, joining=True)
                    if score >= threshold:
                        asked = ("demande", score)
                if asked:
                    taken = call(w, caller, joiner, cause=asked[0], enemies=missing)
                    if taken:
                        w.log(caller, "diplomacy", "call_to_war", joiner,
                              f"{asked[0]}, désir {asked[1]:.0f}, contre {' '.join(taken)}")


def invitations(w, ai):
    """Monthly: mutual `alliance` strategies bring a country into an existing faction."""
    threshold = w.c.defines["NAI"]["DIPLOMATIC_ACTION_PROPOSE_SCORE"]
    for faction in list(w.factions.values()):
        leader = w.countries[faction.leader]
        if not w.exists(faction.leader):
            continue
        for tag, value in sorted(ai.strategy_values(leader, "alliance").items()):
            tag = tag_of(Ctx(w, leader), tag)
            if value < threshold or not tag or not w.exists(tag) or w.countries[tag].overlord:
                continue
            back = ai.strategy_values(w.countries[tag], "alliance")
            if max((back.get(m, 0.0) for m in faction.members), default=0.0) < threshold:
                continue
            if join_refusal(w, tag, faction.leader) is None:
                w.log(tag, "diplomacy", "invitation", faction.leader, f"alliance {value:.0f}")
                w.join_faction(tag, faction.leader)
