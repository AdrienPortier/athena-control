"""Bruit d'Athena à 1 an : mêmes choix, graines différentes (à comparer au bruit du jeu, tools/game_noise_from_logs.py)."""
import sys, statistics
from concurrent.futures import ProcessPoolExecutor
sys.path.insert(0, ".")


def one(seed):
    from hoi.optimise import run
    r = run(({"refineries": 4, "refineries_from": "1936-03-01"}, seed, "1937-01-01", True))
    return r["series"][-1]


if __name__ == "__main__":
    seeds = [104729, 104743, 104759, 104773]
    with ProcessPoolExecutor(4) as ex:
        rows = list(ex.map(one, seeds))
    for k in ("civ", "mil", "dock"):
        v = [r.get(k, 0) for r in rows]
        print(k, v, "écart relatif max", (max(v) - min(v)) / (sum(v) / len(v)) if sum(v) else 0)
