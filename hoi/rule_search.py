"""Recherche de la structure des règles (PLAN_V3 lot V3-3) : mutations sur un livre de règles + sélection (1+λ).

Les opérateurs produisent toujours des règles légales (validées par `rules.validate_rules`). Une pénalité de complexité
(nombre de règles et de conditions, O8) évite les politiques bourrées de règles inutiles. L'évaluation est fournie par
l'appelant : `score(rulebook, seed) -> float`.
"""
from __future__ import annotations

import copy
import random
from typing import Callable, Sequence

import numpy as np

from . import evaluation as E
from . import rules as R


class Vocabulary:
    """Ce que les mutations peuvent employer : chemins numériques avec bornes, patchs candidats."""

    def __init__(self, numeric_paths: dict[str, tuple[float, float]], patches: Sequence[dict],
                 date_range=("1936-02-01", "1944-01-01")):
        self.numeric_paths = dict(numeric_paths)
        self.patches = [dict(p) for p in patches]
        self.date_range = date_range

    def random_cond(self, rng: random.Random) -> R.Cond:
        if rng.random() < 0.25:
            import datetime as dt
            a, b = (dt.date.fromisoformat(x) for x in self.date_range)
            d = a + dt.timedelta(days=rng.randrange((b - a).days))
            return R.Cond("date", ">=", d.isoformat())
        path = rng.choice(sorted(self.numeric_paths))
        lo, hi = self.numeric_paths[path]
        return R.Cond(path, rng.choice([">", "<"]), round(lo + rng.random() * (hi - lo), 3))


def complexity(book: Sequence[R.Rule]) -> int:
    return len(book) + sum(len(r.when) for r in book)


def mutate(book: Sequence[R.Rule], vocab: Vocabulary, rng: random.Random) -> list[R.Rule]:
    """Une mutation au hasard : ajouter / supprimer une règle, changer un seuil, un patch, ajouter / retirer une condition."""
    book = copy.deepcopy(list(book))
    ops = ["add"] + (["drop", "threshold", "patch", "cond+", "cond-"] if book else [])
    op = rng.choice(ops)
    if op == "add":
        n = len(book)
        book.append(R.Rule(f"r{n}_{rng.randrange(10**6)}", (vocab.random_cond(rng),), dict(rng.choice(vocab.patches))))
    elif op == "drop":
        book.pop(rng.randrange(len(book)))
    else:
        i = rng.randrange(len(book))
        r = book[i]
        if op == "threshold":
            k = rng.randrange(len(r.when))
            c = r.when[k]
            if c.path in vocab.numeric_paths:
                lo, hi = vocab.numeric_paths[c.path]
                nv = min(hi, max(lo, c.value + rng.gauss(0, 0.15 * (hi - lo))))
                r.when = r.when[:k] + (R.Cond(c.path, c.op, round(nv, 3)),) + r.when[k + 1:]
        elif op == "patch":
            r.then = dict(rng.choice(vocab.patches))
        elif op == "cond+":
            r.when = r.when + (vocab.random_cond(rng),)
        elif op == "cond-" and len(r.when) > 1:
            k = rng.randrange(len(r.when))
            r.when = r.when[:k] + r.when[k + 1:]
    return book


def search(score: Callable[[list, int], float], vocab: Vocabulary, seeds_search: Sequence[int], seeds_sel: Sequence[int],
           generations: int = 30, lam: int = 8, penalty: float = 0.005, alpha: float = 0.10, seed: int = 0,
           start: Sequence[R.Rule] = ()):
    """(1+λ) : chaque génération mute l'incumbent λ fois, garde le meilleur sur S_search, ne le promeut que si le gain
    pénalisé est démontré sur S_sel (bornes appariées)."""
    rng = random.Random(seed)
    inc = list(start)

    def pen(book, scores):
        return np.asarray(scores, float) - penalty * complexity(book)

    inc_sel = pen(inc, [score(inc, s) for s in seeds_sel])
    history = []
    for g in range(generations):
        kids = [mutate(inc, vocab, rng) for _ in range(lam)]
        kids = [k for k in kids if not R.validate_rules(k)]
        if not kids:
            continue
        sc = [np.mean(pen(k, [score(k, s) for s in seeds_search])) for k in kids]
        best = kids[int(np.argmax(sc))]
        cand_sel = pen(best, [score(best, s) for s in seeds_sel])
        dec = E.promote(cand_sel, inc_sel, alpha=alpha)
        if dec["promote"]:
            inc, inc_sel = best, cand_sel
        history.append({"gen": g, "promoted": dec["promote"], "J_sel": float(inc_sel.mean()), "complexity": complexity(inc)})
    return inc, history
