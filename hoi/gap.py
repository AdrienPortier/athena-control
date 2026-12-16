"""Lot 1, step 1.1: focuses taken in a recorded run against the AI plans of the game.

Run from sim/, after `python -m hoi.dashboard`:  python -m hoi.gap [seed]
Reads the journal of output/tableau_<seed>.pickle and writes ../ECARTS_FOCUS.md.
The month beside a focus is the comment written in the plan file: a reference, not a rule of the game.
"""
import datetime as dt
import glob
import os
import pickle
import re
import sys

import gamedata as g
from clausewitz import get, items, values

from .plots import OUTPUT, Follow

MAJORS = [("GER", "Allemagne"), ("ITA", "Italie"), ("FRA", "France"), ("ENG", "Royaume-Uni"), ("SOV", "URSS"),
          ("JAP", "Japon"), ("USA", "États-Unis"), ("POL", "Pologne")]
MONTHS = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"]
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "notes", "ECARTS_FOCUS.md")


def file_months():
    """plan -> {focus: first of the month named in its comment inside that plan}."""
    out = {}
    # "May 39", "AUG 36", "July 30 1936" (day before the year)
    pattern = re.compile(r"\s*([A-Za-z0-9_]+)\s*#.*?\b(%s)[a-z]*\.?[\s,]*(?:\d{1,2}(?:st|nd|rd|th)?[\s,]+)?"
                         r"(?:19)?(3[6-9]|4\d)\b" % "|".join(MONTHS), re.I)
    for path in glob.glob(g.path("common", "ai_strategy_plans", "*.txt")):
        plan = None
        with open(path, encoding="utf-8-sig", errors="replace") as f:
            for line in f:
                top = re.match(r"([A-Za-z0-9_]+)\s*=\s*\{", line)
                if top:
                    plan = top.group(1)
                found = pattern.match(line)
                if found:
                    month = MONTHS.index(found.group(2).lower()) + 1
                    out.setdefault(plan, {}).setdefault(found.group(1), dt.date(1900 + int(found.group(3)), month, 1))
    return out


def months_between(real, wanted):
    return (real.year - wanted.year) * 12 + real.month - wanted.month


def why_not(tree, name, done):
    """What the files and the journal alone can tell about a focus that was never completed."""
    body = tree.get(name)
    if body is None:
        return "absent de l'arbre chargé"
    rivals = [x for k, v in items(body) if k == "mutually_exclusive" for _, x in items(v, "focus") if x in done]
    if rivals:
        return f"exclu par `{rivals[0]}`"
    for k, v in items(body):
        if k == "prerequisite":
            wanted = [x for _, x in items(v, "focus")]
            if wanted and not any(x in done for x in wanted):
                return "prérequis non fait : " + " ou ".join(f"`{x}`" for x in wanted)
    if get(body, "available") is not None:
        return "condition `available` ou place dans la liste (à examiner)"
    return "pas encore atteint dans la liste (à examiner)"


def main(seed=1):
    with open(os.path.join(OUTPUT, f"tableau_{seed}.pickle"), "rb") as f:
        data = pickle.load(f)
    end = data["end"]
    follow = Follow(seed, baseline=True)      # diagnostic of the heuristic, not a searched policy
    w = follow.w
    ai = follow.engine.chooser("FRA")
    months = file_months()
    out = [f"# Lot 1, étape 1.1 : focus pris contre les plans de l'IA (graine {seed}, jusqu'au {end:%d/%m/%Y})", "",
           "Le mois « fichier » est le commentaire du plan : une référence, pas une règle du jeu. Écart en mois,",
           "positif = en retard. L'Allemagne est ici jouée par l'IA. Les plans sont ceux actifs au 1er janvier 1936.", ""]
    summary = ["| Pays | Focus du plan | Faits | Datés | À ±2 mois | En retard | En avance | Datés avant la fin, jamais faits |",
               "|---|---:|---:|---:|---:|---:|---:|---:|"]
    details = []
    for tag, label in MAJORS:
        ai.refresh_plans(w.countries[tag])
        listed, dates = [], {}
        for plan, body in ai.active.get(tag, []):
            for focus, when in months.get(plan, {}).items():
                dates.setdefault(focus, when)
            listed += [n for n in values(get(body, "ai_national_focuses", [])) if n not in listed]
        done = {}
        for row in data["journal"]:
            if row[1] == tag and row[2] == "focus" and row[3] in ("complete", "bypass"):
                done.setdefault(row[4], row[0])
        tree = w.c.trees[w.countries[tag].tree]["focuses"]
        on_time = late = early = missed = dated = 0
        rows = []
        for n in listed:
            wanted, real = dates.get(n), done.get(n)
            if wanted and real:
                gap = months_between(real, wanted)
                dated += 1
                on_time += abs(gap) <= 2
                late += gap > 2
                early += gap < -2
                if abs(gap) > 2:
                    rows.append(f"| `{n}` | {wanted:%m/%Y} | {real:%m/%Y} | {gap:+d} | |")
            elif wanted and wanted < end:
                missed += 1
                rows.append(f"| `{n}` | {wanted:%m/%Y} | jamais | | {why_not(tree, n, done)} |")
        made = sum(n in done for n in listed)
        summary.append(f"| {label} | {len(listed)} | {made} | {dated} | {on_time} | {late} | {early} | {missed} |")
        outside = [n for n, when in sorted(done.items(), key=lambda x: x[1]) if n not in listed]
        details += [f"## {label}", ""]
        if rows:
            details += ["| Focus | Fichier | Simulé | Écart | Cause lisible |", "|---|---|---|---:|---|"] + rows
        else:
            details.append("Aucun écart daté.")
        if outside:
            details += ["", f"Pris hors de la liste du plan ({len(outside)}) : "
                        + ", ".join(f"`{n}` ({done[n]:%m/%y})" for n in outside[:15])
                        + (" …" if len(outside) > 15 else "")]
        details.append("")
    with open(OUT, "w", encoding="utf-8") as f:
        f.write("\n".join(out + summary + [""] + details))
    print("\n".join(summary))
    print(OUT)


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 1)
