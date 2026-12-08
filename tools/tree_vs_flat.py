"""Comparaison arbre à rollouts (hoi/rollout_tree.py) vs recherche à plat, à budget de simulation comparable.

Objectif ω : GER, capitulation de FRA créditée avant l'échéance, survie. Score lissé = omega_score (plus tôt = mieux).
Évaluation finale sur graines HORS recherche (courbe de la malédiction du vainqueur : jamais sur les graines de sélection).
Usage : python tools/tree_vs_flat.py [--smoke]
"""
import json, os, sys, time
sys.path.insert(0, ".")
from concurrent.futures import ProcessPoolExecutor
from hoi import rollout_tree as R
from hoi.objective import Omega, Goal

def main():
    smoke = "--smoke" in sys.argv
    if smoke:
        END, SW, NR, BEAM, KIDS, ROLL, NF, SF, HELD, W = "1937-06-01", ["1936-07-01", "1937-01-01"], 2, 1, 1, 1, 2, 1, [9001], 4
    else:
        END, SW, NR, BEAM, KIDS, ROLL, NF, SF, HELD, W = "1941-01-01", ["1938-01-01", "1939-07-01"], 12, 4, 3, 2, 12, 3, [9001, 9002, 9003, 9004, 9005, 9006], 11
    omega = Omega(country="GER", goals=(Goal.of("FRA", "FRA"),), deadline=END)
    out = os.path.join("output", "tree_vs_flat" + ("_smoke" if smoke else ""))
    os.makedirs(out, exist_ok=True)
    t0 = time.time()
    say = lambda m: print(f"[{(time.time()-t0)/60:6.1f} min] {m}", flush=True)

    path, v_tree, log = R.tree_search(omega, SW, NR, BEAM, KIDS, ROLL, None, os.path.join(out, "ckpt"), W, progress=say)
    say(f"arbre : valeur estimée {v_tree:.4f}")
    flat, v_flat, vals = R.flat_search(omega, NF, SF, W, progress=say)
    say(f"à plat : meilleure valeur estimée {v_flat:.4f} (moyenne des candidats {sum(vals)/len(vals):.4f})")

    jobs = []
    for name, patches, sw in (("arbre", path, SW), ("plat", [flat], []), ("IA", [{}], [])):
        for s in HELD:
            jobs.append((name, (patches, sw, s, END, omega)))
    with ProcessPoolExecutor(W) as ex:
        sc = list(ex.map(R.full_task, [j[1] for j in jobs]))
    res = {}
    for (name, _), v in zip(jobs, sc):
        res.setdefault(name, []).append(v)
    rec = dict(end=END, estimated=dict(arbre=v_tree, plat=v_flat), held_out={k: dict(scores=v, mean=sum(v) / len(v)) for k, v in res.items()},
               phases=log, flat_values=vals, tree_path=path, flat_strategy=flat, minutes=(time.time() - t0) / 60)
    json.dump(rec, open(os.path.join(out, "result.json"), "w"), indent=1, default=str)
    say("hors recherche : " + "; ".join(f"{k} {sum(v)/len(v):.4f}" for k, v in res.items()))


if __name__ == "__main__":
    main()
