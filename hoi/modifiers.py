"""Country modifiers: ideas and dynamic modifiers added up (lot 1 uses the political ones)."""
from clausewitz import items, get, values

from .script import Ctx, check, value
from .identity_cache import cached


_IDEA_MODS = {}
_IDEA_SET_CACHE = {}
_IDEA_SET_MAX = 4096


def _idea_mods(c, idea):
    return cached(_IDEA_MODS, c, lambda: _build_idea_mods(c, idea), idea)


def _idea_set_sum(c, ideas):
    """Aggregate static modifiers + dynamic entries for a country's exact current idea set (bit-exact)."""
    key = (id(c), tuple(ideas))
    hit = _IDEA_SET_CACHE.get(key)
    if hit is not None:
        return hit
    static_sum = {}
    dyn_all = []
    for idea in ideas:
        static, dyn = _idea_mods(c, idea)
        for k, v in static.items():
            static_sum[k] = static_sum.get(k, 0.0) + v
        if dyn:
            dyn_all.extend(dyn)
    res = (static_sum, tuple(dyn_all))
    if len(_IDEA_SET_CACHE) >= _IDEA_SET_MAX:
        _IDEA_SET_CACHE.clear()
    _IDEA_SET_CACHE[key] = res
    return res


def _build_idea_mods(c, idea):
    body = c.ideas.get(idea, (None, []))[1]
    static, dyn = {}, []
    for k, v in items(get(body, "modifier", [])):
        if not isinstance(v, list):
            try:
                static[k] = static.get(k, 0.0) + float(v)
            except ValueError:
                dyn.append((k, v))
    traits = get(body, "traits", [])                 # an idea can carry the traits of a leader (George V: popular_figurehead)
    if isinstance(traits, list) and traits and idea not in _advisors(c):
        from . import characters
        for t in values(traits):
            for k, v in characters.defs().traits.get(t, {}).items():
                static[k] = static.get(k, 0.0) + v
    return static, tuple(dyn)


def _advisors(c):
    """Ideas that are hired people: their traits are summed by characters.modifiers."""
    return _ADVISORS.setdefault(id(c), frozenset(
        n for n, (slot, _) in c.ideas.items() if slot in ("political_advisor", "theorist", "army_chief", "navy_chief", "air_chief", "high_command")))


_ADVISORS = {}


# Écart constant entre le soutien affiché par le jeu et la somme des fichiers : +0,05 pour GER, FRA, ENG, SOV et USA au
# 1er janvier 1936, dans les deux parties enregistrées (output/hoi4_telemetry_*). Origine inconnue : constante mesurée.
WAR_SUPPORT_OFFSET = 0.05
_LANDMARKS = {}


def landmarks(c):
    """monument -> (pays qui en profitent, {modificateur: valeur}), lu dans common/buildings."""
    if not _LANDMARKS:
        for name, body in c.buildings.items():
            cm = get(body, "country_modifiers") if name.startswith("landmark_") and isinstance(body, list) else None
            if isinstance(cm, list):
                mods = {k: float(v) for k, v in items(get(cm, "modifiers", [])) if not isinstance(v, list)}
                _LANDMARKS[name] = (frozenset(values(get(cm, "enable_for_controllers", []))), mods)
    return _LANDMARKS


def _landmark_sites(w):
    """pays -> [(état, modificateurs)] ; les monuments ne changent pas de place pendant la partie."""
    sites = getattr(w, "landmark_sites", None)
    if sites is None:
        sites = w.landmark_sites = {}
        for i, s in (getattr(w, "states", None) or {}).items():
            for built in getattr(s, "province_buildings", {}).values():
                for name, level in built.items():
                    if level and name in landmarks(w.c):
                        tags, mods = landmarks(w.c)[name]
                        for t in tags:
                            sites.setdefault(t, []).append((i, mods))
    return sites


def total(w, country, *names):
    """Sum of the named modifiers over the country's ideas and dynamic modifiers."""
    out = dict.fromkeys(names, 0.0)
    if country.tech_mods is None:
        country.tech_mods = {}
        for tech in country.techs:
            for k, v in items(w.c.technologies.get(tech, [])):
                if not isinstance(v, list):
                    try:
                        country.tech_mods[k] = country.tech_mods.get(k, 0.0) + float(v)
                    except ValueError:
                        pass
    for k in out:
        out[k] += country.tech_mods.get(k, 0.0)
    for dkey, state in country.decisions.items():       # modifiers of a decision while it runs
        name = dkey[0] if isinstance(dkey, tuple) else dkey
        found = w.c.decisions.get(name)
        if found and state.get("running"):
            for k, v in items(get(found[1], "modifier", [])):
                if k in out and not isinstance(v, list):
                    out[k] += value(Ctx(w, country), v, 0.0)
    for i, mods in _landmark_sites(w).get(country.tag, ()):
        if w.states[i].controller == country.tag:
            for k, v in mods.items():
                if k in out:
                    out[k] += v
    if country.ideas:
        static_sum, dyn_all = _idea_set_sum(w.c, country.ideas)
        for k in out:
            if k in static_sum:
                out[k] += static_sum[k]
        for k, v in dyn_all:
            if k in out:
                out[k] += value(Ctx(w, country), v, 0.0)
    if country.ideas or country.characters:             # ruling leader's and hired advisors' traits (characters.py)
        from . import characters
        for k, v in characters.modifiers(w, country).items():
            if k in out:
                out[k] += v
    if getattr(country, "balances", None):                                # range of each balance of power
        from . import balance_of_power
        for k, v in balance_of_power.modifiers(w, country).items():
            if k in out:
                out[k] += v
    for name in country.dynamic:
        body = w.c.dynamic_modifiers.get(name, [])
        enable = get(body, "enable")
        if isinstance(enable, list) and check(Ctx(w, country), enable) is not True:
            continue
        for k, v in items(body):
            if k in out and not isinstance(v, list):
                out[k] += value(Ctx(w, country), v, 0.0)
    return out


def stability(w, country):
    """Base + ruling party + ideas; at war BASE_STABILITY_WAR_FACTOR and war_support_during_war x (1 - war support).

    Italy on 1 January 1936: 0.6 + 0.15 x 0.73 + 0.05 - 0.2 - 0.3 x (1 - 0.65) = 0.4545, the value of the recorded game."""
    d = w.c.defines.get("NCountry", {})
    pop = country.popularity.get(country.government, 0.0)
    if pop > 1.0:
        pop /= 100.0
    names = ("stability_factor", "party_popularity_stability_factor")
    at_war = bool(w.enemies(country.tag))
    if at_war:
        side = "offensive_war_stability_factor" if country.tag in w.aggressors else "defensive_war_stability_factor"
        names += ("war_stability_factor", side)
    m = total(w, country, *names)
    out = country.stability + m["stability_factor"]
    out += (d.get("BASE_STABILITY_PARTY_POPULARITY_FACTOR", 0.15) + m["party_popularity_stability_factor"]) * pop
    if at_war:
        out += d.get("BASE_STABILITY_WAR_FACTOR", -0.2) + m["war_stability_factor"] + m[side]
        out -= 0.3 * (1 - war_support(w, country))
    return max(0.0, min(1.0, out))


def war_support(w, country):
    # constants WAR_SUPPORT_TENSION_IMPACT / OFFNSIVE_WAR / DEFENSIVE_WAR; ASSUMED linear in tension
    base = (country.war_support + total(w, country, "war_support_factor")["war_support_factor"]
            + country.bombing_support + sum(country.morale_hits.values()) + WAR_SUPPORT_OFFSET)
    d = w.c.defines["NCountry"]
    base += d.get("WAR_SUPPORT_TENSION_IMPACT", 0.4) * w.tension / 100
    if w.enemies(country.tag):
        attacking = country.tag in w.aggressors
        base += d.get("WAR_SUPPORT_OFFNSIVE_WAR" if attacking else "WAR_SUPPORT_DEFENSIVE_WAR",
                      -0.2 if attacking else 0.2)
    return max(0.0, min(1.0, base))
