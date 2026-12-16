"""Every input a player of one country has, and where its conditions are written: ../INPUTS.md.

Run from sim/:  python -m hoi.inventory
"""
import os
from collections import Counter

from clausewitz import items, get, values
from .content import content, each, named
from .script import Ctx, check
from .setup import new_world

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "notes", "INPUTS.md")
TAG = "GER"


def allowed(ctx, *blocks):
    """True unless a condition that never changes during a game is false."""
    out = True
    for block in blocks:
        if isinstance(block, list):
            r = check(ctx, block)
            if r is False:
                return False
            if r is None:
                out = None
    return out


def keys_used(bodies, wanted):
    return Counter(k for body in bodies for k, v in items(body) if k in wanted)


def decisions_of(w, ctx):
    c = w.c
    out = {}
    for name, (category, body) in c.decisions.items():
        head = c.categories.get(category, [])
        if category.startswith("debug"):
            continue
        r = allowed(ctx, get(head, "allowed"), get(body, "allowed"))
        if r is not False:
            out[name] = (category, body, r)
    return out


def ideas_of(w, ctx):
    out = Counter()
    for name, (slot, body) in w.c.ideas.items():
        if slot in ("country", "hidden_ideas"):
            continue
        if allowed(ctx, get(body, "allowed")) is not False:
            out[slot] += 1
    return out


def advisor_roles(w):
    out = Counter()
    for _, root in each("common", "characters", "*.txt"):
        for _, block in items(root, "characters"):
            for name, body in items(block):
                if name.startswith(TAG + "_"):
                    for _, role in items(body, "advisor"):
                        out[get(role, "slot")] += 1
    return out


def report():
    w = new_world()
    c = w.c
    ctx = Ctx(w, TAG)
    country = w.countries[TAG]
    tree = c.trees[country.tree]["focuses"]
    decisions = decisions_of(w, ctx)
    lines = [f"# Inventaire des inputs : {TAG}, au 1er janvier 1936", "",
             "Produit par `python -m hoi.inventory`, à partir des fichiers installés. Il dit **ce qu'un joueur peut",
             "commander** et **où le jeu écrit ce qui l'autorise**. Les règles codées dans le moteur ne figurent pas ici.",
             ""]

    lines += ["## 1. Focus", "", f"Arbre `{country.tree}` : {len(tree)} focus.", "",
              "| Clé qui encadre le focus | Focus concernés |", "|---|---:|"]
    wanted = ("prerequisite", "mutually_exclusive", "available", "bypass", "allow_branch", "cancel_if_invalid",
              "continue_if_invalid", "available_if_capitulated", "will_lead_to_war_with")
    used = keys_used(tree.values(), wanted)
    lines += [f"| `{k}` | {used[k]} |" for k in wanted if used[k]]

    by_category = Counter(category for category, _, _ in decisions.values())
    unsure = sum(1 for _, _, r in decisions.values() if r is None)
    gates = keys_used([b for _, b, _ in decisions.values()],
                      ("visible", "available", "cost", "custom_cost_trigger", "days_remove", "days_re_enable",
                       "fire_only_once", "activation", "days_mission_timeout", "target_trigger"))
    lines += ["", "## 2. Décisions et missions", "",
              f"{len(decisions)} décisions et missions ne sont pas exclues d'emblée pour {TAG} (sur "
              f"{len(c.decisions)} dans le jeu), dont {unsure} dont la condition `allowed` n'est pas évaluable ici.",
              "Encadrement : " + ", ".join(f"`{k}` {n}" for k, n in gates.most_common()) + ".", "",
              "| Catégorie (20 plus grosses) | Décisions |", "|---|---:|"]
    lines += [f"| `{k}` | {n} |" for k, n in by_category.most_common(20)]
    lines.append(f"| autres ({max(0, len(by_category) - 20)} catégories) | "
                 f"{sum(n for _, n in by_category.most_common()[20:])} |")

    slots = ideas_of(w, ctx)
    roles = advisor_roles(w)
    lines += ["", "## 3. Lois, conseillers, concepteurs", "",
              "Conditions : `allowed`, `available`, `visible`, `cost` de chaque idée ou rôle de conseiller.", "",
              "| Emplacement (idées) | Choix |", "|---|---:|"]
    lines += [f"| `{k}` | {n} |" for k, n in slots.most_common()]
    lines += ["", "| Emplacement (personnages allemands) | Choix |", "|---|---:|"]
    lines += [f"| `{k}` | {n} |" for k, n in roles.most_common()]

    ideologies = {}
    for _, root in each("common", "ideologies", "*.txt"):
        for _, block in items(root, "ideologies"):
            for name, body in items(block):
                ideologies[name] = dict(items(get(body, "rules", [])))
    rules = sorted({k for r in ideologies.values() for k in r})
    lines += ["", "## 4. Diplomatie et guerre : les interdictions", "",
              "### Règles par idéologie au pouvoir (`common/ideologies`)", "",
              "| Règle | " + " | ".join(ideologies) + " |", "|---|" + "---|" * len(ideologies)]
    lines += [f"| `{k}` | " + " | ".join(ideologies[i].get(k, "défaut") for i in ideologies) + " |" for k in rules]

    wargoals = {}
    for _, root in each("common", "wargoals", "*.txt"):
        for _, block in items(root, "wargoal_types"):
            for name, body in items(block):
                wargoals[name] = body
    lines += ["", "### Buts de guerre (`common/wargoals`)", "",
              "| Type | Justifiable | Coût de base | Expire (jours) | Tension |", "|---|---|---:|---:|---:|"]
    for name, body in wargoals.items():
        gate = get(body, "allowed", [])
        justifiable = "non (focus ou événement)" if get(gate, "always") == "no" else \
            "sous condition" if gate else "oui"
        lines.append(f"| `{name}` | {justifiable} | {get(body, 'generate_base_cost', '')} | "
                     f"{get(body, 'expire', '')} | {get(body, 'threat', '')} |")

    d = c.defines["NDiplomacy"]
    names = ("BASE_GENERATE_WARGOAL_DAILY_PP", "WARGOAL_WORLD_TENSION_REDUCTION",
             "WARGOAL_VERSUS_MAJOR_AT_WAR_REDUCTION", "WARGOAL_JUSTIFY_TENSION_FROM_PRODUCTION",
             "MIN_WARGOAL_JUSTIFY_COST", "WARGOAL_PER_JUSTIFY_AND_WAR_COST_FACTOR", "GUARANTEE_COST",
             "NAP_EXPIRY_MONTHS", "NAP_UNBREAKABLE_MONTHS", "VOLUNTEERS_DIVISIONS_REQUIRED",
             "TENSION_CB_WAR", "TENSION_NO_CB_WAR", "TENSION_FACTION_JOIN", "TENSION_GUARANTEE")
    lines += ["", "### Constantes (`NDiplomacy`)", "", ", ".join(f"`{n}` = {d[n]:g}" for n in names if n in d)]

    templates = named(("common", "factions", "templates", "*.txt"))
    lines += ["", "### Factions (`common/factions`)", "", "| Modèle | Règles de départ |", "|---|---|"]
    for name in ("faction_template_axis", "faction_template_allies", "faction_template_comintern"):
        if name in templates:
            lines.append(f"| `{name}` | " + ", ".join(f"`{x}`" for x in values(get(templates[name], "default_rules",
                                                                                   []))) + " |")
    rule_files = Counter(get(v, "type") for v in named(("common", "factions", "rules", "*.txt")).values())
    lines += ["", "Règles disponibles : " + ", ".join(f"{k} {n}" for k, n in rule_files.most_common() if k) + "."]
    lines += ["", "Les actions ajoutées par script sont dans `common/scripted_diplomatic_actions` (non relevées ici)."]

    lines += ["", "## 5. Constructions", "", "| Bâtiment | Coût de base | Niveau maximal | Emplacement partagé |",
              "|---|---:|---|---|"]
    for name, body in c.buildings.items():
        if name.startswith("landmark"):
            continue
        cap = get(body, "level_cap", [])
        top = get(cap, "state_max") or get(cap, "province_max") or ""
        lines.append(f"| `{name}` | {get(body, 'base_cost', '')} | {top} | "
                     f"{'oui' if get(cap, 'shares_slots') == 'yes' else ''} |")

    folders = Counter()
    for name, body in c.technologies.items():
        folder = get(body, "folder", [])
        gate = allowed(ctx, get(body, "allow_branch"))
        if gate is not False:
            folders[get(folder, "name", "(sans dossier)") if folder else "(sans dossier)"] += 1
    lines += ["", "## 6. Recherche et doctrines", "",
              f"{sum(folders.values())} technologies visibles pour {TAG}, {country.research_slots} emplacements au "
              "départ. Conditions : prérequis (`path`), `allow`, `allow_branch`, année (pénalité d'avance).", "",
              "| Dossier | Technologies |", "|---|---:|"]
    lines += [f"| `{k}` | {n} |" for k, n in folders.most_common()]

    other = [
        ("Équipements (archétypes et modèles)", len(named(("common", "units", "equipment", "*.txt"), "equipments")),
         "technologie, `can_be_produced`, modules autorisés", 3),
        ("Modules de conception", len(named(("common", "units", "equipment", "modules", "*.txt"),
                                             "equipment_modules")), "technologie, catégorie d'emplacement, XP", 3),
        ("Bataillons et compagnies d'appui", len(named(("common", "units", "*.txt"), "sub_units")),
         "technologie, XP d'armée, effectifs", 4),
        ("Organisations militaro-industrielles", len(named(("common", "military_industrial_organization",
                                                             "organizations", "*.txt"))), "`allowed`, taille, traits", 3),
        ("Fichiers de projets spéciaux", len(list(each("common", "special_projects", "**", "*.txt"))),
         "scientifique, installation, découverte", 7),
        ("Lois d'occupation", len(named(("common", "occupation_laws", "*.txt"))), "`visible`, `available`", 4),
        ("Opérations de renseignement", len(named(("common", "operations", "*.txt"))),
         "agence, agents, `visible`, `available`", 8),
        ("Raids", len(named(("common", "raids", "*.txt"), "types")), "unités, distance, `available`", 7),
    ]
    lines += ["", "## 7. Autres familles de choix", "",
              "| Famille | Définitions (tous pays) | Ce qui les encadre | Lot |", "|---|---:|---|---:|"]
    lines += [f"| {a} | {b} | {x} | {lot} |" for a, b, x, lot in other]

    lines += ["", "## 8. Sans liste finie : où, quand, combien", "",
              "Armées, fronts, offensives, généraux, ravitaillement (rails, dépôts, camions, trains), répartition",
              "aérienne et navale, commerce, parts de production, placement des constructions, entraînement. Ces choix",
              "sont continus ou dépendent de la carte : le plan les traite par des politiques paramétrées (section 4).", ""]
    with open(OUT, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines))
    return w, lines


if __name__ == "__main__":
    w, lines = report()
    print("\n".join(lines[:60]))
    print("...", len(lines), "lines; unknown", w.unknown_triggers.most_common(10))
