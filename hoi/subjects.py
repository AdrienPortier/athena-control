"""Subjects: autonomy levels, what a subject gives its overlord, freedom score, independence.

Read from the files: common/autonomous_states (level, `min_freedom_level`, `manpower_influence`, modifiers, rules,
`use_for_peace_conference_weight`, `ai_subject_wants_higher`), the NDiplomacy defines on autonomy
(RESOURCE_SENT_AUTONOMY_DAILY_FACTOR, WAR_SCORE_AUTONOMY_FACTOR, AUTONOMY_FREEDOM_FROM_CAPITULATE,
AUTONOMY_LEVEL_CHANGE_*). The factories handed to the overlord (`cic_to_overlord_factor`,
`mic_to_overlord_factor`) are already done by `industry.transferred`; nothing is duplicated here.
"""
from collections import Counter

from clausewitz import items, get

from .content import each
from .script import Ctx, check

ASSUMPTIONS = [
    "liberté : un score de 0 à 1 par satellite (`Country.freedom`, None = milieu du niveau, comme dans les sauvegardes) ; le niveau occupe la "
    "plage [`min_freedom_level`, plancher du niveau supérieur de l'échelle] ; l'échelle est celle du jeu de base "
    "(intégré 0,2, marionnette 0,4, colonie 0,6, dominion 0,8) ; un niveau propre à un DLC (Reichskommissariat...) "
    "monte vers le premier niveau de l'échelle au plancher plus haut ; indépendance à 1,0",
    "gain de liberté par jour (en points, sur une échelle de 5 000 relevée dans les sauvegardes) = (`autonomy_gain` du niveau et du pays) "
    "x (1 + `autonomy_gain_global_factor` du niveau et du pays + `subjects_autonomy_gain` du suzerain) + "
    "RESOURCE_SENT_AUTONOMY_DAILY_FACTOR x ressources envoyées, seulement quand le suzerain est en guerre (les sauvegardes ne bougent pas en paix) ; sans autre source, la liberté ne bouge pas ; "
    "ni prêt-bail, ni attachés, ni construction par le suzerain",
    "montée de niveau : quand la liberté atteint le plancher du niveau supérieur et que `ai_subject_wants_higher` "
    "(facteur + modificateurs dont le déclencheur tient) est positif ; sinon la liberté reste plafonnée à ce plancher ; "
    "le suzerain ne baisse jamais le niveau tout seul (`ai_overlord_wants_lower` non lu) ; la baisse est une action "
    "du joueur (`change_level`, coût AUTONOMY_LEVEL_CHANGE_PP_COST_BASE, délai AUTONOMY_LEVEL_CHANGE_SANCTUARY)",
    "ressources : le suzerain reçoit `extra_trade_to_overlord_factor` (au plus 1) x la production brute des "
    "États du satellite, déduite de la production extraite du satellite avant partage ; `overlord_trade_cost_factor` "
    "(réduction du prix d'achat) n'est pas simulé puisque ces ressources arrivent déjà sans achat",
    "main-d'œuvre : le suzerain dispose de `autonomy_manpower_share` x la main-d'œuvre recrutable du satellite ; "
    "troupes : les divisions d'un satellite dont le niveau a `units_deployed_to_overlord` sont commandées par le "
    "suzerain (`troops`) ; les autres restent sous le satellite",
    "appel à la guerre : un satellite dont le niveau a `can_decline_call_to_war` ne suit que si son suzerain est "
    "attaqué (même règle que la démocratie dans `factions.refuses`) ; `can_not_declare_war` interdit toute "
    "déclaration",
    "quand le suzerain capitule, la liberté de chaque satellite augmente de AUTONOMY_FREEDOM_FROM_CAPITULATE",
]

#: autonomy ladder of the base game, from the most controlled level to the least
LADDER = ("autonomy_integrated_puppet", "autonomy_puppet", "autonomy_colony", "autonomy_dominion")
SOURCE_OF_FREEDOM = 5000.0          # points of the whole ladder: the saves hold 3350 for a colony (0.6) at 0.35 of its level
RUNG = 0.2                          # one level is 1000 points

_LEVELS = {}


class Level:
    def __init__(self, body):
        self.id = get(body, "id")
        self.body = body
        self.floor = _num(get(body, "min_freedom_level"), 0.0)
        self.manpower_influence = _num(get(body, "manpower_influence"), 0.0)
        self.puppet = get(body, "is_puppet") == "yes"
        self.initial = _num(get(body, "peace_conference_initial_freedom"), None)
        self.modifier = {k: _num(v, 0.0) for k, v in items(get(body, "modifier", [])) if not isinstance(v, list)}
        self.rule = {k: v == "yes" for k, v in items(get(body, "rule", [])) if not isinstance(v, list)}

    def __repr__(self):
        return f"Level({self.id}, {self.floor})"


def _num(x, default):
    try:
        return float(x)
    except (TypeError, ValueError):
        return default


def levels():
    if not _LEVELS:
        for _, root in each("common", "autonomous_states", "*.txt"):
            for _, body in items(root, "autonomy_state"):
                if isinstance(body, list) and get(body, "id"):
                    _LEVELS[get(body, "id")] = Level(body)
    return _LEVELS


def level_of(country):
    """Level of a subject (None for a free country)."""
    return levels().get(country.autonomy) if country.overlord else None


def rule(country, name, default=False):
    lv = level_of(country)
    return lv.rule.get(name, default) if lv else default


def modifier(country, name):
    lv = level_of(country)
    return lv.modifier.get(name, 0.0) if lv else 0.0


# ------------------------------------------------------------------ the ladder and the freedom score
def ladder():
    return sorted((levels()[i] for i in LADDER if i in levels()), key=lambda lv: lv.floor)


def next_level(level):
    """The level above on the ladder, or None (then freedom 1.0 is independence)."""
    for lv in ladder():
        if lv.floor > level.floor and lv.id != level.id:
            return lv
    return None


def freedom(country):
    lv = level_of(country)
    if lv is None:
        return None
    if country.freedom is None:
        start_at(country)
    return country.freedom


def start_at(country, share=None):
    """Freedom of a new subject: `freedom_level` is the share of its level already covered, half of it by default (saves)."""
    lv = level_of(country)
    if lv is not None:
        country.freedom = lv.floor + RUNG * (0.5 if share is None else share)


def wants_higher(w, tag):
    """`ai_subject_wants_higher` of the level: factor plus the modifiers whose conditions hold."""
    country = w.countries[tag]
    lv = level_of(country)
    block = get(lv.body, "ai_subject_wants_higher", []) if lv else []
    score = _num(get(block, "factor"), 0.0)
    ctx = Ctx(w, country)
    for _, mod in items(block, "modifier"):
        add = _num(get(mod, "add"), 0.0)
        cond = [x for x in mod if x[0] not in ("add", "factor")]
        try:
            ok = check(ctx, cond) is True
        except Exception:
            ok = False
        if ok:
            score += add
    return score


def daily_gain(w, tag):
    """Freedom gained in one day (scale 0 to 1), from the level, the modifiers and the resources sent."""
    from .modifiers import total          # modifiers imports script, which imports factions, which imports this module
    country = w.countries[tag]
    lv = level_of(country)
    if lv is None:
        return 0.0
    m = total(w, country, "autonomy_gain", "autonomy_gain_global_factor")
    overlord = w.countries[country.overlord]
    mo = total(w, overlord, "subjects_autonomy_gain")
    d = w.c.defines["NDiplomacy"]
    points = lv.modifier.get("autonomy_gain", 0.0) + m["autonomy_gain"]
    factor = 1 + lv.modifier.get("autonomy_gain_global_factor", 0.0) + m["autonomy_gain_global_factor"] + mo["subjects_autonomy_gain"]
    # the resources sent count only while the overlord is at war: in eleven real saves the score of every colony that
    # ships them (Burma, Malaya, the Dutch East Indies) stands still in peace and moves by a few tenths a day in war
    sent = sum(resources_from(w, tag).values()) if w.enemies(country.overlord) else 0.0
    points = points * max(0.0, factor) + d.get("RESOURCE_SENT_AUTONOMY_DAILY_BASE", 0.0) * (1 if sent else 0) \
        + d.get("RESOURCE_SENT_AUTONOMY_DAILY_FACTOR", 0.005) * sent * max(0.0, factor)
    return points / SOURCE_OF_FREEDOM


def weekly(w):
    """Freedom moves, levels rise, free countries leave. Weekly: the day rate is multiplied by 7."""
    for tag in sorted(t for t, c in w.countries.items() if c.overlord and w.owned[t]):
        country = w.countries[tag]
        lv = level_of(country)
        if lv is None:
            continue
        f = freedom(country) + 7 * daily_gain(w, tag)
        nxt = next_level(lv)
        while nxt is not None and f >= nxt.floor:
            if wants_higher(w, tag) > 0 and _sanctuary_over(w, country):
                _set_level(w, country, nxt.id)
                lv, nxt = nxt, next_level(nxt)
            else:
                f = min(f, nxt.floor)
                break
        country.freedom = min(1.0, f)
        if country.freedom >= 1.0:
            release(w, tag)


def _sanctuary_over(w, country):
    days = w.c.defines["NDiplomacy"].get("AUTONOMY_LEVEL_CHANGE_SANCTUARY", 30)
    return country.autonomy_changed is None or (w.date - country.autonomy_changed).days >= days


def _set_level(w, country, level_id):
    old = country.autonomy
    country.autonomy = level_id
    country.autonomy_changed = w.date
    w.log(country.overlord, "diplomacy", "autonomy_level", country.tag, f"{old} -> {level_id}")


def release(w, tag):
    """The subject breaks free: independent, at peace with its former overlord."""
    country = w.countries[tag]
    overlord = country.overlord
    if not overlord:
        return
    w.set_overlord(tag, None)
    country.freedom = None
    country.autonomy_changed = None
    w.log(tag, "diplomacy", "independence", overlord, "freedom 1.0")


def change_level(w, tag, level_id, pay=True):
    """The overlord moves a subject to another level (the player's action). Costs political power."""
    country = w.countries[tag]
    overlord = w.countries.get(country.overlord) if country.overlord else None
    lv = levels().get(level_id)
    if overlord is None or lv is None or level_id == country.autonomy or not _sanctuary_over(w, country):
        return False
    cost = w.c.defines["NDiplomacy"].get("AUTONOMY_LEVEL_CHANGE_PP_COST_BASE", 50.0)
    if pay:
        if overlord.political_power < cost:
            return False
        overlord.political_power -= cost
    _set_level(w, country, level_id)
    f = freedom(country)
    country.freedom = min(1.0, max(f, lv.floor)) if f < lv.floor else min(f, _ceiling(lv))
    return True


def _ceiling(level):
    nxt = next_level(level)
    return nxt.floor if nxt else 1.0


def on_overlord_capitulation(w, overlord):
    """Subjects of a capitulated overlord gain AUTONOMY_FREEDOM_FROM_CAPITULATE; those at 1.0 break free."""
    gain = w.c.defines["NDiplomacy"].get("AUTONOMY_FREEDOM_FROM_CAPITULATE", 0.5)
    freed = []
    for tag in w.subjects(overlord):
        country = w.countries[tag]
        country.freedom = min(1.0, freedom(country) + gain)
        if country.freedom >= 1.0:
            release(w, tag)
            freed.append(tag)
    return freed


def war_score_freedom(w, tag, share):
    """A subject that earned `share` (0 to 1) of the war score gains WAR_SCORE_AUTONOMY_FACTOR x share of freedom."""
    country = w.countries[tag]
    if level_of(country) is None or share <= 0:
        return
    d = w.c.defines["NDiplomacy"]
    country.freedom = min(1.0, freedom(country) + d.get("WAR_SCORE_AUTONOMY_BASE", 0.0)
                          + d.get("WAR_SCORE_AUTONOMY_FACTOR", 0.6) * share)
    if country.freedom >= 1.0:
        release(w, tag)


# ------------------------------------------------------------------ what a subject gives its overlord
def resources_from(w, tag):
    """Raw resources this subject sends to its overlord (production of its states x `extra_trade_to_overlord_factor`)."""
    country = w.countries[tag]
    lv = level_of(country)
    if lv is None:
        return Counter()
    share = min(1.0, max(0.0, lv.modifier.get("extra_trade_to_overlord_factor", 0.0)))
    bonus = w.c.defines.get("NProduction", {}).get("INFRASTRUCTURE_RESOURCE_BONUS",
                                                   w.c.defines.get("NBuildings", {}).get(
                                                       "INFRASTRUCTURE_RESOURCE_BONUS", 0.15))
    out = Counter()
    for i in sorted(w.owned[tag] & w.controlled[tag]):
        state = w.states[i]
        for name, amount in state.resources.items():
            out[name] += share * amount * (1 + bonus * state.buildings["infrastructure"])
    return out


def resources_for(w, tag):
    """Resources the overlord `tag` receives from all its subjects (add to what it mines)."""
    out = Counter()
    for s in w.subjects(tag):
        if w.owned[s]:
            out.update(resources_from(w, s))
    return out


def manpower_share(w, tag):
    """Men the overlord `tag` can recruit among its subjects: `autonomy_manpower_share` x their men who are not under arms."""
    from .forces import in_army, recruitable
    total_men = 0.0
    for s in w.subjects(tag):
        if w.owned[s]:
            share = modifier(w.countries[s], "autonomy_manpower_share")
            if share:
                total_men += share * max(0.0, recruitable(w, w.countries[s]) - in_army(w, w.countries[s]))
    return total_men


def troops(w, tag):
    """(subject, division) the overlord `tag` commands: those of subjects whose level deploys units to the overlord."""
    out = []
    for s in w.subjects(tag):
        if rule(w.countries[s], "units_deployed_to_overlord"):
            out += [(s, d) for d in w.countries[s].divisions]
    return out


# ------------------------------------------------------------------ diplomacy rules
def can_declare_war(w, tag):
    return not rule(w.countries[tag], "can_not_declare_war")


def follows_call(w, subject, caller):
    """Does the subject follow its overlord's war? A level that can decline follows only a defensive war."""
    country = w.countries[subject]
    if not rule(country, "can_decline_call_to_war"):
        return True
    return caller not in w.aggressors


# ------------------------------------------------------------------ puppeting in a peace conference
def peace_level(w, loser, taker):
    """Level a conference gives the puppet: the one whose `use_for_peace_conference_weight` is highest."""
    best, best_weight = "autonomy_puppet", -1.0
    ctx = Ctx(w, loser, froms=(taker,))
    for ident, lv in sorted(levels().items()):
        block = get(lv.body, "use_for_peace_conference_weight", [])
        if not block:
            continue
        weight = _num(get(block, "base"), 0.0)
        for _, mod in items(block, "modifier"):
            cond = [x for x in mod if x[0] != "add"]
            try:
                ok = check(ctx, cond) is True
            except Exception:
                ok = False
            if ok:
                weight += _num(get(mod, "add"), 0.0)
        if weight > best_weight:
            best, best_weight = ident, weight
    return best


def make_puppet(w, loser, taker, level=None):
    """`loser` becomes a puppet of `taker` at the conference level; its freedom starts at the level's floor."""
    level = level or peace_level(w, loser, taker)
    w.set_overlord(loser, taker, level)
    lv = levels().get(level)
    country = w.countries[loser]
    country.freedom = lv.initial if lv and lv.initial is not None else (lv.floor if lv else None)
    country.autonomy_changed = w.date
    return level
