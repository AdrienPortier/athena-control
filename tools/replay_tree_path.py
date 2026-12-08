# Usage: python tools/replay_tree_path.py <sim_dir> <out.json>  (best tree-v1 path, nominal psi, 4 seeds + baseline)
import json, sys, multiprocessing, time
sys.path.insert(0, sys.argv[1])
from hoi import continuous_tree as ct, calibration
def main():
    d = json.load(open(sys.argv[1] + "/docs/engine_evolution/continuous_tree_ger_results.json"))
    patches = d["best_patches"]
    psi = calibration.load_calibrated(sys.argv[1] + "/docs/engine_evolution/calibrated_psi0.json")[0]
    jobs = [("nominal_psi_seed%d" % s, "GER", patches, s, psi) for s in (104729, 224737, 350377, 479909)]
    jobs.append(("baseline_nominal_104729", "GER", [{"economy": "ai", "civ_until": "1937-07-01"}], 104729, psi))
    t = time.time()
    with multiprocessing.Pool(5) as p:
        res = p.map(ct._eval_piecewise_full, jobs)
    for r in res:
        print(r["name"], r["seed"], r["z"], r["survived"], r["dead_k"], r["total_fac"], {k: v for k, v in r["caps"].items() if k in ("POL","FRA","ENG","SOV","GER","ITA","HOL")})
    json.dump(res, open(sys.argv[2], "w"), indent=1)
    print("elapsed", round(time.time() - t))
if __name__ == "__main__":
    main()
