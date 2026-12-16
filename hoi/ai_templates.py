"""The AI redesigns its infantry division (common/ai_templates): it aims at the target template of highest priority, pays army experience for
each change, trains the new design and converts the divisions in the field as the equipment comes in.

ASSUMED: only the infantry role is redesigned (nine divisions in ten of the recorded games that changed); the date of a change is drawn, at a
rate fitted to the twelve saves of these games (GER, SOV and ITA changed in 1936-1937, BEL in 1937, ENG in 1938, FRA in 1939, USA and POL never).
"""
from collections import Counter

from clausewitz import get, items

from . import forces, industry
from .arsenal import arsenal, num
from .content import each
from .script import Ctx, check, weight

RATE = 0.03                      # probability per month that an AI country redesigns its infantry
_ROLES = []
ASSUMPTIONS = ["IA, modèles : seule la division d'infanterie est redessinée, une fois tous les 33 mois en moyenne, vers la cible de common/ai_templates"]


def roles():
    if not _ROLES:
        _ROLES.extend((name, body) for _, root in each("common", "ai_templates", "*.txt") for name, body in items(root)
                      if isinstance(body, list) and get(body, "role") == "infantry")
        _ROLES.append(None)
    return [r for r in _ROLES if r]


def _tags(block):
    return {t if isinstance(t, str) else t[-1] for t in block or ()}


def target(w, country):
    """(battalions, support) the AI aims at now, or None."""
    ctx = Ctx(w, country)
    best = None
    for _, body in roles():
        only, blocked = get(body, "available_for"), get(body, "blocked_for")
        if (only and country.original_tag not in _tags(only)) or (blocked and country.original_tag in _tags(blocked)):
            continue
        for _, entry in items(body):
            block = get(entry, "target_template") if isinstance(entry, list) else None
            if not block or check(ctx, get(entry, "enable", [])) is False:
                continue
            x = weight(ctx, get(entry, "upgrade_prio", []), 1.0)
            if x > 0 and (best is None or x > best[0]):
                best = (x, Counter({k: int(num(v)) for k, v in items(get(block, "regiments", []))}), [k for k, _ in items(get(block, "support", []))])
    return best[1:] if best else None


def producible(w, country, unit):
    a = arsenal(w.c)
    return unit in a.units and all(industry.design(w, country, item) is not None for item in a.template([unit])["need"])


def redesign(w, country):
    """One redesign of the most common infantry division; returns the name of the new template or None."""
    mix = forces.training_mix(country)
    names = [n for n in mix if n in country.templates and Counter(country.templates[n]["battalions"])["infantry"] >= 6]
    aim = target(w, country)
    if not names or aim is None:
        return None
    old = max(names, key=lambda n: (mix[n], n))
    battalions, support = list(country.templates[old]["battalions"]), list(country.templates[old]["support"])
    nai, mil = w.c.defines.get("NAI", {}), w.c.defines.get("NMilitary", {})
    factor = nai.get("DIVISION_TEMPLATE_XP_COST_FACTOR", 0.5)
    line, slot = mil.get("BASE_DIVISION_BRIGADE_CHANGE_COST", 5) * factor, mil.get("BASE_DIVISION_SUPPORT_SLOT_COST", 10) * factor
    have, spent = Counter(battalions), 0.0
    for unit, n in aim[0].items():
        while have[unit] < n and spent + line <= country.xp["army"] and producible(w, country, unit):
            battalions.append(unit)
            have[unit] += 1
            spent += line
    for unit in aim[1]:
        if unit not in support and len(support) < 5 and spent + slot <= country.xp["army"] and producible(w, country, unit):
            support.append(unit)
            spent += slot
    if not spent:
        return None
    name = f"Infantry {w.date.year}"
    while name in country.templates:
        name += " B"
    country.xp["army"] -= spent
    country.templates[name] = arsenal(w.c).template(battalions, support)
    mix[name] += mix.pop(old)
    country.redesigned[old] = name
    w.log(country.tag, "template", "redesign", f"{old} -> {name}")
    return name


def convert(w, country):
    """Divisions of the old design take the new one while the stock covers what it needs on top."""
    for old, name in country.redesigned.items():
        before, after = country.templates[old]["need"], country.templates[name]["need"]
        extra = {i: n - before.get(i, 0.0) for i, n in after.items() if n > before.get(i, 0.0)}
        free = {i: country.equipment.get(i, 0.0) for i in extra}
        for d in country.divisions:
            if d["template"] != old or d.get("fighting"):
                continue
            if any(free[i] < n for i, n in extra.items()):
                break
            for i, n in extra.items():
                free[i] -= n
            d["template"] = name


def monthly(w, country):
    if w.rng.random() < RATE:
        redesign(w, country)
    convert(w, country)
