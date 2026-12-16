"""Effet d'une pénurie de ressources sur une chaîne : sur la production du jour et sur le gain d'efficacité.

    python tools/shortage.py <dossier des sauvegardes datées> <journal>

Pour chaque chaîne en manque, entre deux jours consécutifs :
  sortie = speed(D) / (base x somme e(D-1) x (1 + M))           M lu sur les chaînes sans manque du même pays
  gain   = (e(D) - e(D-1)) / (0,001 x plafond² / e(D-1))        plafond et g lus par `modifier@`"""
import collections
import datetime
import glob
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from tools import step0  # noqa: E402


def load(folder, log_path):
    with open(log_path, encoding="utf-8", errors="replace") as f:
        rows = re.findall(r"\[(\d{4}\.\d\d\.\d\d)\.\d\d\].*?ATHENA\|(\w+)\|(\w+)=(-?[\d.]+)", f.read())
    log = collections.defaultdict(dict)
    for date, country, token, value in rows:
        log[datetime.date(*map(int, date.split(".")))][country, token] = float(value)
    saves = sorted((step0.read_save(p) for p in glob.glob(os.path.join(folder, "TEST_FAIL_*.hoi4"))), key=lambda s: s[0])
    return saves, log, [(a, b) for a, b in zip(saves, saves[1:]) if b[0] - a[0] == datetime.timedelta(days=1)]


def observations(folder, log_path):
    saves, log, pairs = load(folder, log_path)
    for before, after in pairs:
        said = log[after[0]]
        clean = collections.defaultdict(list)
        for key, x in after[2].items():
            y = before[2].get(key)
            if not x["manufacturer"] and x["lack"] == 0 and y and y["n"] == x["n"]:
                clean[key[0], key[1]].append(x["speed"] / (step0.BASE[key[1]] * y["eff"]) - 1)
        for key, x in after[2].items():
            y = before[2].get(key)
            if x["lack"] == 0 or not y or y["n"] != x["n"]:
                continue
            country, kind, _ = key
            token = step0.TOKENS[0] if kind == "military_lines" else step0.TOKENS[1]
            values = clean.get((country, kind))
            multiplier = sum(values) / len(values) if values else said.get((country, token))
            if multiplier is None:
                continue
            cap = 0.5 + said.get((country, "production_factory_max_efficiency_factor"), 0.0)
            g = said.get((country, "production_factory_efficiency_gain_factor"), 0.0)
            gains = [(a - b) / (0.001 * cap * cap / b) for a, b in zip(x["efficiencies"][:x["n"]], y["efficiencies"][:y["n"]])
                     if b > 0 and a < cap - 1e-6]
            yield {"date": after[0], "country": country, "kind": kind[:3], "n": x["n"], "org": x["manufacturer"],
                   "exact": bool(values), "missing": [(r, a, m) for r, a, m in x["resources"] if m > 0],
                   "amounts": [(r, a) for r, a, _ in x["resources"]],
                   "out": x["speed"] / (step0.BASE[kind] * y["eff"] * (1 + multiplier)),
                   "gain": sum(gains) / len(gains) if gains else None, "g": g}


if __name__ == "__main__":
    for o in observations(sys.argv[1], sys.argv[2]):
        print(o["date"], o["country"], o["kind"], "usines", o["n"], "org" if o["org"] else "---",
              "M", "chaînes" if o["exact"] else "journal", "manque", o["missing"],
              "sortie %.4f" % o["out"], "gain %s" % ("-" if o["gain"] is None else "%.4f" % o["gain"]), "g", o["g"])
