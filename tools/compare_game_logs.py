"""Compare les journaux de télémétrie de plusieurs parties HOI4 : bruit du jeu (même politique, plusieurs lancements).

Usage : python tools/compare_game_logs.py output/noise_1/game.log output/noise_2/game.log ...
Sort, pour chaque variable de ATHENA1/ATHENA2 à la dernière date commune, les valeurs et l'écart-type.
"""
import re, statistics, sys


def last_state(path):
    best = {}
    for line in open(path, encoding="utf-8", errors="replace"):
        m = re.search(r"ATHENA([12])\| ([^|]+)\|GER\|(.*)", line)
        if not m:
            continue
        kv = dict(x.split("=", 1) for x in m.group(3).strip().split("|") if "=" in x)
        best.setdefault(m.group(2), {}).update(kv)
    return best


def main(paths):
    states = [last_state(p) for p in paths]
    common = set.intersection(*[set(s) for s in states])
    key = max(common, key=lambda d: __import__("datetime").datetime.strptime(d.strip(), "%H:%M, %d %B, %Y"))
    print("date commune la plus tardive :", key)
    out = {}
    for var in sorted(states[0][key]):
        try:
            vals = [float(s[key][var]) for s in states]
        except (KeyError, ValueError):
            continue
        sd = statistics.pstdev(vals) if len(vals) > 1 else 0.0
        out[var] = (vals, sd)
        print(f"{var:12s} {vals}  écart-type={sd:.4g}")
    return out


if __name__ == "__main__":
    main(sys.argv[1:])
