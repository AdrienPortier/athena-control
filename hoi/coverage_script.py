"""What the interpreter understands of the game's scripts: writes ../INTERPRETEUR.md.

Run from sim/:  python -m hoi.coverage_script
Static scan of every script that drives the world. Each name is interpreted, cosmetic, assigned to a
later lot, or not interpreted at all. All names of the last two classes are listed.
"""
import os
from collections import Counter, defaultdict

from clausewitz import items
from . import script
from .content import content, each

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "notes", "INTERPRETEUR.md")
CONTROL = ("if", "else_if", "else", "limit", "and", "or", "not", "hidden_trigger", "hidden_effect")


class Scan:
    def __init__(self, c):
        self.c = c
        self.uses = {"condition": Counter(), "effet": Counter()}
        self.where = {"condition": defaultdict(set), "effet": defaultdict(set)}

    def classify(self, kind, name):
        table = script.TRIGGERS if kind == "condition" else script.EFFECTS
        scripted = self.c.scripted_triggers if kind == "condition" else self.c.scripted_effects
        if name in table or name.lower() in table or name.lower() in CONTROL:
            return "interprété"
        if name in scripted:
            return "interprété"
        if name in script.DEFERRED:
            return "lot " + script.DEFERRED[name]
        if kind == "effet" and name in script.COSMETIC:
            return "affichage"
        if kind == "condition" and name in self.c.buildings:
            return "interprété"
        m = script.ITERATOR.match(name)
        if m and m.group(2) in script.COLLECTIONS:
            return "interprété"
        return "non interprété"

    def count(self, kind, name, source):
        self.uses[kind][name] += 1
        self.where[kind][name].add(source)

    def structural(self, name, block):
        """Blocks that only change scope or control flow."""
        if not isinstance(block, list):
            return False
        if name.lower() in CONTROL or script.is_scope_key(name) or name in self.c.characters:
            return True
        m = script.ITERATOR.match(name)
        return bool(m) and m.group(2) in script.COLLECTIONS

    def triggers(self, block, source):
        for k, v in items(block):
            if k in script.PARAMETERS and k != "limit":
                continue
            if self.structural(k, v) or k in ("custom_trigger_tooltip", "count_triggers"):
                if isinstance(v, list):
                    if k not in CONTROL and script.ITERATOR.match(k):
                        self.count("condition", k, source)
                    self.triggers(v, source)
            elif k not in ("tooltip", "amount"):
                self.count("condition", k, source)

    def effects(self, block, source):
        for k, v in items(block):
            if k == "limit" and isinstance(v, list):
                self.triggers(v, source)
            elif k in script.PARAMETERS:
                continue
            elif k == "random_list" and isinstance(v, list):
                self.count("effet", k, source)
                for _, body in items(v):
                    if isinstance(body, list):
                        self.effects([x for x in body if x[0] != "modifier"], source)
            elif k == "random" and isinstance(v, list):
                self.count("effet", k, source)
                self.effects([x for x in v if x[0] != "chance"], source)
            elif self.structural(k, v):
                if script.ITERATOR.match(k):
                    self.count("effet", k, source)
                self.effects(v, source)
            else:
                self.count("effet", k, source)


def scan(c):
    s = Scan(c)
    for focus in c.focus_index.values():
        for k, v in items(focus):
            if not isinstance(v, list):
                continue
            if k in ("available", "bypass", "allow_branch", "cancel"):
                s.triggers(v, "focus")
            elif k in ("completion_reward", "select_effect"):
                s.effects(v, "focus")
    for kind, event in c.events.values():
        for k, v in items(event):
            if k == "trigger" and isinstance(v, list):
                s.triggers(v, "événements")
            elif k == "immediate" and isinstance(v, list):
                s.effects(v, "événements")
            elif k == "option" and isinstance(v, list):
                for a, x in items(v):
                    if a == "trigger":
                        s.triggers(x, "événements")
                s.effects([x for x in v if x[0] not in ("trigger", "ai_chance", "original_recipient_only")],
                          "événements")
    for _, decision in c.decisions.values():
        for k, v in items(decision):
            if not isinstance(v, list):
                continue
            if k in ("allowed", "visible", "available", "cancel_trigger", "activation", "target_trigger",
                     "remove_trigger", "custom_cost_trigger"):
                s.triggers(v, "décisions")
            elif k in ("complete_effect", "remove_effect", "timeout_effect", "cancel_effect"):
                s.effects(v, "décisions")
    for blocks in c.on_actions.values():
        for block in blocks:
            for k, v in items(block):
                if k == "effect" and isinstance(v, list):
                    s.effects(v, "on_actions")
                elif k == "random_events":
                    continue
    for block in c.scripted_triggers.values():
        s.triggers(block, "conditions scriptées")
    for block in c.scripted_effects.values():
        s.effects(block, "effets scriptés")
    return s


def report():
    c = content()
    s = scan(c)
    lines = ["# Ce que l'interpréteur comprend des scripts du jeu",
             "",
             "Produit par `python -m hoi.coverage_script`. Balayage statique des focus, événements, décisions,",
             "on_actions, conditions et effets scriptés de l'installation. « Interprété » signifie qu'un nom est",
             "reconnu par un gestionnaire, **pas que tous ses paramètres ou son raccord au moteur sont validés**.",
             "Un gestionnaire peut ne stocker qu'un état sans effet mécanique complet. Une condition non interprétée",
             "vaut « inconnue » ; son traitement dépend de l'appelant. Voir RECONCILIATION.md pour les raccords et",
             "les limites identifiés. Ce balayage ne constitue pas une validation en jeu.", ""]
    for kind in ("condition", "effet"):
        uses = s.uses[kind]
        total = sum(uses.values())
        classes = Counter()
        distinct = Counter()
        for name, n in uses.items():
            k = s.classify(kind, name)
            classes[k] += n
            distinct[k] += 1
        lines += [f"## {kind.capitalize()}s : {total} usages, {len(uses)} noms", "",
                  "| Classe | Noms | Usages | Part des usages |", "|---|---:|---:|---:|"]
        for k, n in sorted(classes.items(), key=lambda kv: -kv[1]):
            lines.append(f"| {k} | {distinct[k]} | {n} | {100 * n / total:.1f} % |")
        lines.append("")
    for kind in ("condition", "effet"):
        groups = defaultdict(list)
        for name, n in s.uses[kind].most_common():
            k = s.classify(kind, name)
            if k not in ("interprété", "affichage"):
                groups[k].append(f"`{name}` {n}")
        for k in sorted(groups):
            lines += [f"## {kind.capitalize()}s, {k} ({len(groups[k])} noms, avec le nombre d'usages)", "",
                      ", ".join(groups[k]), ""]
    with open(OUT, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines))
    return s


if __name__ == "__main__":
    s = report()
    for kind in ("condition", "effet"):
        c = Counter()
        for name, n in s.uses[kind].items():
            c[s.classify(kind, name)] += n
        print(kind, dict(c))
        print("  top missing:", [(n, u) for n, u in s.uses[kind].most_common()
                                 if s.classify(kind, n) == "non interprété"][:70])
