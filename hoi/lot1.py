"""Lot 1: draw frequencies, historical order of events, probabilities of what the others will do.

Run from sim/:
    python -m hoi.lot1 draws  [N]          checks the AI path draws against the weights
    python -m hoi.lot1 run    [H] [R]      H historical and R non-historical worlds, in parallel
    python -m hoi.lot1 report              writes ../LOT1.md from the stored runs
"""
import datetime as dt
import json
import math
import os
import sys
import time
from collections import Counter, defaultdict
from multiprocessing import Pool

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

from hoi.engine import Engine, ASSUMPTIONS        # noqa: E402
from hoi.setup import new_world                   # noqa: E402
from hoi.world import Settings                    # noqa: E402

CACHE = os.path.join(os.path.dirname(HERE), "cache")
RUNS = os.path.join(CACHE, "lot1_runs.jsonl")
DRAWS = os.path.join(CACHE, "lot1_draws.json")
OUT = os.path.join(os.path.dirname(HERE), "notes", "LOT1.md")
END = dt.date(1940, 7, 1)
WORKERS = max(1, (os.cpu_count() or 2) - 1)
WATCHED = ("ENG", "FRA", "SOV", "USA", "ITA", "JAP", "POL")
# the player's Germany in non-historical worlds follows its usual path, so that only the others vary
PLAYER_RULES = {"GER_ai_behavior": "FASCIST"}

owns_core = lambda w, owner, core: any(core in w.states[i].cores for i in w.owned[owner])    # noqa: E731
war = lambda a, b: (lambda w: w.at_war(a, b))                                                 # noqa: E731

# key -> (label, date in our history (general knowledge, not from the files), test on the world)
MILESTONES = {
    "rhineland": ("Remilitarisation de la Rhénanie", "1936-03-07",
                  lambda w: "GER_remilitarize_the_rhineland" in w.countries["GER"].done),
    "ethiopia": ("Annexion de l'Éthiopie", "1936-05-09", lambda w: not w.exists("ETH")),
    "spain": ("Guerre civile en Espagne", "1936-07-17", lambda w: False),
    "anticomintern": ("Pacte anti-Komintern", "1936-11-25",
                      lambda w: "GER_anti_comintern_pact" in w.countries["GER"].done),
    "china": ("Guerre Japon-Chine", "1937-07-07", war("JAP", "CHI")),
    "anschluss": ("Anschluss", "1938-03-12", lambda w: not w.exists("AUS")),
    "sudetes": ("Sudètes allemandes", "1938-10-01",
                lambda w: w.exists("CZE") and owns_core(w, "GER", "CZE")),
    "czech": ("Fin de la Tchécoslovaquie", "1939-03-15", lambda w: not w.exists("CZE")),
    "guarantee": ("Garantie britannique à la Pologne", "1939-03-31",
                  lambda w: "POL" in w.countries["ENG"].guarantees or "POL" in w.allies("ENG")),
    "albania": ("Italie en Albanie", "1939-04-07",
                lambda w: not w.exists("ALB") or w.countries["ALB"].overlord == "ITA"),
    "pact": ("Pacte germano-soviétique", "1939-08-23", lambda w: "SOV" in w.countries["GER"].pacts),
    "poland": ("Allemagne contre Pologne", "1939-09-01", war("GER", "POL")),
    "allies": ("Royaume-Uni en guerre contre l'Allemagne", "1939-09-03", war("GER", "ENG")),
    "sov_poland": ("URSS contre Pologne", "1939-09-17", war("SOV", "POL")),
    "winter": ("Guerre d'Hiver", "1939-11-30", war("SOV", "FIN")),
    "north": ("Danemark ou Norvège attaqués", "1940-04-09",
              lambda w: w.at_war("GER", "DEN") or w.at_war("GER", "NOR")),
    "benelux": ("Pays-Bas ou Belgique attaqués", "1940-05-10",
                lambda w: w.at_war("GER", "HOL") or w.at_war("GER", "BEL")),
    "italy": ("Italie en guerre contre les Alliés", "1940-06-10",
              lambda w: w.at_war("ITA", "FRA") or w.at_war("ITA", "ENG")),
}


def public_facts(w, tag):
    """What every player sees about a country without any intelligence."""
    c = w.countries[tag]
    faction = w.faction_of(tag)
    return dict(government=c.government, faction=faction.leader if faction else None,
                at_war_with_germany=w.at_war(tag, "GER"), guarantees=sorted(c.guarantees),
                exists=w.exists(tag))


def one_run(job):
    seed, historical = job
    started = time.time()
    try:
        w = new_world(Settings(historical=historical, seed=seed, rules={} if historical else PLAYER_RULES),
                      journal=False)
        w.draws = []
        engine = Engine(w)
        engine.start()
        paths = {t: sorted(f for f in c.flags if "RANDOM" in f.upper()) for t, c in w.countries.items() if t in WATCHED}
        w.draws = None
        reached, seen_focus, snapshots = {}, defaultdict(list), {}
        while w.date < END:
            engine.day()
            if w.date.day in (1, 15):
                for key, (_, _, test) in MILESTONES.items():
                    if key not in reached and test(w):
                        reached[key] = w.date.isoformat()
            for tag in WATCHED:
                focus = w.countries[tag].focus
                if focus and (not seen_focus[tag] or seen_focus[tag][-1][0] != focus) and len(seen_focus[tag]) < 6:
                    seen_focus[tag].append((focus, w.date.isoformat()))
            if w.date.isoformat() in ("1937-01-01", "1938-01-01", "1939-01-01", "1939-09-01", "1940-07-01"):
                snapshots[w.date.isoformat()] = dict({t: public_facts(w, t) for t in WATCHED},
                                                     tension=round(w.tension, 1))
        return dict(seed=seed, historical=historical, paths=paths, reached=reached, focus=seen_focus,
                    snapshots=snapshots, seconds=round(time.time() - started, 1))
    except Exception as error:                    # a run that breaks is reported, not hidden
        import traceback
        return dict(seed=seed, historical=historical, error=repr(error), trace=traceback.format_exc()[-2000:])


def run_all(historical, other):
    os.makedirs(CACHE, exist_ok=True)
    jobs = [(i, True) for i in range(historical)] + [(1000 + i, False) for i in range(other)]
    t = time.time()
    with Pool(WORKERS) as pool, open(RUNS, "w", encoding="utf-8") as f:
        for n, result in enumerate(pool.imap_unordered(one_run, jobs), 1):
            f.write(json.dumps(result) + "\n")
            f.flush()
            if n % 11 == 0 or n == len(jobs):
                print(f"{n}/{len(jobs)} runs, {time.time() - t:.0f} s", flush=True)


def draw_once(seed):
    w = new_world(Settings(historical=False, seed=seed), journal=False)
    w.draws = []
    Engine(w).start()
    return [(tuple(x or "(aucun drapeau)" for x in labels), probabilities, chosen)
            for labels, probabilities, chosen in w.draws]


def draws(n):
    os.makedirs(CACHE, exist_ok=True)
    expected, variance, observed = Counter(), Counter(), Counter()
    with Pool(WORKERS) as pool:
        for result in pool.imap_unordered(draw_once, range(n), chunksize=8):
            for labels, probabilities, chosen in result:
                for i, (label, p) in enumerate(zip(labels, probabilities)):
                    key = (labels[0] if label == "(aucun drapeau)" else label) + (
                        " [sans drapeau]" if label == "(aucun drapeau)" else "")
                    expected[key] += p
                    variance[key] += p * (1 - p)
                    observed[key] += i == chosen
    rows = {k: (expected[k], variance[k], observed[k]) for k in expected}
    scores = [(o - e) / math.sqrt(v) for e, v, o in rows.values() if v > 1]
    out = dict(runs=n, entries=len(rows), tested=len(scores),
               beyond2=sum(abs(z) > 2 for z in scores), beyond3=sum(abs(z) > 3 for z in scores),
               worst=max(map(abs, scores)), rows=rows)
    with open(DRAWS, "w", encoding="utf-8") as f:
        json.dump(out, f)
    print({k: v for k, v in out.items() if k != "rows"})


def share(k, n):
    return "—" if not n else f"{100 * k / n:.0f} %"


def margin(k, n):
    """Half width of a 95 % interval, in points."""
    if not n:
        return 0
    p = (k + 1) / (n + 2)
    return 196 * math.sqrt(p * (1 - p) / n)


def median(values):
    values = sorted(values)
    return values[len(values) // 2] if values else "—"


def report():
    with open(RUNS, encoding="utf-8") as f:
        runs = [json.loads(line) for line in f]
    broken = [r for r in runs if "error" in r]
    runs = [r for r in runs if "error" not in r]
    historical = [r for r in runs if r["historical"]]
    other = [r for r in runs if not r["historical"]]
    lines = ["# Lot 1 : le monde en paix, 1936 à juillet 1940", "",
             "Produit par `python -m hoi.lot1`. **Rien n'est validé en jeu** : ces fréquences sont celles du",
             f"simulateur. {len(historical)} mondes en IA historique, {len(other)} en IA non historique, "
             f"{len(broken)} partie(s) interrompue(s) par une erreur. Les armées n'existent pas encore : après",
             "septembre 1939 les guerres sont déclarées mais pas menées.", ""]

    if os.path.exists(DRAWS):
        with open(DRAWS, encoding="utf-8") as f:
            d = json.load(f)
        lines += ["## 1. Tirages des voies de l'IA", "",
                  f"{d['runs']} tirages de départ ; {d['tested']} entrées testées : {d['beyond2']} à plus de 2 écarts-types "
                  f"de la fréquence attendue (environ {0.046 * d['tested']:.0f} attendues par hasard), {d['beyond3']} à plus "
                  f"de 3 (environ {0.003 * d['tested']:.1f}), écart maximal {d['worst']:.1f}.", "",
                  "La fréquence attendue est la somme des probabilités au moment de chaque tirage, modificateurs",
                  "d'équilibrage compris. Ce test vérifie le tirage, pas que le moteur tire de la même façon.", ""]

    lines += ["## 2. Ordre historique (IA historique)", "",
              "La date réelle vient de mes connaissances générales, pas des fichiers.", "",
              "| Événement | Dans l'histoire | Parties où il a lieu | Date médiane simulée |", "|---|---|---:|---|"]
    dates = {}
    for key, (label, real, _) in MILESTONES.items():
        found = [r["reached"][key] for r in historical if key in r["reached"]]
        dates[key] = median(found)
        lines.append(f"| {label} | {real} | {share(len(found), len(historical))} | {dates[key]} |")
    pairs = agreed = 0
    for r in historical:
        keys = [k for k in MILESTONES if k in r["reached"]]
        for i, a in enumerate(keys):
            for b in keys[i + 1:]:
                if r["reached"][a] != r["reached"][b]:
                    pairs += 1
                    agreed += (r["reached"][a] < r["reached"][b]) == (MILESTONES[a][1] < MILESTONES[b][1])
    lines += ["", f"Paires d'événements dans le même ordre que l'histoire : {share(agreed, pairs)} "
                  f"({agreed} sur {pairs}).", ""]

    lines += ["## 3. Trajectoires des autres (IA non historique)", "",
              "L'Allemagne du joueur suit ici sa voie fasciste habituelle ; seules les autres varient. Entre",
              "parenthèses, la demi-largeur de l'intervalle à 95 % en points.", ""]
    for tag in WATCHED:
        paths = Counter(", ".join(r["paths"].get(tag, [])) or "(pas de tirage)" for r in other)
        lines += [f"### {tag}", "",
                  "| Voie tirée | Fréquence | En guerre contre l'Allemagne en 07/1940 | Faction en 09/1939 (chef) | "
                  "Gouvernement en 09/1939 |", "|---|---:|---:|---|---|"]
        for path, n in paths.most_common():
            group = [r for r in other if (", ".join(r["paths"].get(tag, [])) or "(pas de tirage)") == path]
            at_war = sum(r["snapshots"]["1940-07-01"][tag]["at_war_with_germany"] for r in group)
            factions = Counter(r["snapshots"]["1939-09-01"][tag]["faction"] or "aucune" for r in group)
            governments = Counter(r["snapshots"]["1939-09-01"][tag]["government"] for r in group)
            lines.append(f"| `{path}` | {share(n, len(other))} (±{margin(n, len(other)):.0f}) | "
                         f"{share(at_war, n)} | " + ", ".join(f"{k} {share(v, n)}" for k, v in factions.most_common(3))
                         + " | " + ", ".join(f"{k} {share(v, n)}" for k, v in governments.most_common(3)) + " |")
        lines.append("")
    lines += ["### Événements", "", "| Événement | IA historique | IA non historique |", "|---|---:|---:|"]
    for key, (label, _, _) in MILESTONES.items():
        a = sum(key in r["reached"] for r in historical)
        b = sum(key in r["reached"] for r in other)
        lines.append(f"| {label} | {share(a, len(historical))} | {share(b, len(other))} (±{margin(b, len(other)):.0f}) |")

    lines += ["", "## 4. Ce que tu apprends en observant", "",
              "Probabilité de la voie la plus probable après une observation, comparée à ce qu'on savait au départ.",
              "« Premier focus » suppose un renseignement civil d'au moins 70 % (seuil des fichiers) ; le",
              "« gouvernement au 01/1938 » est public.", "",
              "| Pays | Sans observation | Avec le premier focus | Avec le gouvernement au 01/1938 |",
              "|---|---:|---:|---:|"]
    for tag in WATCHED:
        path_of = [(", ".join(r["paths"].get(tag, [])) or "(pas de tirage)") for r in other]
        if not other or len(set(path_of)) < 2:
            continue
        prior = Counter(path_of).most_common(1)[0][1] / len(other)

        def informed(signal):
            groups = defaultdict(Counter)
            for r, path in zip(other, path_of):
                groups[signal(r)][path] += 1
            return sum(g.most_common(1)[0][1] for g in groups.values()) / len(other)

        first = informed(lambda r: r["focus"].get(tag, [["", ""]])[0][0])
        government = informed(lambda r: r["snapshots"]["1938-01-01"][tag]["government"])
        lines.append(f"| {tag} | {100 * prior:.0f} % | {100 * first:.0f} % | {100 * government:.0f} % |")
    lines += ["", "Lecture : 100 % voudrait dire que l'observation suffit à connaître la voie. Ces valeurs sont",
              "mesurées sur les mêmes parties que le modèle : elles sont un peu optimistes.", "",
              "## 5. Hypothèses du moteur", ""] + [f"- {a}" for a in ASSUMPTIONS]
    lines += ["", "## 6. Prévu au lot 1 et pas fait", "",
              "- **Règles de faction** (`common/factions/rules` : adhésion, appel, déclaration) : non appliquées ;",
              "  un nouveau membre entre dans les guerres du chef.",
              "- **Renseignement** : les niveaux ne sont pas calculés ; la section 4 suppose les seuils atteints ou non.",
              "- **Guerre civile d'Espagne** et autres guerres civiles : absentes (reportées au lot 4).",
              "- **Équilibres des pouvoirs** : valeurs suivies, effets quotidiens absents.",
              "- **Conseillers, élections, prêt-bail, volontaires, offres diplomatiques et leur acceptation** : absents,",
              "  sauf quand un événement ou un focus les écrit.",
              "- L'Allemagne n'est pas encore pilotée par un « joueur » : c'est l'IA du jeu telle que les fichiers la",
              "  décrivent."]
    if broken:
        lines += ["", "## Erreurs rencontrées", ""] + [f"- graine {r['seed']} : {r['error']}" for r in broken[:20]]
    seconds = [r["seconds"] for r in runs]
    if seconds:
        lines += ["", f"Durée d'une partie : médiane {median(seconds):.0f} s sur un cœur."]
    with open(OUT, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines) + "\n")
    print(f"{OUT}: {len(historical)} historical, {len(other)} other, {len(broken)} broken")
    for r in broken[:3]:
        print(r["trace"])


if __name__ == "__main__":
    command = sys.argv[1] if len(sys.argv) > 1 else "report"
    if command == "draws":
        draws(int(sys.argv[2]) if len(sys.argv) > 2 else 2000)
    elif command == "run":
        run_all(int(sys.argv[2]), int(sys.argv[3]))
    else:
        report()
