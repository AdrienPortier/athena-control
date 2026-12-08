"""Lot N0 (PLAN_V6, niveau 0 du papier) : état initial 1936-01-01 des 7 puissances, Athena contre la télémétrie du jeu.

Compteurs discrets : usines civiles, militaires, chantiers navals, usines civiles libres, divisions, navires, États.
Critère de la porte G1 : écart relatif < 1 % sur chaque compteur. Écart relatif = |a - j| / ((|a| + |j|) / 2).
Source du jeu : journal de télémétrie existant (aucun lancement du jeu). Sortie : output/level0_check.json.
Reprise : python tools/level0_check.py [journal.log]
"""
import datetime as dt, json, sys

sys.path.insert(0, ".")
from tools.game_noise_from_logs import parse

TAGS = ["GER", "ENG", "FRA", "ITA", "JAP", "SOV", "USA"]
KEYS = ("civ", "mil", "dock", "divs", "ships", "states")   # free_civ exclu : definitions non comparables (voir PLAN_V3 §17)


def fleet_count(c):
    return int(round(sum(c.fleet.values())))


def athena_state():
    from hoi.setup import new_world
    from hoi.world import Settings
    w = new_world(Settings(seed=1, historical=True), journal=False)
    out = {}
    for t in TAGS:
        c = w.countries[t]
        out[t] = {"civ": c.eco["civ"], "mil": c.eco["mil"], "dock": c.eco["dock"], "free_civ": c.eco.get("free"),
                  "divs": len(c.divisions), "ships": fleet_count(c), "states": len(w.owned[t])}
    return out


def main(log):
    from hoi.replay_identity import engine_version
    A = athena_state()
    d0 = dt.date(1936, 1, 1)
    rows = []
    for t in TAGS:
        g = parse(log, t)[d0]
        for k in KEYS:
            a, j = A[t][k], g.get(k)
            if a is None or j is None:
                continue
            m = (abs(a) + abs(j)) / 2
            rows.append({"pays": t, "compteur": k, "athena": a, "jeu": j, "ecart": a - j, "relatif": abs(a - j) / m if m else 0.0})
    print(f"{'pays':5s}{'compteur':10s}{'Athena':>8s}{'jeu':>8s}{'écart':>7s}{'relatif':>9s}")
    for r in rows:
        print(f"{r['pays']:5s}{r['compteur']:10s}{r['athena']:8.0f}{r['jeu']:8.0f}{r['ecart']:7.0f}{r['relatif']:9.1%}" + ("" if r["relatif"] < 0.01 else "   <-- >= 1 %"))
    bad = [r for r in rows if r["relatif"] >= 0.01]
    print(f"\n{len(rows)} compteurs, {len(bad)} à 1 % ou plus ; moteur {engine_version()} ; journal {log}")
    json.dump({"engine_version": engine_version(), "log": log, "rows": rows}, open("output/level0_check.json", "w"), indent=1)
    return rows


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "output/hoi4_telemetry_1936_1943_run1.log")
