import random

import numpy as np

from hoi import evaluation as E
from hoi import rule_search as RS
from hoi import rules as R

VOCAB = RS.Vocabulary({"tension": (0.0, 1.0)}, [{"civ_until": "1936-06-01"}, {"civ_until": "1938-01-01"},
                                              {"air_share": 0.4}])


def test_mutations_stay_legal_and_vary():
    rng = random.Random(0)
    book = []
    seen = set()
    for _ in range(300):
        book = RS.mutate(book, VOCAB, rng)
        assert R.validate_rules(book) == [], book
        seen.add(len(book))
        if len(book) > 6:
            book = book[:3]
    assert len(seen) > 2


def toy_score(book, seed):
    """Politique optimale cachée : civ_until précoce si tension > 0,5, tardive sinon ; une journée = une graine."""
    rng = np.random.default_rng(seed)
    tension = rng.uniform(0, 1, 30)
    hit = 0
    for t in tension:
        chosen = "1938-01-01"
        for r in book:
            if all(R.holds(c, {"tension": float(t), "date": __import__("datetime").date(1936, 6, 1)}) for c in r.when) \
                    and "civ_until" in r.then:
                chosen = r.then["civ_until"]
        want = "1936-06-01" if t > 0.5 else "1938-01-01"
        hit += chosen == want
    return hit / 30


def test_search_finds_hidden_rule_with_small_book():
    sets = E.make_seed_sets(n_search=12, n_sel=12, n_test=12)
    book, hist = RS.search(toy_score, VOCAB, sets.search, sets.sel, generations=40, lam=10, seed=3)
    test = np.mean([toy_score(book, s) for s in sets.test])
    base = np.mean([toy_score([], s) for s in sets.test])
    assert test > base + 0.2 and test > 0.85, (test, base, [r.to_json() for r in book])
    assert RS.complexity(book) <= 8                      # parcimonie
    js = [h["J_sel"] for h in hist]
    assert all(js[i] <= js[i + 1] + 1e-12 for i in range(len(js) - 1))
