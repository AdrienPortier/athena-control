"""Étape 1 : forme « base × modificateurs » pour un champ d'un objet.

    python -m autoengine.pilot_factors speed

Facteurs essayés : les nombres de l'objet (listes résumées par leur somme et leur longueur), les constantes des fichiers
dont le nom parle de vitesse, 100, et (1 + m) pour chaque total de modificateurs du pays journalisé ce jour-là."""
import os
import re
import sys
import time

import numpy as np

from autoengine import entities, observed, pilot, synth

FAMILY = "countries/*/production/military_lines"
FOLDER, LOG = "20261216-211324", os.path.join(pilot.ROOT, "output", "probe", "lab5.log")


def main(field):
    logged = observed.modifiers(LOG)
    rows = []
    for first, second in pilot.day_pairs(os.path.join(pilot.RUNS, FOLDER)):
        date = "%d.%d.%d" % tuple(int(x) for x in re.findall(r"\d+", os.path.basename(second))[-4:-1])
        before = entities.read(first)
        for key, ent in entities.read(second).items():
            if key[1] == FAMILY and field in ent["fields"] and (key[0], date) in logged:
                fields = dict(ent["fields"])
                for name, numbers in ent["lists"].items():      # somme des k premiers, k champ entier de l'objet
                    for k, v in ent["fields"].items():
                        if v == int(v) and 0 <= v <= len(numbers) and "." not in k:
                            fields["%s.somme_des_%s" % (name, k)] = sum(numbers[:int(v)])
                old = before.get(key, {"fields": {}, "lists": {}})
                for name, numbers in old.get("lists", {}).items():
                    for k, v in ent["fields"].items():
                        if v == int(v) and 0 <= v <= len(numbers) and "." not in k:
                            fields["%s_veille.somme_des_%s" % (name, k)] = sum(numbers[:int(v)])
                rows.append((key[0], fields, logged[key[0], date]))
    target = np.array([r[1][field] for r in rows])
    train = pilot.split(rows)
    factors = {}
    for name in sorted({k for r in rows for k in r[1]}):
        values = pilot.column([r[1] for r in rows], name)
        if name != field and len(np.unique(values)) > 1:
            factors[name] = values
    for name in sorted({k for r in rows for k in r[2]}):
        values = pilot.column([r[2] for r in rows], name)
        if np.any(values != 0):
            factors["(1+%s)" % name] = 1 + values
    for name, value in sorted(observed.defines("FACTORY_SPEED").items()) + [("100", 100.0)]:
        factors[name] = np.full(len(rows), value)
    print("%d exemples, %d facteurs" % (len(rows), len(factors)), flush=True)
    t = time.time()
    for hit, held, size, text, _ in synth.products(factors, target, train, tol=6e-4):      # les modificateurs sont journalisés à 3 décimales
        print("  %.4f (pays neufs %.4f)  %s" % (hit, held, text))
    print("recherche %.0f s" % (time.time() - t))


if __name__ == "__main__":
    main(sys.argv[1])
