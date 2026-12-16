"""Étape 0 du plan : les prises sur le jeu.

    python -m autoengine.step0_grip run       # quatre parties (environ 40 min, jeu caché)
    python -m autoengine.step0_grip report    # compare les sauvegardes

Partie A : continue, écrit la sauvegarde source vers le 6 janvier puis des sauvegardes aux 13 janvier et 11 février.
Parties B et C : chargent la source et vont aux mêmes dates (B contre C : le jeu est-il déterministe ? A contre B : charger
change-t-il la suite ?). Partie D : charge la source après avoir ajouté des stocks à un pays (la modification tient-elle ?)."""
import collections
import json
import os
import re
import sys

from autoengine import harness, state

DAYS = ["1936.1.12", "1936.2.10"]


def add_stock(text, tag="FRA", extra=1000):
    """Ajoute `extra` unités à chaque stock d'équipement d'un pays."""
    start = text.index("\ncountries={")
    m = re.compile(r"\n\t%s=\{" % tag).search(text, start)
    end = text.index("\n\t}", m.end())
    body = text[m.end():end]
    i = body.index("\n\t\tproduction={")
    j = body.index("\n\t\t}", i + 3)
    block, n = re.subn(r"(amount=)(\d+(?:\.\d+)?)(\s*\n\t+\})",
                       lambda x: x[1] + str(float(x[2]) + extra) + x[3], body[i:j])
    print("stocks modifiés :", n, flush=True)
    return text[:m.end()] + body[:i] + block + body[j:] + text[end:]


def run():
    a = harness.run("step0_A", ["1936.1.5"] + DAYS)
    if not a["saves"]:
        raise SystemExit("la partie A n'a rien écrit")
    source = min(a["saves"], key=lambda p: [int(x) for x in re.findall(r"\d+", os.path.basename(p))[-3:]])
    print("source :", os.path.basename(source), flush=True)
    for name, edit in (("step0_B", None), ("step0_C", None), ("step0_D", add_stock)):
        r = harness.run(name, DAYS, load=source, edit=edit)
        if not r["saves"]:
            print(name, ": rien écrit, on s'arrête là", flush=True)
            break


def saves_by_date(name):
    with open(os.path.join(harness.OUT, name, "run.json"), encoding="utf-8") as f:
        r = json.load(f)
    return {re.search(r"(\d{4}_\d+_\d+)\.hoi4$", p)[1]: p for p in r["saves"]}


def report():
    runs = {n: saves_by_date(n) for n in ("step0_A", "step0_B", "step0_C", "step0_D")
            if os.path.exists(os.path.join(harness.OUT, n, "run.json"))}
    for n, d in runs.items():
        print(n, ":", " ".join(sorted(d)))
    for x, y in (("step0_B", "step0_C"), ("step0_A", "step0_B"), ("step0_B", "step0_D")):
        if x not in runs or y not in runs:
            continue
        for date in sorted(set(runs[x]) & set(runs[y])):
            a, b = state.read(runs[x][date]), state.read(runs[y][date])
            d = state.diff(a, b)
            branches = collections.Counter("/".join(state.shape(p).split("/")[:3]) for p in d)
            print("%s vs %s au %s : %d variables différentes sur %d" % (x, y, date, len(d), len(a)))
            for k, n in branches.most_common(8):
                print("     %7d  %s" % (n, k))


if __name__ == "__main__":
    {"run": run, "report": report}[sys.argv[1]]()
