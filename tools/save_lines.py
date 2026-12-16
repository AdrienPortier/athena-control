"""Chaînes de production militaires et navales lues dans une sauvegarde texte, avec le `speed` que le jeu a calculé.

    python tools/save_lines.py sauvegarde.hoi4 [PAYS ...]

speed / (usines x vitesse de base) donne le produit (efficacité x modificateurs) sans autre hypothèse. Lecture seule."""
import re
import sys

QUOTED = re.compile(r'"[^"]*"')


def lines(path, energy=None):
    """Rend un dictionnaire par chaîne : pays, sorte, usines, speed, cost, efficacités, organisation, manque de ressources.
    Si `energy` est un dictionnaire, il reçoit par pays l'énergie demandée et manquante."""
    stack, line = [], None
    with open(path, encoding="utf-8", errors="replace") as f:
        for text in f:
            word = QUOTED.sub('""', text.strip())
            opened, closed = word.count("{"), word.count("}")
            if energy is not None and stack and stack[-1] == "energy_production_cost" and "countries" in stack:
                key, _, value = word.partition("=")
                if key in ("amount", "need"):
                    energy.setdefault(stack[stack.index("countries") + 1], {})[key] = float(value)
            if line:
                if word.startswith("industrial_manufacturer="):
                    line["manufacturer"] = True
                elif len(stack) == line["depth"] and word.startswith("id={"):
                    line["id"] = int(re.search(r"id=(\d+)", word[4:]).group(1))
                elif word.startswith("resource="):
                    line["resources"].append([word[9:], 0.0, 0.0])
                elif word.startswith("amount=") and len(stack) > line["depth"] and stack[line["depth"]] == "resources":
                    line["resources"][-1][1] = float(word[7:])
                elif word.startswith("equipment_variant_index={"):
                    line["variant"] = int(re.search(r"id=(\d+)", word[25:]).group(1))
                elif len(stack) == line["depth"] + 1 and stack[-1] == "equipment_variant_index" and word.startswith("id="):
                    line["variant"] = int(word[3:])
                elif word.startswith("need="):
                    line["lack"] += float(word[5:])
                    line["resources"][-1][2] = float(word[5:])
                elif stack and stack[-1] == "factory_efficiencies" and not closed:
                    line["efficiencies"] += [float(x) / 100 for x in word.split()]
                elif len(stack) == line["depth"] + 1 and stack[-1] == "id" and word.startswith("id="):
                    line["id"] = int(word[3:])
                elif len(stack) == line["depth"] and not opened and "=" in word:
                    key, value = word.split("=", 1)
                    if key in ("speed", "cost", "produced", "active_factories", "priority"):
                        line[key] = float(value)
            if opened > closed:
                name = word.split("={", 1)[0] if "={" in word else ""
                for _ in range(opened - closed):
                    stack.append(name)
                if line is None and name in ("military_lines", "naval_lines") and "countries" in stack:
                    line = {"country": stack[stack.index("countries") + 1], "kind": name, "depth": len(stack),
                            "efficiencies": [], "manufacturer": False, "lack": 0.0,
                            "resources": []}
            for _ in range(closed - opened):
                if not stack:
                    break
                if line and len(stack) == line["depth"]:
                    yield line
                    line = None
                stack.pop()


def licensed(path):
    """Numéros des variantes d'équipement produites sous licence (origine différente du producteur)."""
    out, current, creator, origin = set(), None, None, None
    with open(path, encoding="utf-8", errors="replace") as f:
        for text in f:
            word = text.strip()
            found = re.match(r"id=\{\s*id=(\d+) type=70\s*\}", word)
            if found:
                current, creator, origin = int(found[1]), None, None
            elif word.startswith("creator="):
                creator = word[8:].strip('"')
            elif word.startswith("origin="):
                origin = word[7:].strip('"')
            if current is not None and creator and origin and origin not in ("---", creator):
                out.add(current)
    return out


if __name__ == "__main__":
    wanted = sys.argv[2:]
    for x in lines(sys.argv[1]):
        if not wanted or x["country"] in wanted:
            n = int(x.get("active_factories", 0))
            e = x["efficiencies"][:n]
            print(x["country"], x["kind"], n, x.get("speed"), x.get("cost"), sum(e) / n if n and e else None, x["manufacturer"])
