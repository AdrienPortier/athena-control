"""Securing continental Europe under the game's rules: one focus slot, war goals, alliances.

Decisions searched: the priority order of the diplomatic focuses, how many economy focuses come first,
and the date of the switch to military factories. A country is secured when allied, puppet or conquered.
Not validated against the game. See rules.py / RULES.md for the focus routes and conditions.
Run: python campaign.py   (writes CAMPAIGN.md and output/campaign.png; about 15 min, all cores)
"""
import bisect
import csv
import datetime as dt
import os
import random
import re
import time
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from types import SimpleNamespace

import numpy as np

import army
import chain
import game
import gamedata as g
import rules
import war

HERE = os.path.dirname(os.path.abspath(__file__))
START, END = dt.date(1936, 1, 1), dt.date(1946, 1, 1)
STEP = 7
OCCUPIED = 0.35                 # share of a conquered country's military factories Germany can use
REGROUP = 45                    # days between two campaigns
SUCCESS = 0.8                   # a war is fought only if it wins this often within DEADLINE
DEADLINE, SEEDS = 120, 8
GARRISON, LAND_SHARE, TRAINING = 0.3, 0.6, 90
EFFICIENCY, DEFENDER_CONSCRIPTION = 0.5, 0.015
SIZES = (40, 60, 80, 100, 120, 140, 160, 200)      # German divisions in the war table
YEARS = (1936, 1938, 1940, 1942)                   # defender strength in the war table
SWITCHES = ("1936-01-01", "1936-07-01", "1937-01-01")
ECONOMY_FIRST = (0, 2, 4, 6, 8, 10, 14)
MINUTES = 5

# focuses of the other branches, left out (allies are enough, so the ally routes are used)
BANNED = {"GER_" + n for n in ("befriend_czechoslovakia", "integrate_czechoslovakia", "danzig_for_slovakia",
                               "influence_the_benelux", "invade_italy", "operation_felix", "operation_isabella",
                               "influence_the_baltics", "utilize_the_nordliche_gesellschaft", "war_with_greece",
                               "the_swiss_gold", "heed_von_neuraths_concerns")}
GOALS = ["anschluss", "demand_sudetenland", "fate_of_czechoslovakia", "reassert_eastern_claims",
         "expand_claims_in_baltic", "danzig_or_war", "form_rome_berlin_axis", "around_maginot",
         "operation_weserubung", "war_with_france", "operation_tannenbaum", "secure_finland",
         "subjugate_romanian_economy", "alliance_with_spain", "alliance_with_portugal", "fate_of_yugoslavia",
         "second_ljubljana_award"]
# what completing a focus does (read from the rewards; assumption: allies accept, war targets refuse)
ALLY = {"form_rome_berlin_axis": ["ITA"], "subjugate_romanian_economy": ["ROM"], "secure_finland": ["FIN"],
        "alliance_with_spain": ["SPR"], "alliance_with_portugal": ["POR"], "fate_of_czechoslovakia": ["HUN"]}
WARGOAL = {"expand_claims_in_baltic": ["LIT", "LAT", "EST"], "danzig_or_war": ["POL"],
           "around_maginot": ["HOL", "LUX", "BEL"], "operation_weserubung": ["DEN"], "war_with_france": ["FRA"],
           "operation_tannenbaum": ["SWI"], "fate_of_yugoslavia": ["YUG"], "second_ljubljana_award": ["GRE"]}
GUARANTEED = {"POL", "BEL", "FRA", "YUG"}      # attacking them means war with Britain and France (POL: assumed)
GROUP = {tag: focus for focus, tags in WARGOAL.items() for tag in tags}
# countries that must already be German-held or allied so that the target can be attacked by land
CONTEXT = {"POL": [], "LIT": [], "LAT": ["LIT"], "EST": ["LIT", "LAT"], "HOL": [], "BEL": ["HOL", "LUX"], "LUX": [],
           "DEN": [], "FRA": [], "SWI": [], "YUG": ["AUS", "HUN"], "GRE": ["AUS", "HUN", "YUG"]}
UNCOVERED = {"NOR": "war goal exists but needs a naval invasion (not modelled)",
             "SWE": "demand needs a state of Norway first", "BUL": "no German focus", "ALB": "no German focus"}


def continental(world):
    """Provinces of the European landmass reached from Berlin, straits included."""
    continent = {}
    with open(g.path("map", "definition.csv"), encoding="utf-8", errors="replace") as f:
        for row in csv.reader(f, delimiter=";"):
            if len(row) >= 8 and row[0].isdigit():
                continent[int(row[0])] = int(row[7])
    near = {p: list(q) for p, q in world.near.items()}
    with open(g.path("map", "adjacencies.csv"), encoding="utf-8", errors="replace") as f:
        for row in csv.reader(f, delimiter=";"):
            if len(row) > 2 and row[0].isdigit() and row[1].isdigit() and row[2] == "sea":
                a, b = int(row[0]), int(row[1])
                if a in near and b in near and b not in near[a]:
                    near[a].append(b)
                    near[b].append(a)
    world.near = {p: tuple(sorted(q)) for p, q in near.items()}
    seen, todo = {6521}, [6521]
    while todo:
        for q in world.near[todo.pop()]:
            if q not in seen and continent.get(q) == 1:
                seen.add(q)
                todo.append(q)
    return seen


def focus_set():
    """The diplomatic focuses with their prerequisites, avoiding the banned branches."""
    tree = rules.Tree()

    def closure(name, seen=()):
        out = {}
        for group in tree.prerequisites(name):
            options = []
            for f in group:
                if f not in BANNED and f not in seen:
                    sub = closure(f, seen + (name,))
                    if sub is not None:
                        options.append(sub)
            if not options:
                return None
            out.update(min(options, key=lambda c: sum(tree.days(f) for f in c)))
        out[name] = True
        return out

    needed = {}
    for goal in GOALS:
        needed.update(closure("GER_" + goal))
    info = {}
    for f in needed:
        body = tree.focuses[f]
        found = re.search(r"has_army_manpower = \{ size > (\d+)", rules.text(game.get(body, "available", [])))
        info[f] = dict(pre=tree.prerequisites(f), days=tree.days(f),
                       excl={x for k, _, v in body if k == "mutually_exclusive" for _, x in game.items(v)},
                       men=int(found.group(1)) if found else 0)
    if "Gotterdammerung" in g.installed_dlcs():       # the manpower line of the anschluss is the no-DLC branch
        info["GER_anschluss"]["men"] = 0
    return list(needed), info


class World:
    """Everything fixed: countries, armies, the war table and the economy plans."""

    def __init__(self, workers):
        t0 = time.time()
        arsenal = army.Arsenal()
        ger = army.Nation(arsenal, "GER")
        world = war.Map()
        region = continental(world)
        data = game.Data("GER", strict=True)
        state_of = {p: s.id for s in data.states.values() for p in s.provinces if p in region}
        owner = {p: data.states[i].owner for p, i in state_of.items()}
        world.owner = dict(owner)
        self.data, self.state_of, self.owner = data, state_of, owner
        self.countries = {}
        for tag in sorted(set(owner.values()) - {"GER", "SOV", "ENG", "TUR"}):
            mine = {state_of[p] for p, o in owner.items() if o == tag}
            total = Counter()
            for i in mine:
                s = data.states[i]
                total["mil"] += s.buildings["arms_factory"]
                total["people"] += s.manpower
            if any(owner.get(p) == tag for p in world.vp):
                self.countries[tag] = total
        self.infantry = ger.division(["infantry"] * 6 + ["artillery_brigade"] * 2)
        self.base = [(n, s) for _, n, s in ger.army()]
        self.base_divisions = sum(n for n, _ in self.base)
        self.base_men = sum(n * s["manpower"] for n, s in self.base)
        nations = {t: army.Nation(arsenal, t) for t in self.countries}
        self.focuses, self.info = focus_set()
        self.table = self.war_table(world, nations, workers)
        print(f"war table: {len(self.table)} cases, {time.time() - t0:.0f}s", flush=True)
        with ProcessPoolExecutor(len(SWITCHES)) as pool:
            found = pool.map(chain.search, [(True, sw, dt.date(1939, 6, 1)) for sw in SWITCHES])
            self.economy = {sw: [f for _, f in r[1]] for sw, r in zip(SWITCHES, found)}
        print(f"economy plans done, {time.time() - t0:.0f}s", flush=True)

    def defender(self, nation, tag, year):
        units = [(n, s) for _, n, s in nation.army()]
        stats = nation.division(["infantry"] * 9)
        a = self.countries[tag]
        produced = (dt.date(year, 1, 1) - START).days * a["mil"] * game.MIL_SPEED * EFFICIENCY * LAND_SHARE
        spare = max(0.0, a["people"] * DEFENDER_CONSCRIPTION - sum(n * s["manpower"] for n, s in units))
        extra = int(min(produced // stats["ic"], spare // stats["manpower"]))
        if not units:
            extra = max(extra, 4)
        return units + [(extra, stats)]

    def war_table(self, world, nations, workers):
        """(target, German divisions, year) -> (share of wins, median days, mean German losses in IC)."""
        cases, jobs = [], []
        for tag, context in CONTEXT.items():
            changed = {p: "GER" for p, o in self.owner.items() if o in context}
            for size in SIZES:
                units = self.base + [(size - self.base_divisions, self.infantry)]
                attack = [(int(round(n * (1 - GARRISON))), s) for n, s in units]
                for year in YEARS:
                    cases.append((tag, size, year))
                    jobs += [("GER", tag, attack, self.defender(nations[tag], tag, year), seed, DEADLINE, changed)
                             for seed in range(SEEDS)]
        results = war.campaigns(world, jobs, workers)
        table = {}
        for k, case in enumerate(cases):
            chunk = results[k * SEEDS:(k + 1) * SEEDS]
            won = sorted(d for d, _, _ in chunk if d)
            table[case] = (len(won) / SEEDS, won[len(won) // 2] if won else None,
                           float(np.mean([c[2] for c in chunk])))
        return table

    def war(self, tag, divisions, day):
        """Table value, rounding the German army down and the date up (both against Germany)."""
        size = bisect.bisect_right(SIZES, divisions) - 1
        if size < 0:
            return 0.0, None, 0.0
        year = YEARS[min(len(YEARS) - 1, bisect.bisect_left(YEARS, day.year))]
        return self.table[tag, SIZES[size], year]


def play(w, plan, trace=False):
    """One game. plan = (priority order of diplomatic focuses, economy focuses first, switch date)."""
    order, first, switch = plan
    s = game.Game(w.data, switch)
    economy = [f for f in w.economy[switch] if f not in w.info]
    done, secured, goals, log = set(), {}, [], []
    taken_economy, current, losses, extra_ic = 0, None, 0.0, 0.0
    history, busy_until, p, at_war = [(START, 0.0)], START, 1.0, False
    occupied = 0.0
    rank = {f: k for k, f in enumerate(order)}
    annexed = set()                                    # states whose people can be recruited

    def divisions(day):
        past = day - dt.timedelta(days=TRAINING)
        k = bisect.bisect_right(history, (past, float("inf"))) - 1
        produced = history[k][1] if k >= 0 else 0.0
        mine = s.mine()
        people = sum(w.data.states[i].manpower for i in mine if "GER" in w.data.states[i].cores or i in annexed)
        men = people * s.modifiers()["conscription"] - w.base_men
        new = min(max(0.0, produced * LAND_SHARE - losses) // w.infantry["ic"], max(0.0, men) // w.infantry["manpower"])
        return w.base_divisions + int(new)

    def secure(tag, day, how, detail=""):
        if tag in w.countries and tag not in secured:
            secured[tag] = (day, how)
            log.append((day, tag, how, detail))

    def take_states(tag):
        for i, st in w.data.states.items():
            if st.owner == tag:
                s._take(i)
                annexed.add(i)

    def complete(f, day):
        nonlocal at_war
        name = f[4:]
        done.add(f)
        if name == "anschluss":
            take_states("AUS")
            secure("AUS", day, "annexed")
        elif name == "demand_sudetenland":
            for i in (69, 972, 74):
                s._take(i)
                annexed.add(i)
        elif name == "fate_of_czechoslovakia":
            take_states("CZE")
            secure("CZE", day, "annexed")
        for tag in ALLY.get(name, ()):
            secure(tag, day, "ally")
        for tag in WARGOAL.get(name, ()):
            goals.append((tag, rank.get(f, 99)))

    def held(tag, day):
        return tag in secured and secured[tag][0] <= day

    def ready(f, day, army_divisions):
        info = w.info[f]
        if f in done or (current and current == f) or info["excl"] & done:
            return False
        if not all(any(x in done for x in group) for group in info["pre"]):
            return False
        men = w.base_men + (army_divisions - w.base_divisions) * w.infantry["manpower"]
        if men <= info["men"]:
            return False
        name = f[4:]
        if name == "operation_weserubung":            # war with Britain, Danzig held
            return at_war and held("POL", day)
        if name in ("alliance_with_spain", "alliance_with_portugal"):
            return name != "alliance_with_spain" or held("FRA", day)
        if name == "danzig_or_war":                   # declares war at once: only when the army is ready
            return day >= busy_until and w.war("POL", army_divisions, day)[0] >= SUCCESS
        return True

    front = None                                       # focus whose war goals are being fought together
    day = START
    while day < END:
        size = divisions(day)
        # war goals not yet used: fight the one whose focus has the highest priority
        if day >= busy_until:
            queue = sorted(goals, key=lambda x: (GROUP[x[0]] != front, x[1]))
            for tag, _ in queue:
                if tag in secured or not all(c in secured for c in CONTEXT[tag]):
                    continue
                win, days, lost = w.war(tag, size, day)
                if win >= SUCCESS:
                    p *= win
                    losses += lost
                    if tag in GUARANTEED and not at_war:
                        at_war = True
                    if at_war and "GER_around_maginot" in done and ("FRA", 0) not in goals:
                        goals.append(("FRA", rank["GER_war_with_france"]))
                    end = day + dt.timedelta(days=days)
                    secure(tag, end, "war", f"from {day}, {size} divisions, {win:.0%}")
                    occupied += OCCUPIED * w.countries[tag]["mil"]
                    front = GROUP[tag]
                    more = any(t not in secured and GROUP[t] == front for t, _ in goals)
                    busy_until = end if more else end + dt.timedelta(days=REGROUP)
                    break
        # focus slot
        if current is None:
            if "GER_war_with_france" not in done and at_war and all(
                    any(x in done for x in group) for group in w.info["GER_war_with_france"]["pre"]):
                done.add("GER_war_with_france")        # bypassed by the game: already at war with France
                if not any(t == "FRA" for t, _ in goals):
                    goals.append(("FRA", rank["GER_war_with_france"]))
            pick = None
            if taken_economy >= first:
                pick = next((f for f in order if ready(f, day, size)), None)
            if pick is None:
                pick = next((f for f in economy if s.can_take(f)), None)
                if pick:
                    taken_economy += 1
            if pick is None and taken_economy < first:
                first = taken_economy
            if pick:
                current = pick
                s.start(pick)
                if trace:
                    log.append((day, "", "focus", pick[4:]))
        nxt = day + dt.timedelta(days=STEP)
        if current and s.focus_end <= nxt:
            nxt = max(s.focus_end, day + dt.timedelta(days=1))
        before = s.ic
        s.advance(nxt, STEP)
        extra_ic += occupied * game.MIL_SPEED * EFFICIENCY * (nxt - day).days
        history.append((nxt, s.ic + extra_ic))
        day = nxt
        if current and day >= s.focus_end:
            if current in w.info:
                s.focus, s.focus_end = None, None
                complete(current, day)
            else:
                s.finish_focus()
                done.add(current)
            current = None
        if len(secured) == len(w.countries) - len(UNCOVERED):
            break
    last = max((d for d, _ in secured.values()), default=START)
    return dict(secured=secured, last=last, p=p, log=sorted(log, key=lambda x: x[0]))


def score(r):
    """Most countries secured, then the earliest last one, then each as early as possible, then safest."""
    return (len(r["secured"]), -r["last"].toordinal(),
            -sum(d.toordinal() for d, _ in r["secured"].values()), r["p"])


_WORLD = None


def _start(w):
    global _WORLD
    _WORLD = w


def _score(plan):
    return score(play(_WORLD, plan))


def mutate(plan, rng):
    order, first, switch = list(plan[0]), plan[1], plan[2]
    kind = rng.random()
    if kind < 0.1:
        first = rng.choice(ECONOMY_FIRST)
    elif kind < 0.15:
        switch = rng.choice(SWITCHES)
    else:
        for _ in range(rng.choice((1, 1, 2, 3))):
            f = order.pop(rng.randrange(len(order)))
            order.insert(rng.randrange(len(order) + 1), f)
    return tuple(order), first, switch


def search(w, pool, workers):
    t0, rng = time.time(), random.Random(1)
    order = tuple(w.focuses)
    starts = [(order, first, sw) for first in ECONOMY_FIRST for sw in SWITCHES]
    found = sorted(zip(pool.map(_score, starts), starts), reverse=True)
    top, tried, report = found[:8], len(starts), t0
    reference = found[0]
    while time.time() - t0 < 60 * MINUTES:
        plans = [mutate(rng.choice(top)[1], rng) for _ in range(8 * workers)]
        results = list(pool.map(_score, plans, chunksize=4))
        tried += len(plans)
        merged = {plan: value for value, plan in top}
        merged.update(zip(plans, results))
        top = sorted(((v, k) for k, v in merged.items()), reverse=True)[:8]
        if time.time() - report > 30:
            report = time.time()
            count, minus_day = top[0][0][:2]
            print(f"{tried} games: {count} secured by {dt.date.fromordinal(-minus_day)}", flush=True)
    return top[0][1], reference[1], tried


def write(w, best, plain, tried):
    result, first_result = play(w, best, trace=True), play(w, plain)
    checks = []
    for label, name, value in (("half the equipment goes to infantry", "LAND_SHARE", 0.3),
                               ("a fifth of it", "LAND_SHARE", 0.12),
                               ("conquests give nothing", "OCCUPIED", 0.0),
                               ("90 days between wars", "REGROUP", 90),
                               ("20 days between wars", "REGROUP", 20),
                               ("wars need every run won", "SUCCESS", 1.0)):
        old = globals()[name]
        globals()[name] = value
        r = play(w, best)
        globals()[name] = old
        checks.append(f"| {label} | {len(r['secured'])} | {r['last']} |")
    reachable = len(w.countries) - len(UNCOVERED)
    focuses = [x for x in result["log"] if x[2] == "focus"]
    L = ["# Securing continental Europe under the game's rules", "",
         "Generated by `campaign.py`. **Not validated against the game.** Allied or puppet counts as secured.", "",
         f"{tried} games simulated. Local search: the best plan found is not proven optimal.", "",
         "| Plan | Countries secured | Last one on | Product of war success rates |", "|---|---:|---|---:|",
         f"| best found | {len(result['secured'])} of {reachable} | {result['last']} | {result['p']:.0%} |",
         f"| focus order left unsearched | {len(first_result['secured'])} of {reachable} | {first_result['last']} | "
         f"{first_result['p']:.0%} |", "",
         f"Best plan: {best[1]} economy focuses first, switch to military factories {best[2][:7]}.", "",
         "## Countries, in the order they are secured", "", "| Date | Country | How | War details |", "|---|---|---|---|"]
    L += [f"| {d} | {tag} | {how} | {detail} |" for d, tag, how, detail in result["log"] if how != "focus"]
    missing = [t for t in w.countries if t not in result["secured"] and t not in UNCOVERED]
    L += ["", "## Same plan, other assumptions", "", "| Change | Countries secured | Last one on |", "|---|---:|---|",
          f"| reference | {len(result['secured'])} | {result['last']} |"] + checks
    L += ["", f"Reachable but not secured: {', '.join(missing) or 'none'}.", "",
          "Outside the model (not counted): " + "; ".join(f"{t}: {why}" for t, why in UNCOVERED.items()) + ".", "",
          "## Focus order of the best plan", "",
          " > ".join(f"`{name}` ({d:%Y-%m})" for d, _, _, name in focuses), "",
          "## Assumptions (mine, not read from the game)", "",
          "- allies accept every alliance and Austria and Czechoslovakia give in; every war target refuses",
          "- Poland is guaranteed by Britain and France; the western front is only held by the garrison while Germany",
          "  fights elsewhere (no Allied attack); Britain sends no troops",
          f"- {GARRISON:.0%} of divisions in garrison, {REGROUP} days between wars, one war at a time, war fought only "
          f"if it succeeds in {SUCCESS:.0%} of {SEEDS} runs",
          f"- {OCCUPIED:.0%} of conquered military factories used; {LAND_SHARE:.0%} of military output goes to infantry "
          f"divisions, ready after {TRAINING} days; resources, air, navy, supply and forts ignored",
          "- political conditions of other countries (government, ideology drift) assumed met; political power ignored",
          "- starting armies of the targets plus infantry from their factories; they do not react to Germany",
          "- side effects of the diplomatic focuses on the economy ignored"]
    with open(os.path.join(HERE, "notes", "CAMPAIGN.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(L) + "\n")
    figure(w, result)
    print("\n".join(L))


def figure(w, result):
    import matplotlib.pyplot as plt
    import maps
    m = maps.World()
    xs = [m.cx[p] for p in w.owner]
    ys = [m.cy[p] for p in w.owner]
    crop = (int(np.percentile(xs, 0.3)) - 20, int(np.percentile(xs, 99.7)) + 20,
            int(np.percentile(ys, 0.3)) - 20, int(max(ys)) + 20)
    colours = {"war": (0.16, 0.47, 0.84), "annexed": (0.11, 0.69, 0.48), "ally": (0.93, 0.63, 0.0)}
    base = np.ones((len(m.cx), 3)) * 0.9
    for p, o in w.owner.items():
        if o == "GER":
            base[p] = (0.35, 0.35, 0.38)
        elif o in result["secured"]:
            base[p] = colours[result["secured"][o][1]]
        elif o in w.countries:
            base[p] = (0.72, 0.72, 0.72)
    fig, ax = plt.subplots(figsize=(10, 8), layout="constrained")
    m.paint(ax, None, crop, base=base)
    for tag, (day, _) in result["secured"].items():
        pts = np.array([(m.cx[p], m.cy[p]) for p, o in w.owner.items() if o == tag])
        x, y = np.median(pts, axis=0)
        ax.text(x, y, f"{day:%m.%y}", ha="center", va="center", fontsize=6.5,
                bbox=dict(boxstyle="round,pad=0.15", fc="white", ec="none"))
    from matplotlib.patches import Patch
    names = {"war": "conquered", "annexed": "annexed without war", "ally": "ally"}
    handles = [Patch(color=c, label=names[k]) for k, c in colours.items()]
    handles += [Patch(color=(0.35, 0.35, 0.38), label="Germany 1936"), Patch(color=(0.72,) * 3, label="not secured")]
    ax.legend(handles=handles, loc="upper left", fontsize=8)
    ax.set_title("Best plan found: date each country is secured (month.year). Simulated, not validated", fontsize=10)
    fig.savefig(os.path.join(HERE, "output", "campaign.png"), dpi=180)
    plt.close(fig)


def main():
    t0 = time.time()
    workers = max(1, (os.cpu_count() or 2) - 1)
    w = World(workers)
    with ProcessPoolExecutor(workers, initializer=_start, initargs=(w,)) as pool:
        best, plain, tried = search(w, pool, workers)
    write(w, best, plain, tried)
    print(f"done in {time.time() - t0:.0f}s")


if __name__ == "__main__":
    main()
