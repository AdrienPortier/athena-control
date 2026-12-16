"""Runs the economy, compares it with the logged game, draws figures, writes ECONOMY.md.

Run: python economy_report.py
"""
import datetime as dt
import os
from dataclasses import replace

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

import economy as e
import maps

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "output")
LOG = os.path.join(HERE, "..", "tools", "match_logs", "match_20261204_035524.log")
BLUE, AQUA, YELLOW, INK, GRID = "#2a78d6", "#1baf7a", "#eda100", "#0b0b0b", "#e4e3df"
WAR = "1939-09-01"
ANSCHLUSS = dt.date(1938, 3, 1)


def style(ax, title, ylabel):
    ax.set_title(title, fontsize=10, loc="left")
    ax.set_ylabel(ylabel, fontsize=8)
    ax.tick_params(labelsize=7)
    ax.grid(color=GRID, lw=0.6)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)


def months(a, b):
    out, d = [], dt.date.fromisoformat(a)
    while d <= dt.date.fromisoformat(b):
        out.append(d.isoformat())
        d = dt.date(d.year + d.month // 12, d.month % 12 + 1, 1)
    return out


def fig_trajectories(runs):
    fig, axs = plt.subplots(1, 2, figsize=(11, 3.8), layout="constrained")
    for (label, r), colour in zip(runs, (BLUE, AQUA, YELLOW)):
        x = [h["date"] for h in r["history"]]
        axs[0].plot(x, [h["civ"] for h in r["history"]], color=colour, lw=2, label=label)
        axs[1].plot(x, [h["mil"] for h in r["history"]], color=colour, lw=2, label=label)
    style(axs[0], "Civilian factories", "factories")
    style(axs[1], "Military factories", "factories")
    axs[0].legend(fontsize=8, frameon=False)
    fig.suptitle("Germany, simulated construction only (no focuses, no annexations)", fontsize=11)
    fig.savefig(os.path.join(OUT, "economy_trajectories.png"), dpi=180)
    plt.close(fig)


def fig_observed(obs, sim, label):
    obs = [o for o in obs if o["date"] < ANSCHLUSS]
    sim = [h for h in sim["history"] if h["date"] < ANSCHLUSS]
    fig, axs = plt.subplots(1, 2, figsize=(11, 3.8), layout="constrained")
    for data, colour, name in ((obs, INK, "logged game"), (sim, BLUE, "simulator, " + label)):
        x = [d["date"] for d in data]
        axs[0].plot(x, [d["civ"] + d["mil"] for d in data], color=colour, lw=2, label=name)
        axs[1].plot(x, [100 * d.get("cg", d.get("cg_ratio")) for d in data], color=colour, lw=2, label=name)
    style(axs[0], "Civilian + military factories", "factories")
    style(axs[1], "Consumer goods ratio", "%")
    axs[1].set_ylim(0, 70)
    axs[0].legend(fontsize=8, frameon=False)
    fig.suptitle("Before the Anschluss: logged game against simulator", fontsize=11)
    for ax in axs:
        ax.xaxis.set_major_formatter(matplotlib.dates.DateFormatter("%m/%y"))
    fig.savefig(os.path.join(OUT, "economy_vs_log.png"), dpi=180)
    plt.close(fig)


def fig_tradeoff(sweep):
    x = [dt.date.fromisoformat(s) for s, _ in sweep]
    fig, axs = plt.subplots(1, 3, figsize=(11, 3.5), layout="constrained")
    series = [("Military factories, Sep 1939", [e.at(r, WAR)["mil"] for _, r in sweep]),
              ("Military factory-months until Sep 1939", [r["mil_months"] for _, r in sweep]),
              ("Civilian factories, Sep 1939", [e.at(r, WAR)["civ"] for _, r in sweep])]
    for ax, (title, y) in zip(axs, series):
        ax.plot(x, y, color=BLUE, lw=2)
        style(ax, title, "")
        ax.set_xlabel("date of switch to military", fontsize=8)
        ax.xaxis.set_major_locator(matplotlib.dates.YearLocator())
        ax.xaxis.set_major_formatter(matplotlib.dates.DateFormatter("%Y"))
        i = max(range(len(y)), key=y.__getitem__)
        ax.plot(x[i], y[i], "o", color=BLUE, ms=8)
        first_half = i < len(y) / 2
        ax.annotate(f"max {y[i]:.0f} ({x[i]:%m/%Y})", (x[i], y[i]), fontsize=8,
                    ha="left" if first_half else "right", va="center",
                    xytext=(10 if first_half else -10, 2), textcoords="offset points")
        ax.margins(y=0.1)
    fig.suptitle("What the switch date trades off", fontsize=11)
    fig.savefig(os.path.join(OUT, "economy_switch.png"), dpi=180)
    plt.close(fig)


def fig_map(country, result, label):
    w = maps.World()
    crop = w.europe()
    # zoom on Germany
    pts = [(w.cx[p], w.cy[p]) for s in country.states.values() if s.owner == "GER" and s.id != 5
           for p in s.provinces]
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    crop = (int(min(xs)) - 30, int(max(xs)) + 30, int(min(ys)) - 30, int(max(ys)) + 30)
    new = {}
    for _, state, kind in result["built"]:
        new.setdefault(kind, {}).setdefault(state, 0)
        new[kind][state] += 1
    fig, axs = plt.subplots(1, 2, figsize=(11, 4.6), layout="constrained")
    for ax, kind, title in ((axs[0], "industrial_complex", "New civilian factories"),
                            (axs[1], "arms_factory", "New military factories")):
        w.choropleth(ax, fig, lambda s: new.get(kind, {}).get(s.id, 0), title, crop, cmap="Blues")
    fig.suptitle(f"Where the simulator builds, 1936 to Sep 1939 ({label})", fontsize=11)
    fig.savefig(os.path.join(OUT, "economy_map.png"), dpi=180)
    plt.close(fig)


def main():
    os.makedirs(OUT, exist_ok=True)
    ger = e.Country("GER")
    dates = months("1936-01-01", WAR)
    sweep = [(d, e.simulate(ger, e.Policy(switch=d))) for d in dates]
    runs = [(f"switch {d[:7]}", e.simulate(ger, e.Policy(switch=d)))
            for d in ("1937-01-01", "1938-01-01", "1939-01-01")]
    fig_trajectories(runs)
    fig_tradeoff(sweep)
    obs = e.observed(LOG)
    mid = runs[1][1]
    fig_observed(obs, mid, "switch 1938-01")
    fig_map(ger, mid, "switch 1938-01")

    L = ["# Economy simulator: first results", "",
         "Generated by `economy_report.py`. **Not validated.** Construction only: no focuses, decisions,",
         "advisors, trade needs, annexations or war.", "",
         "## Starting situation read from the files", "",
         f"- starting ideas: {', '.join(ger.ideas)}",
         f"- combined modifiers: " + ", ".join(f"{k} {v:+.2f}" for k, v in ger.base_modifiers().items()
                                              if "production_speed" in k or "consumer" in k),
         "", "## Switch date (civilian factories before, military after)", "",
         "| Switch | Civ Sep 1939 | Mil Sep 1939 | Mil factory-months |", "|---|---:|---:|---:|"]
    for d, r in sweep[::6]:
        h = e.at(r, WAR)
        L.append(f"| {d[:7]} | {h['civ']} | {h['mil']} | {r['mil_months']:.0f} |")

    L += ["", "## Infrastructure first (switch 1938-01)", "",
          "| States raised to infrastructure 5 first | Civ Sep 1939 | Mil Sep 1939 | Mil factory-months |",
          "|---:|---:|---:|---:|"]
    for n in (0, 2, 4, 6):
        r = e.simulate(ger, e.Policy(switch="1938-01-01", infra_states=n))
        h = e.at(r, WAR)
        L.append(f"| {n} | {h['civ']} | {h['mil']} | {r['mil_months']:.0f} |")

    L += ["", "## Sensitivity to the assumptions", "",
          "Best switch date for each criterion, when one assumption changes.", "",
          "| Variant | Best switch, mil Sep 1939 | Mil | Best switch, factory-months | Factory-months |",
          "|---|---|---:|---|---:|"]
    base = e.Assumptions()
    variants = [("reference", base),
                ("factory speed 4 (no power)", replace(base, powered_speed=4.0)),
                ("infrastructure +10% per level", replace(base, infra_per_level=0.1)),
                ("8 civs spent on imports", replace(base, trade_civs=8)),
                ("consumer goods factor +0.5", replace(base, cg_factor_extra=0.5)),
                ("no industry research", replace(base, techs=()))]
    for name, a in variants:
        rs = [(d, e.simulate(ger, e.Policy(switch=d), a)) for d in dates]
        d1, r1 = max(rs, key=lambda p: e.at(p[1], WAR)["mil"])
        d2, r2 = max(rs, key=lambda p: p[1]["mil_months"])
        L.append(f"| {name} | {d1[:7]} | {e.at(r1, WAR)['mil']} | {d2[:7]} | {r2['mil_months']:.0f} |")

    L += ["", "## Horizon", "",
          "Same economy run further (still no war, no conquests): best switch date for the number of",
          "military factories and for military factory-months at the horizon.", "",
          "| Horizon | Best switch, mil at horizon | Mil | Best switch, factory-months |",
          "|---|---|---:|---|"]
    for horizon in (WAR, "1941-06-01", "1943-01-01"):
        end = dt.date.fromisoformat(horizon)
        rs = [(d, e.simulate(ger, e.Policy(switch=d), end=end)) for d in months("1936-01-01", horizon)]
        d1, r1 = max(rs, key=lambda p: e.at(p[1], horizon)["mil"])
        d2, _ = max(rs, key=lambda p: p[1]["mil_months"])
        L.append(f"| {horizon[:7]} | {d1[:7]} | {e.at(r1, horizon)['mil']} | {d2[:7]} |")

    last = [o for o in obs if o["date"] < ANSCHLUSS][-1]
    L += ["", "## Against the logged game, before the Anschluss", "",
          f"Last logged month before March 1938: {last['date']:%Y-%m}.", "",
          "| | Civ | Mil | Total |", "|---|---:|---:|---:|",
          f"| logged, Jan 1936 | {obs[0]['civ']} | {obs[0]['mil']} | {obs[0]['civ'] + obs[0]['mil']} |",
          f"| logged, {last['date']:%Y-%m} | {last['civ']} | {last['mil']} | {last['civ'] + last['mil']} |"]
    h0 = e.at(mid, "1936-01-01")
    L.append(f"| simulator, Jan 1936 | {h0['civ']} | {h0['mil']} | {h0['civ'] + h0['mil']} |")
    for label, r in runs:
        h = e.at(r, last["date"].isoformat())
        L.append(f"| simulator, {label} | {h['civ']} | {h['mil']} | {h['civ'] + h['mil']} |")
    cg = [o["cg"] for o in obs if o["date"] < ANSCHLUSS]
    sg = [h["cg_ratio"] for h in mid["history"] if h["date"] < ANSCHLUSS]
    L += ["", f"Consumer goods ratio: logged {min(cg):.0%} to {max(cg):.0%}, "
          f"simulator {min(sg):.0%} to {max(sg):.0%}. The build choices of that game are unknown.", "",
          "## Assumptions not read from the files", ""]
    L += [f"- `{k}` = {v}" for k, v in vars(base).items()]
    L += ["- consumer goods apply to civilian plus military factories, at least 10%",
          "- build slot bonus does not apply to a state's extra slots",
          "- the economy always has enough energy (check not written)",
          "- construction goes to the state with the best infrastructure, then most free slots"]
    with open(os.path.join(HERE, "notes", "ECONOMY.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
