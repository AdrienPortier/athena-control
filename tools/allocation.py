"""Les ressources sont-elles servies dans l'ordre de priorité des chaînes ? (notes/PREDICTIONS_penurie.md, hypothèse G)

    python tools/allocation.py <dossier des sauvegardes> [...]"""
import collections
import glob
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from tools.save_lines import lines  # noqa: E402


def inversions(path):
    """(ressources en manque d'un pays examinées, inversions, et parmi elles celles qui viennent d'une organisation)."""
    queues = collections.defaultdict(list)
    for x in lines(path):
        queues[x["country"]].append(x)
    tested, wrong = 0, []
    for country, queue in queues.items():
        queue.sort(key=lambda x: x.get("priority", 0))
        short, bad, later = {}, set(), set()
        for x in queue:
            for name, amount, need in x["resources"]:
                if name in short and amount + need > 1e-6:
                    later.add(name)                 # une chaîne suivante la demande : le cas peut départager
                if name in short and amount > 1e-6 and name not in bad:
                    bad.add(name)
                    wrong.append((os.path.basename(path), country, name, round(amount, 4), x["manufacturer"], short[name]))
                if need > 1e-6:
                    short.setdefault(name, x["manufacturer"])
        tested += len(later)
    return tested, wrong


if __name__ == "__main__":
    total, wrong = 0, []
    for folder in sys.argv[1:]:
        for path in glob.glob(os.path.join(folder, "TEST_FAIL_*.hoi4")):
            n, w = inversions(path)
            total += n
            wrong += w
    print("ressources en manque examinées : %d ; inversions : %d" % (total, len(wrong)))
    for w in wrong[:12]:
        print("  ", w)
    with open(os.path.join(ROOT, "output", "control", "allocation.json"), "w", encoding="utf-8") as f:
        json.dump({"cases": total, "inversions": len(wrong)}, f)
