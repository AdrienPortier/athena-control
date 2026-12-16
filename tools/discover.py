"""Recherche automatique de formules : variation d'un jour d'une variable = formule des `modifier@` du jour.

    python tools/discover.py <daily.pickle> <journal> variable [variable ...]

Formes essayées, de la plus simple à la plus longue, x et y étant des modificateurs et c une constante estimée :
  c ; c(1+x) ; c+x ; (c+x)(1+y) ; c(1+x+y) ; c(1+x)(1+y) ; (c+x)(1+x2)...
Score : part des observations exactes à la précision d'écriture (0,002 + 0,2 %). La constante est la médiane de ce que
chaque observation impose. Seules les variations strictement positives sont jugées (les dépenses sont exclues)."""
import collections
import datetime
import pickle
import re
import sys

import numpy as np


def modifiers(path):
    out = collections.defaultdict(lambda: collections.defaultdict(dict))
    pattern = re.compile(r"\[(\d{4}\.\d\d\.\d\d)\.\d\d\].*?ATHENA\|(\w+)\|(\w+)=(-?[\d.]+)")
    with open(path, encoding="utf-8", errors="replace") as f:
        for line in f:
            m = pattern.search(line)
            if m:
                out[m[1]][m[2]][m[3]] = float(m[4])
    return out


def observations(saves, log, name):
    """(variation, {jeton: valeur}, pays, date) pour chaque paire de jours consécutifs."""
    out = []
    for (d0, before), (d1, after) in zip(saves, saves[1:]):
        if (d1 - d0).days != 1:
            continue
        said = log.get("%d.%02d.%02d" % (d1.year, d1.month, d1.day), {})
        for country, values in after.items():
            if name in values and name in before.get(country, {}) and country in said:
                delta = values[name] - before[country][name]
                if delta > 1e-9:
                    out.append((delta, said[country], country, d1))
    return out


def search(obs, keep=5):
    delta = np.array([o[0] for o in obs])
    tokens = sorted({t for o in obs for t, v in o[1].items() if v})
    values = {t: np.array([o[1].get(t, 0.0) for o in obs]) for t in tokens}
    values = {t: v for t, v in values.items() if np.ptp(v) > 0}
    tolerance = 0.002 + 0.002 * np.abs(delta)
    found = []

    def judge(label, size, rest, scale, shift):
        """delta = scale * (c + shift) : c est la médiane de delta/scale - shift."""
        if np.any(np.abs(scale) < 1e-6):
            return
        c = np.median(delta / scale - shift)
        c = round(float(c), 4)
        ok = np.abs(scale * (c + shift) - delta) <= tolerance
        found.append((int(ok.sum()), -size, label % c, rest))

    one, zero = np.ones_like(delta), np.zeros_like(delta)
    judge("%s", 0, (), one, zero)
    names = list(values)
    for x in names:
        judge("%s (1+" + x + ")", 1, (x,), 1 + values[x], zero)
        judge("(%s + " + x + ")", 1, (x,), one, values[x])
    best = sorted(names, key=lambda x: -max((f[0] for f in found if x in f[3]), default=0))[:40]
    for x in best:
        for y in names:
            if x == y:
                continue
            judge("(%s + " + x + ")(1+" + y + ")", 2, (x, y), 1 + values[y], values[x])
            judge("%s (1+" + x + "+" + y + ")", 2, (x, y), 1 + values[x] + values[y], zero)
            judge("%s (1+" + x + ")(1+" + y + ")", 2, (x, y), (1 + values[x]) * (1 + values[y]), zero)
    found.sort(key=lambda f: (-f[0], -f[1]))
    return found[:keep]


if __name__ == "__main__":
    with open(sys.argv[1], "rb") as f:
        saves = pickle.load(f)
    log = modifiers(sys.argv[2])
    for name in sys.argv[3:]:
        obs = observations(saves, log, name)
        print("\n== %s : %d variations positives, %d pays" % (name, len(obs), len({o[2] for o in obs})))
        if len(obs) >= 20:
            for ok, size, label, _ in search(obs):
                print("   %5.1f %%  %s" % (100 * ok / len(obs), label))
