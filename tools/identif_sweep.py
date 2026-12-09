"""Test dédié : ψ_civ est-il détectable ? Balayage de ψ_civ (ψ_mil = 1.15 fixé) sur 6 politiques, 6 graines ; écart de J_A entre ψ_civ = 1.12 et 1.25 contre le bruit d'une moyenne de 10 parties."""
import json, sys, time
import numpy as np
from multiprocessing import Pool
sys.path.insert(0, ".")
from hoi import planted, schema as S, slot_space as SS
END = "1937-07-01"; CIV = [1.0, 1.12, 1.25, 1.4]; SEEDS = list(range(1, 7)); NPOL = 6
def main():
    rng = np.random.default_rng(4242); pols = [SS.sample_pi0(rng) for _ in range(NPOL)]
    jobs = [(S.strategy_from_slots(p), s, END, {"industry.speed_civ": c, "industry.speed_mil": 1.15}) for p in pols for c in CIV for s in SEEDS]
    t0 = time.time()
    with Pool(12) as pool:
        r = np.array([x["z_pl"] for x in pool.imap(planted.episode, jobs, chunksize=1)]).reshape(NPOL, len(CIV), len(SEEDS))
    m = r.mean(2); sd = r.std(2, ddof=1)
    out = dict(civ=CIV, mean=m.tolist(), sd_game=float(np.sqrt((sd ** 2).mean())), diff_112_125=(m[:, 2] - m[:, 1]).tolist(),
               se_10games=float(np.sqrt((sd ** 2).mean()) / np.sqrt(10)), elapsed_s=time.time() - t0)
    json.dump(out, open("output/examples/identif_sweep.json", "w"), indent=1); print(json.dumps(out, indent=1))
if __name__ == "__main__":
    main()
