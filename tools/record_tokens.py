"""Les modificateurs les plus employés par les fichiers du jeu, pour un grand enregistrement.

    python tools/record_tokens.py [nombre]"""
import collections
import glob
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import gamedata as g  # noqa: E402


def top(count=150):
    """Jetons de modificateur documentés, hors unités et bâtiments d'État, du plus employé au moins employé."""
    with open(os.path.join(g.path(), "documentation", "modifiers_documentation.md"), encoding="utf-8", errors="replace") as f:
        known = set(re.findall(r"^#+\s*([a-z][a-z0-9_]{3,})\s*$", f.read(), re.M))
    used = collections.Counter()
    for path in glob.glob(os.path.join(g.path(), "common", "**", "*.txt"), recursive=True):
        with open(path, encoding="utf-8", errors="replace") as f:
            used.update(t for t in re.findall(r"^\s*([a-z][a-z0-9_]+)\s*=\s*-?[\d.]+\s*(?:#.*)?$", f.read(), re.M) if t in known)
    skip = ("army_", "navy_", "naval_", "air_", "unit_", "state_", "local_", "ai_")
    return [t for t, _ in used.most_common() if not t.startswith(skip)][:count]


if __name__ == "__main__":
    names = top(int(sys.argv[1]) if sys.argv[1:] else 150)
    print(len(names), " ".join(names))
