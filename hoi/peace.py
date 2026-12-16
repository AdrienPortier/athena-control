"""The end of a war: the peace conference held when a country capitulates.

Read from the files: the NDiplomacy defines on the conference (PEACE_SCORE_SCALE_FACTOR, PEACE_SCORE_DISTRIBUTION,
PEACE_SCORE_RESET_*, PEACE_COST_FACTOR_*, BASE_PEACE_*, PEACE_CONTEST_REFUND_FACTOR, stackable costs and lengths),
the cost multipliers of common/peace_conference/cost_modifiers/00_generic_peace.txt (by name), the autonomy levels
(`hoi.subjects`) and the NCountry defines of governments in exile (GIE_*). What the engine computes and the files do not
give (value of a state, who bids on what) is in ASSUMPTIONS.
"""
import re
from collections import Counter

import gamedata as g
from clausewitz import items, get

from .content import each
from .script import Ctx, check
from . import subjects

ASSUMPTIONS = [
    "valeur d'un État = 10 + 2 x points de victoire + 4 x usines (civiles, militaires, chantiers) ; le jeu ne donne "
    "pas la formule, seuls les rapports comptent car la réserve de points est PEACE_SCORE_SCALE_FACTOR x la valeur "
    "totale du perdant",
    "points de guerre : chaque vainqueur reçoit la part de la valeur des États qu'il tient (points de victoire tenus "
    "au moment de la capitulation, le titulaire de la capitale compte CAPITAL_CAPITULATE_BONUS_SCORE_MUL fois) ; un "
    "satellite vainqueur transmet à son suzerain la part `peace_score_ratio_transferred_to_overlord` de son niveau "
    "et gagne de la liberté (WAR_SCORE_AUTONOMY_FACTOR) ; un vainqueur sous PEACE_SCORE_RESET_LOW_SCORE_THRESHOLD "
    "donne tout aux autres (sauf si aucun n'atteint PEACE_SCORE_RESET_LOW_SCORE_MINIMUM_FOR_RECEIVER) ; la part "
    "transmise au chef de faction n'est pas lue (règle de partie), ni l'influence de faction",
    "coût d'une action = valeur x base (prise d'États 1, marionnette BASE_PEACE_PUPPET_FACTOR %, libération "
    "BASE_PEACE_LIBERATE_FACTOR %, changement de gouvernement BASE_PEACE_FORCE_GOVERNMENT_COST) x les "
    "multiplicateurs du fichier générique dont le déclencheur est traduit en Python (cœur, revendication, occupation "
    "avec conformité, idéologie du négociateur, cœur d'un allié majeur, guerre défensive, État appartenant à un "
    "autre) ; les fichiers par pays (ENG_peace...), les modificateurs de faction et les modificateurs d'événements "
    "ne sont pas lus",
    "enchères : cinq tours (PEACE_SCORE_DISTRIBUTION), à chaque tour chaque vainqueur reçoit sa part, puis mise à "
    "tour de rôle sur l'unité la plus prioritaire qu'il peut payer (cœur, tenu, revendiqué, voisin ; le vainqueur "
    "principal prend aussi le reste) ; une enchère disputée est gagnée par le plus de points restants puis le plus "
    "d'usines, et le prix du perdant est remboursé (PEACE_CONTEST_REFUND_FACTOR) ; un joueur contre une IA gagne "
    "avec la probabilité 1 - PEACE_BID_FOLD_AGAINST_PLAYER_CHANCE ; le coût qui augmente avec les tours sans "
    "enchère rivale n'est pas simulé ; l'influence (distance) n'est pas simulée",
    "libération : un État qui n'est pas un cœur du perdant mais d'un pays qui n'existe plus, que le preneur ne tient "
    "pas en cœur, est libéré quand la libération coûte moins que la prise (démocraties surtout) ; le pays libéré "
    "garde son gouvernement par défaut ; `is_unlikely_country_tag` n'est pas dans les fichiers : le coût "
    "`dormant_national_identity` s'applique aux pays sans capitale",
    "ce que personne n'a pris reste au perdant ; le vainqueur qui peut le payer et a la règle `can_puppet` en fait "
    "une marionnette (niveau par `use_for_peace_conference_weight`) ; sinon il peut y imposer son gouvernement ; le "
    "reste des points achète la démilitarisation (+ PEACE_COST_FACTOR_STACK_DEMILITARIZED_ZONE) des États tenus ; "
    "démilitarisation, droits sur les ressources, réparations et démantèlement de l'industrie ne durent que "
    "PEACE_TIMED_EFFECT_LENGTH_* jours ; seule la démilitarisation est jouée",
    "le perdant qui garde des États reprend le contrôle de ses États et redevient actif (capitulated = False) ; "
    "celui qui n'en garde aucun disparaît : son gouvernement s'exile chez un allié encore actif, légitimité = "
    "GIE_CAPITULATION_LEGITIMACY_WARSCORE_FACTOR x (part d'usines du perdant dans la guerre, en %) + "
    "GIE_CAPITULATION_LEGITIMACY_WARLENGTH_FACTOR x semaines de guerre, au plus GIE_MAX_LEGITIMACY",
]

GENERIC = ("common", "peace_conference", "cost_modifiers", "00_generic_peace.txt")
_MULT = {}
_TABLES = {}
FALLBACK = {"PEACE_SCORE_DISTRIBUTION": [0.2] * 5, "PEACE_CONTEST_REFUND_FACTOR": [1.0, 0.92, 0.84, 0.76],
            "PEACE_COST_FACTOR_COMPLIANCE_STEPS": [0, 1.0, 30, 0.9, 70, 0.8]}


def mult(name):
    """`cost_multiplier` of a modifier of the generic file."""
    if not _MULT:
        for _, root in each(*GENERIC):
            for _, body in items(root, "peace_action_modifiers"):
                for k, v in items(body):
                    if isinstance(v, list) and get(v, "cost_multiplier") is not None:
                        _MULT[k] = float(get(v, "cost_multiplier"))
    return _MULT.get(name, 1.0)


def table(name):
    """A table of the defines (`NAME = { 1, 2, 3 }`), which the loader of the defines does not parse."""
    if name not in _TABLES:
        with open(g.path("common", "defines", "00_defines.lua"), encoding="utf-8", errors="replace") as f:
            text = f.read()
        m = re.search(r"\b%s\s*=\s*\{([^{}]*)\}" % re.escape(name), text)
        nums = [float(x) for x in re.findall(r"(?<![\w.])-?\d+(?:\.\d+)?", re.sub(r"--[^\n]*", "", m.group(1)))] if m else []
        _TABLES[name] = nums or FALLBACK[name]
    return _TABLES[name]


def define(w, name, default=0.0):
    return w.c.defines["NDiplomacy"].get(name, default)


# ------------------------------------------------------------------ what a state is worth, who holds it
def value(w, i):
    s = w.states[i]
    return 10.0 + 2.0 * sum(s.victory_points.values()) + 4.0 * sum(s.buildings[k] for k in ("industrial_complex", "arms_factory", "dockyard"))


def contributions(w, loser, ctrl=None):
    """War score of each country that holds states of the loser: {"score": tag -> points, "held": state -> holder}.

    `ctrl` is the map province -> holder of the war engine (call before the capitulation changes controllers)."""
    ctrl = ctrl or {}
    score, held = Counter(), {}
    bonus = define(w, "CAPITAL_CAPITULATE_BONUS_SCORE_MUL", 1.5)
    capital = w.countries[loser].capital
    for i in sorted(w.owned[loser]):
        s = w.states[i]
        shares = Counter()
        for p, v in s.victory_points.items():
            holder = ctrl.get(p) or s.controller
            if holder and holder != loser and w.at_war(loser, holder):
                shares[holder] += v
        if not shares and s.controller and s.controller != loser and (w.at_war(loser, s.controller)):
            shares[s.controller] = 1.0
        if not shares:
            continue
        whole = sum(shares.values())
        for holder, v in shares.items():
            score[holder] += value(w, i) * v / whole * (bonus if i == capital else 1.0)
        held[i] = sorted(shares.items(), key=lambda x: (-x[1], x[0]))[0][0]
    return dict(score=score, held=held)


# ------------------------------------------------------------------ costs
def _compliance_factor(w, i, taker):
    rec = w.occupied.get(i)
    if not rec or rec.get("by") != taker or rec.get("com", 0.0) <= 0:
        return 1.0
    steps = table("PEACE_COST_FACTOR_COMPLIANCE_STEPS")
    factor = 1.0
    for level, f in zip(steps[0::2], steps[1::2]):
        if rec["com"] >= level:
            factor = f
    return factor * mult("generic_occupies_state")


def take_cost(w, loser, taker, i, held):
    """Cost of taking state `i` for `taker` (the negotiator is the taker itself)."""
    country = w.countries[taker]
    s = w.states[i]
    m = 1.0
    core = taker in s.cores
    puppet = country.overlord is not None
    if core:
        m *= mult("generic_is_core_of_puppet" if puppet else "generic_is_core")
        if loser not in s.cores:
            m *= mult("generic_is_not_losers_core")
    elif taker in s.claims and not puppet:
        m *= mult("generic_has_claim")
    if held.get(i) == taker:
        m *= _compliance_factor(w, i, taker)
    gov = country.government
    if gov == "fascism":
        m *= mult("fascism_take_state")
    elif gov == "communism":
        m *= mult("communism_take_state")
    elif gov == "democratic" and not core:
        m *= mult("democracy_take_state")
    if any(t != taker and w.exists(t) and w.is_major(t) and w.countries[t].overlord is None and w.at_war(t, loser)
           for t in s.cores):
        m *= mult("generic_major_participant_has_core")
    if taker not in w.aggressors:
        m *= mult("defensive_war_take_state")
    if any(t != taker and w.exists(t) and t != loser for t in s.cores):
        m *= mult("belonged_to_someone_else")
    return value(w, i) * m


def liberate_candidates(w, loser, i, victors):
    if loser in w.states[i].cores:
        return []                           # the loser's own core is never liberated (ASSUMED)
    return sorted(t for t in w.states[i].cores
                  if t != loser and t not in victors and not w.exists(t) and t in w.countries)


def liberate_cost(w, taker, tag, ids, held):
    country = w.countries[taker]
    m = define(w, "BASE_PEACE_LIBERATE_FACTOR", 100.0) / 100.0
    gov = country.government
    if gov == "fascism":
        m *= mult("fascism_liberate")
    elif gov == "communism":
        m *= mult("communism_liberate")
    elif gov == "democratic" and w.countries[tag].government == "democratic":
        m *= mult("democracy_liberate")
    if not w.countries[tag].capital:
        m *= mult("dormant_national_identity")
    if taker not in w.aggressors:
        m *= mult("defensive_war_liberate")
    return sum(value(w, i) for i in ids) * m


def puppet_cost(w, taker, ids, held):
    country = w.countries[taker]
    m = define(w, "BASE_PEACE_PUPPET_FACTOR", 100.0) / 100.0
    gov = country.government
    m *= {"fascism": mult("fascism_puppet"), "communism": mult("communism_puppet"),
          "democratic": mult("democracy_puppet")}.get(gov, 1.0)
    ids = list(ids)
    if ids and sum(1 for i in ids if held.get(i) == taker) * 2 >= len(ids):
        m *= mult("generic_occupies_state")
    return sum(value(w, i) for i in ids) * m


def force_government_cost(w, taker, loser):
    m = define(w, "BASE_PEACE_FORCE_GOVERNMENT_COST", 100.0)
    a, b = w.countries[taker].government, w.countries[loser].government
    if a == "democratic" and b in ("fascism", "communism"):
        m *= mult("democracy_force_government_on_evil_" + b)
    return m


# ------------------------------------------------------------------ the conference
def _priority(w, taker, i, held, rim):
    s = w.states[i]
    if taker in s.cores:
        return 3
    if held.get(i) == taker:
        return 2
    if taker in s.claims:
        return 1
    return 0.5 if i in rim.get(taker, ()) else 0


def _scores(w, loser, victors, shares):
    """Normalised war score of each victor after the transfers to overlords and the low-score reset."""
    raw = Counter({v: max(0.0, float(shares.get(v, 0.0))) for v in victors})
    if not sum(raw.values()):
        raw[victors[0]] = 1.0
    for v in sorted(raw):
        lv = subjects.level_of(w.countries[v]) if w.countries[v].overlord else None
        if lv:
            ratio = lv.modifier.get("peace_score_ratio_transferred_to_overlord", 0.0)
            over = w.countries[v].overlord
            if over in raw:
                moved = raw[v] * ratio
                raw[v] -= moved
                raw[over] += moved
    total = sum(raw.values())
    frac = {v: raw[v] / total for v in raw}
    low = define(w, "PEACE_SCORE_RESET_LOW_SCORE_THRESHOLD", 0.05)
    minimum = define(w, "PEACE_SCORE_RESET_LOW_SCORE_MINIMUM_FOR_RECEIVER", 0.1)
    if max(frac.values()) >= minimum:
        kept = {v: f for v, f in frac.items() if f >= low}
        if kept and len(kept) < len(frac):
            s = sum(kept.values())
            frac = {v: kept[v] / s for v in kept}
    return frac


def _rim(w, loser, victors):
    """States of the loser (tag or iterable of state ids) next to the states each victor owns."""
    target = w.owned[loser] if isinstance(loser, str) else loser
    out = {}
    for v in victors:
        mine = w.owned[v] | w.controlled[v]
        out[v] = {i for i in target
                  if any(j in mine for j in w.c.state_neighbours.get(i, ()))}
    return out


def _empty_result(loser):
    return dict(loser=loser, taken={}, liberated={}, puppet=None, government=None, demilitarized=[], exile=None,
                score={}, unspent={}, freed=[])


def _dedupe(seq):
    seen = set()
    out = []
    for item in seq:
        if item not in seen:
            seen.add(item)
            out.append(item)
    return out


def _run_conference(w, losers, victors, shares, held, single=False):
    """Run one unified peace conference over `losers` for `victors`."""
    losers_set = set(losers)
    state_loser = {i: l for l in losers for i in sorted(w.owned[l])}
    states = sorted(state_loser)
    results = {l: _empty_result(l) for l in losers}
    if not victors or not states:
        if not single:
            for l in losers:
                for v in victors:
                    if w.at_war(l, v):
                        w.end_war(l, v)
        return results
    if held:
        held = dict(held)
    else:
        held = {i: w.states[i].controller for i in states
                if w.states[i].controller is not None and w.states[i].controller not in losers_set}
    shares = shares or {}
    frac = _scores(w, losers[0], victors, shares)
    winners = [v for v in victors if v in frac] + sorted(v for v in frac if v not in victors)
    main = winners[0]
    factories_before = {t: _industry(w, t) for t in losers + winners}
    war_starts = {l: min([w.war_dates.get(frozenset((l, v)), w.date) for v in victors] or [w.date]) for l in losers}
    pool = define(w, "PEACE_SCORE_SCALE_FACTOR", 1.35) * sum(value(w, i) for i in states)
    score = {v: 0.0 for v in winners}
    for l in losers:
        results[l]["score"] = {v: round(pool * frac[v], 2) for v in winners}
    distribution = table("PEACE_SCORE_DISTRIBUTION")
    refund = table("PEACE_CONTEST_REFUND_FACTOR")
    contested = define(w, "PEACE_COST_FACTOR_CONTESTED_BID", 1.2)
    fold = w.c.defines.get("NAI", {}).get("PEACE_BID_FOLD_AGAINST_PLAYER_CHANCE", 0.5)
    player = w.settings.player
    rim = _rim(w, states, winners)
    free = set(states)
    fights = Counter()                     # unit -> times contested
    memo = {}
    excluded_liberate = winners if single else list(dict.fromkeys(winners + losers))

    def cost_of(v, i):
        if (v, i) not in memo:
            memo[v, i] = take_cost(w, state_loser[i], v, i, held)
        return memo[v, i]

    def units(v):
        """(priority, cost, unit) of everything `v` may still take, best first."""
        out = []
        by_tag = {}
        for i in sorted(free):
            p = _priority(w, v, i, held, rim)
            if v != main and p < 1:
                continue
            take = cost_of(v, i)
            tags = liberate_candidates(w, state_loser[i], i, excluded_liberate) if v not in w.states[i].cores else []
            if tags:
                tag = sorted(tags, key=lambda t: (-sum(1 for j in states if t in w.states[j].cores), t))[0]
                by_tag.setdefault(tag, []).append((i, p, take))
                continue
            out.append((-p, take, ("take", i)))
        for tag, rows in sorted(by_tag.items()):
            ids = [i for i, _, _ in rows]
            lib = liberate_cost(w, v, tag, ids, held)
            take = sum(t for _, _, t in rows)
            p = max(p for _, p, _ in rows)
            if lib < take:
                out.append((-p, lib, ("liberate", tag, tuple(ids))))
            else:
                out += [(-q, t, ("take", i)) for i, q, t in rows]
        return sorted(out, key=lambda x: (x[0], x[1], str(x[2])))

    for turn in range(len(distribution)):
        for v in winners:
            score[v] += pool * frac[v] * distribution[turn]
        for _ in range(1000):
            bids = {}
            for v in winners:
                for _, cost, unit in units(v):
                    price = cost * contested ** min(fights[unit], 15)
                    if price <= score[v] + 1e-9:
                        bids.setdefault(unit, []).append((v, price))
                        break
            if not bids:
                break
            placed = False
            for unit in sorted(bids, key=str):
                rows = [(v, p) for v, p in bids[unit] if unit_free(unit, free)]
                if not rows:
                    continue
                if len(rows) > 1:
                    fights[unit] += 1
                    win = _winner(w, rows, score, factories_before, player, fold)
                    # the losers' bids are refunded, minus what the refund factor keeps
                    keep = 1.0 - refund[min(fights[unit] - 1, len(refund) - 1)]
                    for v, p in rows:
                        if v != win:
                            score[v] -= p * keep
                    rows = [(v, p) for v, p in rows if v == win]
                v, price = rows[0]
                if price > score[v] + 1e-9:
                    continue
                score[v] -= price
                _apply(w, state_loser, v, unit, free, results, held)
                placed = True
            if not placed and not any(len(r) > 1 for r in bids.values()):
                break
    for l in losers:
        rump = sorted(i for i in free if state_loser[i] == l)
        if rump:
            _rump(w, l, winners, main, score, rump, held, results[l], shares)
    unspent = {v: round(score[v], 2) for v in winners}
    for v in winners:
        if w.countries[v].overlord:
            subjects.war_score_freedom(w, v, frac.get(v, 0.0))
    for l in losers:
        results[l]["unspent"] = dict(unspent)
        _settle(w, l, winners, main, results[l], factories_before, war_starts[l], frac,
                all_losers=losers_set, all_victors=set(winners if single else victors), freedom_done=True)
    return results


def conference(w, loser, victors, shares=None, held=None):
    """Share the states of `loser` among `victors` (the first is the main victor), deterministically.

    `shares` is {victor: war score}; `held` is {state: holder} at the capitulation (default: the controller).
    Returns a dict: taken, liberated, puppet, government, demilitarized, exile, score, unspent."""
    victors = [v for i, v in enumerate(victors) if v != loser and w.exists(v) and v not in victors[:i]]
    return _run_conference(w, [loser], victors, shares, held, single=True)[loser]


def _aggregate_contributions(w, losers, contributions):
    """Build combined (shares, held) across `losers` from None, a merged dict, per-loser dicts, or a score map."""
    losers_set = set(losers)
    if contributions is None:
        scores, held = Counter(), {}
        for l in losers:
            c = contributions_of(w, l)
            scores.update(c["score"])
            held.update(c["held"])
        return dict(scores), held
    if "score" in contributions or "held" in contributions:
        return dict(contributions.get("score", {})), contributions.get("held")
    if any(k in losers_set and isinstance(v, dict) for k, v in contributions.items()):
        scores, held = Counter(), {}
        for l in losers:
            c = contributions.get(l)
            if not c:
                continue
            if "score" in c or "held" in c:
                scores.update(c.get("score", {}))
                held.update(c.get("held", {}))
            else:
                scores.update(c)
        return dict(scores), (held or None)
    return dict(contributions), None


contributions_of = contributions


def global_peace_conference(w, losers, winners, contributions=None):
    """Settle a defeated coalition (`losers`) together in one conference for `winners`.

    Aggregates scores and held states across all `losers` so `winners` bid across the whole coalition,
    settling ownership, subjects, exiles, and ending wars cleanly. Returns `{loser_tag: conference_result}`."""
    losers = _dedupe(l for l in losers if l in w.countries)
    if not losers:
        return {}
    losers_set = set(losers)
    victors = _dedupe(v for v in winners if v not in losers_set and w.exists(v))
    shares, held = _aggregate_contributions(w, losers, contributions)
    return _run_conference(w, losers, victors, shares, held, single=False)


def faction_defeated(w, tag):
    """Return True if all major members of `tag`'s faction have capitulated (or no longer exist)."""
    if tag not in w.countries:
        return False
    faction = w.faction_of(tag)
    if faction is None:
        return bool(w.countries[tag].capitulated or not w.exists(tag))
    minimum = w.c.defines.get("NCountry", {}).get("MAJOR_MIN_FACTORIES", 35)
    majors = [m for m in faction.members
              if w.countries[m].major or w.is_major(m) or _industry(w, m) >= minimum]
    if not majors:
        majors = [faction.leader] if faction.leader in faction.members else list(faction.members)
    return bool(majors) and all(w.countries[m].capitulated or not w.exists(m) for m in majors)


def _industry(w, tag):
    """Factories of the states a country owns, whoever controls them."""
    return sum(w.states[i].buildings[k] for i in w.owned[tag] for k in ("industrial_complex", "arms_factory", "dockyard"))


def unit_free(unit, free):
    return all(i in free for i in ((unit[1],) if unit[0] == "take" else unit[2]))


def _winner(w, rows, score, factories, player, fold):
    contenders = [v for v, _ in rows]
    if player in contenders and len(contenders) > 1 and w.rng.random() >= fold:
        return player
    return sorted(contenders, key=lambda v: (-score[v], -factories.get(v, 0), v))[0]


def _apply(w, loser, v, unit, free, result, held):
    state_loser = loser if isinstance(loser, dict) else None
    if unit[0] == "take":
        i = unit[1]
        from_tag = state_loser[i] if state_loser is not None else loser
        target_res = result[from_tag] if state_loser is not None else result
        free.discard(i)
        w.set_owner(w.states[i], v, controller=True)
        target_res["taken"][i] = v
        w.log(v, "peace", "take_state", i, f"from {from_tag}")
    else:
        _, tag, ids = unit
        from_tags = set()
        for i in ids:
            from_tag = state_loser[i] if state_loser is not None else loser
            target_res = result[from_tag] if state_loser is not None else result
            from_tags.add(from_tag)
            free.discard(i)
            w.set_owner(w.states[i], tag, controller=True)
            target_res["liberated"][i] = tag
        country = w.countries[tag]
        if country.capital not in w.owned[tag]:
            country.capital = ids[0]
        country.capitulated = False
        w.log(v, "peace", "liberate", tag, f"{len(ids)} states from {', '.join(sorted(from_tags))}")


def _rump(w, loser, winners, main, score, rump, held, result, shares):
    """What nobody took: puppet, government, demilitarisation."""
    if w.countries[loser].overlord:
        return
    for v in sorted(winners, key=lambda x: (x != main, -score[x], x)):
        if w.countries[v].overlord or check(Ctx(w, w.countries[v]), [("has_rule", "=", "can_puppet")]) is not True:
            continue
        cost = puppet_cost(w, v, rump, held)
        if cost <= score[v] + 1e-9:
            score[v] -= cost
            level = subjects.make_puppet(w, loser, v)
            result["puppet"] = (v, level)
            return
    for v in sorted(winners, key=lambda x: (x != main, -score[x], x)):
        if w.countries[v].government != w.countries[loser].government:
            cost = force_government_cost(w, v, loser)
            if cost <= score[v] + 1e-9:
                score[v] -= cost
                w.countries[loser].government = w.countries[v].government
                result["government"] = (v, w.countries[v].government)
                w.log(v, "peace", "force_government", loser, w.countries[v].government)
                break
    step = define(w, "PEACE_COST_FACTOR_STACK_DEMILITARIZED_ZONE", 0.25)
    for i in rump:
        v = held.get(i)
        if v in score and score[v] >= step * value(w, i):
            score[v] -= step * value(w, i)
            w.states[i].demilitarized = True
            result["demilitarized"].append(i)

def _settle(w, loser, winners, main, result, factories_before, war_start, frac,
            all_losers=None, all_victors=None, freedom_done=False):
    """Peace with the winners, subjects, faction, exile."""
    w.notices += [("on_peaceconference_ended", v, loser, None) for v in winners]
    country = w.countries[loser]
    losers_set = all_losers if all_losers is not None else {loser}
    victors_set = all_victors if all_victors is not None else set(winners)
    # subjects of the loser: freedom from the capitulation of their overlord
    result["freed"] = subjects.on_overlord_capitulation(w, loser)
    if not freedom_done:
        for v in winners:
            if w.countries[v].overlord:
                subjects.war_score_freedom(w, v, frac.get(v, 0.0))
    for v in sorted(victors_set):
        if w.at_war(loser, v):
            w.end_war(loser, v)
    for i in sorted(w.owned[loser]):
        state = w.states[i]
        if state.controller != loser and (state.controller is None or state.controller in victors_set
                                          or state.controller in losers_set or w.countries[state.controller].capitulated):
            w.set_controller(state, loser)
    if w.owned[loser]:
        country.capitulated = False
        return
    # the country is gone: faction, subjects, wargoals, then the exile
    host_candidates = [t for t in sorted((w.faction_of(loser).members if w.faction_of(loser) else []))
                       if t != loser and t not in victors_set and t not in losers_set
                       and w.exists(t) and not w.countries[t].capitulated]
    if w.faction_of(loser) and w.faction_of(loser).leader in host_candidates:
        host_candidates.sort(key=lambda t: t != w.faction_of(loser).leader)
    else:
        host_candidates.sort(key=lambda t: (-w.factories(t), t))
    w.leave_faction(loser)
    for s in w.subjects(loser):
        w.set_overlord(s, None)
    country.overlord = None
    w._subjects_cache = None
    country.focus = None
    for other in w.countries.values():
        other.wargoals.pop(loser, None)
        other.justifying.pop(loser, None)
        other.guarantees.discard(loser)
        other.pacts.discard(loser)
    if host_candidates:
        from . import intel
        mine = factories_before.get(loser, 0)
        theirs = sum(factories_before.get(v, 0) for v in winners) + mine
        weeks = max(0, (w.date - war_start).days) // 7
        legit = (w.c.defines["NCountry"].get("GIE_CAPITULATION_LEGITIMACY_WARSCORE_FACTOR", 0.5)
                 * 100.0 * (mine / theirs if theirs else 0.0)
                 + w.c.defines["NCountry"].get("GIE_CAPITULATION_LEGITIMACY_WARLENGTH_FACTOR", 1.0) * weeks)
        legit = min(w.c.defines["NCountry"].get("GIE_MAX_LEGITIMACY", 100.0), legit)
        intel.become_exiled(country, host_candidates[0], legit)
        result["exile"] = (host_candidates[0], round(legit, 1))
        w.log(loser, "peace", "exile", host_candidates[0], f"legitimacy {legit:.0f}")
    country.capitulated = True


# ------------------------------------------------------------------ the hooks of the war engine
def after_capitulation(war, loser, victor, shares=None):
    """Called by `War.capitulate` once the loser has fallen: holds the conference and brings the war map back in line.

    `shares` is the result of `contributions` taken before the capitulation moved the controllers."""
    w = war.w
    shares = shares or contributions(w, loser, getattr(war, "ctrl", None))
    victors = [victor] + [t for t in sorted(shares["score"], key=lambda x: (-shares["score"][x], x)) if t != victor]
    victors += [t for t in sorted(w.enemies(loser)) if t not in victors]
    before = {i: (w.states[i].owner, w.states[i].controller) for i in w.owned[loser]}
    result = conference(w, loser, victors, shares["score"], shares["held"])
    changed = [i for i, (o, c) in before.items() if (w.states[i].owner, w.states[i].controller) != (o, c)]
    sync(war, changed)
    return result


def sync(war, ids):
    """The province maps of the war engine follow the owners and controllers of the states."""
    held, ctrl = getattr(war, "held", None), getattr(war, "ctrl", None)
    for i in ids:
        state = war.w.states[i]
        for p in state.provinces:
            if held is not None:
                held.pop(p, None)
            if ctrl is not None and p in ctrl:
                ctrl[p] = state.controller
