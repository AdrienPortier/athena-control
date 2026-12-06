"""How often and when each war, alliance and surrender happens over many worlds.

Run from sim/:  python -m hoi.trajectories [worlds] [end] [historical|non_historical]
Writes ../TRAJECTOIRES_<setting>.md. The frequencies are those of the simulator, with all the assumptions of
engine.ASSUMPTIONS: they are not those of the game until the rules are validated.
"""
import datetime as dt
import math
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WATCHED = {"declare_war": "déclare la guerre à", "join_faction": "entre dans", "create_faction": "crée",
           "capitulation": "capitule devant"}


def events(seed, historical, end):
    """(actor, event, object) -> first date, for one world."""
    from .engine import simulate
    from .world import Settings
    w = simulate(Settings(seed=seed, historical=historical), end=end).w
    out = {}
    for row in w.journal.rows:
        date, actor, _, event = row[:4]
        if event in WATCHED:
            out.setdefault((actor, event, str(row[4])), date)
    return out


def wilson(k, n, z=1.96):
    """95 % interval of a frequency."""
    if not n:
        return (0.0, 1.0)
    p = k / n
    centre = p + z * z / (2 * n)
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    scale = 1 + z * z / n
    return (max(0.0, (centre - half) / scale), min(1.0, (centre + half) / scale))


def summarise(worlds):
    """Rows (key, count, probability, interval, 10th, median, 90th date), most frequent first."""
    dates = {}
    for world in worlds:
        for key, date in world.items():
            dates.setdefault(key, []).append(date)
    n = len(worlds)
    rows = []
    for key, found in dates.items():
        found.sort()
        pick = lambda q: found[round(q * (len(found) - 1))]
        rows.append((key, len(found), len(found) / n, wilson(len(found), n), pick(0.1), pick(0.5), pick(0.9)))
    return sorted(rows, key=lambda r: (-r[1], r[5], r[0]))


def report(rows, n, setting, end, path):
    lines = [f"# Trajectoires simulées, IA {setting}, jusqu'au {end:%d/%m/%Y}, {n} mondes", "",
             "Fréquences du simulateur, sous ses hypothèses ; pas encore validées contre le jeu.", "",
             "| Pays | Événement | Objet | Fréquence | Intervalle à 95 % | Date médiane | 10 % – 90 % |",
             "|---|---|---|---:|---|---|---|"]
    for (actor, event, what), _, p, (low, high), first, median, last in rows:
        lines.append(f"| {actor} | {WATCHED[event]} | {what} | {p:.0%} | {low:.0%} – {high:.0%} | {median:%m/%Y} "
                     f"| {first:%m/%Y} – {last:%m/%Y} |")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")


def main(n=12, end=dt.date(1940, 1, 1), setting="historical", folder=ROOT):
    started = time.time()
    with ProcessPoolExecutor(max_workers=min(n, max(1, (os.cpu_count() or 2) // 2))) as pool:
        worlds = list(pool.map(events, range(1, n + 1), [setting == "historical"] * n, [end] * n))
    path = os.path.join(folder, f"TRAJECTOIRES_{setting}.md")
    report(summarise(worlds), n, "historique" if setting == "historical" else "non historique", end, path)
    print(f"{n} mondes en {time.time() - started:.0f} s -> {path}")


if __name__ == "__main__":
    args = sys.argv[1:]
    main(int(args[0]) if args else 12,
         dt.date.fromisoformat(args[1]) if len(args) > 1 else dt.date(1940, 1, 1),
         args[2] if len(args) > 2 else "historical")
