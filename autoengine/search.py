"""Étape 1 bis : chercher une stratégie directement dans le jeu, sans moteur.

    python -m autoengine.search levers     # le jeu obéit-il à l'ordre de construction ? (2 parties)
    python -m autoengine.search noise      # 5 parties du jeu seul et 5 d'une stratégie fixe
    python -m autoengine.search search     # élimination par moitiés sur l'espace des stratégies, puis confirmation
    python -m autoengine.search report

Objectif : le plus d'usines militaires au jour d'arrivée. Le nombre d'usines est écrit chaque mois dans game.log par le
mod, ce qui donne aussi la trajectoire et l'obéissance. La France sert de pays d'essai."""
import json
import os
import re
import statistics
import sys

from autoengine import harness

TAG = "FRA"
HORIZON = "1938.1.2"
RESULTS = os.path.join(harness.OUT, "search", "results.jsonl")

FOCUS = {"industrie": ["FRA_begin_rearmament", "FRA_invest_in_the_metropole", "FRA_metropolitan_france",
                       "FRA_industrial_expansion", "FRA_military_factories"]}

LOG = """on_actions = {
\ton_monthly_%s = {
\t\teffect = {
\t\t\tset_temp_variable = { athena_mil = num_of_military_factories }
\t\t\tset_temp_variable = { athena_civ = num_of_civilian_factories }
\t\t\tlog = "SCORE|[?athena_mil|0]|[?athena_civ|0]"
\t\t}
\t}
}
""" % TAG


def build_orders(switch):
    """`switch` : date à partir de laquelle on construit du militaire ; « jamais » et « debut » sont les extrêmes."""
    def one(name, enable, value):
        return ("%s = {\n\tallowed = { original_tag = %s }\n\tenable = { %s }\n\tabort_when_not_enabled = yes\n"
                "\tai_strategy = { type = added_military_to_civilian_factory_ratio value = %d }\n}\n"
                % (name, TAG, enable, value))
    if switch == "debut":
        return one("athena_mil", "always = yes", 100)
    if switch == "jamais":
        return one("athena_civ", "always = yes", -100)
    return (one("athena_civ", "date < %s" % switch, -100)
            + one("athena_mil", "date > %s" % switch, 100))


def mod(strategy):
    """Le mod d'une stratégie ; `{}` est le jeu seul (mesure seule)."""
    def write(mod_dir):
        def put(relative, text):
            path = os.path.join(mod_dir, *relative.split("/"))
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8") as f:
                f.write(text)
        put("common/on_actions/zz_athena_score.txt", LOG)
        if "switch" in strategy:
            put("common/ai_strategy/zz_athena_build.txt", build_orders(strategy["switch"]))
        if "focus" in strategy:
            plan = ('athena_plan = {\n\tname = "athena"\n\tdesc = "athena"\n\tallowed = { original_tag = %s }\n'
                    "\tenable = { always = yes }\n\tabort = { always = no }\n\tai_national_focuses = { %s }\n"
                    "\tweight = { factor = 100.0 }\n}\n" % (TAG, " ".join(FOCUS[strategy["focus"]])))
            put("common/ai_strategy_plans/FRA_historical_strategy_plan.txt", plan)
            put("common/ai_strategy_plans/FRA_alternate_strategy_plan.txt", "")
    return write


def months(log):
    """[(année, mois, militaires, civiles)] lus dans game.log."""
    out = []
    with open(log, encoding="utf-8", errors="replace") as f:
        for line in f:
            m = re.search(r"\[(\d{4})\.(\d\d)\.\d\d[^\]]*\].*SCORE\|(\d+)\|(\d+)", line)
            if m:
                out.append(tuple(int(v) for v in m.groups()))
    return out


def done():
    """Parties déjà jouées et lisibles, par nom : la recherche reprend où elle s'est arrêtée."""
    if not os.path.exists(RESULTS):
        return {}
    with open(RESULTS, encoding="utf-8") as f:
        return {row["name"]: row for row in map(json.loads, f) if row["score"] is not None}


def evaluate(name, strategy, horizon=HORIZON):
    old = done().get(name)
    if old and old["strategy"] == strategy and old["horizon"] == horizon:
        return old
    years = int(horizon.split(".")[0]) - 1936 + 1
    r = harness.run("search/" + name, [horizon], extra=mod(strategy), timeout=240 + 480 * years)
    log = os.path.join(harness.OUT, "search", name, "game.log")
    series = months(log) if os.path.exists(log) and r["saves"] else []
    row = {"name": name, "strategy": strategy, "horizon": horizon, "seconds": r.get("seconds"),
           "months": series, "saves": r["saves"],
           "score": series[-1][2] if series and series[-1][0] >= int(horizon.split(".")[0]) else None}
    os.makedirs(os.path.dirname(RESULTS), exist_ok=True)
    with open(RESULTS, "a", encoding="utf-8") as f:
        f.write(json.dumps(row) + "\n")
    print(name, "score", row["score"], "| dernier relevé", series[-1] if series else None, flush=True)
    return row


def levers():
    for switch in ("jamais", "debut"):
        evaluate("levier_" + switch, {"switch": switch}, horizon="1937.1.2")


def noise(n=5):
    fixed = {"switch": "1936.7.1", "focus": "industrie"}
    for i in range(n):
        evaluate("bruit_jeu_%d" % i, {})
        evaluate("bruit_fixe_%d" % i, fixed)


SPACE = [dict({"switch": s}, **({"focus": f} if f else {}))
         for s in ("debut", "1936.7.1", "1937.1.1", "1937.7.1", "jamais") for f in (None, "industrie")]


def label(strategy):
    return "%s_%s" % (strategy.get("switch", "jeu"), strategy.get("focus", "ia"))


def search(rounds=((1, 5), (2, 2), (3, 1)), confirm=10):
    """rounds : (parties de plus par candidat, candidats gardés ensuite). Le jeu seul reste en lice comme référence.
    La stratégie retenue est rejouée `confirm` fois à neuf contre le jeu seul : seul ce dernier écart est rapporté,
    les notes de la recherche étant optimistes pour le gagnant."""
    alive, scores, played = list(SPACE) + [{}], {}, {}
    for n, keep in rounds:
        for strategy in alive:
            key = label(strategy)
            for _ in range(n):
                i = played[key] = played.get(key, -1) + 1
                score = evaluate("r_%s_%d" % (key, i), strategy)["score"]
                if score is not None:
                    scores.setdefault(key, []).append(score)
        ranked = sorted((x for x in alive if x), key=lambda x: -statistics.mean(scores.get(label(x), [0])))
        alive = ranked[:keep] + [{}]
        print("retenues :", [(label(x), statistics.mean(scores[label(x)])) for x in ranked[:keep]], flush=True)
    best = alive[0]
    for i in range(confirm):
        evaluate("c_%s_%d" % (label(best), i), best)
        evaluate("c_jeu_ia_%d" % i, {})
    rows = done()
    for x in (best, {}):
        values = [rows["c_%s_%d" % (label(x), i)]["score"] for i in range(confirm) if "c_%s_%d" % (label(x), i) in rows]
        print("confirmation", label(x), "n=%d moyenne %.2f écart-type %.2f" % (
            len(values), statistics.mean(values), statistics.stdev(values)), values, flush=True)


def report():
    groups = {}
    with open(RESULTS, encoding="utf-8") as f:
        for row in map(json.loads, f):
            if row["score"] is not None:
                groups.setdefault((row["horizon"], json.dumps(row["strategy"], sort_keys=True)), []).append(row)
    for (horizon, strategy), rows in sorted(groups.items()):
        scores = [r["score"] for r in rows]
        print("%s %-44s n=%d moyenne %.1f écart-type %.1f  %s  (%.0f s par partie)"
              % (horizon, strategy, len(scores), statistics.mean(scores),
                 statistics.stdev(scores) if len(scores) > 1 else 0.0, scores,
                 statistics.mean(r["seconds"] for r in rows)))


if __name__ == "__main__":
    {"levers": levers, "noise": noise, "search": search, "report": report}[sys.argv[1]]()
