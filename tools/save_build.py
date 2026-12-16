"""La file de construction de chaque pays dans une sauvegarde datée, et les niveaux d'infrastructure des États."""
import datetime
import re

QUOTED = re.compile(r'"[^"]*"')
FIELDS = ("produced", "cost", "speed", "active_factories", "priority", "amount")


def constructions(path):
    """(date, {(pays, id): champs du chantier, avec `type` et `etat`})."""
    stack, out, item, date = [], {}, None, None
    with open(path, encoding="utf-8", errors="replace") as f:
        for text in f:
            word = text.strip()
            if date is None and word.startswith("date="):
                date = datetime.date(*map(int, word[5:].strip('"').split(".")[:3]))
            if '"' in word:
                word = QUOTED.sub(lambda m: m[0][1:-1].replace("{", "").replace("}", "").replace(" ", "_"), word)
            opened, closed = word.count("{"), word.count("}")
            if item is not None:
                depth = len(stack) - item["_depth"]
                key, eq, value = word.partition("=")
                if eq and not opened:
                    if depth == 0 and key in FIELDS:
                        item[key] = float(value)
                    elif depth == 1 and stack[-1] == "building" and key == "template":
                        item["type"] = value
                    elif depth == 1 and stack[-1] == "building" and key == "location":
                        item["etat"] = int(float(value))
                    elif depth == 1 and stack[-1] == "id" and key == "id":
                        item["id"] = int(value)
                elif word.startswith("id={") and depth == 0:
                    found = re.search(r"\bid=(\d+)", word[4:])
                    if found:
                        item["id"] = int(found[1])
            if opened > closed:
                name = word.split("={", 1)[0] if "={" in word else ""
                for _ in range(opened - closed):
                    stack.append(name)
                if name == "building" and item is None and len(stack) >= 3 and stack[0] == "countries":
                    item = {"_depth": len(stack), "_country": stack[1]}
            elif closed > opened:
                del stack[max(0, len(stack) - (closed - opened)):]
                if item is not None and len(stack) < item["_depth"]:
                    if "speed" in item and "type" in item:
                        out[item["_country"], item.get("id")] = item
                    item = None
    return date, out


def infrastructure(path):
    """{état: (niveaux d'infrastructure, niveaux en bon état)}."""
    stack, out = [], {}
    with open(path, encoding="utf-8", errors="replace") as f:
        for text in f:
            word = text.strip()
            if '"' in word:
                word = QUOTED.sub('""', word)
            opened, closed = word.count("{"), word.count("}")
            if len(stack) == 4 and stack[0] == "states" and stack[2] == "buildings" and stack[3] == "infrastructure":
                key, eq, value = word.partition("=")
                if eq and key in ("level", "healthy_levels"):
                    out.setdefault(int(stack[1]), {})[key] = float(value)
            if opened > closed:
                name = word.split("={", 1)[0] if "={" in word else ""
                for _ in range(opened - closed):
                    stack.append(name)
            elif closed > opened:
                del stack[max(0, len(stack) - (closed - opened)):]
    return {k: (v.get("level", 0), v.get("healthy_levels", v.get("level", 0))) for k, v in out.items()}
