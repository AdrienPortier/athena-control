"""Mises à jour d'HOI4 (PLAN_BOUCLE_AUTONOME §F, lot V3-7) : instantané des fichiers du jeu, différence entre deux
versions, et rapport d'impact : quels modules du moteur lisent les fichiers qui ont changé.

L'index « module -> dossiers du jeu lus » est extrait du code lui-même (appels `g.path(...)` / `g.files(...)`), il n'est
donc pas à maintenir à la main. Un fichier modifié que personne ne lit est signalé (information, pas erreur).
"""
from __future__ import annotations

import ast
import hashlib
import json
import os
from dataclasses import dataclass, field

DEFAULT_DIRS = ("common", "history", "events", "map", "script", "dlc", "integrated_dlc")
DEFAULT_SUFFIXES = {".txt", ".lua", ".csv", ".dlc", ".bmp", ".yml"}
MAX_HASH_BYTES = 25_000_000


def snapshot(root: str, dirs=DEFAULT_DIRS, suffixes=DEFAULT_SUFFIXES) -> dict[str, str]:
    """relpath (avec /) -> empreinte sha256 du contenu (taille+nom si le fichier dépasse MAX_HASH_BYTES)."""
    out: dict[str, str] = {}
    for d in dirs:
        base = os.path.join(root, d)
        for dp, _, fns in os.walk(base):
            for fn in fns:
                if os.path.splitext(fn)[1].lower() not in suffixes:
                    continue
                p = os.path.join(dp, fn)
                rel = os.path.relpath(p, root).replace(os.sep, "/")
                size = os.path.getsize(p)
                if size > MAX_HASH_BYTES:
                    out[rel] = f"big:{size}"
                    continue
                h = hashlib.sha256()
                with open(p, "rb") as f:
                    for chunk in iter(lambda: f.read(1 << 20), b""):
                        h.update(chunk)
                out[rel] = h.hexdigest()
    return out


def save(snap: dict, path: str, meta: dict | None = None) -> None:
    with open(path, "w", encoding="utf-8") as f:
        json.dump({"meta": meta or {}, "files": snap}, f)


def load(path: str) -> dict[str, str]:
    return json.load(open(path, encoding="utf-8"))["files"]


@dataclass
class Diff:
    added: list = field(default_factory=list)
    removed: list = field(default_factory=list)
    changed: list = field(default_factory=list)

    @property
    def touched(self) -> list:
        return sorted(set(self.added) | set(self.removed) | set(self.changed))


def diff(old: dict, new: dict) -> Diff:
    return Diff(added=sorted(set(new) - set(old)), removed=sorted(set(old) - set(new)),
                changed=sorted(k for k in set(old) & set(new) if old[k] != new[k]))


# -- index du code -----------------------------------------------------------------------

_READERS = {"path", "files"}


def _literal_parts(call: ast.Call) -> tuple[str, ...]:
    """Parties littérales initiales d'un appel g.path / g.files ; s'arrête au premier argument non littéral ou joker."""
    parts = []
    for a in call.args:
        if isinstance(a, ast.Constant) and isinstance(a.value, str) and not any(c in a.value for c in "*?["):
            parts.append(a.value)
        else:
            break
    return tuple(parts)


def code_dependency_index(hoi_dir: str) -> dict[str, list[str]]:
    """module -> préfixes de chemins du jeu lus (ex. « common/units/equipment »). Un nom de fichier exact est un préfixe valide."""
    index: dict[str, set] = {}
    for fn in sorted(os.listdir(hoi_dir)):
        if not fn.endswith(".py"):
            continue
        try:
            tree = ast.parse(open(os.path.join(hoi_dir, fn), encoding="utf-8").read())
        except SyntaxError:
            continue
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr in _READERS \
                    and isinstance(node.func.value, ast.Name) and node.func.value.id in ("g", "gamedata"):
                parts = _literal_parts(node)
                if parts and parts[0] in DEFAULT_DIRS + ("localisation", "interface", "gfx"):
                    index.setdefault(fn[:-3], set()).add("/".join(parts))
    return {k: sorted(v) for k, v in index.items()}


def impact(d: Diff, index: dict[str, list[str]]) -> dict:
    """Modules du moteur concernés par les fichiers touchés, et fichiers touchés que le code ne lit pas."""
    modules: dict[str, list[str]] = {}
    read: set[str] = set()
    for rel in d.touched:
        for mod, prefixes in index.items():
            if any(rel == p or rel.startswith(p.rstrip("/") + "/") for p in prefixes):
                modules.setdefault(mod, []).append(rel)
                read.add(rel)
    return {"modules": {m: sorted(v) for m, v in sorted(modules.items())},
            "unread": sorted(set(d.touched) - read), "n_touched": len(d.touched)}
