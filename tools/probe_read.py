"""Relevés du mod de mesure (tools/sandbox_mod.py) : game.log -> CSV date ; pays ; rang ; organisation ; force.

    python tools/probe_read.py <game.log> > releves.csv

Le rang est l'ordre des lignes d'un pays à une même heure : les divisions étant identiques, il ne les suit pas."""
import re
import sys
from collections import Counter

LINE = re.compile(r"\[(\d{4}\.\d\d\.\d\d\.\d\d)\].*?PROBE\|(\w+)\|org=([\d.]+)\|str=([\d.]+)")


def read(lines):
    seen, out = Counter(), []
    for line in lines:
        m = LINE.search(line)
        if m:
            date, tag, org, strength = m.groups()
            seen[date, tag] += 1
            out.append((date, tag, seen[date, tag], float(org), float(strength)))
    return out


if __name__ == "__main__":
    with open(sys.argv[1], encoding="utf-8", errors="replace") as f:
        print("date;pays;rang;organisation;force")
        for row in read(f):
            print(";".join(map(str, row)))
