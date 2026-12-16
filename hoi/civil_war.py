"""Civil wars and periodic elections (lot 1.5).

Provides:
- `start_civil_war(ctx, c, v)`: splits states, divisions, equipment, air, and fleet into a
  dynamic rebel tag (`D01`..`D99`) and declares war between the original country and the rebels.
- `elections_monthly(w)`: checks countries with `elections_allowed=True`, holds 4-yearly elections
  when due, updates government if another ideology strictly exceeds 50% popularity, and logs.
"""
import datetime as dt

from clausewitz import get, values

from .script import Ctx, DEFERRED, check, resolve, value
from .effects import appoint, country_effect
from .world import Country

DEFAULT_IDEOLOGIES = ("democratic", "communism", "fascism", "neutrality")
MIN_CIVIL_WAR_SIZE = 0.05
MAX_CIVIL_WAR_SIZE = 0.95
ELECTION_PERIOD_YEARS = 4

ASSUMPTIONS = [
    "le rebelle prend un tag dynamique D01..D99 qui garde l'original_tag du pays (les scripts écrivent `SPD`, `SPR` : "
    "un jeton absent du monde est gardé comme cible en attente et relié au premier rebelle du pays)",
    "size = part des états hors capitale (arrondie, au moins un), des divisions, des stocks, des avions, des navires "
    "et des chaînes de production tirée du pays ; `states` désigne des états précis ; usines et ressources suivent les "
    "états (l'économie est recalculée depuis les états possédés)",
    "faction : le rebelle rejoint la faction du pays d'origine si son chef a l'idéologie du rebelle et pas celle du pays "
    "(le pays d'origine la quitte alors) ; sinon il naît sans faction, et la guerre civile n'entraîne pas la faction",
    "fin : un camp n'a plus d'état, ou a capitulé, ou la paix est signée ; le perdant dont il reste des états est annexé "
    "par le vainqueur ; l'état de la guerre est relu chaque mois (`civil_wars_monthly`)",
]


def registry(w):
    """Every civil war of the world, finished ones kept: dict(origin, rebel, ideology, since, targets, active)."""
    return w.__dict__.setdefault("civil_wars", [])


def active_wars(w, tag):
    return [r for r in registry(w) if r["active"] and tag in (r["origin"], r["rebel"])]


def opponents(w, tag):
    """Tags fought in a civil war by `tag`."""
    out = set()
    for r in active_wars(w, tag):
        out.add(r["rebel"] if tag == r["origin"] else r["origin"])
    return out


def add_target(w, tag, target):
    """`tag` designates `target` (a tag, possibly not yet in the world) as the other side of its civil war."""
    wars = active_wars(w, tag)
    if wars:
        wars[-1]["targets"].add(target)
        return wars[-1]
    if target not in w.countries or tag == target:
        return None
    record = {"origin": tag, "rebel": target, "ideology": w.countries[target].government, "since": w.date,
              "targets": {target}, "active": True, "winner": None}
    registry(w).append(record)
    return record


def _clamp_size(raw):
    if raw is None:
        return 0.5
    return max(MIN_CIVIL_WAR_SIZE, min(MAX_CIVIL_WAR_SIZE, float(raw)))


def _add_years(day, years=ELECTION_PERIOD_YEARS):
    try:
        return day.replace(year=day.year + years)
    except ValueError:
        # Handle Feb 29 -> Feb 28 in non-leap years.
        return day.replace(year=day.year + years, day=28)


def _land_provinces(w, state_ids):
    provs = []
    for sid in sorted(state_ids):
        state = w.states.get(sid)
        if state is None:
            continue
        land = [p for p in state.provinces if w.c.provinces.get(p, (0, 0, 0, "land"))[3] == "land"]
        provs.extend(land or state.provinces)
    return provs


def _all_provinces(w, state_ids):
    out = set()
    for sid in state_ids:
        state = w.states.get(sid)
        if state is not None:
            out.update(state.provinces)
    return out


def _allocate_dynamic_tag(w):
    for n in range(1, 100):
        tag = f"D{n:02d}"
        if tag not in w.countries:
            return tag
    for n in range(1, 100):
        tag = f"D{n:02d}"
        if not w.owned.get(tag) and not getattr(w.countries[tag], "reserved", False):
            return tag
    return None


def _rebel_popularity(w, c, ideology, size):
    ideologies = list(w.c.ideology_rules) if w.c.ideology_rules else list(DEFAULT_IDEOLOGIES)
    if ideology not in ideologies:
        ideologies.append(ideology)
    share = max(0.6, min(0.9, size + 0.2))
    others = [k for k in ideologies if k != ideology]
    weights = {k: max(0.0, float(c.popularity.get(k, 0.0))) for k in others}
    total_other = sum(weights.values())
    pop = {ideology: share}
    rem = 1.0 - share
    if total_other > 0:
        for k, wt in weights.items():
            pop[k] = rem * wt / total_other
    elif others:
        equal = rem / len(others)
        for k in others:
            pop[k] = equal
    return pop


def _split_counter(src, dst, size, *, discrete=False):
    for key, qty in list(src.items()):
        if qty <= 0:
            continue
        if discrete and qty == int(qty):
            give = float(int(round(qty * size)))
        else:
            give = qty * size
        give = max(0.0, min(qty, give))
        keep = qty - give
        if keep <= 0:
            src.pop(key, None)
        else:
            src[key] = keep
        if give > 0:
            dst[key] += give


def _parse_states(v):
    raw = get(v, "states")
    if raw is None or raw == "all":
        return None
    out = []
    for item in values(raw):
        try:
            out.append(int(float(item)))
        except (TypeError, ValueError):
            continue
    return out


def _select_rebel_states(w, c, explicit_states, size, only_own_territory):
    owned = sorted(w.owned.get(c.tag, ()))
    if len(owned) <= 1:
        return []
    owned_set = set(owned)
    if explicit_states is not None:
        pool = owned_set if only_own_territory else owned_set
        chosen = [sid for sid in explicit_states if sid in pool]
        # Never strip the last state from the original country.
        if len(chosen) >= len(owned):
            keep = c.capital if c.capital in chosen else chosen[-1]
            chosen = [sid for sid in chosen if sid != keep]
        return list(dict.fromkeys(chosen))
    eligible = [sid for sid in owned if sid != c.capital]
    if not eligible:
        return []
    count = int(round(size * len(eligible)))
    count = max(1, min(len(eligible), count))
    return eligible[:count]


@country_effect("start_civil_war")
def start_civil_war(ctx, c, v):
    """Trigger a civil war splitting `c` into original and a dynamic rebel country."""
    if c is None or not isinstance(v, list):
        return None
    w = ctx.w
    ruling_party = get(v, "ruling_party")
    if ruling_party:
        if ruling_party not in w.c.ideology_rules:
            other = resolve(ctx, ruling_party)
            ruling_party = other.government if isinstance(other, Country) else None
        if ruling_party:
            c.government = ruling_party
            appoint(w, c)

    ideology = get(v, "ideology")
    if not ideology or ideology == "ruling_party":
        ideology = c.government
    size = _clamp_size(value(ctx, get(v, "size"), 0.5))
    only_own = get(v, "only_own_territory") == "yes"
    explicit_states = _parse_states(v)
    rebel_states = _select_rebel_states(w, c, explicit_states, size, only_own)
    if not rebel_states:
        return None

    rebel_tag = _allocate_dynamic_tag(w)
    if rebel_tag is None:
        return None

    rebel = w.country(rebel_tag)
    rebel.original_tag = c.original_tag
    rebel.government = ideology
    rebel.popularity = _rebel_popularity(w, c, ideology, size)
    rebel.elections_allowed = c.elections_allowed
    rebel.stability = c.stability
    rebel.war_support = c.war_support
    rebel.ideas = c.ideas.copy()
    rebel.techs = c.techs.copy()
    rebel.tech_mods = None
    rebel.templates = {k: dict(tmpl) for k, tmpl in c.templates.items()}
    rebel.variants = c.variants.copy()
    rebel.tree = c.tree
    rebel.research_slots = c.research_slots

    # Transfer states cleanly via set_owner & set_controller.
    rebel_state_set = set(rebel_states)
    for sid in rebel_states:
        state = w.states.get(sid)
        if state is not None:
            w.set_owner(state, rebel_tag, controller=True)

    # Ensure both capitals point to valid owned states.
    raw_cap = get(v, "capital")
    try:
        req_cap = int(float(raw_cap)) if raw_cap is not None else None
    except (TypeError, ValueError):
        req_cap = None
    if req_cap in rebel_state_set:
        rebel.capital = req_cap
    else:
        rebel.capital = next((sid for sid in rebel_states if w.states[sid].victory_points), rebel_states[0])
    if c.capital not in w.owned[c.tag]:
        c.capital = next(iter(sorted(w.owned[c.tag])), None)

    # Split divisions while conserving total division count and updating provinces.
    rebel_all_provs = _all_provinces(w, rebel_states)
    rebel_land = _land_provinces(w, rebel_states)
    c_land = _land_provinces(w, w.controlled[c.tag])

    total_divs = len(c.divisions)
    n_rebel = min(total_divs, max(0, int(round(size * total_divs))))
    in_rebel = [d for d in c.divisions if d.get("province") in rebel_all_provs]
    in_orig = [d for d in c.divisions if d.get("province") not in rebel_all_provs]
    ordered = in_rebel + in_orig
    rebel_divs = ordered[:n_rebel]
    orig_divs = ordered[n_rebel:]

    for idx, d in enumerate(rebel_divs):
        if d.get("province") not in rebel_all_provs and rebel_land:
            d["province"] = rebel_land[idx % len(rebel_land)]
    for idx, d in enumerate(orig_divs):
        if d.get("province") in rebel_all_provs and c_land:
            d["province"] = c_land[idx % len(c_land)]

    c.divisions = orig_divs
    rebel.divisions = rebel_divs
    n_lines = min(len(c.lines), int(round(size * len(c.lines))))
    if n_lines:
        rebel.lines = c.lines[-n_lines:]
        c.lines = c.lines[:-n_lines]

    # Split stockpiles and fleets while conserving totals.
    _split_counter(c.equipment, rebel.equipment, size, discrete=False)
    _split_counter(c.air, rebel.air, size, discrete=True)
    _split_counter(c.fleet, rebel.fleet, size, discrete=True)

    # Optional unit leader trigger check (if character state is initialized).
    keep_trigger = get(v, "keep_unit_leaders_trigger")
    if isinstance(keep_trigger, list):
        for name in list(c.characters):
            if check(Ctx(w, c), keep_trigger) is False:
                c.characters.pop(name, None)
                rebel.characters[name] = True
    appoint(w, rebel)

    _faction_accords(w, c, rebel)
    w.add_war(c.tag, rebel_tag, cause="civil_war")
    w.aggressors.add(rebel_tag)
    record = {"origin": c.tag, "rebel": rebel_tag, "ideology": ideology, "since": w.date, "targets": {rebel_tag},
              "active": True, "winner": None}
    for earlier in registry(w):          # a target named before the split (add_civil_war_target = SPD) is now this tag
        if earlier["active"] and earlier["origin"] == c.tag and earlier["rebel"] not in w.countries:
            record["targets"] |= earlier["targets"]
            earlier["active"] = False
    registry(w).append(record)
    w.log(c.tag, "politics", "civil_war", rebel_tag, f"{ideology}, size={size:.2f}")
    return rebel_tag


DEFERRED.pop("start_civil_war", None)


def _faction_accords(w, c, rebel):
    faction = w.factions.get(c.faction) if c.faction else None
    if faction is None or faction.leader == c.tag:
        return
    leader = w.countries.get(faction.leader)
    if leader is not None and leader.government == rebel.government != c.government:
        w.leave_faction(c.tag)
        w.join_faction(rebel.tag, faction.leader)


def civil_wars_monthly(w, announce=lambda *a: None):
    """Close the civil wars whose side vanished, capitulated or made peace; the loser's remnant is annexed.

    `announce(on_action, winner, loser)` runs the scripts of the end of the war, some of them before the annexation."""
    ended = []
    for r in registry(w):
        if not r["active"]:
            continue
        a, b = r["origin"], r["rebel"]
        if b not in w.countries:
            continue
        gone = [t for t in (a, b) if not w.exists(t)]
        beaten = [t for t in (a, b) if w.exists(t) and w.countries[t].capitulated]
        peace = not w.at_war(a, b)
        if not (gone or beaten or peace):
            continue
        loser = (gone or beaten or [None])[0]
        winner = (b if loser == a else a) if loser else None
        r["active"] = False
        r["winner"] = winner
        if w.at_war(a, b):
            w.end_war(a, b)
        if loser and winner and w.exists(winner):
            announce("on_civil_war_end_before_annexation", winner, loser)
            if w.exists(loser):
                w.annex(winner, loser)
            announce("on_civil_war_end", winner, loser)
        w.log(winner or a, "politics", "civil_war_end", b if winner == a else a, f"winner={winner}")
        ended.append((a, b, winner))
    return ended


def schedule_election(w, tag, last, months):
    """`set_politics` of the files: the next election is `election_frequency` months after the last one (Spain: 16 February 1936)."""
    try:
        y, m, d = (int(x) for x in str(last).strip('"').split(".")[:3])
    except ValueError:
        return
    months = max(1, int(months))
    m += months - 1
    due = dt.date(y + m // 12, m % 12 + 1, min(d, 28))
    while due <= w.date:
        m = due.month - 1 + months
        due = dt.date(due.year + m // 12, m % 12 + 1, due.day)
    w.__dict__.setdefault("elections_state", {})[tag] = due
    w.__dict__.setdefault("elections_every", {})[tag] = months


def elections_monthly(w):
    """Hold the elections that are due, every four years unless the files say otherwise; called every day."""
    state = w.__dict__.setdefault("elections_state", {})
    held = []
    for tag in sorted(w.countries):
        country = w.countries[tag]
        if not w.exists(tag) or not country.elections_allowed:
            state.pop(tag, None)
            continue
        due = state.get(tag)
        if due is None:
            state[tag] = _add_years(w.date, ELECTION_PERIOD_YEARS)
            continue
        if w.date >= due:
            if country.popularity:
                top_ideology, top_share = max(country.popularity.items(), key=lambda kv: (kv[1], kv[0]))
                if top_ideology != country.government and top_share > 0.5:
                    country.government = top_ideology
            w.log(tag, "politics", "election", country.government)
            months = w.__dict__.get("elections_every", {}).get(tag)
            if months:
                m = w.date.month - 1 + months
                state[tag] = dt.date(w.date.year + m // 12, m % 12 + 1, min(w.date.day, 28))
            else:
                state[tag] = _add_years(w.date, ELECTION_PERIOD_YEARS)
            w.notices.append(("on_new_term_election", tag, None, None))
            held.append((tag, country.government))
    return held
