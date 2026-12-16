"""War support lost every week to casualties and to convoys sunk, and its recovery (NCountry)."""
from .modifiers import total

ASSUMPTIONS = [
    "moral : pertes de la semaine rapportées à WAR_SUPPORT_FROM_CASUALTIES (2,5 %) de la population nationale, fois "
    "HEROES_BEING_KILLED_WAR_SUPPORT_PENALTY_SCALE ; le fichier ne donne pas la formule, d'où le paramètre politics.casualties_morale",
    "moral : convois coulés dans la semaine rapportés aux convois possédés, fois CONVOYS_BEING_RAIDED_WAR_SUPPORT_PENALTY_SCALE ; "
    "weekly_casualties_war_support et weekly_convoys_war_support s'ajoutent à la variation de la semaine",
]


def weekly(w):
    from . import navy, psi
    d = w.c.defines["NCountry"]
    sunk = navy.state(w)["sunk_convoys"]
    seen = w.__dict__.setdefault("morale_convoys", {})
    scale = psi.literal(w, "politics.casualties_morale", 1.0)
    for tag, c in w.countries.items():
        if not w.owned.get(tag):
            continue
        dead, c.casualties_seen = max(0.0, c.casualties - c.casualties_seen), c.casualties
        lost, seen[tag] = sunk[tag] - seen.get(tag, 0.0), sunk[tag]
        if not dead and not lost and not c.morale_hits:
            continue
        m = total(w, c, "weekly_casualties_war_support", "weekly_convoys_war_support", "weekly_bombing_war_support")
        people = sum(w.states[i].manpower for i in w.owned[tag] if tag in w.states[i].cores)
        for cause, share, head, extra in (
                ("casualties", scale * dead / max(1.0, d.get("WAR_SUPPORT_FROM_CASUALTIES", 0.025) * people), "HEROES_BEING_KILLED",
                 m["weekly_casualties_war_support"]),
                ("convoys", lost / max(1.0, c.equipment["convoy"] + lost), "CONVOYS_BEING_RAIDED", m["weekly_convoys_war_support"])):
            hit = max(d.get(f"MAX_{head}_WEEKLY_WAR_SUPPORT_PENALTY", -0.006),
                      d.get(f"{head}_WAR_SUPPORT_PENALTY_SCALE", -0.03) * max(0.0, share))
            if hit < 0:
                hit = min(0.0, hit + extra)
            rest = min(0.0, c.morale_hits.get(cause, 0.0) + d.get(f"{head}_WEEKLY_WAR_SUPPORT_PENALTY_DECAY", 0.001))
            c.morale_hits[cause] = max(d.get(f"MAX_{head}_WAR_SUPPORT_IMPACT", -0.3), rest + hit)
        if not any(c.morale_hits.values()):
            c.morale_hits.clear()
