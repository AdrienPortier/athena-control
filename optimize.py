"""Search over focus sequences and the civilian/military switch date.

Objective: a PROXY, equipment produced up to the horizon.
The real objective (chances of taking Europe, the UK, the USSR) needs the war model.

Beam search: a partial plan is ranked by what it yields if no further focus is taken.
Run: python optimize.py   (writes FOCUS_SEARCH.md)
"""
import datetime as dt
import os
import time
from concurrent.futures import ProcessPoolExecutor

import game

HERE = os.path.dirname(os.path.abspath(__file__))


def score(state, horizon, step):
    s = state.clone()
    s.advance(horizon, step)
    return s.ic


def signature(s):
    return (frozenset(s.done), s.day, s.totals())


EXCLUDED = ("oppose_hitler",)          # civil war branches: war is not simulated


def effect(before, after):
    """What changed that the proxy can feel."""
    keys = ("consumer", "production_speed_buildings", "production_speed_industrial", "production_speed_arms",
            "industrial_capacity_factory")
    mods = lambda s: {k: round(v, 3) for k, v in s.modifiers().items() if k.startswith(keys) and v}
    d = {}
    for name, x, y in zip(("civ", "mil", "dock"), before.totals(), after.totals()):
        if y != x:
            d[name] = y - x
    slots = sum(after.slots(i) for i in after.mine()) - sum(before.slots(i) for i in before.mine())
    if slots:
        d["slots"] = slots
    m0, m1 = mods(before), mods(after)
    for k in sorted(set(m0) | set(m1)):
        if m0.get(k, 0) != m1.get(k, 0):
            d[k] = round(m1.get(k, 0) - m0.get(k, 0), 3)
    return d


def valuable(data):
    """Focuses whose reward changes something the proxy can feel, tried from two starting points."""
    early = game.Game(data)
    late = game.Game(data)
    for f in ("GER_anschluss", "GER_demand_sudetenland"):
        late.apply(game.get(data.focuses[f], "completion_reward", []), data.tag)
    late.day = dt.date(1939, 1, 1)
    out = []
    for f, body in data.focuses.items():
        for start in (early, late):
            s = start.clone()
            s.apply(game.get(body, "completion_reward", []), data.tag)
            if effect(start, s):
                out.append(f)
                break
    return out


def chain(data, state, target, planned=()):
    """Focuses still needed, in order, to complete `target` (shortest choice at each fork); None if impossible."""
    have = state.done | set(planned)
    if target in have:
        return []
    if any(x in target for x in EXCLUDED) or len(planned) > 12:
        return None
    body = data.focuses.get(target)
    if body is None:
        return None
    order = []
    for k, v in game.items(body):
        if k == "mutually_exclusive" and any(x in have for _, x in game.items(v, "focus")):
            return None
        if k != "prerequisite":
            continue
        choices = [x for _, x in game.items(v, "focus")]
        if any(x in have or x in order for x in choices):
            continue
        found = [c for c in (chain(data, state, x, tuple(planned) + tuple(order) + (target,)) for x in choices)
                 if c is not None]
        if not found:
            return None
        order += [x for x in min(found, key=len) if x not in order]
    return order + [target]


def follow(state, steps, horizon, step):
    """Takes the focuses one after the other; False if one is not available or ends too late."""
    for f in steps:
        if not state.can_take(f):
            return False
        state.start(f)
        if state.focus_end >= horizon:
            return False
        state.advance(state.focus_end, step)
        state.finish_focus()
    return True


def beam_search(data, switch, horizon, targets, width=10, step=28, bucket=35):
    """Beam over 'pursue this focus' moves, comparing partial plans that reached the same date."""
    buckets = {0: [(0.0, game.Game(data, switch))]}
    best_score, best = -1.0, None
    seen = set()
    index = 0
    while buckets:
        if index not in buckets:
            index += 1
            continue
        nodes = sorted(buckets.pop(index), key=lambda p: -p[0])[:width]
        for value, node in nodes:
            value = score(node, horizon, step)
            if value > best_score:
                best_score, best = value, node
            for target in targets:
                steps = chain(data, node, target)
                if not steps:
                    continue
                child = node.clone()
                if not follow(child, steps, horizon, step):
                    continue
                key = (frozenset(child.done), child.day)
                if key in seen:
                    continue
                seen.add(key)
                slot = max(index + 1, (child.day - game.e.START).days // bucket)
                kept = buckets.setdefault(slot, [])
                kept.append((score(child, horizon, step), child))
                if len(kept) > 4 * width:
                    kept.sort(key=lambda p: -p[0])
                    del kept[width:]
        index += 1
    return best


def replay(data, switch, path, horizon):
    """Daily re-simulation of a found plan; returns the final state."""
    s = game.Game(data, switch)
    for _, f in path:
        if not s.can_take(f):                  # also records what availability had to assume
            s.assumed["not available when replayed day by day: " + f] += 1
        s.start(f)
        s.advance(s.focus_end, 1)
        s.finish_focus()
    s.advance(horizon, 1)
    return s


def no_focus(data, switch, horizon):
    s = game.Game(data, switch)
    s.advance(horizon, 1)
    return s


def steps_table(data, switch, path):
    s = game.Game(data, switch)
    rows = []
    for n, (day, f) in enumerate(path, 1):
        s.start(f)
        s.advance(s.focus_end, 1)
        before = s.clone()
        s.finish_focus()
        d = effect(before, s)
        rows.append(f"| {n} | {day} | `{f}` | {', '.join(f'{k} {v:+g}' for k, v in d.items()) or '-'} |")
    return rows


def one_search(job):
    """One (strict, switch date) search, in its own process."""
    strict, sw, end, width = job
    data = game.Data(strict=strict)
    targets = valuable(data)
    return beam_search(data, sw, end, targets, width).path, len(targets)


def main(horizon="1939-09-01", switches=("1936-01-01", "1937-01-01", "1938-01-01"), width=10):
    t0 = time.time()
    end = dt.date.fromisoformat(horizon)
    modes = ((False, "optimistic"), (True, "prudent"))
    jobs = [(strict, sw, end, width) for strict, _ in modes for sw in switches]
    with ProcessPoolExecutor(min(len(jobs), max(1, (os.cpu_count() or 2) - 1))) as pool:
        found = list(pool.map(one_search, jobs))
    data_for = {strict: game.Data(strict=strict) for strict, _ in modes}
    runs = {}
    for (strict, sw, _, _), (path, n_targets) in zip(jobs, found):
        mode = dict(modes)[strict]
        data = data_for[strict]
        final = replay(data, sw, path, end)
        base = no_focus(data, sw, end)
        runs[mode, sw] = (data, final, base)
        targets = range(n_targets)
        print(mode, sw, "with focuses", round(final.output), final.totals(), "| none", round(base.output),
              base.totals(), flush=True)
    print(f"searches done in {time.time() - t0:.0f}s")

    L = ["# Search over German focuses (first version)", "",
         "Generated by `optimize.py`. **Proxy objective** (equipment produced; the tables show military factory-months), not the chance of winning.",
         "Not a proven optimum (beam search over focus chains). Not validated against the game.", "",
         "- optimistic: conditions that cannot be evaluated are true, other countries give in when asked;",
         "- prudent: unknown conditions about other countries are false, they answer with their first option.", "",
         f"Horizon {horizon}, beam width {width}, {len(targets)} focuses with an effect the proxy can feel.", "",
         "| Mode | Switch to military | Proxy | Civ / mil / dock | States | Proxy without focuses |",
         "|---|---|---:|---|---:|---:|"]
    for (mode, sw), (_, f, b) in runs.items():
        L.append(f"| {mode} | {sw[:7]} | {f.output:.0f} | {' / '.join(map(str, f.totals()))} | {len(f.mine())} "
                 f"| {b.output:.0f} |")
    for mode in ("optimistic", "prudent"):
        sw, (data, best, _) = max(((s, r) for (m, s), r in runs.items() if m == mode), key=lambda p: p[1][1].output)
        L += ["", f"## Best {mode} plan found (switch {sw[:7]})", "",
              "| # | Completed | Focus | Effect seen by the model |", "|---:|---|---|---|"]
        L += steps_table(data, sw, best.path)
        L += ["", "Effects on this plan that are not interpreted (worth zero to the search):",
              ", ".join(f"`{k}` x{v}" for k, v in best.ignored.most_common()),
              "", "Conditions assumed true because they could not be evaluated:",
              ", ".join(f"`{k}` x{v}" for k, v in best.assumed.most_common())]
    L += ["", "Absent: decisions, advisors and design companies, law changes, political power, research (two",
          "industry lines at fixed dates), trade, energy, army, war, reactions of other countries."]
    with open(os.path.join(HERE, "notes", "FOCUS_SEARCH.md"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
