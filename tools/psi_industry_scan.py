"""Balayage de industry.speed_civ (ex-industry_speed_scale, jamais lu, retiré le 12/12) : quelle valeur rapproche Athena des usines du jeu à 1 an ? (sans lancer HOI4)"""
import datetime as dt, sys
from concurrent.futures import ProcessPoolExecutor
sys.path.insert(0, ".")


def one(scale):
    import types
    from hoi import psi
    from hoi.ai import AI
    from hoi.engine import Engine
    from hoi.player import Player
    from hoi.setup import new_world
    from hoi.world import Settings
    w = new_world(Settings(seed=104729, historical=True), journal=False)
    psi.apply(types.SimpleNamespace(w=w, theatre=None), {"industry.speed_civ": scale})
    ai = AI(w)
    e = Engine(w, ai, {"GER": Player(ai, {"refineries": 4, "refineries_from": "1936-03-01"})})
    e.start()
    while w.date < dt.date(1937, 1, 1):
        e.day()
    eco = w.countries["GER"].eco or {}
    return scale, eco.get("civ"), eco.get("mil"), eco.get("dock"), len(w.countries["GER"].divisions)


if __name__ == "__main__":
    scales = [1.0, 1.1, 1.2, 1.3, 1.5, 2.0]
    with ProcessPoolExecutor(6) as ex:
        for r in ex.map(one, scales):
            print(r)
    print("jeu au 1937-01-01 : civ 49-50, mil 30, dock 10, divisions 47-50")
