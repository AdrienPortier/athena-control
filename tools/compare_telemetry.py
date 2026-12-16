"""Compare une partie d'Athena (toutes les nations à l'IA) aux parties enregistrées dans le jeu, pour les sept puissances.

    python tools/compare_telemetry.py 1941-01-01 [graine] [sortie.json]

Les deux enregistrements (output/hoi4_telemetry_1936_1943_run1.log, run2.log) donnent l'écart d'une partie du jeu à l'autre : c'est
la référence à laquelle on compare l'écart d'Athena."""
import datetime as dt
import json
import os
import re
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
TAGS = ("GER", "FRA", "ENG", "SOV", "ITA", "USA", "JAP")
FIELDS = ("civ", "mil", "dock", "mp", "divs", "ships", "stab", "ws", "cp", "casualties", "war", "states")
MONTHS = {m: i + 1 for i, m in enumerate("January February March April May June July August September October November December".split())}


def recorded(path):
    """(année, mois, pays) -> champs, au premier relevé du mois."""
    out = {}
    with open(path, encoding="utf-8", errors="replace") as f:
        for line in f:
            m = re.search(r"ATHENA[12]\|\s*\d+:\d+, (\d+) (\w+), (\d+)\|(\w+)\|(.*)", line)
            if not m or int(m[1]) != 1:
                continue
            row = out.setdefault((int(m[3]), MONTHS[m[2]], m[4]), {})
            for part in m[5].strip().split("|"):
                k, _, v = part.partition("=")
                try:
                    row.setdefault(k, float(v))
                except ValueError:
                    pass
    return out


def observe(w, tag):
    from hoi import forces
    from hoi.modifiers import stability, war_support
    c = w.countries[tag]
    e = c.eco or {}
    return dict(civ=e.get("civ", 0), mil=e.get("mil", 0), dock=e.get("dock", 0), mp=round(forces.manpower_free(w, c) / 1e3, 1),
                divs=len(c.divisions), ships=round(sum(n for n in c.fleet.values() if n > 0)), stab=round(stability(w, c), 3),
                ws=round(war_support(w, c), 3), cp=round(float(c.command_power), 1), casualties=round(c.casualties / 1e3, 1),
                war=int(bool(w.enemies(tag))), states=len(w.owned[tag]))


def play(end, seed=1, report=print):
    import hoi.engine as engine
    from hoi.setup import new_world
    from hoi.world import Settings
    w = new_world(Settings(seed=seed, historical=True), journal=False)
    g = engine.Engine(w)
    g.start()
    rows, start = {}, time.time()
    held = {t: False for t in TAGS}
    while w.date < end:
        g.day()
        if w.date.day == 1:
            for t in TAGS:
                rows[w.date.year, w.date.month, t] = observe(w, t)
            if w.date.month in (1, 7):
                report(w.date, f"{time.time() - start:.0f} s", flush=True)
                for t in TAGS:
                    report(t, {k: round(v / 1e3, 1) for k, v in w.countries[t].losses.most_common(4)}, flush=True)
        for t in TAGS:
            if w.countries[t].capitulated != held[t]:
                held[t] = w.countries[t].capitulated
                report(w.date, t, "capitule" if held[t] else "revient", flush=True)
    return rows, dict(guerres=sorted((str(d), "-".join(sorted(p))) for p, d in w.war_dates.items() if set(p) & set(TAGS)),
                      erreurs=dict(w.errors))


def main():
    real = [recorded(os.path.join(ROOT, "output", f"hoi4_telemetry_1936_1943_run{i}.log")) for i in (1, 2)]
    if sys.argv[1].endswith(".json"):                    # relire une partie déjà jouée
        saved = json.load(open(sys.argv[1], encoding="utf-8"))
        rows = {(int(k.split("|")[0]), int(k.split("|")[1]), k.split("|")[2]): v for k, v in saved.pop("rows").items()}
        extra = saved
    else:
        rows, extra = play(dt.date.fromisoformat(sys.argv[1]), int(sys.argv[2]) if len(sys.argv) > 2 else 1)
    for y, m in sorted({k[:2] for k in rows}):
        if m not in (1, 7):
            continue
        print(f"\n--- {y}-{m:02d}   Athena (jeu 1 / jeu 2)")
        for t in TAGS:
            mine, a, b = rows[y, m, t], real[0].get((y, m, t), {}), real[1].get((y, m, t), {})
            print(t, "  ".join(f"{k} {mine[k]:g} ({a.get(k, float('nan')):g}/{b.get(k, float('nan')):g})" for k in FIELDS))
    print(extra.get("guerres"))
    if len(sys.argv) > 3:
        with open(sys.argv[3], "w", encoding="utf-8") as f:
            json.dump(dict(rows={"|".join(map(str, k)): v for k, v in rows.items()}, **extra), f, ensure_ascii=False, indent=1, default=str)


if __name__ == "__main__":
    from reproducible import ensure
    ensure()
    main()
