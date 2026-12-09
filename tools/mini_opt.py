"""Maximum d'une fonction de la politique sur [0,1]^5 pour le petit jeu.

Sert deux fois, de la même façon : (1) la meilleure politique du jeu, qui définit le gap to the optimum G* ;
(2) la politique qu'Athena préfère, c'est-à-dire la recherche dans Athena.
Les candidats de départ sont les 32 sommets du cube, plus un tirage (la meilleure politique du petit jeu est un sommet,
et un tirage uniforme n'en approche aucun : le meilleur de 1500 tirages est 0,065 sous l'optimum à nu = 0) ;
les meilleurs sont ensuite affinés par L-BFGS-B dans les bornes.
"""
import itertools
import numpy as np
from scipy.optimize import minimize

D = 5
CORNERS = np.array(list(itertools.product([0.0, 1.0], repeat=D)))


def maximize(f, pool=None, top=3):
    """f : une politique (tableau de D nombres) -> un nombre. Renvoie (valeur, politique)."""
    C = CORNERS if pool is None else np.vstack([np.asarray(pool, float), CORNERS])
    v = np.array([f(u) for u in C]); idx = np.argsort(-v)[:top]
    best = (float(v[idx[0]]), C[idx[0]].copy())
    for i in idx:
        o = minimize(lambda u: -float(f(u)), C[i], bounds=[(0.0, 1.0)] * D, method="L-BFGS-B")
        if -o.fun > best[0]:
            best = (float(-o.fun), np.clip(o.x, 0.0, 1.0))
    return best


def true_best(f, seed=12345):
    """Valeur de la meilleure politique du jeu (sommets, 64 départs tirés, 8 affinages)."""
    return maximize(f, np.random.default_rng(seed).uniform(size=(64, D)), top=8)[0]


def pick(f, pool):
    """Politique qu'Athena préfère : maximum de f sur [0,1]^5, à partir du tirage et des sommets."""
    return maximize(f, pool, top=3)[1]
