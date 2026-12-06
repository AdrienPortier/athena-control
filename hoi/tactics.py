"""Combat tactics of common/combat_tactics.txt, as the expected effect of the draw each side makes.

Each side holds one tactic in a battle, drawn among those whose trigger holds, in proportion to their
weight (base factor and modifiers); it is drawn again every TACTIC_SWAP_FREQUENCEY hours. The files give the
damage each tactic adds to the attacker's and to the defender's side, and which tactic counters it. The
simulator takes the expectation over both draws instead of drawing.
"""
from clausewitz import items, get

from .content import each

ASSUMPTIONS = [
    "tactiques : la valeur attendue des deux tirages remplace le tirage (12 h entre deux changements) ; une "
    "tactique contrée perd ses bonus ; les tactiques qui changent de phase (assaut, corps à corps, ponts, retraite "
    "tactique) ne sont pas jouées ; les traits des généraux comptent pour absents et la compétence vaut 2 sans "
    "général",
    "tactiques : « attaquant » modifie les dégâts de l'attaquant, « défenseur » ceux du défenseur, quelle que soit "
    "la tactique qui les porte",
]
DEFAULT_SKILL = 2.0


class Tactic:
    def __init__(self, name, body):
        self.name = name
        self.attacker = float(get(body, "attacker", 0.0))
        self.defender = float(get(body, "defender", 0.0))
        self.is_attacker = get(body, "is_attacker") == "yes"
        self.active = get(body, "active") == "yes"
        self.trigger = get(body, "trigger", [])
        self.base = get(body, "base", [])
        self.counter = get(body, "countered_by")
        self.phase_change = get(body, "phase") is not None
        self.shown_in_phase = get(body, "display_phase") is not None


_CACHE = {}


def tactics(c):
    found = _CACHE.get(id(c))
    if found is None:
        found = {}
        for _, root in each("common", "combat_tactics.txt"):
            for name, body in items(root):
                if name.startswith("tactic_") and isinstance(body, list):
                    t = Tactic(name, body)
                    if not t.phase_change and not t.shown_in_phase:
                        found[name] = t
        _CACHE[id(c)] = found
    return found


def _compare(op, left, right):
    right = float(right)
    return left > right if op == ">" else left < right if op == "<" else left == right


def holds(block, facts, owner=None):
    """Conditions of a trigger against `facts`; what the simulator does not know is false."""
    for k, op, v in block:
        if k in ("OR", "or"):
            if not any(holds([x], facts, owner) for x in v):
                return False
        elif k in ("AND", "and"):
            if not holds(v, facts, owner):
                return False
        elif k in ("NOT", "not"):
            if holds(v, facts, owner):
                return False
        elif k == "is_attacker":
            if (v == "yes") != facts["attacker"]:
                return False
        elif k == "phase":
            if v != "no":
                return False
        elif k == "hardness":
            if not _compare(op, facts["hardness"], v):
                return False
        elif k == "skill":
            if not _compare(op, facts["skill"], v):
                return False
        elif k == "skill_advantage":
            if not _compare(op, facts["advantage"], v):
                return False
        elif k == "has_artillery_ratio":
            if not _compare(op, facts["artillery"], v):
                return False
        elif k in ("frontage_full", "has_reserves"):
            if (v == "yes") != facts[k]:
                return False
        elif k == "is_fighting_in_terrain":
            if v != facts["terrain"]:
                return False
        elif k == "OWNER":
            if not holds(v, facts, owner):
                return False
        elif k == "has_tactic":
            if v not in (owner or ()):
                return False
        else:               # has_trait, tag, ... : not modelled
            return False
    return True


def weight(t, facts):
    out = 1.0
    for k, _, v in t.base:
        if k == "factor":
            out = float(v)
    for k, _, v in t.base:
        if k == "modifier":
            rest = [x for x in v if x[0] not in ("add", "factor")]
            if holds(rest, facts):
                for a, _, x in v:
                    if a == "add":
                        out += float(x)
                    elif a == "factor":
                        out *= float(x)
    return max(0.0, out)


def draw(c, facts, enabled):
    """[(probability, Tactic)] for one side."""
    out = []
    for t in tactics(c).values():
        if t.is_attacker != facts["attacker"] or not (t.active or t.name in enabled):
            continue
        if holds(t.trigger, facts, enabled):
            out.append((weight(t, facts), t))
    total = sum(x for x, _ in out)
    return [(x / total, t) for x, t in out] if total > 0 else []


def expected(c, mine, theirs, my_tactics, their_tactics):
    """(change to the attacker's damage, change to the defender's damage), `mine` being the attacker's facts."""
    a, d = draw(c, mine, my_tactics), draw(c, theirs, their_tactics)
    if not a or not d:
        return 0.0, 0.0
    atk = dfn = 0.0
    for pa, ta in a:
        for pd, td in d:
            hit_a = ta.counter != td.name
            hit_d = td.counter != ta.name
            atk += pa * pd * ((ta.attacker if hit_a else 0.0) + (td.attacker if hit_d else 0.0))
            dfn += pa * pd * ((ta.defender if hit_a else 0.0) + (td.defender if hit_d else 0.0))
    return atk, dfn
