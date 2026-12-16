"""Effet d'une pénurie de ressources sur une chaîne : sur la production du jour et sur le gain d'efficacité.

    python tools/shortage.py <dossier des sauvegardes datées> <journal>         # les chaînes en manque
    python tools/shortage.py <dossier> <journal> judge                          # formules de notes/PREDICTIONS_penurie.md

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


def unchanged(before, after):
    """La même chaîne d'un jour à l'autre : mêmes usines, même matériel, aucune efficacité en baisse."""
    return bool(before) and before["n"] == after["n"] and before.get("variant") == after.get("variant") and all(
        a >= b - 1e-9 for a, b in zip(after["efficiencies"][:after["n"]], before["efficiencies"][:before["n"]]))


def observations(folder, log_path):
    saves, log, pairs = load(folder, log_path)
    for before, after in pairs:
        said = log[after[0]]
        clean = collections.defaultdict(list)
        for key, x in after[2].items():
            y = before[2].get(key)
            if not x["manufacturer"] and x["lack"] == 0 and unchanged(y, x):
                clean[key[0], key[1]].append(x["speed"] / (step0.BASE[key[1]] * y["eff"]) - 1)
        for key, x in after[2].items():
            y = before[2].get(key)
            if x["lack"] == 0 or not unchanged(y, x):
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
                     if 0 < b <= a < cap - 1e-6]      # une baisse signale un changement de matériel ou d'usine
            written = step0.BASE[kind] * y["eff"]
            if values:                       # M déduit des chaînes sans manque : précis à l'écriture près
                low_m, high_m = min(values) - 2e-5, max(values) + 2e-5
            else:                            # M lu au journal : tronqué à trois décimales, vers zéro
                low_m = multiplier if multiplier > 0 else multiplier - 0.001
                high_m = multiplier if multiplier < 0 else multiplier + 0.001
            p_low = 1 - (x["speed"] + 1e-5) / (written * (1 + low_m))
            p_high = 1 - (x["speed"] - 1e-5) / (written * (1 + high_m))
            yield {"date": after[0], "country": country, "kind": kind[:3], "n": x["n"], "org": x["manufacturer"],
                   "p": (p_low, p_high), "u": sum(m for _, _, m in x["resources"]),
                   "f": said.get((country, "production_lack_of_resource_penalty_factor")),
                   "exact": bool(values), "missing": [(r, a, m) for r, a, m in x["resources"] if m > 0],
                   "all": [tuple(t) for t in x["resources"]],
                   "out": x["speed"] / (step0.BASE[kind] * y["eff"] * (1 + multiplier)),
                   "gain": sum(gains) / len(gains) if gains else None, "g": g}


PENALTY = {"P1 0,05 (u/n) (1+f)": lambda u, n, f: 0.05 * u / n * (1 + f),
           "P2 (0,05+f) (u/n)": lambda u, n, f: (0.05 + f) * u / n,
           "P3 0,05 (u/n) + f": lambda u, n, f: 0.05 * u / n + f}
GAIN = {"G1 1 + g - p": lambda g, p: 1 + g - p, "G2 (1+g)(1-p)": lambda g, p: (1 + g) * (1 - p)}


def judge(found, org=False):
    """Pour chaque formule : (chaînes compatibles, chaînes jugées, chaînes où elle diffère de toutes ses concurrentes, contre-exemples).
    La pénalité du gain est celle lue sur la sortie (p observé), pour juger G indépendamment de P."""
    found = [o for o in found if o["org"] == org]
    out = {}
    for name, formula in PENALTY.items():
        ok = total = apart = 0
        wrong = []
        for o in found:
            if o["f"] is None:
                continue
            value = formula(o["u"], o["n"], o["f"])
            total += 1
            apart += all(abs(value - other(o["u"], o["n"], o["f"])) > 0.005 for k, other in PENALTY.items() if k != name)
            slack = 0.001 * o["u"] / o["n"] * 0.05 + 2e-4
            if o["p"][0] - slack <= value <= o["p"][1] + slack:
                ok += 1
            else:
                wrong.append((str(o["date"]), o["country"], o["u"], o["n"], o["f"], round(value, 4), [round(v, 4) for v in o["p"]]))
        out[name] = (ok, total, apart, wrong)
    for name, formula in GAIN.items():
        ok = total = apart = 0
        wrong = []
        for o in found:
            if o["gain"] is None:
                continue
            p = sum(o["p"]) / 2
            value = formula(o["g"], p)
            total += 1
            apart += all(abs(value - other(o["g"], p)) > 0.006 for k, other in GAIN.items() if k != name)
            if abs(o["gain"] - value) <= 0.003 + (o["p"][1] - o["p"][0]) / 2:
                ok += 1
            else:
                wrong.append((str(o["date"]), o["country"], o["g"], round(p, 4), round(value, 4), round(o["gain"], 4)))
        out[name] = (ok, total, apart, wrong)
    return out


if __name__ == "__main__" and sys.argv[3:4] == ["judge"]:
    found = list(observations(sys.argv[1], sys.argv[2]))
    for org in (False, True):
        print("chaînes avec organisation" if org else "chaînes sans organisation")
        for name, (ok, total, apart, wrong) in judge(found, org).items():
            print("  %-22s compatible %d/%d ; dont distinctives %d ; contre-exemples : %s" % (name, ok, total, apart, wrong[:4]))
elif __name__ == "__main__":
    for o in observations(sys.argv[1], sys.argv[2]):
        print(o["date"], o["country"], o["kind"], "usines", o["n"], "org" if o["org"] else "---",
              "M", "chaînes" if o["exact"] else "journal", "manque", o["missing"],
              "sortie %.4f" % o["out"], "gain %s" % ("-" if o["gain"] is None else "%.4f" % o["gain"]), "g", o["g"])
