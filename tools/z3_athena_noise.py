"""Lot Z3 (PLAN_V6) : bruit propre d'Athena. 10 graines, IA pure, 1936-01-01 -> 1941-01-01, mêmes choix.

Sortie : output/z3/seed_<graine>.json (série mensuelle + capitulations) et output/z3/summary.json.
Reprise : relancer la même commande ; les graines déjà faites sont sautées (idempotent).
Commande : python tools/z3_athena_noise.py
"""
import json, os, sys, time
from concurrent.futures import ProcessPoolExecutor, as_completed
sys.path.insert(0, ".")

SEEDS = [104729, 104743, 104759, 104761, 104773, 104779, 104789, 104801, 104803, 104827]
END = "1941-01-01"
OUT = os.path.join("output", "z3")


def one(seed):
    path = os.path.join(OUT, f"seed_{seed}.json")
    if os.path.exists(path):
        return seed, "déjà fait"
    from hoi.optimise import run
    from hoi.replay_identity import engine_version
    r = run(({}, seed, END, True))
    rec = {"seed": seed, "end": END, "engine_version": engine_version(),
           "series": r["series"], "capitulations": r["capitulations"]}
    tmp = path + ".tmp"
    json.dump(rec, open(tmp, "w"), default=str)
    os.replace(tmp, path)                      # écriture atomique
    return seed, "fait"


def main():
    from hoi.progress import Progress
    os.makedirs(OUT, exist_ok=True)
    with Progress("z3", "Z3 : bruit d'Athena (10 graines)", kind="athena", detail=f"IA pure, 1936→{END}") as pr:
        pr.stage("graines", len(SEEDS), "graines")
        with ProcessPoolExecutor(6) as ex:
            futs = [ex.submit(one, s) for s in SEEDS]
            for f in as_completed(futs):
                seed, st = f.result()
                pr.step(note=f"graine {seed} {st}")
    print("Z3 terminé :", len(os.listdir(OUT)), "fichiers dans", OUT)


if __name__ == "__main__":
    main()
