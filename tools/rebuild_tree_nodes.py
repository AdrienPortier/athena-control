# Usage: python tools/rebuild_tree_nodes.py <sim_dir> <out.json>  (metrics of every phase-1..3 node from cache/continuous_tree)
import json, os, sys, pickle, re, datetime as dt, multiprocessing
SIM = sys.argv[1]; sys.path.insert(0, SIM)
from hoi import continuous_tree as ct
CK = os.path.join(SIM, "cache", "continuous_tree")
P1 = ["p1_00","p1_01_HOL","p1_02_POL","p1_03_BEL","p1_04_YUG"] + ["p1_%02d" % i for i in range(5, 12)] + ["p1_12_CZE","p1_13","p1_14","p1_15_BEL","p1_16","p1_17"]
def job(nid):
    with open(os.path.join(CK, "ger_%s.pkl" % nid), "rb") as f:
        eng = pickle.load(f)
    w = eng.w
    depth = nid.count("_p") + 1
    end = dt.date.fromisoformat(ct.PHASES[depth - 1][2])
    m = ct._phase_metrics(w, "GER")
    surv, caps, x, z = ct._compute_z(eng, "GER", end)
    c = w.countries["GER"]
    air = {k: round(float(v)) for k, v in c.air.items()}
    tension = getattr(w, "tension", None)
    return {"id": nid, "depth": depth, "date": w.date.isoformat(), "survived": surv, "z": round(z, 4), "metrics": m,
            "air": air, "caps": caps, "tension": tension if isinstance(tension, (int, float)) else None,
            "enemies": sorted(w.enemies("GER"))}
if __name__ == "__main__":
    names = sorted(f[4:-4] for f in os.listdir(CK) if f.endswith(".pkl"))
    keep = [n for n in names if n.split("_p2")[0] in P1 and n.count("_p") + 1 <= 3]
    with multiprocessing.Pool(3) as p:
        res = p.map(job, keep)
    json.dump(res, open(sys.argv[2], "w"), indent=1)
    for r in res: print(r["id"], r["date"], r["survived"], r["z"], r["metrics"]["total_fac"], r["tension"], len(r["caps"]))
