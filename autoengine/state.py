"""L'état du jeu tel qu'une sauvegarde texte l'écrit : un dictionnaire chemin -> valeur, sans liste écrite à la main.

Un chemin est un tuple de (clé, rang), rang comptant les répétitions d'une même clé dans son bloc.
`shape` remplace les identifiants (pays, numéros) par * : c'est la famille de la variable."""
import collections
import os
import pickle
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import clausewitz  # noqa: E402

_ID = re.compile(r"None|\d+|[A-Z][A-Z0-9]{2}|.*_\d+")


def flatten(block, path=(), out=None):
    out = {} if out is None else out
    if isinstance(block, list):
        seen = collections.Counter()
        for item in block:
            key, value = (item[0], item[-1]) if isinstance(item, tuple) and len(item) >= 2 else (None, item)
            flatten(value, path + ((str(key), seen[key]),), out)
            seen[key] += 1
    else:
        out[path] = block
    return out


def read(path, cache=True):
    """Lit une sauvegarde ; le résultat est mis en cache à côté d'elle (lecture longue)."""
    stored = path + ".state.pickle"
    if cache and os.path.exists(stored) and os.path.getmtime(stored) >= os.path.getmtime(path):
        with open(stored, "rb") as f:
            return pickle.load(f)
    with open(path, encoding="utf-8", errors="replace") as f:
        state = flatten(clausewitz.parse_text(f.read()))
    if cache:
        with open(stored, "wb") as f:
            pickle.dump(state, f, pickle.HIGHEST_PROTOCOL)
    return state


def shape(path):
    return "/".join("*" if _ID.fullmatch(key) else key for key, _ in path)


def diff(a, b):
    """Chemins dont la valeur diffère, présents d'un seul côté compris."""
    return [p for p in a.keys() | b.keys() if a.get(p) != b.get(p)]
