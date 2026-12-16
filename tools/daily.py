"""Toutes les variables numériques d'un pays dans les sauvegardes datées, et leur variation d'un jour à l'autre.

    python tools/daily.py <dossier des sauvegardes> <sortie.pickle>

Chemin d'une variable : les clés imbriquées dans le bloc du pays, trois niveaux au plus (blocs répétés ignorés)."""
import collections
import datetime
import glob
import pickle
import re
import sys

QUOTED = re.compile(r'"[^"]*"')
NUMBER = re.compile(r"^-?\d+(\.\d+)?$")


def country_values(path, depth_max=3, root="countries"):
    """(date, {pays: {chemin: valeur}}) ; un chemin vu deux fois dans un pays (bloc répété) est retiré."""
    stack, out, repeated, date = [], collections.defaultdict(dict), collections.defaultdict(set), None
    with open(path, encoding="utf-8", errors="replace") as f:
        for text in f:
            word = text.strip()
            if date is None and word.startswith("date="):
                date = datetime.date(*map(int, word[5:].strip('"').split(".")[:3]))
            if '"' in word:
                word = QUOTED.sub('""', word)
            opened, closed = word.count("{"), word.count("}")
            if len(stack) >= 2 and stack[0] == root and len(stack) - 2 < depth_max and not opened and not closed:
                key, eq, value = word.partition("=")
                if eq and NUMBER.match(value):
                    name = "/".join(stack[2:] + [key])
                    country = stack[1]
                    if name in out[country] or name in repeated[country]:
                        out[country].pop(name, None)
                        repeated[country].add(name)
                    else:
                        out[country][name] = float(value)
            if opened > closed:
                name = word.split("={", 1)[0] if "={" in word else ""
                for _ in range(opened - closed):
                    stack.append(name)
            elif closed > opened:
                del stack[max(0, len(stack) - (closed - opened)):]
    return date, dict(out)


if __name__ == "__main__":
    saves = sorted((country_values(p) for p in glob.glob(sys.argv[1] + "/TEST_FAIL_*.hoi4")), key=lambda s: s[0])
    with open(sys.argv[2], "wb") as f:
        pickle.dump(saves, f)
    pairs = [(a, b) for a, b in zip(saves, saves[1:]) if (b[0] - a[0]).days == 1]
    changed, present = collections.Counter(), collections.Counter()
    for (_, before), (_, after) in pairs:
        for country, values in after.items():
            for name, value in values.items():
                if name in before.get(country, {}):
                    present[name] += 1
                    changed[name] += value != before[country][name]
    print(len(saves), "sauvegardes,", len(pairs), "paires ;", len(present), "variables")
    wanted = [(n, changed[n], present[n]) for n in present if changed[n] >= 200]
    for name, c, p in sorted(wanted, key=lambda x: -x[1])[:90]:
        print("%s %d/%d" % (name, c, p))
