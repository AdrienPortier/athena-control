"""V3-3, critère d'acceptation : la politique à règles (sans règle) égale `lhd_021` sur un banc fixe.
Compare l'état complet (empreinte) après `--until` pour Player(lhd_021) et RuleDrivenPlayer(lhd_021, []) puis avec
une règle sans effet (patch = valeur déjà en place)."""
import argparse, datetime as dt, json, multiprocessing, os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from hoi.progress import Progress
from hoi.replay_identity import engine_version


def one(args):
    mode, until, seed = args
    from hoi import rules as R
    from hoi.ai import AI
    from hoi.engine import Engine
    from hoi.player import Player
    from hoi.setup import new_world
    from hoi.world import Settings
    from tools.equivalence_suite import fingerprint
    d = json.load(open(os.path.join(ROOT, "output", "athena_v2_ger_results.json"), encoding="utf-8"))
    strat = next(x for x in d["cvar_portfolio"] if x["name"] == "lhd_021")["strategy"]
    w = new_world(Settings(seed=seed, historical=True), journal=False)
    ai = AI(w)
    if mode == "player":
        pl = Player(ai, dict(strat))
    elif mode == "rules_empty":
        pl = R.RuleDrivenPlayer(ai, dict(strat), [])
    else:
        noop = R.Rule("noop", (R.Cond("date", ">=", "1936-03-01"),), {"civ_until": strat["civ_until"], "air_share": strat.get("air_share")})
        pl = R.RuleDrivenPlayer(ai, dict(strat), [noop])
    e = Engine(w, ai, {"GER": pl})
    e.start()
    end = dt.date.fromisoformat(until)
    while w.date < end:
        e.day()
    return mode, fingerprint(e), getattr(pl, "fired", [])


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--until", default="1937-01-01")
    ap.add_argument("--seed", type=int, default=104729)
    a = ap.parse_args()
    modes = ["player", "rules_empty", "rules_noop"]
    with Progress("rules_equal", "Politique à règles = lhd_021 ?", kind="athena",
                  detail=f"horizon {a.until}, graine {a.seed}, moteur {engine_version()}") as p:
        p.stage("variantes", len(modes), unit="variantes")
        with multiprocessing.Pool(3) as pool:
            res = []
            for r in pool.imap_unordered(one, [(m, a.until, a.seed) for m in modes]):
                res.append(r); p.step(note=r[0])
    fps = {m: f for m, f, _ in res}
    print(json.dumps({"fingerprints": fps, "all_equal": len(set(fps.values())) == 1,
                      "noop_fired": [x for m, _, x in res if m == "rules_noop"]}, indent=1))
