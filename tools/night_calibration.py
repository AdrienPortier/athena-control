"""Calage des paramètres de l'IA et de l'occupation sur les deux parties enregistrées dans le jeu.

    python tools/night_calibration.py output/night_1 [heures] [processus]

Chaque essai joue 1936-1941 avec toutes les nations à l'IA et mesure, pour les sept puissances, l'écart de douze relevés au milieu des deux
parties du jeu. Trois étapes : un plan en hypercube latin, des essais autour des meilleurs, puis une confirmation des finalistes et du
réglage d'origine sur des tirages neufs. Chaque essai est écrit aussitôt dans essais.jsonl ; relancer la commande reprend où elle en était."""
import datetime as dt
import json
import os
import sys
import time
import traceback
from concurrent.futures import FIRST_COMPLETED, ProcessPoolExecutor, wait

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT, os.path.join(ROOT, "tools")]
from compare_telemetry import TAGS, observe, recorded  # noqa: E402

BOUNDS = {"ai.exchange": (0.5, 1.5), "ai.mil_per_civ": (0.6, 1.8), "ai.wanted_units": (0.7, 1.8), "ai.field_strength": (0.5, 1.3),
          "ai.dock_per_mil": (0.4, 1.6), "supply.population": (0.5, 3.0), "supply.hub_call": (0.5, 2.5),
          "occupation.men_per_suppression": (0.3, 1.5), "land.attrition_scale": (0.5, 1.5), "politics.mobilization_speed": (0.5, 2.0), "ai.law_manpower": (0.5, 2.0)}
# relevé -> (poids, plancher de l'échelle) ; les pertes se comparent en logarithme
FIELDS = {"civ": 1.0, "mil": 1.0, "dock": 0.5, "divs": 1.5, "mp": 0.5, "states": 1.0, "stab": 0.5, "ws": 0.5, "casualties": 1.0}
END = dt.date(1941, 1, 2)


def distance(rows, real):
    """(écart total, écart par relevé, écart entre les deux parties du jeu par relevé)."""
    gap = {f: [] for f in FIELDS}
    noise = {f: [] for f in FIELDS}
    for (y, m, t), mine in rows.items():
        a, b = (r.get((y, m, t), {}) for r in real)
        if m not in (1, 4, 7, 10):
            continue
        for f in FIELDS:
            x, u, v = mine[f], a.get(f), b.get(f)
            if u is None or v is None:
                continue
            if f == "casualties":
                g = lambda p, q: min(3.0, abs(np.log((p + 20.0) / (q + 20.0))))
                gap[f].append((g(x, u) + g(x, v)) / 2)
                noise[f].append(g(u, v))
            else:
                s = 1.0 if f in ("stab", "ws") else max(abs(u), abs(v), 5.0)
                gap[f].append(min(2.0, (abs(x - u) + abs(x - v)) / 2 / s))
                noise[f].append(min(2.0, abs(u - v) / s))
    mean = {f: float(np.mean(v)) for f, v in gap.items()}
    base = {f: float(np.mean(v)) for f, v in noise.items()}
    whole = sum(FIELDS.values())
    return sum(FIELDS[f] * mean[f] for f in FIELDS) / whole, mean, base


def trial(job):
    start = time.time()
    try:
        import hoi.engine as engine
        from hoi import psi
        from hoi.setup import new_world
        from hoi.world import Settings
        w = new_world(Settings(seed=job["seed"], historical=True), journal=False)
        g = engine.Engine(w)
        psi.apply(g, job["psi"])
        g.start()
        rows, fell = {}, {}
        while w.date < END:
            g.day()
            if w.date.day == 1:
                for t in TAGS:
                    rows[w.date.year, w.date.month, t] = observe(w, t)
            for t in TAGS + ("ETH", "POL", "HOL", "BEL"):
                if t in w.countries and w.countries[t].capitulated and t not in fell:
                    fell[t] = str(w.date)
        wars = {"-".join(sorted(p)): str(d) for p, d in w.war_dates.items() if len(set(p) & set(TAGS)) == 2}
        real = [recorded(os.path.join(ROOT, "output", f"hoi4_telemetry_1936_1943_run{i}.log")) for i in (1, 2)]
        score, by, noise = distance(rows, real)
        return dict(job, score=score, by=by, noise=noise, fell=fell, wars=wars, seconds=round(time.time() - start),
                    rows={"|".join(map(str, k)): v for k, v in rows.items() if k[1] in (1, 7)})
    except Exception:
        return dict(job, error=traceback.format_exc()[-1500:], seconds=round(time.time() - start))


def latin(n, rng):
    u = (np.array([rng.permutation(n) for _ in BOUNDS]).T + rng.random((n, len(BOUNDS)))) / n
    return [{k: round(float(lo * (hi / lo) ** x), 4) for x, (k, (lo, hi)) in zip(row, BOUNDS.items())} for row in u]


def near(point, rng, width):
    out = {}
    for k, (lo, hi) in BOUNDS.items():
        x = np.log(point.get(k, 1.0)) + rng.normal(0, width * np.log(hi / lo))
        out[k] = round(float(np.exp(np.clip(x, np.log(lo), np.log(hi)))), 4)
    return out


def main():
    folder, hours = sys.argv[1], float(sys.argv[2]) if len(sys.argv) > 2 else 6.0
    n = int(sys.argv[3]) if len(sys.argv) > 3 else 9
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, "essais.jsonl")
    done = [json.loads(x) for x in open(path, encoding="utf-8")] if os.path.exists(path) else []
    start, rng = time.time(), np.random.default_rng(20261216 + len(done))
    design = [{}] * 3 + latin(45, np.random.default_rng(1))
    design = [dict(stage="plan", id=i, psi=p, seed=i + 1 if not p else 1) for i, p in enumerate(design)]
    seen = {(d["stage"], d["id"]) for d in done}
    queue = [j for j in design if (j["stage"], j["id"]) not in seen]
    stage = {"plan": True, "autour": False, "confirmation": False}
    if any(d["stage"] == "confirmation" for d in done):
        stage["confirmation"] = True

    def key(p):
        return json.dumps(p, sort_keys=True)

    def ranked():
        groups = {}
        for d in done:
            if "score" in d and d["stage"] != "confirmation":
                groups.setdefault(key(d["psi"]), []).append(d["score"])
        return sorted(groups, key=lambda k: np.mean(groups[k]))

    number = 1000 + len(done)
    with ProcessPoolExecutor(n, max_tasks_per_child=1) as pool, open(path, "a", encoding="utf-8") as out:
        running = set()
        while True:
            spent = (time.time() - start) / 3600
            if spent > 0.68 * hours and not stage["confirmation"]:
                stage["confirmation"] = True
                finalists = ["{}"] + [k for k in ranked() if k != "{}"][:4]
                queue = [dict(stage="confirmation", id=100 * s + i, psi=json.loads(k), seed=s) for s in range(11, 19) for i, k in enumerate(finalists)]
            while len(running) < n and spent < hours - 0.6:
                if not queue:
                    if stage["confirmation"]:
                        break
                    best = ranked()[:5]
                    if len(best) < 2:
                        break
                    number += 1
                    queue.append(dict(stage="autour", id=number, seed=int(rng.integers(1, 4)), psi=near(json.loads(best[int(rng.integers(len(best)))]), rng, 0.12)))
                job = queue.pop(0)
                running.add(pool.submit(trial, job))
            if not running:
                break
            finished, running = wait(running, return_when=FIRST_COMPLETED)
            for f in finished:
                try:
                    d = f.result()
                except Exception as e:          # le groupe de processus est perdu : on sort, la commande reprend où elle en était
                    print("ARRÊT", repr(e), flush=True)
                    sys.exit(3)
                done.append(d)
                out.write(json.dumps(d, ensure_ascii=False, default=str) + "\n")
                out.flush()
                report(folder, done)
                print(d["stage"], d["id"], round(d.get("score", float("nan")), 4), d.get("fell"), d["seconds"], d.get("error", "")[-300:], flush=True)
    report(folder, done)


def fate(ds, tag):
    """« 5/8, médiane 1940-06-14 » : parties où le pays capitule avant la fin, et date médiane."""
    dates = sorted(d["fell"][tag] for d in ds if tag in d["fell"])
    return f"{len(dates)}/{len(ds)}" + (f", médiane {dates[len(dates) // 2]}" if dates else "")


def report(folder, done):
    """bilan.md, réécrit après chaque essai : les réglages comparés au jeu, en clair."""
    good = [d for d in done if "score" in d]
    if not good:
        return
    last = [d for d in good if d["stage"] == "confirmation"]
    groups = {}
    for d in last or good:
        groups.setdefault(json.dumps(d["psi"], sort_keys=True), []).append(d)
    order = sorted(groups, key=lambda k: np.mean([d["score"] for d in groups[k]]))
    noise = sum(FIELDS[f] * good[0]["noise"][f] for f in FIELDS) / sum(FIELDS.values())
    mean = lambda k: np.mean([d["score"] for d in groups[k]])
    err = lambda k: np.std([d["score"] for d in groups[k]], ddof=1) / len(groups[k]) ** 0.5 if len(groups[k]) > 1 else float("nan")
    lines = ["# Calage de nuit : Athena face à deux parties du jeu\n\n",
             f"{len(done)} parties jouées de 1936 à 1941, {sum('error' in d for d in done)} en erreur. ",
             "Étape atteinte : " + ("confirmation sur des tirages neufs.\n\n" if last else "recherche (classement provisoire, une partie par réglage : à ne pas croire tel quel).\n\n"),
             f"L'écart vaut 0 pour une copie parfaite. Deux parties du jeu diffèrent entre elles de {noise:.3f}.\n\n",
             "| réglage | parties | écart moyen | erreur type | France tombée | Pologne tombée |\n|---|---|---|---|---|---|\n"]
    names = {}
    for n, k in enumerate(order[:12]):
        names[k] = "origine" if k == "{}" else f"n° {n + 1}"
    for k in dict.fromkeys(order[:12] + (["{}"] if "{}" in groups else [])):
        ds = groups[k]
        lines.append(f"| {names.get(k, 'origine')} | {len(ds)} | {mean(k):.3f} | {'–' if err(k) != err(k) else format(err(k), '.3f')} | {fate(ds, 'FRA')} | {fate(ds, 'POL')} |\n")
    best = order[0]
    lines.append("\n## Meilleur réglage\n\n" + ("Le réglage d'origine.\n" if best == "{}" else "".join(
        f"- `{k}` × {v:.2f}\n" for k, v in json.loads(best).items())))
    lines.append("\n## Écart par relevé\n\n| relevé | meilleur | origine | jeu contre jeu |\n|---|---|---|---|\n")
    for f in FIELDS:
        cell = [f"{np.mean([d['by'][f] for d in groups[k]]):.3f}" if k in groups else "" for k in (best, "{}")]
        lines.append(f"| {f} | {cell[0]} | {cell[1]} | {good[0]['noise'][f]:.3f} |\n")
    explore = [d for d in good if d["stage"] == "plan" and d["psi"]]
    if len(explore) > 15:
        from scipy.stats import spearmanr
        lines.append("\n## Quels paramètres comptent\n\nCorrélation de rang avec l'écart sur le plan initial (négatif : augmenter rapproche du jeu).\n\n")
        y = [d["score"] for d in explore]
        rho = {k: spearmanr([d["psi"].get(k, 1.0) for d in explore], y)[0] for k in BOUNDS}
        lines += [f"- `{k}` : {r:+.2f}\n" for k, r in sorted(rho.items(), key=lambda x: -abs(x[1]))]
        lines.append(f"\nUne valeur sous {2 / len(explore) ** 0.5:.2f} en taille ne se distingue pas du hasard.\n")
    with open(os.path.join(folder, "bilan.md"), "w", encoding="utf-8") as f:
        f.writelines(lines)


if __name__ == "__main__":
    from reproducible import ensure
    ensure()
    main()
