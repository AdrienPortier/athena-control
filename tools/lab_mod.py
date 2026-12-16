"""Monde de laboratoire : des pays fictifs identiques, deux par deux, sur des provinces de même terrain.

    python tools/lab_mod.py --switch no_dice          # écrit lab_mod/ et lab_mod/cells.json, sans lancer le jeu
    python tools/run_probe.py --lab no_dice           # essai dans le jeu (caché, sans son)

Une « cellule » est une expérience : un attaquant et un défenseur, chacun un pays fictif d'une seule province, les deux
provinces voisines et tout le reste infranchissable. Toutes les cellules ont la même industrie, les mêmes lois, la même
technologie, le même climat ; seule la variable étudiée change. Deux cellules de référence identiques vérifient que rien
d'autre ne diffère : sans dés, leurs relevés doivent être égaux. Les réglages de combat du jeu servent d'interrupteurs.
Le mod remplace l'histoire des états et des unités du jeu. Il est séparé de tout autre mod. Pas encore essayé en jeu."""
import argparse
import glob
import json
import os
import re
import shutil
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import gamedata as g  # noqa: E402
from tools.sandbox_mod import effects, write  # noqa: E402

HOURS = 24 * 45
FILLER = "Q00"                              # propriétaire passif du reste du monde
INFRASTRUCTURE = 5
REPLACE = ("history/states", "history/units")

# Interrupteurs : constantes de NDefines.NMilitary. La pénalité de nuit dépend de la longitude, elle est toujours coupée.
NIGHT = {"BASE_NIGHT_ATTACK_PENALTY": 0}
SWITCHES = {
    "no_dice": {"BASE_CHANCE_TO_AVOID_HIT": 0, "CHANCE_TO_AVOID_HIT_AT_NO_DEF": 0,
                "LAND_COMBAT_ORG_DICE_SIZE": 1, "LAND_COMBAT_STR_DICE_SIZE": 1},
    "threshold": {"BASE_CHANCE_TO_AVOID_HIT": 100, "CHANCE_TO_AVOID_HIT_AT_NO_DEF": 0,
                  "LAND_COMBAT_ORG_DICE_SIZE": 1, "LAND_COMBAT_STR_DICE_SIZE": 1},
    "hit_law": {"LAND_COMBAT_ORG_DICE_SIZE": 1, "LAND_COMBAT_STR_DICE_SIZE": 1},
    "vanilla": {},
}
REFERENCE = {"battalions": 9, "divisions": 1, "experience": 0.0, "bonus": 0.0}


def cell(name, terrain="plains", defender=None, **attacker):
    return {"name": name, "terrain": terrain, "attacker": {**REFERENCE, **attacker},
            "defender": {**REFERENCE, **(defender or {})}}


# Premier plan : témoin double, deux modificateurs seuls puis ensemble (somme ou produit ?), force, terrain.
CELLS = (cell("reference_1"), cell("reference_2"), cell("bonus", bonus=0.5), cell("experience", experience=0.75),
         cell("bonus_experience", bonus=0.5, experience=0.75), cell("bataillons_3", battalions=3),
         cell("bataillons_6", battalions=6), cell("bataillons_12", battalions=12),
         cell("collines", terrain="hills"), cell("foret", terrain="forest"))


def tag(i, side):
    return "Q%02d" % (2 * i + 1 + side)


def definition_rows():
    with open(os.path.join(g.path(), "map", "definition.csv"), encoding="utf-8-sig") as f:
        return [line.split(";") for line in f.read().split("\n") if line]


def adjacency(rows):
    """Paires de provinces voisines et provinces touchées par une rivière, lues sur les images de la carte."""
    import numpy as np
    from PIL import Image
    Image.MAX_IMAGE_PIXELS = None
    colour = {(int(r[1]) << 16) | (int(r[2]) << 8) | int(r[3]): int(r[0]) for r in rows}
    pixels = np.asarray(Image.open(os.path.join(g.path(), "map", "provinces.bmp")).convert("RGB"), dtype=np.int32)
    keys = np.array(sorted(colour))
    ids = np.array([colour[k] for k in keys])
    province = ids[np.searchsorted(keys, (pixels[..., 0] << 16) | (pixels[..., 1] << 8) | pixels[..., 2])]
    pairs = set()
    for a, b in ((province[:, :-1], province[:, 1:]), (province[:-1], province[1:])):
        edge = a != b
        found = np.unique(np.stack([np.minimum(a[edge], b[edge]), np.maximum(a[edge], b[edge])], 1), axis=0)
        pairs |= {(int(p), int(q)) for p, q in found}
    rivers = np.asarray(Image.open(os.path.join(g.path(), "map", "rivers.bmp")))
    return pairs, {int(p) for p in np.unique(province[rivers <= 11])}


def read_states():
    """{id: (provinces, texte)} pour tous les états du jeu."""
    states = {}
    for path in glob.glob(os.path.join(g.path(), "history", "states", "*.txt")):
        with open(path, encoding="utf-8-sig", errors="replace") as f:
            text = re.sub(r"#.*", "", f.read())
        number = int(re.search(r"\bid\s*=\s*(\d+)", text).group(1))
        states[number] = [int(x) for x in re.search(r"provinces\s*=\s*\{([^}]*)\}", text).group(1).split()]
    return states


def choose_pairs(count, rows, pairs, rivers, states):
    """`count` paires de provinces intérieures, sans rivière ni détroit, qui ne se touchent pas entre elles."""
    ok = {int(r[0]) for r in rows if r[4] == "land" and r[5] == "false"} - rivers
    with open(os.path.join(g.path(), "map", "adjacencies.csv"), encoding="utf-8-sig", errors="replace") as f:
        for line in f.read().split("\n")[1:]:
            ok -= {int(x) for x in line.split(";")[:4] if x.strip().isdigit()}
    neighbours = {}
    for p, q in pairs:
        neighbours.setdefault(p, set()).add(q)
        neighbours.setdefault(q, set()).add(p)
    owner = {p: s for s, provinces in states.items() for p in provinces}
    left = {s: len(provinces) for s, provinces in states.items()}
    chosen, blocked = [], set()
    for p, q in sorted(pairs):
        if len(chosen) == count:
            break
        if p not in ok or q not in ok or p in blocked or q in blocked or p not in owner or q not in owner:
            continue
        taken = [owner[p], owner[q]]
        if any(left[s] - taken.count(s) < 1 for s in set(taken)):
            continue
        for s in taken:
            left[s] -= 1
        chosen.append((p, q))
        blocked |= {p, q} | neighbours[p] | neighbours[q]
    if len(chosen) < count:
        raise RuntimeError("pas assez de paires isolées sur la carte")
    return chosen


def state_file(number, provinces, owner, extra=""):
    return ("state={\n\tid=%d\n\tname=\"STATE_%d\"\n\tmanpower=1000\n\tstate_category=town\n%s\thistory={\n\t\towner = %s\n"
            "\t\tadd_core_of = %s\n%s\t}\n\tprovinces={ %s }\n}\n"
            % (number, number, "" if owner != FILLER else "\timpassable = yes\n", owner, owner, extra,
               " ".join(map(str, provinces))))


def clear_weather(text):
    """Remplace le climat d'une région stratégique par un temps fixe."""
    start = text.index("weather")
    depth, i = 0, text.index("{", start)
    while True:
        depth += {"{": 1, "}": -1}.get(text[i], 0)
        i += 1
        if depth == 0:
            break
    calm = ("weather={\n\t\tperiod={\n\t\t\tbetween={ 0.0 30.11 }\n\t\t\ttemperature={ 15.0 15.0 }\n\t\t\tno_phenomenon=1.000\n"
            + "".join("\t\t\t%s=0.000\n" % k for k in ("rain_light", "rain_heavy", "snow", "blizzard", "arctic_water",
                                                         "mud", "sandstorm", "min_snow_level"))
            + "\t\t}\n\t}")
    return text[:start] + calm + text[i:]


def country(folder, name, capital, side):
    """Un pays fictif : mêmes lois, même technologie, aucune recherche ni point politique."""
    ideas = "athena_lab_frozen" + (" athena_lab_bonus" if side["bonus"] else "")
    write(folder, "history/countries/%s - Lab.txt" % name,
          "capital = %d\noob = \"%s_lab\"\nset_research_slots = 0\nset_stability = 0.5\nset_war_support = 0.5\n"
          "set_technology = { infantry_weapons = 1 }\nset_politics = { ruling_party = neutrality elections_allowed = no }\n"
          "set_popularities = { neutrality = 100 }\nadd_ideas = { %s }\n" % (capital, name, ideas))


def army(folder, name, province, side):
    regiments = "".join("\t\tinfantry = { x = %d y = %d }\n" % (k // 3, k % 3) for k in range(side["battalions"]))
    division = ("\tdivision = { location = %d division_template = \"Lab\" start_experience_factor = %.2f "
                "start_equipment_factor = 1.0 }\n" % (province, side["experience"]))
    write(folder, "history/units/%s_lab.txt" % name,
          "division_template = {\n\tname = \"Lab\"\n\tregiments = {\n%s\t}\n}\nunits = {\n%s}\n"
          % (regiments, division * side["divisions"]))


def orders(cells):
    """L'IA du jeu reçoit l'ordre d'attaquer d'un côté et de tenir de l'autre."""
    out = ""
    for i in range(len(cells)):
        for side, other, execution, go in ((0, 1, "rush", "yes"), (1, 0, "careful", "no")):
            out += ("athena_lab_%s = {\n\tenable = { original_tag = %s }\n\tabort = { always = no }\n\tai_strategy = {\n"
                    "\t\ttype = front_control\n\t\ttag = %s\n\t\tratio = 0.0\n\t\tpriority = 1000\n\t\tordertype = front\n"
                    "\t\texecution_type = %s\n\t\texecute_order = %s\n\t\tmanual_attack = %s\n\t}\n}\n"
                    % (tag(i, side), tag(i, side), tag(i, other), execution, go, go))
    return out


def script(cells):
    """Au lancement : les guerres, puis un relevé par heure de chaque division."""
    wars = "".join("\t\t%s = { declare_war_on = { target = %s type = annex_everything } }\n" % (tag(i, 0), tag(i, 1))
                   for i in range(len(cells)))
    readings = "".join("\t\t\t%s = {\n\t\t\t\tevery_country_division = {\n\t\t\t\t\tathena_probe_read_org = yes\n"
                       "\t\t\t\t\tathena_probe_read_str = yes\n\t\t\t\t\tlog = \"PROBE|%s|org=[?athena_org|4]|str=[?athena_str|4]\"\n"
                       "\t\t\t\t}\n\t\t\t}\n" % (tag(i, side), tag(i, side)) for i in range(len(cells)) for side in (0, 1))
    schedule = "".join("\t\tcountry_event = { id = athena_lab.2 hours = %d }\n" % h for h in range(1, HOURS + 1))
    return ("add_namespace = athena_lab\n\ncountry_event = {\n\tid = athena_lab.1\n\thidden = yes\n\tis_triggered_only = yes\n"
            "\timmediate = {\n%s\t\tlog = \"PROBE_START|cells=%d\"\n%s\t}\n}\n\ncountry_event = {\n\tid = athena_lab.2\n"
            "\thidden = yes\n\tis_triggered_only = yes\n\timmediate = {\n\t\thidden_effect = {\n%s\t\t}\n\t}\n}\n"
            % (wars, len(cells), schedule, readings))


def build(folder, switch="no_dice", cells=CELLS):
    rows, states = definition_rows(), read_states()
    pairs, rivers = adjacency(rows)
    chosen = choose_pairs(len(cells), rows, pairs, rivers, states)
    shutil.rmtree(folder, ignore_errors=True)
    write(folder, "descriptor.mod", 'name="Athena Lab"\nsupported_version="1.20.*"\n'
          + "".join('replace_path="%s"\n' % p for p in REPLACE))
    used = {p for pair in chosen for p in pair}
    for number, provinces in states.items():
        write(folder, "history/states/%d-rest.txt" % number,
              state_file(number, [p for p in provinces if p not in used], FILLER))
    manifest, number, nodes = [], max(states), ""
    terrain = {}
    names = [FILLER]
    for i, (spec, pair) in enumerate(zip(cells, chosen)):
        for side, role in enumerate(("attacker", "defender")):
            name, province = tag(i, side), pair[side]
            number += 1
            names.append(name)
            terrain[province] = spec["terrain"]
            write(folder, "history/states/%d-lab.txt" % number, state_file(
                number, [province], name, "\t\tbuildings = { infrastructure = %d }\n" % INFRASTRUCTURE))
            country(folder, name, number, spec[role])
            army(folder, name, province, spec[role])
            nodes += "1 %d \n" % province
            manifest.append({"cell": spec["name"], "role": role, "tag": name, "province": province, **spec[role],
                             "terrain": spec["terrain"]})
    write(folder, "history/countries/%s - Lab.txt" % FILLER, "capital = %d\n" % min(states))
    write(folder, "common/country_tags/zz_athena_lab.txt",
          "".join('%s = "countries/AthenaLab.txt"\n' % n for n in names))
    write(folder, "common/countries/AthenaLab.txt",
          "graphical_culture = western_european_gfx\ngraphical_culture_2d = western_european_2d\ncolor = { 120 120 120 }\n")
    write(folder, "common/ideas/zz_athena_lab.txt",
          "ideas = {\n\tcountry = {\n\t\tathena_lab_frozen = { modifier = { political_power_factor = -10 "
          "experience_gain_army_factor = -1 } }\n\t\tathena_lab_bonus = { modifier = { army_attack_factor = 0.5 } }\n\t}\n}\n")
    write(folder, "common/ai_strategy/zz_athena_lab.txt", orders(cells))
    write(folder, "common/scripted_effects/athena_probe_effects.txt", effects())
    write(folder, "events/athena_lab.txt", script(cells), bom=True)
    write(folder, "common/on_actions/zz_athena_lab.txt",
          "on_actions = {\n\ton_startup = {\n\t\teffect = {\n\t\t\t%s = { country_event = { id = athena_lab.1 } }\n"
          "\t\t}\n\t}\n}\n" % FILLER)
    write(folder, "common/defines/zz_athena_lab.lua",
          "".join("NDefines.NMilitary.%s = %s\n" % kv for kv in {**NIGHT, **SWITCHES[switch]}.items()))
    write(folder, "map/definition.csv", "".join(
        ";".join(r[:6] + [terrain.get(int(r[0]), r[6])] + r[7:]) + "\n" for r in rows))
    write(folder, "map/supply_nodes.txt", nodes)
    write(folder, "map/railways.txt", "")
    for path in glob.glob(os.path.join(g.path(), "map", "strategicregions", "*.txt")):
        with open(path, encoding="utf-8-sig", errors="replace") as f:
            write(folder, "map/strategicregions/" + os.path.basename(path), clear_weather(f.read()))
    write(folder, "cells.json", json.dumps({"switch": switch, "cells": manifest}, indent=1))
    return folder


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default=os.path.join(ROOT, "lab_mod"))
    ap.add_argument("--switch", choices=SWITCHES, default="no_dice")
    a = ap.parse_args()
    print(build(a.out, a.switch))
