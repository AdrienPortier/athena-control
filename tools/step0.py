"""Étape 0 : par quelles voies observer le jeu à dates rapprochées (plan du 16/12/2026).

    python tools/run_probe.py --step0                                   # la partie, puis le rapport
    python tools/step0.py report <dossier des sauvegardes de la partie>

Le mod remplace les tests du jeu par quatre tests qui échouent exprès (le jeu écrit alors une sauvegarde datée du
lendemain du seuil), et journalise chaque jour des totaux de modificateurs (`modifier@`) de tous les pays qui produisent."""
import collections
import datetime
import glob
import math
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from tools.save_lines import lines  # noqa: E402

LOG = os.path.join(ROOT, "output", "probe", "step0.log")
TESTS_LOG = os.path.join(ROOT, "output", "probe", "step0.tests.log")
# seuils « date > D » : les sauvegardes sont datées des 2 et 3 janvier, puis des 2 et 3 février
THRESHOLDS = {"athena_j1": "1936.1.1", "athena_j2": "1936.1.2", "athena_m1": "1936.2.1", "athena_m2": "1936.2.2"}
TOKENS = ("industrial_capacity_factory", "industrial_capacity_dockyard", "industrial_capacity_factory_powered",
          "industrial_capacity_dockyard_powered", "production_factory_max_efficiency_factor",
          "production_factory_efficiency_gain_factor", "production_factory_start_efficiency_factor",
          "production_lack_of_resource_penalty_factor")
BASE = {"military_lines": 4.5, "naval_lines": 2.5}
STOP = "1936.02.10"


def thresholds(days):
    """Pour chaque jour « AAAA.M.J » donné, deux tests à un jour d'écart : les sauvegardes du lendemain et du surlendemain."""
    out = {}
    for i, day in enumerate(days, 1):
        first = datetime.date(*map(int, day.split(".")))
        second = first + datetime.timedelta(days=1)
        out["athena_%da" % i] = "%d.%d.%d" % (first.year, first.month, first.day)
        out["athena_%db" % i] = "%d.%d.%d" % (second.year, second.month, second.day)
    return out


def build(mod_dir, days=None):
    """Sans `days`, les quatre seuils de l'étape 0. Rend la date à laquelle arrêter la partie."""
    wanted = thresholds(days) if days else THRESHOLDS
    last = max(datetime.date(*map(int, v.split("."))) for v in wanted.values()) + datetime.timedelta(days=8)
    on_actions, tests = os.path.join(mod_dir, "common", "on_actions"), os.path.join(mod_dir, "tests")
    os.makedirs(on_actions)
    os.makedirs(tests)
    logs = "".join('\t\t\t\tset_temp_variable = { athena_x = modifier@%s }\n'
                   '\t\t\t\tlog = "ATHENA|[This.GetTag]|%s=[?athena_x|3]"\n' % (t, t) for t in TOKENS)
    window = ""
    if days:                          # partie longue : ne journaliser qu'autour des sauvegardes
        spans = [datetime.date(*map(int, d.split("."))) for d in days]
        week = datetime.timedelta(days=3)
        window = " OR = { %s }" % " ".join(
            "AND = { date > %d.%d.%d date < %d.%d.%d }" % (a.year, a.month, a.day, b.year, b.month, b.day)
            for a, b in ((d - week, d + week) for d in spans))
    with open(os.path.join(on_actions, "zz_athena_step0.txt"), "w", encoding="utf-8") as f:
        f.write("on_actions = {\n\ton_daily = {\n\t\teffect = {\n\t\t\tif = {\n\t\t\t\tlimit = { OR = { "
                "num_of_military_factories > 0 num_of_naval_factories > 0 }" + window + " }\n" + logs + "\t\t\t}\n\t\t}\n\t}\n}\n")
    with open(os.path.join(tests, "athena_step0.txt"), "w", encoding="utf-8") as f:
        f.write("last_date = %d.%d.%d\ntests = {\n" % (last.year, last.month, last.day)
                + "".join("\t%s = { fail = { date > %s } }\n" % kv for kv in wanted.items()) + "}\n")
    return "%d.%02d.%02d" % (last.year, last.month, last.day)


def read_save(path):
    """Date, version et chaînes (pays, sorte, id) d'une sauvegarde."""
    head = {}
    with open(path, encoding="utf-8", errors="replace") as f:
        for _ in range(40):
            key, _, value = f.readline().strip().partition("=")
            head.setdefault(key, value.strip('"'))
    y, m, d = (int(v) for v in head["date"].split(".")[:3])
    found = {}
    for x in lines(path):
        n = int(x.get("active_factories", 0))
        eff = sum(x["efficiencies"][:n])
        if eff > 0:          # une chaîne sans « speed » produit zéro : elle consomme quand même sa place dans la file
            found[x["country"], x["kind"], x.get("id")] = dict(x, n=n, eff=eff, speed=x.get("speed", 0.0))
    return datetime.date(y, m, d), head.get("version"), found


def gaps(now, efficiencies, said):
    """speed / (base x efficacités) - (1 + modifier@), par chaîne sans pénurie, avec ou sans organisation."""
    out = collections.defaultdict(list)
    for key, x in now.items():
        country, kind, _ = key
        token = TOKENS[0] if kind == "military_lines" else TOKENS[1]
        then = efficiencies.get(key)
        if (country, token) not in said or x["lack"] > 0 or not then or then["n"] != x["n"]:
            continue
        out[x["manufacturer"]].append(x["speed"] / (BASE[kind] * then["eff"]) - (1 + said[country, token]))
    return out


def single_multiplier(before, after, efficiencies, said):
    """Si speed = base x somme(efficacités) x (1 + M) avec un seul M par pays et type : dispersion de M entre les chaînes
    d'un même groupe, et nombre de chaînes dont M tronqué à trois décimales (vers zéro) est le `modifier@` du jour.
    Chaînes sans organisation industrielle ni pénurie, présentes les deux jours avec le même nombre d'usines."""
    groups = collections.defaultdict(list)
    for key, x in after.items():
        country, kind, _ = key
        then = efficiencies.get(key)
        if x["manufacturer"] or x["lack"] > 0 or key not in before or not then or then["n"] != x["n"]:
            continue
        groups[country, kind].append(x["speed"] / (BASE[kind] * then["eff"]) - 1)
    spread = max((max(v) - min(v) for v in groups.values() if len(v) > 1), default=0.0)
    total = equal = 0
    for (country, kind), values in groups.items():
        m = said.get((country, TOKENS[0] if kind == "military_lines" else TOKENS[1]))
        if m is not None:
            total += len(values)
            equal += sum(math.trunc(v * 1000 + math.copysign(0.01, v)) / 1000 == m for v in values)
    return spread, equal, total


def report(folder):
    with open(LOG, encoding="utf-8", errors="replace") as f:
        rows = re.findall(r"\[(\d{4}\.\d\d\.\d\d)\.\d\d\].*?ATHENA\|(\w+)\|(\w+)=(-?[\d.]+)", f.read())
    logged = collections.defaultdict(dict)
    for date, country, token, value in rows:
        logged[datetime.date(*map(int, date.split(".")))][country, token] = float(value)
    print("journal : %d relevés, %d jours, %d pays"
          % (len(rows), len(logged), len({r[1] for r in rows})), "" if rows else "-> modifier@ NON VALIDÉ")
    if os.path.exists(TESTS_LOG):
        with open(TESTS_LOG, encoding="utf-8", errors="replace") as f:
            text = f.read()
        print("tests du mod chargés :", "athena_" in text, "| tests d'origine encore là :",
              len(set(re.findall(r"CONFIG - (?!athena_)(\w+)", text))))
    saves = sorted((read_save(p) for p in glob.glob(os.path.join(folder, "TEST_FAIL_athena_*.hoi4"))), key=lambda s: s[0])
    dates = [s[0] for s in saves]
    pairs = [(a, b) for a, b in zip(saves, saves[1:]) if b[0] - a[0] == datetime.timedelta(days=1)]
    print("sauvegardes datées : %s ; versions : %s ; paires de jours consécutifs : %d -> %s"
          % ([str(d) for d in dates], sorted({s[1] for s in saves}), len(pairs),
             "VALIDÉ" if len(pairs) >= 2 else "NON VALIDÉ"))
    for before, after in pairs:
        same = [k for k in after[2] if k in before[2]]
        changed = sum(abs(after[2][k]["eff"] - before[2][k]["eff"]) > 1e-9 for k in same)
        print("%s -> %s : %d chaînes suivies, efficacité changée sur %d" % (before[0], after[0], len(same), changed))
        said = logged.get(after[0], {})
        for label, eff in (("efficacités du jour", after[2]), ("efficacités de la veille", before[2])):
            for org, values in sorted(gaps(after[2], eff, said).items()):
                print("  %s, %s : %d chaînes, écart à modifier@ de %+.4f à %+.4f, %d sous 0,001"
                      % (label, "avec organisation" if org else "sans organisation", len(values), min(values),
                         max(values), sum(abs(v) < 0.001 for v in values)))
        for label, eff in (("de la veille", before[2]), ("du jour", after[2])):
            spread, equal, total = single_multiplier(before[2], after[2], eff, said)
            print("  un multiplicateur par pays, efficacités %s : dispersion %.5f ; troncature = modifier@ sur %d/%d chaînes"
                  % (label, spread, equal, total))


if __name__ == "__main__":
    report(sys.argv[2]) if sys.argv[1:2] == ["report"] else print(__doc__)
