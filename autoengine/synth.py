"""Recherche de formules par énumération : toutes les expressions courtes, une seule gardée par vecteur de valeurs.

Aucune connaissance du jeu : des variables, les constantes 1, et les opérations + - * / min max modulo, plancher."""
import hashlib

import numpy as np

TOL = 3e-5

BINARY = (("+", np.add, True), ("-", np.subtract, False), ("*", np.multiply, True), ("/", np.divide, False),
          ("min", np.minimum, True), ("max", np.maximum, True), ("mod", np.mod, False))


def _key(values):
    """Deux expressions ne sont confondues que si elles valent la même chose sur tous les exemples."""
    return hashlib.blake2b(np.nan_to_num(values, nan=1e30, posinf=2e30, neginf=-2e30).round(9).tobytes(), digest_size=16).digest()


def enumerate_expressions(inputs, max_size, limit=200000):
    """inputs : {nom: vecteur}. Rend les expressions [(texte, taille, vecteur)] jusqu'à `max_size` symboles."""
    seen, by_size = set(), {1: []}

    def add(size, text, values):
        key = _key(values)
        if key not in seen:
            seen.add(key)
            by_size[size].append((text, values))

    n = len(next(iter(inputs.values())))
    for name, values in inputs.items():
        add(1, name, values.astype(float))
    add(1, "1", np.ones(n))
    total = len(by_size[1])
    with np.errstate(all="ignore"):
        for size in range(2, max_size + 1):
            by_size[size] = []
            for text, values in by_size[size - 1]:
                add(size, "floor(%s)" % text, np.floor(values + 1e-7))
            for left in range(1, size - 1):
                right = size - 1 - left
                for a_text, a in by_size[left]:
                    for b_text, b in by_size[right]:
                        for name, op, commutes in BINARY:
                            if commutes and (left > right or (left == right and a_text > b_text)):
                                continue
                            text = "%s(%s, %s)" % (name, a_text, b_text) if name.isalpha() else "(%s %s %s)" % (a_text, name, b_text)
                            add(size, text, op(a, b))
                    if total + len(by_size[size]) > limit:
                        break
                if total + len(by_size[size]) > limit:
                    break
            total += len(by_size[size])
            if total > limit:
                break
    return [(text, size, values) for size, found in by_size.items() for text, values in found]


def score(prediction, target, previous):
    """(part exacte sur les cas qui changent, part exacte sur ceux qui ne changent pas)."""
    with np.errstate(invalid="ignore"):
        exact = np.abs(prediction - target) <= TOL
    changed = np.abs(target - previous) > TOL
    return (exact[changed].mean() if changed.any() else 1.0), (exact[~changed].mean() if (~changed).any() else 1.0)


def best(candidates, target, previous, train, keep=5):
    """candidates : [(texte, taille, vecteur)]. Classement : exactitude totale, puis longueur."""
    ranked = []
    changed = np.abs(target - previous) > TOL

    def balanced(exact, mask):
        parts = [exact[mask & c].mean() for c in (changed, ~changed) if (mask & c).any()]
        return round(float(np.mean(parts)), 4)

    for i, (text, size, values) in enumerate(candidates):
        with np.errstate(invalid="ignore"):
            exact = np.abs(values - target) <= TOL
        ranked.append((-balanced(exact, train), size, text, i))
    ranked.sort()
    found = []
    for v, size, text, i in ranked[:keep]:
        with np.errstate(invalid="ignore"):
            exact = np.abs(candidates[i][2] - target) <= TOL
        found.append((-v, balanced(exact, ~train), size, text, candidates[i][2]))
    return found


def products(factors, target, train, max_factors=4, keep=5, tol=TOL):
    """Forme « base × modificateurs » : tous les produits et quotients d'au plus `max_factors` facteurs.
    factors : {nom: vecteur}. Rend [(part exacte sur `train`, part exacte ailleurs, taille, texte, valeurs)]."""
    names = list(factors)
    table = np.stack([factors[n] for n in names])
    scale = np.maximum(1.0, np.abs(target))
    top = []

    def walk(start, value, used, depth):
        with np.errstate(all="ignore"):
            for i in range(start, len(names)):
                for inverse in (False, True):
                    result = value / table[i] if inverse else value * table[i]
                    hit = float(np.mean(np.abs(result[train] - target[train]) <= tol * scale[train]))
                    text = used + [("/ " if inverse else "* ") + names[i]]
                    if len(top) < keep or hit > top[-1][0]:
                        top.append((hit, depth, " ".join(text), result))
                        top.sort(key=lambda t: (-t[0], t[1]))
                        del top[keep:]
                    if depth < max_factors:
                        walk(i + 1, result, text, depth + 1)

    walk(0, np.ones(len(target)), [], 1)
    with np.errstate(invalid="ignore"):
        return [(h, float(np.mean(np.abs(v[~train] - target[~train]) <= tol * scale[~train])), d, t, v) for h, d, t, v in top]
