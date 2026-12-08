"""Suite d'équivalence de performance (PLAN_V3 §8, lot V3-P1).

Une optimisation est acceptable si les empreintes d'état restent identiques (ou si une nouvelle version de moteur est
inscrite au journal). Deux fenêtres : « paix » (1936-01 -> 1936-06) et « guerre » (1939-09-01 -> 1939-10-20 depuis un
point de reprise fabriqué ici, mis en cache par clé de contenu). Usage :
    python tools/equivalence_suite.py [--seeds 104729,224737] [--out docs/engine_evolution/equivalence_baseline.json]
"""
import argparse, datetime as dt, hashlib, json, os, pickle, sys, time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from hoi.ai import AI
from hoi.engine import Engine
from hoi.player import Player
from hoi.progress import Progress
from hoi.replay_identity import ckpt_key, engine_version
from hoi.setup import new_world
from hoi.world import Settings

STRAT = {"economy": "ai", "civ_until": "1937-07-01"}
CK_DIR = os.path.join(ROOT, "cache", "equivalence")


def fingerprint(eng):
    w = eng.w
    g = w.countries["GER"]
    sig = repr((w.date.isoformat(), w.factories("GER"), sorted((k, round(float(v), 4)) for k, v in g.equipment.items()),
                len(g.divisions), sum(1 for c in w.countries.values() if c.capitulated),
                str(w.rng.getstate() if hasattr(w.rng, "getstate") else w.rng.bit_generator.state)))
    return hashlib.md5(sig.encode()).hexdigest()


def build(seed):
    w = new_world(Settings(seed=seed, historical=True), journal=False)
    ai = AI(w)
    e = Engine(w, ai, {"GER": Player(ai, dict(STRAT))})
    e.start()
    return e


def run_to(e, d, prog=None):
    end = dt.date.fromisoformat(d)
    while e.w.date < end:
        e.day()
        if prog and e.w.date.day == 1:
            prog.set_game_date(e.w.date.isoformat(), prog.game["start"] if prog.game else "1936-01-01", prog.game["end"] if prog.game else d)


def war_checkpoint(seed, prog=None):
    os.makedirs(CK_DIR, exist_ok=True)
    path = os.path.join(CK_DIR, f"war_{ckpt_key('GER', seed, None, [STRAT], '1939-09-01')}.pkl")
    if os.path.exists(path):
        return pickle.load(open(path, "rb"))
    e = build(seed)
    run_to(e, "1939-09-01", prog)
    pickle.dump(e, open(path, "wb"), protocol=pickle.HIGHEST_PROTOCOL)
    return e


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", default="104729,224737")
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    seeds = [int(s) for s in a.seeds.split(",")]
    res = {"engine_version": engine_version(), "windows": {}}
    with Progress("equivalence", "Suite d'équivalence", kind="athena", detail=f"moteur {engine_version()}, graines {a.seeds}") as p:
        p.stage("fenêtres", total=2 * len(seeds), unit="fenêtres")
        for s in seeds:
            t = time.perf_counter()
            e = build(s); run_to(e, "1936-06-01")
            res["windows"][f"paix_{s}"] = {"fp": fingerprint(e), "seconds": round(time.perf_counter() - t, 1)}
            p.step(note=f"paix {s}")
            p.game = None
            e = war_checkpoint(s, p)
            t = time.perf_counter(); run_to(e, "1939-10-20")
            res["windows"][f"guerre_{s}"] = {"fp": fingerprint(e), "seconds": round(time.perf_counter() - t, 1)}
            p.step(note=f"guerre {s}")
    print(json.dumps(res, indent=1))
    if a.out:
        json.dump(res, open(a.out, "w"), indent=1)


if __name__ == "__main__":
    main()
