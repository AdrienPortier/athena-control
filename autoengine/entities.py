"""Objets et liens d'une sauvegarde, découverts sans liste écrite à la main.

Un objet est un bloc qui porte un identifiant `id={id= type=}`. Sa famille est la suite des clés qui mènent à lui.
Un lien est un champ `{id= type=}` qui désigne un autre objet. Les champs d'un objet sont ses nombres directs."""
import os
import pickle
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import clausewitz  # noqa: E402


def _pairs(block):
    return [(i[0], i[-1]) for i in block if isinstance(i, tuple) and len(i) >= 2]


def _ref(value):
    """(id, type) si la valeur est un identifiant, sinon None."""
    if isinstance(value, list):
        d = dict(_pairs(value))
        if set(d) == {"id", "type"} and len(value) == 2:
            return d["id"], d["type"]
    return None


def extract(tree):
    """{(pays, famille, clé): {"fields": {nom: float}, "refs": {nom: clé}}}."""
    out = {}

    def walk(block, path, country):
        pairs = _pairs(block)
        me = next((r for k, v in pairs if k == "id" for r in [_ref(v)] if r), None)
        if me:
            fields, refs, lists = {}, {}, {}
            for k, v in pairs:
                if isinstance(v, str):
                    try:
                        fields[k] = float(v)
                    except ValueError:
                        pass
                elif k != "id" and _ref(v):
                    refs[k] = _ref(v)
                elif isinstance(v, list) and v:
                    bare = [x[-1] if isinstance(x, tuple) and x[0] is None else x for x in v]
                    try:
                        numbers = [float(x) for x in bare]
                    except (ValueError, TypeError):
                        continue
                    fields[k + ".somme"], fields[k + ".n"] = sum(numbers), float(len(numbers))
                    lists[k] = numbers
            out[(country, "/".join(path), me)] = {"fields": fields, "refs": refs, "lists": lists}
        for k, v in pairs:
            if isinstance(v, list):
                if path == ("countries",):
                    walk(v, path + ("*",), k)
                else:
                    walk(v, path + (str(k),), country)

    walk(tree, (), "")
    return out


def read(path):
    stored = path + ".entities4.pickle"
    if os.path.exists(stored) and os.path.getmtime(stored) >= os.path.getmtime(path):
        with open(stored, "rb") as f:
            return pickle.load(f)
    with open(path, encoding="utf-8", errors="replace") as f:
        found = extract(clausewitz.parse_text(f.read()))
    with open(stored, "wb") as f:
        pickle.dump(found, f, pickle.HIGHEST_PROTOCOL)
    return found
