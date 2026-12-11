"""Lot H2 : coût d'une campagne complète d'Athena (1936 -> 1946-01-01), 12 en parallèle, stratégies tirées au hasard.

Écrit output/h2bench/timing.json : pour chaque campagne, le temps écoulé au 1er janvier de chaque année, le score Z_GER final,
et les variables d'état au 1er janvier de chaque année (données de départ de la valeur apprise).
    PYTHONHASHSEED=0 python tools/h2_timing.py
"""
import datetime as dt, json, os, sys, time
from multiprocessing import Pool
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("PYTHONHASHSEED", "0")
import numpy as np

END = "1946-01-01"
D = 42


def campaign(args):
    u, seed = args
    from hoi import athena_v2 as a
    from hoi.ai import AI
    from hoi.engine import Engine
    from hoi.objective_ger import ObjectiveGer
    from hoi.player import Player
    from hoi.setup import new_world
    from hoi.world import Settings
    t0 = time.time()
    w = new_world(Settings(seed=int(seed), historical=True, player="GER"), journal=False)
    ai = AI(w)
    eng = Engine(w, ai, {"GER": Player(ai, a.unit_point_to_strategy(np.asarray(u, float), tag="GER"))})
    eng.start()
    obj = ObjectiveGer(deadline=END)
    end = dt.date.fromisoformat(END)
    marks = []
    while w.date < end:
        eng.day()
        if w.date.month == 1 and w.date.day == 1:
            o = obj.outcome(eng, w.date)
            marks.append(dict(date=str(w.date), t=round(time.time() - t0, 1), x=o["final_x"]))
        if w.countries["GER"].capitulated:
            break
    o = obj.outcome(eng, end)
    z = float(obj.score_features(o["final_x"], o["survived"], o["peace_month"], o["end_month"]))
    return dict(u=list(map(float, u)), seed=int(seed), z=z, survived=o["survived"], end=str(w.date), t=round(time.time() - t0, 1), marks=marks)


if __name__ == "__main__":
    rng = np.random.default_rng(7)
    jobs = [(rng.random(D), 1000 + i) for i in range(12)]
    out = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "output", "h2bench", "timing.json")
    res = []
    with Pool(12) as p:
        for r in p.imap_unordered(campaign, jobs):
            res.append(r)
            print(f"campagne finie en {r['t']/60:.1f} min, z={r['z']:.3f}, fin {r['end']}", flush=True)
            json.dump(res, open(out, "w"), default=str)
