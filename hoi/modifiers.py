"""Country modifiers: ideas and dynamic modifiers added up (lot 1 uses the political ones)."""
from clausewitz import items, get

from .script import Ctx, check, value


_IDEA_MODS = {}


def _idea_mods(c, idea):
    key = (id(c), idea)
    cached = _IDEA_MODS.get(key)
    if cached is not None:
        return cached
    body = c.ideas.get(idea, (None, []))[1]
    static, dyn = {}, []
    for k, v in items(get(body, "modifier", [])):
        if not isinstance(v, list):
            try:
                static[k] = static.get(k, 0.0) + float(v)
            except ValueError:
                dyn.append((k, v))
    cached = _IDEA_MODS[key] = (static, tuple(dyn))
    return cached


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
    for idea in country.ideas:
        static, dyn = _idea_mods(w.c, idea)
        for k in out:
            if k in static:
                out[k] += static[k]
        for k, v in dyn:
            if k in out:
                out[k] += value(Ctx(w, country), v, 0.0)
    if country.ideas or country.characters:             # ruling leader's and hired advisors' traits (characters.py)
        from . import characters
        for k, v in characters.modifiers(w, country).items():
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
    # Base stability + ruling-party popularity bonus (+0.15 * popularity) + idea/modifier stability_factor
    d = w.c.defines.get("NCountry", {})
    pop = country.popularity.get(country.government, 0.0)
    if pop > 1.0:
        pop /= 100.0
    pop_bonus = d.get("POLITICAL_POPULARITY_STABILITY_FACTOR", 0.15) * pop
    return max(0.0, min(1.0, country.stability + pop_bonus + total(w, country, "stability_factor")["stability_factor"]))


def war_support(w, country):
    # constants WAR_SUPPORT_TENSION_IMPACT / OFFNSIVE_WAR / DEFENSIVE_WAR; ASSUMED linear in tension
    base = (country.war_support + total(w, country, "war_support_factor")["war_support_factor"]
            + country.bombing_support)
    d = w.c.defines["NCountry"]
    base += d.get("WAR_SUPPORT_TENSION_IMPACT", 0.4) * w.tension / 100
    if w.enemies(country.tag):
        attacking = country.tag in w.aggressors
        base += d.get("WAR_SUPPORT_OFFNSIVE_WAR" if attacking else "WAR_SUPPORT_DEFENSIVE_WAR",
                      -0.2 if attacking else 0.2)
    return max(0.0, min(1.0, base))
