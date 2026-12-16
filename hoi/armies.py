"""Army command structure, command power abilities, and equipped garrisons (lots 4.5 and 4.8)."""
import datetime as dt

from . import characters, generals

ABILITIES = ("force_attack", "last_stand", "preferred_tactic")
ABILITY_DURATION_DAYS = 7
DEFAULT_MAX_PER_ARMY = 24
DEFAULT_COMMAND_POWER_GAIN = 0.4
DEFAULT_MAX_COMMAND_POWER = 80.0
GARRISON_INFANTRY_EQUIPMENT = 100.0
GARRISON_EQUIPMENT_LOSS_PER_MAN = 0.01
STATS = generals.STATS + ("skill",)


def _state(w):
    """Return the pickleable army command state stored directly on `w.__dict__`."""
    st = w.__dict__.get("army_command")
    if st is None:
        st = {"armies": {}, "abilities": {}}
        w.army_command = st
    return st


def _available_generals(w, country):
    """Ranked list of (name, stats_dict) for alive army commanders recruited by `country`."""
    if country.tag in getattr(w, "chars_touched", ()):
        candidates = []
        for ch in characters.members(w, country):
            for kind in ("field_marshal", "corps_commander"):
                if kind in ch.unit:
                    candidates.append((ch.name, characters.levels(w, ch, kind)))
                    break
    else:
        leaders = generals.generals(w.c).leaders
        candidates = [
            (name, dict(leaders[name]))
            for name in sorted(country.characters)
            if name in leaders and name not in country.dead_characters
        ]
    candidates.sort(
        key=lambda item: (
            -(item[1]["attack"] + item[1]["defense"] + item[1]["planning"] + item[1]["logistics"]),
            -item[1]["skill"],
            item[0],
        )
    )
    return candidates


def assign_armies(w, tag, max_per_army=DEFAULT_MAX_PER_ARMY):
    """Partition `country.divisions` into numbered armies of up to `max_per_army` divisions with distinct generals."""
    country = w.countries[tag]
    cap = max(1, int(max_per_army))
    divisions = list(country.divisions)
    pool = _available_generals(w, country)
    armies = []
    for idx, start in enumerate(range(0, len(divisions), cap)):
        chunk = divisions[start:start + cap]
        if idx < len(pool):
            leader_name, raw_stats = pool[idx]
            stats = {s: float(raw_stats[s]) for s in STATS}
        else:
            leader_name = None
            stats = {s: 0.0 for s in STATS}
        armies.append({
            "id": idx + 1,
            "general": leader_name,
            "stats": stats,
            "divisions": chunk,
        })
    _state(w)["armies"][tag] = armies
    return armies


def army_bonus(w, tag, province=None):
    """Command modifiers of the army holding `province`, average of assigned armies, or `generals.team` fallback."""
    country = w.countries[tag]
    armies = _state(w)["armies"].get(tag)
    if not armies:
        return {s: float(v) for s, v in generals.team(w, country).items()}
    chosen = armies
    if province is not None:
        holding = [a for a in armies if any(d.get("province") == province for d in a["divisions"])]
        if holding:
            chosen = holding
    return {s: sum(a["stats"][s] for a in chosen) / len(chosen) for s in STATS}


def daily_command_power(w):
    """Add daily command power up to the cap for every existing country and prune expired abilities."""
    nc = w.c.defines.get("NCountry", {})
    gain = float(nc.get("BASE_COMMAND_POWER_GAIN", DEFAULT_COMMAND_POWER_GAIN))
    cap = float(nc.get("MAX_COMMAND_POWER", nc.get("BASE_MAX_COMMAND_POWER", DEFAULT_MAX_COMMAND_POWER)))
    from .industry import static
    from .modifiers import total, war_support
    good, bad = (static(f"war_support_{k}_modifier").get("command_power_gain_mult", 0.0) for k in ("good", "bad"))
    for tag, country in w.countries.items():
        if w.exists(tag):
            m = total(w, country, "command_power_gain", "command_power_gain_mult", "max_command_power", "max_command_power_mult")
            ws = war_support(w, country)
            mult = 1 + m["command_power_gain_mult"] + (good * (ws - 0.5) if ws >= 0.5 else bad * (0.5 - ws)) / 0.5
            top = (cap + m["max_command_power"]) * max(0.0, 1 + m["max_command_power_mult"])
            country.command_power = min(top, max(0.0, float(country.command_power)) + max(0.0, (gain + m["command_power_gain"]) * mult))
    abilities = _state(w)["abilities"]
    for tag in list(abilities):
        active = {name: exp for name, exp in abilities[tag].items() if exp > w.date}
        if active:
            abilities[tag] = active
        else:
            del abilities[tag]


def activate_ability(w, tag, ability, cost=20.0):
    """Spend command power to activate a 7-day army command ability."""
    if ability not in ABILITIES or tag not in w.countries or not w.exists(tag):
        return False
    country = w.countries[tag]
    cost = float(cost)
    if country.command_power < cost:
        return False
    country.command_power -= cost
    _state(w)["abilities"].setdefault(tag, {})[ability] = w.date + dt.timedelta(days=ABILITY_DURATION_DAYS)
    w.log(tag, "war", "command_ability", ability)
    return True


def active_abilities(w, tag):
    """Currently active timed command abilities for `tag` as {ability: expiry_date}."""
    entries = _state(w)["abilities"].get(tag, {})
    return {name: exp for name, exp in entries.items() if exp > w.date}


def garrison_equipment_ratio(w, country, needed_divisions):
    """Equipment fill ratio [0.2, 1.0] for occupation garrisons based on `infantry_equipment` stockpile."""
    if needed_divisions <= 0:
        return 1.0
    country = w.countries[country] if isinstance(country, str) else country
    need = float(needed_divisions) * GARRISON_INFANTRY_EQUIPMENT
    avail = max(0.0, float(country.equipment.get("infantry_equipment", 0.0)))
    return min(1.0, max(0.2, avail / need))


def garrison_equipment_loss(w, country, men_lost):
    """Deduct proportional `infantry_equipment` losses cleanly without going negative."""
    if men_lost <= 0:
        return 0.0
    country = w.countries[country] if isinstance(country, str) else country
    avail = max(0.0, float(country.equipment.get("infantry_equipment", 0.0)))
    lost = min(avail, float(men_lost) * GARRISON_EQUIPMENT_LOSS_PER_MAN)
    country.equipment["infantry_equipment"] = max(0.0, avail - lost)
    return lost
