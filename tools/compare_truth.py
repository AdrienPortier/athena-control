"""Compare une partie d'Athena à une sauvegarde du jeu de la même date, pays par pays (voir save_truth.py).

    python tools/compare_truth.py partie.pkl output/truth/1938-02-01_2086043953.json [PAYS ...]

Sans pays : tableau de tous les pays qui ont au moins cinq divisions d'un côté. Avec pays : focus, lois, lignes de production."""
import json
import os
import pickle
import sys
from collections import Counter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
KINDS = ("industrial_complex", "arms_factory", "dockyard")


def mine(w, tag):
    from hoi import forces
    from hoi.modifiers import stability, war_support
    c = w.countries[tag]
    built = Counter()
    for i in w.owned[tag]:
        for k, n in w.states[i].buildings.items():
            built[k] += int(n)
    return dict(buildings=dict(built), divisions=len(c.divisions), training=len(c.training), men=forces.in_army(w, c), owned=len(w.owned[tag]),
                controlled=len(w.controlled[tag]), ideas=sorted(c.ideas), government=c.government, political_power=c.political_power, command_power=c.command_power,
                stability=stability(w, c), war_support=war_support(w, c), tree=c.tree, done=[k for k in c.done], focus=c.focus, progress=c.focus_days,
                parties={k: 100 * v for k, v in c.popularity.items()}, lines=dict(Counter({x["item"]: x["factories"] for x in c.lines})), techs=sorted(c.techs),
                templates=Counter(d["template"] for d in c.divisions))


def real(d, tag):
    c = dict(d["countries"][tag])
    c["men"] = sum(x["men"] for x in c["divisions"])
    c["templates"] = Counter(x["template"] for x in c["divisions"])
    c["divisions"], c["training"] = len(c["divisions"]), len(c["training"])
    return c


def table(w, d):
    rows = []
    for tag in d["countries"]:
        if tag not in w.countries:
            continue
        a, b = mine(w, tag), real(d, tag)
        if max(a["divisions"], b["divisions"]) < 5:
            continue
        rows.append((b["divisions"], tag, a, b))
    print("pays   divisions  hommes(k)  en form.  civ       mil       chant.    états     PP         stab       sout.     focus")
    for _, tag, a, b in sorted(rows, key=lambda r: (-r[0], r[1])):
        x = " ".join(f"{a['buildings'].get(k, 0):4d}/{b['buildings'].get(k, 0):<4d}" for k in KINDS)
        print(f"{tag:5s} {a['divisions']:5d}/{b['divisions']:<4d} {a['men'] / 1e3:5.0f}/{b['men'] / 1e3:<5.0f} {a['training']:3d}/{b['training']:<3d} {x} "
              f"{a['owned']:4d}/{b['owned']:<4d} {a['political_power']:5.0f}/{b['political_power']:<5.0f} {a['stability']:.2f}/{b['stability']:.2f} "
              f"{a['war_support']:.2f}/{b['war_support']:.2f} {len(a['done']):3d}/{len(b['done'])}{'' if a['tree'] == b['tree'] else '  arbre ' + str(a['tree']) + ' / ' + str(b['tree'])}")


def detail(w, d, tag):
    a, b = mine(w, tag), real(d, tag)
    print(f"===== {tag} : Athena / jeu")
    for k in ("divisions", "training", "men", "owned", "controlled", "political_power", "command_power", "stability", "war_support", "government", "tree", "focus", "progress", "parties",
              "buildings", "templates", "lines"):
        print(f"{k:16s} {a[k]}\n{'':16s} {b[k]}")
    for k in ("ideas", "done", "techs"):
        print(f"{k} : seulement Athena {sorted(set(a[k]) - set(b[k]))}\n{k} : seulement le jeu {sorted(set(b[k]) - set(a[k]))}")


if __name__ == "__main__":
    with open(sys.argv[1], "rb") as f:
        world = pickle.load(f).w
    with open(sys.argv[2], encoding="utf-8") as f:
        truth = json.load(f)
    print(f"Athena {world.date}, jeu {truth['date']} ; tension {world.tension:.1f} / {truth['tension']:.1f}")
    if len(sys.argv) > 3:
        for t in sys.argv[3:]:
            detail(world, truth, t)
    else:
        table(world, truth)
