"""The whole chain: focuses and switch date -> factories -> equipment -> divisions -> war.

Question answered: how likely is Germany to take Poland, depending on the date of the attack, the plan
and the division design? Nothing is validated against the game.

Run: python chain.py   (writes CHAIN.md and output/chain_poland.png; a few minutes, all cores)
"""
import datetime as dt
import os
import time
from concurrent.futures import ProcessPoolExecutor

import numpy as np

import army
import game
import optimize
import war

HERE = os.path.dirname(os.path.abspath(__file__))
WAR_DATES = ("1937-01-01", "1937-07-01", "1938-07-01", "1939-09-01")
SWITCHES = ("1936-01-01", "1936-07-01", "1937-01-01", "1938-01-01")
TRAINING = 90               # days: equipment produced later than this does not reach the front in time
LAND_SHARE = 0.6            # share of military output going to the infantry divisions
GARRISON = 0.3              # share of German divisions kept away from Poland
DEADLINE = 90               # days to make Poland surrender
RUNS = 40
POLISH_SWITCH = "1937-07-01"
DESIGNS = {"6 inf + 1 art": (6, 1), "6 inf + 2 art": (6, 2), "7 inf + 1 art": (7, 1)}


def search(job):
    strict, switch, horizon = job
    data = game.Data(strict=strict)
    best = optimize.beam_search(data, switch, horizon, optimize.valuable(data), width=8)
    final = optimize.replay(data, switch, best.path, horizon)
    return final.ic, best.path, dict(final.owner), final.totals()


def plain(data, switch, horizon):
    s = optimize.no_focus(data, switch, horizon)
    return s.ic, [], dict(s.owner), s.totals()


def manpower_left(data, owner, nation, tag):
    """Men available for new divisions: core population x conscription law, minus the 1936 army."""
    start = game.Game(data)
    people = sum(s.manpower for i, s in data.states.items() if owner.get(i) == tag and tag in s.cores)
    used = sum(n * stats["manpower"] for _, n, stats in nation.army())
    return max(0.0, people * start.modifiers()["conscription"] - used)


def reduce_army(units, share):
    return [(int(round(n * (1 - share))), s) for n, s in units]


def main():
    t0 = time.time()
    arsenal = army.Arsenal()
    ger, pol = army.Nation(arsenal, "GER"), army.Nation(arsenal, "POL")
    data = {tag: game.Data(tag) for tag in ("GER", "POL")}
    world = war.Map()
    state_of = {p: s.id for s in data["GER"].states.values() for p in s.provinces}
    polish = pol.division(*pol.templates["Dywizja Piechoty"])
    designs = {name: ger.division(["infantry"] * i + ["artillery_brigade"] * a) for name, (i, a) in DESIGNS.items()}
    horizons = {w: dt.date.fromisoformat(w) - dt.timedelta(days=TRAINING) for w in WAR_DATES}

    jobs = [(strict, sw, horizons[w]) for w in WAR_DATES for strict in (True, False) for sw in SWITCHES
            if dt.date.fromisoformat(sw) < horizons[w]]
    with ProcessPoolExecutor(max(1, (os.cpu_count() or 2) - 1)) as pool:
        found = dict(zip(jobs, pool.map(search, jobs)))
    print(f"{len(jobs)} focus searches in {time.time() - t0:.0f}s", flush=True)

    plans = {}                     # (war date, plan name) -> (ic, switch, path, owner, factories)
    for w, horizon in horizons.items():
        switches = [sw for sw in SWITCHES if dt.date.fromisoformat(sw) < horizon]
        options = {"no focus": [(plain(data["GER"], sw, horizon), sw) for sw in switches],
                   "focuses, prudent": [(found[True, sw, horizon], sw) for sw in switches],
                   "focuses, optimistic": [(found[False, sw, horizon], sw) for sw in switches]}
        for name, results in options.items():
            (ic, path, owner, totals), sw = max(results, key=lambda r: r[0][0])
            plans[w, name] = (ic, sw, path, owner, totals)

    poland = {w: plain(data["POL"], POLISH_SWITCH, h) for w, h in horizons.items()}

    def armies(w, plan, design, land_share, garrison):
        ic, _, _, owner, _ = plans[w, plan]
        stats = designs[design]
        new = int(min(ic * land_share // stats["ic"],
                      manpower_left(data["GER"], owner, ger, "GER") // stats["manpower"]))
        attack = reduce_army([(n, s) for _, n, s in ger.army()] + [(new, stats)], garrison)
        pic, _, powner, _ = poland[w]
        pnew = int(min(pic * land_share // polish["ic"],
                       manpower_left(data["POL"], powner, pol, "POL") // polish["manpower"]))
        defend = [(n, s) for _, n, s in pol.army()] + [(pnew, polish)]
        changed = {p: owner[i] for p, i in state_of.items() if owner.get(i) == "GER"}
        return attack, defend, changed

    def evaluate(cases, land_share=LAND_SHARE, garrison=GARRISON):
        built = [armies(w, plan, design, land_share, garrison) for w, plan, design in cases]
        jobs = [("GER", "POL", a, d, seed, 150, owner) for a, d, owner in built for seed in range(RUNS)]
        results = war.campaigns(world, jobs)
        out = {}
        for k, case in enumerate(cases):
            chunk = results[k * RUNS:(k + 1) * RUNS]
            won = sorted(day for day, _, _ in chunk if day)
            out[case] = dict(p=sum(day <= DEADLINE for day in won) / RUNS,
                             median=won[len(won) // 2] if len(won) > RUNS / 2 else None,
                             vp=float(np.mean([c[1] for c in chunk])),
                             ger=sum(n for n, _ in built[k][0]), pol=sum(n for n, _ in built[k][1]))
        return out

    cases = [(w, plan, design) for w, plan in plans for design in designs]
    results = evaluate(cases)
    print(f"{len(cases) * RUNS} campaigns done, {time.time() - t0:.0f}s", flush=True)
    best = {key: max((c for c in cases if c[:2] == key), key=lambda c: (results[c]["p"], results[c]["vp"]))
            for key in plans}

    L = ["# Germany takes Poland: the whole chain", "",
         "Generated by `chain.py`. **Not validated.** The war model has no air, navy, supply, forts, doctrines",
         "or planning; decisions, advisors, law changes and research choices are missing.", "",
         f"Win = Poland surrenders within {DEADLINE} days. {RUNS} campaigns per line (about ±15 points). The plan is the",
         "one producing the most equipment, with production counted until "
         f"{TRAINING} days before the attack.", "",
         "| Attack | Plan | Switch to mil | Equipment produced (IC) | German / Polish divisions | Best design | Win | Median day |",
         "|---|---|---|---:|---|---|---:|---:|"]
    for (w, plan), case in best.items():
        ic, sw, *_ = plans[w, plan]
        r = results[case]
        L.append(f"| {w[:7]} | {plan} | {sw[:7]} | {ic:.0f} | {r['ger']} / {r['pol']} | {case[2]} | {r['p']:.0%} | "
                 f"{r['median'] or '-'} |")

    L += ["", "## Sensitivity to the scenario (prudent plan, its best design)", "",
          "| Attack | Reference | Nothing kept in garrison | Half kept in garrison | Land share 0.4 |",
          "|---|---:|---:|---:|---:|"]
    refs = [best[w, "focuses, prudent"] for w in WAR_DATES]
    columns = [evaluate(refs, garrison=0.0), evaluate(refs, garrison=0.5), evaluate(refs, land_share=0.4)]
    for case in refs:
        L.append(f"| {case[0][:7]} | {results[case]['p']:.0%} | " + " | ".join(f"{c[case]['p']:.0%}" for c in columns) + " |")

    L += ["", "## Focus order of the prudent plans", ""]
    for w in WAR_DATES:
        path = plans[w, "focuses, prudent"][2]
        L += [f"**Attack {w[:7]}** (switch {plans[w, 'focuses, prudent'][1][:7]}): "
              + " > ".join(f"`{f.replace('GER_', '')}`" for _, f in path), ""]
    L += ["## Scenario choices (mine, not read from the game)", "",
          f"- land share {LAND_SHARE}, garrison {GARRISON}, training {TRAINING} days, Polish switch {POLISH_SWITCH[:7]}",
          "- Poland: no focus tree, builds civilian then military factories; no allies enter the war",
          "- efficiency starts at 10% and rises towards 50% (law assumed), existing lines included"]
    with open(os.path.join(HERE, "notes", "CHAIN.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(L) + "\n")
    print("\n".join(L))
    figure(results, best)
    print(f"total {time.time() - t0:.0f}s")


def figure(results, best):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(8, 4), layout="constrained")
    x = [dt.date.fromisoformat(w) for w in WAR_DATES]
    for plan, colour in (("no focus", "#2a78d6"), ("focuses, prudent", "#1baf7a"),
                         ("focuses, optimistic", "#eda100")):
        ax.plot(x, [100 * results[best[w, plan]]["p"] for w in WAR_DATES], color=colour, lw=2, marker="o",
                ms=8, label=plan)
    ax.set_ylim(-3, 103)
    ax.set_ylabel(f"Poland surrenders within {DEADLINE} days (%)", fontsize=8)
    ax.set_xlabel("date of the attack", fontsize=8)
    ax.tick_params(labelsize=7)
    ax.grid(color="#e4e3df", lw=0.6)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    ax.legend(fontsize=8, frameon=False)
    ax.set_title("Simulated, not validated", fontsize=10, loc="left")
    fig.savefig(os.path.join(HERE, "output", "chain_poland.png"), dpi=180)
    plt.close(fig)


if __name__ == "__main__":
    main()
