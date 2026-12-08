"""Bruit du jeu estimé à partir de journaux de télémétrie de parties identiques (sans relancer le jeu).

Usage : python tools/game_noise_from_logs.py run1.log run2.log [pays=GER]
Pour chaque variable et chaque date mensuelle commune : écart relatif |a-b| / moyenne ; sortie par variable à 1 an, 3 ans, fin.
"""
import datetime as dt, re, statistics, sys


def parse(path, tag):
    out = {}
    pat = re.compile(r"ATHENA([12])\| ([^|]+)\|" + tag + r"\|(.*)")
    for line in open(path, encoding="utf-8", errors="replace"):
        m = pat.search(line)
        if not m:
            continue
        try:
            d = dt.datetime.strptime(m.group(2).strip(), "%H:%M, %d %B, %Y").date()
        except ValueError:
            continue
        kv = {}
        for x in m.group(3).split("|"):
            if "=" in x:
                k, v = x.split("=", 1)
                try:
                    kv[k.strip()] = float(v)
                except ValueError:
                    pass
        out.setdefault(d, {}).update(kv)
    return out


def main(a, b, tag="GER"):
    A, B = parse(a, tag), parse(b, tag)
    dates = sorted(set(A) & set(B))
    res = {}
    for d in dates:
        for k in set(A[d]) & set(B[d]):
            x, y = A[d][k], B[d][k]
            m = (abs(x) + abs(y)) / 2
            res.setdefault(k, []).append((d, abs(x - y) / m if m > 1e-9 else 0.0, x, y))
    print(f"{tag} : {len(dates)} dates communes, {dates[0]} -> {dates[-1]}")
    print(f"{'variable':14s}{'à 1 an':>10s}{'à 3 ans':>10s}{'fin':>10s}   (écart relatif entre les deux parties)")
    rows = {}
    for k, v in sorted(res.items()):
        def at(year):
            c = [r for r in v if r[0] >= dt.date(year, 1, 1)]
            return c[0][1] if c else float("nan")
        rows[k] = (at(1937), at(1939), v[-1][1])
        print(f"{k:14s}{rows[k][0]:10.3f}{rows[k][1]:10.3f}{rows[k][2]:10.3f}")
    return rows, dates


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else "GER")
