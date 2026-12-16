"""Étape 1 du plan : retrouver une règle à partir de paires de sauvegardes, sans règle écrite à la main.

    python -m autoengine.pilot "countries/*/production/military_lines" produced
    python -m autoengine.pilot "countries/*/production/equipments/equipment" amount

Pour le champ demandé, les entrées candidates sont : les champs du même objet la veille et le jour même, et, pour les
objets qui le désignent, des expressions courtes agrégées (somme, maximum). La règle est cherchée sur la moitié des pays
et jugée sur l'autre moitié."""
import collections
import glob
import os
import re
import sys
import time
import zlib

import numpy as np

from autoengine import entities, synth

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RUNS = os.path.join(ROOT, "output", "game_saves")


def day_pairs(folder):
    """Paires de sauvegardes à un jour d'écart d'un dossier, écrites par les tests …a puis …b."""
    found = {}
    for path in glob.glob(os.path.join(folder, "save games", "TEST_FAIL_athena_*.hoi4")):
        m = re.search(r"athena_(\d+)([ab])_", os.path.basename(path))
        if m:
            found.setdefault(int(m[1]), {})[m[2]] = path
    return [(found[i]["a"], found[i]["b"]) for i in sorted(found) if len(found[i]) == 2]


def dataset(pairs, family, field):
    """Un exemple par objet présent le second jour : (pays, cible, veille, champs propres, enfants par lien)."""
    rows = []
    for first, second in pairs:
        a, b = entities.read(first), entities.read(second)
        users = collections.defaultdict(list)          # objet désigné -> (lien, champs des objets qui le désignent)
        for key, ent in b.items():
            for name, target in ent["refs"].items():
                before = a.get(key, {"fields": {}})["fields"]
                users[(key[0], target)].append((key[1] + "." + name, before, ent["fields"]))
        for key, ent in b.items():
            if key[1] != family or field not in ent["fields"]:
                continue
            old = a.get(key, {"fields": {}})["fields"]
            rows.append((key[0], ent["fields"][field], old.get(field, 0.0), old, ent["fields"],
                         users.get((key[0], key[2]), [])))
    return rows


def column(dicts, name):
    return np.array([d.get(name, 0.0) for d in dicts])


def search(rows, field, train, max_size=6, child_size=6, verbose=True):
    """Cherche sur les exemples `train` ; rend [(exactitude, exactitude hors recherche, taille, texte, valeurs)]."""
    target = np.array([r[1] for r in rows])
    names = sorted({k for r in rows for k in r[4]})
    inputs = {}
    for k in names:
        old, new = column([r[3] for r in rows], k), column([r[4] for r in rows], k)
        inputs[k + "_veille"] = old
        if k != field and np.any(old != new):
            inputs[k] = new
    # expressions agrégées sur les objets qui désignent celui-ci, un lien à la fois
    links = collections.Counter(u[0] for r in rows for u in r[5])
    for link, count in links.most_common(3):
        if count < 20:
            continue
        owner, befores, nows = [], [], []
        for i, r in enumerate(rows):
            for name, before, now in r[5]:
                if name == link:
                    owner.append(i)
                    befores.append(before)
                    nows.append(now)
        child = {}
        for k in sorted({k for d in nows for k in d}):
            old, new = column(befores, k), column(nows, k)
            child[k + "_veille"] = old
            if np.any(old != new):
                child[k] = new
        owner = np.array(owner)
        expressions = synth.enumerate_expressions(child, child_size)
        short = link.split("/")[-1]
        for text, size, values in expressions:
            total = np.bincount(owner, weights=np.nan_to_num(values, posinf=0, neginf=0), minlength=len(rows))
            inputs.setdefault("somme[%s](%s)" % (short, text), total)
        if verbose:
            print("  lien %s : %d expressions par objet" % (link, len(expressions)), flush=True)
    base = {k: v for k, v in inputs.items() if not k.startswith("somme[")}
    sums = [(k, 1, v) for k, v in inputs.items() if k.startswith("somme[")]
    previous = np.array([r[2] for r in rows])
    candidates = synth.enumerate_expressions(base, max_size)
    # un champ de l'objet combiné à une somme sur ses utilisateurs
    short_base = synth.enumerate_expressions(base, 3, limit=3000)
    tail = []
    with np.errstate(all="ignore"):
        for stext, _, s in sums:
            for btext, size, b in short_base:
                for op, fn in (("+", np.add), ("-", np.subtract)):
                    value = fn(b, s)
                    hit = np.mean(np.abs(value[train] - target[train]) <= synth.TOL)
                    if hit > 0.6:
                        tail.append(("(%s %s %s)" % (btext, op, stext), size + 2, value))
    return synth.best(candidates + sums + tail, target, previous, train)


def split(rows):
    """Vrai pour les pays qui servent à chercher ; les autres servent à juger."""
    return np.array([zlib.crc32(r[0].encode()) % 2 == 0 for r in rows])


LAB = ["20261216-211324"]           # parties de laboratoire utilisées pour chercher


def main(family, field, folders=None):
    pairs = [p for f in (folders or LAB) for p in day_pairs(os.path.join(RUNS, f))]
    t = time.time()
    rows = dataset(pairs, family, field)
    train = split(rows)
    changed = sum(abs(r[1] - r[2]) > synth.TOL for r in rows)
    print("%d exemples (%d qui changent), %d pour chercher, %d pour juger ; lecture %.0f s"
          % (len(rows), changed, train.sum(), (~train).sum(), time.time() - t), flush=True)
    t = time.time()
    found = search(rows, field, train)
    print("recherche %.0f s ; « rien ne change » est exact sur %.1f %% des exemples" % (time.time() - t, 100 * (1 - changed / len(rows))))
    for value, held, size, text, _ in found:
        print("  %.4f (pays neufs %.4f)  %s" % (value, held, text))
    return found, rows


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sys.argv[3:])
