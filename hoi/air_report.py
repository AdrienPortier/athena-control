"""Control run of the air war: the same campaign with and without aircraft in the air.

Run from sim/:  python -m hoi.air_report [seed] [end]   -> output/aviation_<seed>.png
"""
import datetime as dt
import multiprocessing
import os
import sys

from .plots import OUTPUT

COUNTRIES = [("GER", "Allemagne", "#2a78d6"), ("POL", "Pologne", "#e87ba4"), ("FRA", "France", "#eda100"),
             ("ENG", "Royaume-Uni", "#e34948"), ("SOV", "URSS", "#1baf7a"), ("ITA", "Italie", "#4a3aa7")]


def run(args):
    seed, end, flying = args
    from .air import AirWar
    from .engine import Engine
    from .setup import new_world
    from .world import Settings
    if not flying:
        AirWar.available = lambda self, tag: {}
    w = new_world(Settings(seed=seed))
    engine = Engine(w)
    engine.start()
    theatre = engine.theatre
    series = []
    while w.date < end:
        engine.day()
        if w.date.toordinal() % 7 == 0:
            series.append((w.date,
                           {t: sum(w.countries[t].air.values()) for t, _, _ in COUNTRIES},
                           {t: theatre.air.lost[t] for t, _, _ in COUNTRIES},
                           {t: theatre.air.bombed[t] for t, _, _ in COUNTRIES},
                           {t: theatre.casualties[t] for t, _, _ in COUNTRIES}))
    events = [(row[0], row[1], row[4]) for row in w.journal.rows if row[3] == "capitulation"]
    sorties = {t: dict(v) for t, v in theatre.air.sorties.items()}
    return dict(series=series, events=events, sorties=sorties, kinds=sorted({row[2] for row in w.journal.rows}))


def main(seed=1, end=dt.date(1940, 7, 1)):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    with multiprocessing.Pool(2) as pool:
        with_air, without = pool.map(run, [(seed, end, True), (seed, end, False)])
    fig, axes = plt.subplots(2, 2, figsize=(14, 9), facecolor="#fcfcfb")
    dates = [row[0] for row in with_air["series"]]
    panels = [(axes[0][0], 1, "Avions en stock (avec guerre aérienne)", 1),
              (axes[0][1], 2, "Avions perdus, cumul", 1),
              (axes[1][0], 3, "Niveaux de bâtiments détruits par bombes, cumul", 1)]
    for axis, index, title, scale in panels:
        for tag, label, colour in COUNTRIES:
            axis.plot(dates, [row[index][tag] / scale for row in with_air["series"]], color=colour, lw=2, label=label)
        axis.set_title(title, loc="left")
    axis = axes[1][1]
    for tag, label, colour in COUNTRIES:
        axis.plot(dates, [row[4][tag] / 1000 for row in with_air["series"]], color=colour, lw=2)
        axis.plot(dates, [row[4][tag] / 1000 for row in without["series"]], color=colour, lw=1.2, ls="--")
    axis.set_title("Morts au sol, milliers (plein : avec aviation ; tirets : sans)", loc="left")
    for axis in axes.flat:
        axis.grid(alpha=0.25)
        axis.spines[["top", "right"]].set_visible(False)
    axes[0][0].legend(frameon=False, ncol=3, fontsize=9)
    fig.tight_layout()
    os.makedirs(OUTPUT, exist_ok=True)
    path = os.path.join(OUTPUT, f"aviation_{seed}.png")
    fig.savefig(path, dpi=110)
    for label, result in (("avec", with_air), ("sans", without)):
        last = result["series"][-1]
        print(label, "stock", {t: int(v) for t, v in last[1].items()})
        print(label, "perdus", last[2], "détruits", {t: round(v, 1) for t, v in last[3].items()})
        print(label, "morts", {t: int(v) for t, v in last[4].items()})
        print(label, "capitulations", [(str(a), b, c) for a, b, c in result["events"]])
    print("sorties", with_air["sorties"])
    print(with_air["kinds"])
    print(path)


if __name__ == "__main__":
    from .repro import pin
    pin()
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 1,
         dt.date.fromisoformat(sys.argv[2]) if len(sys.argv) > 2 else dt.date(1940, 7, 1))
