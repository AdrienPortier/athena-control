"""Exemple chiffré : matrice de sensibilité S et conditionnement de H = S^T S sur le jeu planté (2 paramètres)."""
import json, os, sys, time
import numpy as np
from multiprocessing import Pool
sys.path.insert(0, ".")
from hoi import planted, schema as S, slot_space as SS
ACTIVE = ["industry.speed_civ", "industry.speed_mil"]
END, H, SEED, NPOL = "1937-07-01", 0.15, 1, 8
def main():
    rng = np.random.default_rng(2026)
    pols = [SS.sample_pi0(rng) for _ in range(NPOL)]
    pts = [(0, 0), (H, 0), (-H, 0), (0, H), (0, -H)]
    jobs = []
    for u in pols:
        st = S.strategy_from_slots(u)
        for dx, dy in pts:
            jobs.append((st, SEED, END, {ACTIVE[0]: 1.0 + dx, ACTIVE[1]: 1.0 + dy}))
    t0 = time.time()
    with Pool(12) as pool:
        res = [r["z_pl"] for r in pool.imap(planted.episode, jobs, chunksize=1)]
    v = np.array(res).reshape(NPOL, len(pts))
    Smat = np.c_[(v[:, 1] - v[:, 2]) / (2 * H), (v[:, 3] - v[:, 4]) / (2 * H)]
    Hm = Smat.T @ Smat
    ev = np.linalg.eigvalsh(Hm)
    out = dict(h=H, n_policies=NPOL, seed=SEED, end=END, j_a_at_psi1=v[:, 0].tolist(), S=Smat.tolist(), H=Hm.tolist(),
               eigenvalues=ev.tolist(), cond=float(ev[-1] / ev[0]) if ev[0] > 0 else None, elapsed_s=time.time() - t0)
    os.makedirs("output/examples", exist_ok=True)
    json.dump(out, open("output/examples/sensitivity.json", "w"), indent=1)
    print(json.dumps(out, indent=1))
if __name__ == "__main__":
    main()
