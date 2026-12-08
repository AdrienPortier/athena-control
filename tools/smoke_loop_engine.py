"""Test de fumée : la boucle sur le vrai moteur Athena (plomberie, pas un résultat scientifique).
    python tools/smoke_loop_engine.py [--cycles 2] [--end 1936-02-15]"""
import argparse, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from hoi import evaluation as E, experiment_db as D, loop as L
from hoi.athena_problem import AthenaProblem
from hoi.progress import Progress
from hoi.replay_identity import engine_version

ap = argparse.ArgumentParser()
ap.add_argument("--cycles", type=int, default=2)
ap.add_argument("--end", default="1936-02-15")
a = ap.parse_args()
prob = AthenaProblem(end=a.end)
cfg = L.LoopConfig(pop=4, schedule=((1.0, 2),), seed=1)
seeds = E.make_seed_sets(n_search=8, n_sel=3, n_test=3)
db = D.connect()
D.stamp_version(db, "smoke_loop_engine")
with Progress("smoke_loop", "Boucle sur le moteur (test de plomberie)", kind="athena",
              detail=f"horizon {a.end}, moteur {engine_version()}") as p:
    p.stage("cycles", a.cycles, unit="cycles")
    lp = L.Loop(prob, cfg, seeds=seeds, progress=p, db=db)
    lp.run(a.cycles)
    for lg in lp.logs:
        print(lg)
    print("stratégie incumbent :", prob.strategy(lp.incumbent))
