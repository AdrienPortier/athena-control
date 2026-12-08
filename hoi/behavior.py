"""Arbre de comportement extrait de parties (PLAN_BOUCLE_AUTONOME §B) : transformer « ce que la politique a fait selon
l'état observé » en règles lisibles (`rules.Rule`).

Entrée : des enregistrements (features observées, étiquette = patch choisi). Un arbre de décision peu profond est ajusté ;
chaque feuille qui prédit un patch non par défaut devient une règle (conjonction des conditions du chemin). La fidélité
(part des enregistrements que les règles reproduisent) est rapportée : on ne présente pas de règles qui n'expliquent rien.
"""
from __future__ import annotations

import numpy as np
from sklearn.tree import DecisionTreeClassifier

from . import rules as R


def extract_rules(X: np.ndarray, labels: list, names: list[str], patches: dict, default_label,
                  max_depth: int = 3, min_leaf: int = 10, seed: int = 0) -> dict:
    """`labels[i]` est une clé de `patches` (dict clé -> patch de choix) ; `default_label` = comportement de base (sans règle).
    Renvoie {"rules": [...], "fidelity": float, "tree_depth": int}."""
    X = np.asarray(X, float)
    y = np.asarray([str(l) for l in labels])
    clf = DecisionTreeClassifier(max_depth=max_depth, min_samples_leaf=min_leaf, random_state=seed).fit(X, y)
    t = clf.tree_
    out = []

    def walk(node, conds):
        if t.children_left[node] == -1:
            label = clf.classes_[int(np.argmax(t.value[node][0]))]
            if label != str(default_label) and conds:
                out.append(R.Rule(f"leaf{node}_{label}", tuple(conds), dict(patches[label]), once=False, cooldown_days=30))
            return
        f, th = names[t.feature[node]], round(float(t.threshold[node]), 4)
        walk(t.children_left[node], conds + [R.Cond(f, "<=", th)])
        walk(t.children_right[node], conds + [R.Cond(f, ">", th)])

    walk(0, [])
    pred = []
    for row in X:
        snap = {n: float(v) for n, v in zip(names, row)}
        lab = str(default_label)
        for r in out:
            if all(R.holds(c, snap) for c in r.when):
                lab = next(k for k, v in patches.items() if v == r.then)
        pred.append(lab)
    fid = float(np.mean(np.asarray(pred) == y))
    return {"rules": out, "fidelity": fid, "tree_depth": int(clf.get_depth())}
