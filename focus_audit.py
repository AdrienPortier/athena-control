"""Audit of the German focus tree: durations, nesting, factory rewards, and what the simulator makes of them.

The rewards are counted here from the files, independently of game.py, then compared with game.py.
Run: python focus_audit.py   (writes FOCUS_AUDIT.md)
"""
import datetime as dt
import itertools
import os
from collections import Counter

import game
import gamedata as g
from clausewitz import parse_file, items, get, values
from rules import text

HERE = os.path.dirname(os.path.abspath(__file__))
BUILD = {"industrial_complex": "civ", "arms_factory": "mil", "dockyard": "dock", "infrastructure": "infra"}
KINDS = ("civ", "mil", "dock", "slots", "research", "infra")


class Audit:
    def __init__(self):
        self.d = game.Data("GER")
        self.f = self.d.focuses
        self.dlcs = self.d.dlcs
        self.hidden = {n for n, b in self.f.items() if not self.dlc_ok(get(b, "allow_branch", []))}
        self.visible = self.reachable()

    # ---------- structure ----------
    def dlc_ok(self, block):
        """Only the has_dlc lines of allow_branch: what the installation itself hides."""
        for k, v in items(block):
            if k == "has_dlc" and v not in self.dlcs:
                return False
            if k == "NOT" and any(kk == "has_dlc" and vv in self.dlcs for kk, vv in items(v)):
                return False
        return True

    def groups(self, n):
        return [[x for _, x in items(v)] for k, _, v in self.f[n] if k == "prerequisite"]

    def excluded(self, n):
        return {x for k, _, v in self.f[n] if k == "mutually_exclusive" for _, x in items(v)}

    def reachable(self):
        ok = set()
        while True:
            new = {n for n in self.f if n not in ok and n not in self.hidden
                   and all(any(x in ok for x in group) for group in self.groups(n))}
            if not new:
                return ok
            ok |= new

    def days(self, n):
        cost = get(self.f[n], "cost", "10")
        return int(float(self.d.constants.get(cost, cost)) * 7)

    def chain(self, n, seen=()):
        """A cheap set of focuses ending with n: for each prerequisite group, its cheapest member."""
        out = {}
        for group in self.groups(n):
            options = [self.chain(x, seen + (n,)) for x in group if x in self.visible and x not in seen]
            options = [o for o in options if o is not None]
            if not options:
                return None
            out.update(min(options, key=lambda c: sum(self.days(x) for x in c)))
        out[n] = True
        return out

    # ---------- which focuses can exist in the same game ----------
    def solve(self, goals, government=None, exempt=frozenset()):
        """Cheapest set of focuses holding all goals, closed under prerequisites, without any exclusion.
        None: no game can have them all. Only prerequisites, exclusions, DLC and `has_government` are used,
        so a combination found possible may still be blocked by another condition.
        `exempt`: focuses taken before the change of government."""
        best = [None, float("inf")]

        def rec(pending, chosen, cost):
            if cost >= best[1]:
                return
            if not pending:
                best[0], best[1] = chosen, cost
                return
            f, rest = pending[0], pending[1:]
            if f in chosen:
                return rec(rest, chosen, cost)
            if f not in self.visible or self.excluded(f) & chosen or any(f in self.excluded(c) for c in chosen):
                return
            if government and f not in exempt and any(
                    k == "has_government" and v != government for k, v in items(get(self.f[f], "available", []))):
                return
            new = chosen | {f}
            open_groups = [gr for gr in self.groups(f) if not new & set(gr)]
            for combo in itertools.product(*open_groups):
                rec(list(combo) + rest, new, cost + self.days(f))

        rec(["GER_" + x for x in goals], frozenset(), 0)
        return best[0]

    # ---------- rewards, counted from the files ----------
    def count(self, block, out, sure=True, times=1, depth=0, via=""):
        """Adds (kind, quantity, sure, via) rows. `sure` is False under a condition, choice or event."""
        previous = None
        for k, _, v in block:
            if k in ("effect_tooltip", "custom_effect_tooltip", "tooltip", "log", "ai_chance", "limit"):
                continue
            if k == "add_building_construction":
                kind = BUILD.get(get(v, "type"))
                if kind:
                    level = get(v, "level", 1)
                    out.append((kind, times * int(float(level)), sure, via))
            elif k == "add_offsite_building":
                kind = BUILD.get(get(v, "type"))
                if kind:
                    out.append((kind, times * int(float(get(v, "level", 1))), sure, via + " offsite"))
            elif k == "add_extra_state_shared_building_slots":
                out.append(("slots", times * int(float(v)), sure, via))
            elif k == "add_research_slot":
                out.append(("research", times * int(float(v)), sure, via))
            elif not isinstance(v, list):
                if v == "yes" and k in self.d.scripted and depth < 6:
                    self.count(self.d.scripted[k], out, sure, times, depth + 1, via)
            elif k in ("if", "IF", "else_if", "else", "ELSE", "random_list", "random"):
                self.count(v, out, False, times, depth + 1, via)
            elif k in ("country_event", "news_event"):
                ident = get(v, "id")
                self.event(ident, out, depth, times)
            elif k.startswith(("every_", "random_")) and "state" in k:
                amount = get(v, "random_select_amount")
                n = int(float(amount)) if amount else 1
                self.count(v, out, sure and not k.startswith("every_"), times * n, depth + 1,
                           via + (" per state" if k.startswith("every_") else ""))
            elif len(k) == 3 and k.isupper() and k not in ("NOT", "AND", "GER"):
                continue                                     # another country's buildings
            elif k.isdigit():
                self.count(v, out, sure, times, depth + 1, via)
            else:
                self.count(v, out, sure, times, depth + 1, via)
        for k, _, v in block:
            if k in ("country_event", "news_event") and not isinstance(v, list):
                self.event(v, out, depth, times)

    def event(self, ident, out, depth, times):
        body = self.d.events.get(ident)
        if body is None or depth > 3:
            return
        for k, _, v in body:
            if k in ("immediate", "option"):
                self.count(v, out, False, times, depth + 1, f" event {ident}")

    def rewards(self, n):
        rows = []
        for key in ("select_effect", "completion_reward"):
            self.count(get(self.f[n], key, []), rows)
        sure, maybe = Counter(), Counter()
        for kind, q, certain, _ in rows:
            (sure if certain else maybe)[kind] += q
        return sure, maybe, rows

    # ---------- what game.py does with the same reward ----------
    def simulated(self, n, late):
        s = game.Game(self.d)
        for f in self.chain(n) or ():
            if f != n:
                s.done.add(f)
        if late:
            s.day = dt.date(1939, 1, 1)
            for tag in ("AUS", "CZE"):
                s.annex(tag)
        civ0, mil0, dock0 = s.totals()
        extra0 = sum(s.level[i][game.EXTRA] for i in s.mine())
        s.apply(get(self.f[n], "completion_reward", []), "GER")
        civ, mil, dock = s.totals()
        return Counter(civ=civ - civ0, mil=mil - mil0, dock=dock - dock0,
                       slots=sum(s.level[i][game.EXTRA] for i in s.mine()) - extra0)


BRANCHES = {"historical": ("remilitarize_the_rhineland", "fascism"),
            "monarchist": ("revive_the_kaiserreich_ww", "neutrality"),
            "democratic": ("re_establish_free_elections_ww", "democratic"),
            "communist": ("start_the_proletarian_revolution", "communism")}
CHOICES = {"Poland": ("danzig_or_war", "danzig_for_slovakia", None),
           "USSR": ("war_with_the_ussr", "alliance_with_the_ussr", None),
           "Pact": ("molotov_ribbentrop_pact", None),
           "Italy": ("form_rome_berlin_axis", "invade_italy", None),
           "West": ("around_maginot", "influence_the_benelux", None),
           "Britain": ("operation_sea_lion", None)}


def combinations(a):
    feasible = {}
    L = ["", "## What can and cannot be in the same game", "",
         "Exact test on prerequisites, exclusions, DLC and government. It removes combinations **of focuses**:",
         "a war removed here may still be reached by justifying a war goal or by another branch's focus.", "",
         "| Branch | Combinations tested | Possible | Eliminated |", "|---|---:|---:|---:|"]
    options = list(itertools.product(*CHOICES.values()))
    for name, (root, gov) in BRANCHES.items():
        before = a.solve([root]) or frozenset()
        ok = [o for o in options if a.solve([root] + [x for x in o if x], gov, before) is not None]
        L.append(f"| {name} | {len(options)} | {len(ok)} | {len(options) - len(ok)} |")
        feasible[name] = ok
    L += [f"| total | {4 * len(options)} | {sum(map(len, feasible.values()))} | "
          f"{4 * len(options) - sum(map(len, feasible.values()))} |", "",
          "Choices tested: " + "; ".join(f"{k}: " + " / ".join(x or "none" for x in v) for k, v in CHOICES.items()) + ".",
          "", "Why combinations are eliminated (single choices closed to a branch, then pairs of different choices):", ""]
    for name, (root, gov) in BRANCHES.items():
        before = a.solve([root]) or frozenset()
        groups = {x: k for k, v in CHOICES.items() for x in v if x}
        alone = [x for x in groups if a.solve([root, x], gov, before) is not None]
        closed = [x for x in groups if x not in alone]
        pairs = [f"{x} + {y}" for x, y in itertools.combinations(alone, 2)
                 if groups[x] != groups[y] and a.solve([root, x, y], gov, before) is None]
        L.append(f"- **{name}**: closed: {', '.join(closed) or 'none'}; incompatible pairs: {', '.join(pairs) or 'none'}")
    gov = "fascism"
    root = BRANCHES["historical"][0]
    L += ["", "## Shortest time for whole strategies (focuses only, one after the other, no economy focus)", "",
          "| Strategy | Focuses | Days | Not before |", "|---|---:|---:|---|"]
    plans = {"Poland, France": ["danzig_or_war", "around_maginot", "war_with_france"],
             "+ landing in Britain": ["danzig_or_war", "around_maginot", "war_with_france", "operation_sea_lion"],
             "+ pact, then war on the USSR": ["danzig_or_war", "around_maginot", "war_with_france",
                                              "operation_sea_lion", "molotov_ribbentrop_pact", "war_with_the_ussr",
                                              "form_rome_berlin_axis"]}
    for label, goals in plans.items():
        got = a.solve([root] + goals, gov)
        if got is None:
            L.append(f"| {label} | - | - | impossible |")
        else:
            days = sum(a.days(x) for x in got)
            L.append(f"| {label} | {len(got)} | {days} | {dt.date(1936, 1, 1) + dt.timedelta(days=days)} |")
    return L


def fmt(c):
    return ", ".join(f"{k} {c[k]}" for k in KINDS if c[k]) or "-"


def main():
    a = Audit()
    short = lambda x: x.replace("GER_", "")
    vis = sorted(a.visible)
    L = ["# German focus tree: audit", "", "Generated by `focus_audit.py` from the installed files. Not checked in game.", "",
         "## Timing (defines, NFocus)", "",
         "- one cost point = 7 days (`FOCUS_POINT_DAYS`); focuses progress in war as in peace;",
         "- up to 10 days of progress are saved while no focus is selected (`MAX_SAVED_FOCUS_PROGRESS`);",
         "- `bypass` completes a focus without its time and, as far as I know, without its reward (engine, not verified).",
         "", "| Duration | Focuses available with this installation |", "|---:|---:|"]
    L += [f"| {d} days | {n} |" for d, n in sorted(Counter(a.days(x) for x in vis).items())]
    L += ["", "## Nesting", "",
          f"- {len(a.f)} focuses in the single tree `german_focus`, no shared focus;",
          f"- {len(a.visible)} reachable with the installed DLC, {len(a.f) - len(a.visible)} hidden "
          "(branches replaced by Götterdämmerung);",
          "- several `prerequisite` blocks: all needed (AND); several focuses in one block: one is enough (OR);",
          f"- {sum(len(a.groups(x)) > 1 for x in vis)} focuses need two or more branches; "
          f"{sum(any(len(gr) > 1 for gr in a.groups(x)) for x in vis)} offer alternative routes;",
          f"- {sum(bool(a.excluded(x)) for x in vis)} exclude another focus;",
          f"- {sum(get(a.f[x], 'bypass') not in (None, []) for x in vis)} have a bypass, "
          f"{sum(get(a.f[x], 'cancel') not in (None, []) for x in vis)} a cancel condition, "
          f"{sum(get(a.f[x], 'select_effect') not in (None, []) for x in vis)} an effect as soon as selected.",
          "", "## Focuses that give factories, building slots or research slots", "",
          "'Sure' is what the reward gives unconditionally; 'conditional' depends on an `if`, a choice or an event",
          "(an upper bound: alternative branches are added together).",
          "'Earliest' is a cheap prerequisite chain taken back to back from 1936, conditions ignored.",
          "'Simulator' is what `game.py` adds when the reward is applied (1936 state; 1939 state with Austria and",
          "Czechoslovakia if different).", "",
          "| Focus | Days | Chain: focuses / days | Earliest | Sure | Conditional | Simulator | Needs |",
          "|---|---:|---|---|---|---|---|---|"]
    rows, mismatch = [], []
    for n in vis:
        sure, maybe, _ = a.rewards(n)
        if not any(sure[k] + maybe[k] for k in ("civ", "mil", "dock", "slots", "research")):
            continue
        chain = a.chain(n)
        total = sum(a.days(x) for x in chain)
        early, late = a.simulated(n, False), a.simulated(n, True)
        sim = fmt(early) + (f" (1939: {fmt(late)})" if late != early else "")
        needs = " & ".join(" or ".join(short(x) for x in gr) for gr in a.groups(n)) or "-"
        excl = ", ".join(short(x) for x in a.excluded(n))
        rows.append((total, f"| `{short(n)}` | {a.days(n)} | {len(chain)} / {total} | "
                     f"{dt.date(1936, 1, 1) + dt.timedelta(days=total)} | {fmt(sure)} | {fmt(maybe)} | {sim} | "
                     f"{needs}{f'; excludes {excl}' if excl else ''} |"))
        for k in ("civ", "mil", "dock", "slots"):
            if sure[k] and early[k] < sure[k] and late[k] < sure[k]:
                mismatch.append((short(n), k, sure[k], early[k], late[k]))
            elif (early[k] or late[k]) and max(early[k], late[k]) > sure[k] + maybe[k]:
                mismatch.append((short(n), k, sure[k] + maybe[k], early[k], late[k]))
    L += [r for _, r in sorted(rows)]
    totals = Counter()
    for n in vis:
        sure, maybe, _ = a.rewards(n)
        if sure["civ"] or maybe["civ"]:
            totals["focuses"] += 1
            totals["sure"] += sure["civ"]
            totals["maybe"] += maybe["civ"]
    L += ["", f"Civilian factories: {totals['focuses']} reachable focuses give some ({totals['sure']} sure, up to "
          f"{totals['maybe']} more under conditions). Exclusive branches mean no game can take them all.", "",
          "## Disagreements between the files and the simulator", "",
          "| Focus | Kind | Files say | Simulator 1936 | Simulator 1939 |", "|---|---|---:|---:|---:|"]
    L += [f"| `{n}` | {k} | {w} | {e} | {l} |" for n, k, w, e, l in mismatch] or ["| none | | | | |"]
    L += combinations(a)
    L += ["", "## Not counted here", "",
          "- factories obtained by annexation, puppets or trade;",
          "- decisions unlocked by a focus, and national spirits that change construction speed or consumer goods;",
          "- continuous focuses."]
    with open(os.path.join(HERE, "notes", "FOCUS_AUDIT.md"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
