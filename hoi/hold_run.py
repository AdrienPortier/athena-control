"""Une partie d'Athena jouée par un pays quelconque pour l'objectif défensif (`objective_hold`)."""
from __future__ import annotations

import datetime as dt
import time

from . import objective_hold as oh


def play(strategy: dict, seed: int, objective: oh.ObjectiveHold | None = None, historical: bool = True, psi=None) -> dict:
    from .ai import AI
    from .athena_v2 import extract_state_features
    from .engine import Engine
    from .player import Player
    from .setup import new_world
    from .world import Settings
    obj = objective or oh.ObjectiveHold()
    tag, t0 = obj.country, time.perf_counter()
    w = new_world(Settings(seed=seed, historical=historical, player=tag), journal=False)
    ai = AI(w)
    eng = Engine(w, ai, {tag: Player(ai, strategy, tag)})
    home = oh.core_provinces(w, tag)
    eng.start()
    if psi is not None:
        from . import calibration
        calibration.apply(w, psi)
    me, end = w.countries[tag], dt.date.fromisoformat(obj.deadline)
    fall, at_war, series = None, {}, []
    while w.date + dt.timedelta(days=1) < end:
        eng.day()
        for e in w.enemies(tag):
            at_war.setdefault(e, str(w.date))
        if w.date.day == 1:
            eco = me.eco or {}
            series.append(dict(date=str(w.date), civ=eco.get("civ", 0), mil=eco.get("mil", 0),
                               divisions=len(me.divisions), casualties=me.casualties))
        if me.capitulated or not w.owned.get(tag):
            fall = w.date
            break
    ctrl = eng.theatre.ctrl or {}
    owner = {p: t for t, ids in w.owned.items() for s in ids for p in w.states[s].provinces}
    kept = sum(ctrl.get(p, owner.get(p)) == tag for p in home) / max(1, len(home))
    x = extract_state_features(w, eng.theatre, tag)
    caps = [(str(d), l, v) for d, l, v in eng.capitulations]
    z = obj.of(dict(fall=fall, kept=kept, survived=fall is None, capitulations=caps, final_x=x)) if hasattr(obj, "of") else obj.score_hold(fall, kept, x)
    return dict(tag=tag, seed=seed, strategy=strategy, z=z, fall=str(fall) if fall else None,
                kept=kept, quality=oh.campaign_quality(x), wars=at_war, final_date=str(w.date),
                capitulations=caps, series=series,
                focuses=[(str(d), n) for n, d in me.done.items() if d.year > 1935],
                elapsed_s=round(time.perf_counter() - t0, 1))
