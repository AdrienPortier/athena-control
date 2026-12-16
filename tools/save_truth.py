"""Extrait d'une sauvegarde texte du jeu l'état de chaque pays, pour le comparer à Athena.

    python tools/save_truth.py                 # toutes les sauvegardes TEST_FAIL_* -> output/truth/<date>_<graine>.json
    python tools/save_truth.py fichier.hoi4    # une seule

Les tests internes du jeu ont écrit ces sauvegardes pendant les parties de télémétrie (tout à l'IA, historique activé). Lecture seule."""
import glob
import json
import os
import re
import sys
from collections import Counter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from clausewitz import get, items, parse_text, values  # noqa: E402

SAVES = os.path.join(os.path.expanduser("~"), "Documents", "Paradox Interactive", "Hearts of Iron IV", "save games")
OUT = os.path.join(ROOT, "output", "truth")


def sections(path, wanted):
    """Top-level blocks `name={ ... }` of a save, as lists of lines. Braces are counted: the save's indentation is not reliable."""
    out, name, lines, head, depth = {}, None, [], {}, 0
    with open(path, encoding="utf-8", errors="replace") as f:
        for line in f:
            if name is None:
                m = re.match(r"^([a-z_]+)=(.*)$", line)
                if not m:
                    continue
                if m[2].strip() == "{":
                    name, lines, depth = m[1], [], 1
                else:
                    head.setdefault(m[1], m[2].strip().strip('"'))
                continue
            depth += line.count("{") - line.count("}")
            if depth <= 0:
                if name in wanted:
                    out.setdefault(name, []).append(lines)
                name = None
            elif name in wanted:
                lines.append(line)
    return head, out


def blocks(lines):
    """(key, text) of the blocks one level down in a section."""
    key, body, depth = None, [], 0
    for line in lines:
        if key is None:
            m = re.match(r"^\s*([^\s=]+)=\{\s*$", line)
            if m:
                key, body, depth = m[1], [], 1
            continue
        depth += line.count("{") - line.count("}")
        if depth <= 0:
            yield key, "".join(body)
            key = None
        else:
            body.append(line)


def number(x, default=0.0):
    try:
        return float(x)
    except (TypeError, ValueError):
        return default


def ident(block):
    v = get(block, "id")
    return get(v, "id") if isinstance(v, list) else v


def battalions(template):
    out = {}
    for key in ("regiments", "support"):
        out[key] = dict(Counter(k for k, _ in items(get(template, key, []))))
    return out


def extract(path):
    head, part = sections(path, {"countries", "states", "division_templates", "equipments", "faction", "threat"})
    kinds = {}
    for key, text in blocks(part["equipments"][0]):
        m = re.search(r"id=\{ id=(\d+)", text)
        if m:
            kinds[m[1]] = key
    templates = {}
    for _, t in items(parse_text("".join(part["division_templates"][0]))):
        templates[ident(t)] = dict(name=get(t, "name"), country=get(t, "country"), role=get(t, "role"), **battalions(t))
    owned, controlled, built, states = Counter(), Counter(), {}, {}
    for key, text in blocks(part["states"][0]):
        s = parse_text(text)
        owner, holder = get(s, "owner"), get(s, "controller", get(s, "owner"))
        states[key] = dict(owner=owner, controller=holder)
        owned[owner] += 1
        controlled[holder] += 1
        for k, v in items(get(s, "buildings", [])):
            if isinstance(v, list) and get(v, "level"):
                states[key][k] = int(number(get(v, "level")))
                built.setdefault(owner, Counter())[k] += states[key][k]
    factions = [dict(name=get(f, "name"), members=values(get(f, "members", []))) for f in (parse_text("".join(x)) for x in part.get("faction", []))]
    threat = sum(number(get(v, "threat")) for _, v in items(parse_text("".join(part.get("threat", [[]])[0]))) if isinstance(v, list))
    out = {}
    for tag, text in blocks(part["countries"][0]):
        if not owned[tag] and len(text) < 20000:
            continue
        c = parse_text(text)
        divisions, queue = [], []
        for _, d in items(get(c, "units", []), "division"):
            men = get(d, "army_manpower", [])
            held = sum(number(get(v, "value")) for _, v in items(get(men, "army_manpower_value", [])))
            need = sum(number(get(v, "value")) for _, v in items(get(men, "army_manpower_need", [])))
            t = templates.get(get(get(d, "division_template_id", []), "id"), {})
            divisions.append(dict(template=t.get("name"), men=held, need=need, location=get(d, "location"), xp=number(get(d, "experience")),
                                  org=number(get(d, "organisation")), country=get(d, "logical_country")))
        for _, conveyor in items(get(c, "deployment", []), "military_deployment_conveyor"):
            t = templates.get(get(get(conveyor, "division_template_id", []), "id"), {})
            for _, line in items(conveyor, "military_deployment_line"):
                for _, x in items(line, "military_deployment"):
                    queue.append(dict(template=t.get("name"), training=number(get(x, "training")), top=number(get(x, "max_training"))))
        politics = get(c, "politics", [])
        lines = Counter()
        for key in ("military_lines", "naval_lines"):
            for _, line in items(get(c, "production", []), key):
                kind = kinds.get(get(get(line, "equipment_variant_index", []), "id"), "?")
                lines[key[:3] + ":" + kind] += int(number(get(line, "active_factories")))
        focus = get(c, "focus", [])
        used = {d["template"] for d in divisions} | {q["template"] for q in queue}
        out[tag] = dict(
            owned=owned[tag], controlled=controlled[tag], buildings=dict(built.get(tag, {})), divisions=divisions, training=queue,
            templates={t["name"]: t for t in templates.values() if t["country"] == tag and t["name"] in used},
            ideas=values(get(politics, "ideas", [])), government=get(politics, "ruling_party"), political_power=number(get(politics, "political_power")),
            parties={k: number(get(v, "popularity")) for k, v in items(get(politics, "parties", []))},
            command_power=number(get(c, "command_power")), stability=number(get(c, "stability")), war_support=number(get(c, "war_support")),
            tree=get(c, "focus_tree"), done=[v for _, v in items(focus, "completed")], focus=get(focus, "current"), progress=number(get(focus, "progress")),
            lines=dict(lines), ships=int(number(get(c, "num_ships"))), major=get(c, "major") == "yes",
            strategies=[(int(number(get(v, "type"))), get(v, "id"), number(get(v, "value"))) for k, v in items(get(c, "ai", []))
                        if k in ("ai_strategy", "persistent_strategy")],
            techs=sorted(k for k, v in items(get(get(c, "technology", []), "technologies", [])) if isinstance(v, list) and number(get(v, "level")) > 0))
    return dict(date=head.get("date"), seed=head.get("game_unique_seed"), dlcs=head.get("dlcs"), tension=threat, factions=factions, states=states,
                countries=out)


def job(path):
    d = extract(path)
    y, m, day = (int(x) for x in d["date"].split(".")[:3])
    name = f"{y:04d}-{m:02d}-{day:02d}_{d['seed']}.json"
    with open(os.path.join(OUT, name), "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False)
    return name, len(d["countries"])


if __name__ == "__main__":
    from concurrent.futures import ProcessPoolExecutor
    os.makedirs(OUT, exist_ok=True)
    paths = sys.argv[1:] or sorted(glob.glob(os.path.join(SAVES, "TEST_FAIL_*.hoi4")))
    with ProcessPoolExecutor(3) as pool:
        for name, n in pool.map(job, paths):
            print(name, n, "pays", flush=True)
