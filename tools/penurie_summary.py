"""Résume les jugements archivés de la règle de pénurie dans output/control/penurie.json (lu par le papier).

    python tools/penurie_summary.py"""
import ast
import json
import math
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RUNS = ("step0", "obs1", "obs2", "grand1", "lab1", "lab2", "lab3", "lab4", "lab5")


def read(name):
    with open(os.path.join(ROOT, "output", "probe", name + "_queue.txt"), encoding="utf-8") as f:
        text = f.read()
    m = re.search(r"chaînes distinctes : (\d+) dans (\d+) pays ; en échec : (\{.*\})", text)
    n = int(re.search(r"chaînes en manque jugées : (\d+)", text)[1])
    return {"observations": n, "chains": int(m[1]), "countries": int(m[2]), "failed": ast.literal_eval(m[3])}


if __name__ == "__main__":
    out = {name: read(name) for name in RUNS}
    last = out["lab5"]
    # les chaînes d'un pays partagent une file : l'unité indépendante du tirage est le pays
    last["bound_percent"] = (100 * math.log(20) / last["countries"]) if not last["failed"]["C-res2"] else None
    out["grand1"]["failed_rule"] = out["grand1"]["failed"]["C-res2"]
    with open(os.path.join(ROOT, "output", "control", "penurie.json"), "w", encoding="utf-8") as f:
        json.dump(out, f, indent=1, ensure_ascii=False)
    print(json.dumps(last, ensure_ascii=False))
