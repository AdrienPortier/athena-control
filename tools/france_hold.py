"""France défensive : compare des stratégies écrites à la main sur les mêmes graines (tenir jusqu'à fin 1941).

    python tools/france_hold.py --seeds 4 --workers 4      # reprend où il s'est arrêté
Résultats : output/france_hold/<stratégie>_<graine>.json, résumé affiché par --summary.
"""
import argparse
import glob
import json
import multiprocessing as mp
import os
import statistics as st
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
OUT = os.path.join(ROOT, "output", "france_hold")

ARMS = dict(civ_until="1936-06-01", economy_law_target="war_economy", conscription_law_cap="service_by_requirement",
            conscription_trigger_k=400.0)
DEFENCE = dict(land_doctrine="grand_battleplan", attack_exchange_ratio=5.0, min_attack_ready=0.95,
               inf_support=["artillery", "anti_tank", "engineer"], training_cap_factor=1.5,
               focus_priorities=["FRA_devalue_the_franc", "FRA_begin_rearmament", "FRA_defensive_focus",
                                 "FRA_fortification_focus", "FRA_extend_the_maginot_line", "FRA_methodical_battle",
                                 "FRA_infantry_focus", "FRA_artillery_focus", "FRA_army_reform"])
STRATEGIES = {"reference": {}, "armement": ARMS, "defense": DEFENCE, "armement_defense": {**ARMS, **DEFENCE}}


def job(args):
    name, seed, deadline = args
    from hoi import hold_run, objective_ger
    obj = objective_ger.get("FRA", deadline=deadline)
    r = dict(hold_run.play(STRATEGIES[name], seed, obj), name=name, deadline=deadline)
    path = os.path.join(OUT, f"{name}_{seed}.json")
    with open(path + ".tmp", "w", encoding="utf-8") as f:
        json.dump(r, f, ensure_ascii=False, indent=1)
    os.replace(path + ".tmp", path)
    return f"{name} {seed} z={r['z']:.3f} chute={r['fall']} GER={r['wars'].get('GER')} {r['elapsed_s']:.0f}s"


def summary():
    rows = {}
    for p in glob.glob(os.path.join(OUT, "*.json")):
        with open(p, encoding="utf-8") as f:
            r = json.load(f)
        rows.setdefault(r["name"], {})[r["seed"]] = r
    ref = rows.get("reference", {})
    for name, by in rows.items():
        d = [by[s]["z"] - ref[s]["z"] for s in by if s in ref]
        print(f"{name:18s} n={len(by)} Z={st.mean(r['z'] for r in by.values()):.3f} écart apparié={st.mean(d) if d else 0:+.3f}"
              f" en guerre={sum('GER' in r['wars'] for r in by.values())}"
              f" tenues={sum(r['fall'] is None for r in by.values())} chutes={sorted(r['fall'] or 'tient' for r in by.values())}")


if __name__ == "__main__":
    from reproducible import ensure
    ensure()
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", type=int, default=4)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--deadline", default="1942-01-01")
    ap.add_argument("--only", nargs="*", default=list(STRATEGIES))
    ap.add_argument("--summary", action="store_true")
    a = ap.parse_args()
    os.makedirs(OUT, exist_ok=True)
    if not a.summary:
        jobs = [(n, 1000 + s, a.deadline) for s in range(a.seeds) for n in a.only
                if not os.path.exists(os.path.join(OUT, f"{n}_{1000 + s}.json"))]
        with mp.Pool(a.workers, maxtasksperchild=1) as pool:
            for line in pool.imap_unordered(job, jobs):
                print(line, flush=True)
    summary()
