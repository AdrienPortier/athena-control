"""Politiques à règles (PLAN_V3 lot V3-3, début) : « si <condition sur l'observation>, alors <patch de choix> ».

Les règles sont des données (JSON), pas du code : on peut les chercher, les muter, les extraire d'une exécution et les
compiler vers `athena_pilot`. Les conditions ne lisent que `view.snapshot` (jamais le monde), via des chemins
pointés et des opérateurs fermés (pas d'`eval`). Un patch ne touche que des choix du registre légaux pour le pays.

    Rule("france_tombee_ussr", when=[Cond("countries.FRA.capitulated", "==", True)],
         then={"ussr_date": "1941-06-22"})
"""
from __future__ import annotations

import copy
import datetime as dt
import json
import operator
import types
from dataclasses import dataclass, field
from typing import Any

from . import choices as C
from .player import DEFAULT, Player

OPS = {"==": operator.eq, "!=": operator.ne, "<": operator.lt, "<=": operator.le, ">": operator.gt,
       ">=": operator.ge, "in": lambda a, b: a in b, "not in": lambda a, b: a not in b}
_SENTINEL = object()


@dataclass(frozen=True)
class Cond:
    path: str            # « date », « tension », « me.factories », « countries.FRA.capitulated », « at_war_with.FRA »
    op: str
    value: Any

    def to_json(self):
        return [self.path, self.op, self.value]


def resolve(snap, path: str):
    """Valeur d'un chemin pointé dans l'observation ; `_SENTINEL` si absent. `at_war_with.TAG` est un prédicat dérivé."""
    head, _, rest = path.partition(".")
    if head == "at_war_with":
        me = snap["me"]["tag"]
        return frozenset((me, rest)) in snap["wars"]
    cur = snap
    for part in path.split("."):
        try:
            cur = cur[part]
        except (KeyError, TypeError):
            return _SENTINEL
    return cur


def holds(cond: Cond, snap) -> bool:
    if cond.op not in OPS:
        raise ValueError(f"opérateur inconnu : {cond.op}")
    v = resolve(snap, cond.path)
    if v is _SENTINEL:
        return False  # information absente (brouillard) : la condition n'est pas satisfaite
    ref = cond.value
    if isinstance(v, dt.date) and isinstance(ref, str):
        ref = dt.date.fromisoformat(ref)
    try:
        return bool(OPS[cond.op](v, ref))
    except TypeError:
        return False


@dataclass
class Rule:
    id: str
    when: tuple[Cond, ...]
    then: dict
    once: bool = True
    cooldown_days: int = 0
    note: str = ""

    def to_json(self):
        return {"id": self.id, "when": [c.to_json() for c in self.when], "then": self.then, "once": self.once,
                "cooldown_days": self.cooldown_days, "note": self.note}

    @staticmethod
    def from_json(d):
        return Rule(d["id"], tuple(Cond(*c) for c in d["when"]), dict(d["then"]), d.get("once", True),
                    d.get("cooldown_days", 0), d.get("note", ""))


def validate_rules(rules, tag="GER", ctx=None) -> list[str]:
    errs = []
    seen = set()
    for r in rules:
        if r.id in seen:
            errs.append(f"{r.id}: identifiant en double")
        seen.add(r.id)
        if not r.when:
            errs.append(f"{r.id}: règle sans condition")
        for c in r.when:
            if c.op not in OPS:
                errs.append(f"{r.id}: opérateur {c.op}")
            if not c.path or not isinstance(c.path, str):
                errs.append(f"{r.id}: chemin invalide")
        errs += [f"{r.id}: {e}" for e in C.validate(r.then, tag, ctx)]
    return errs


def dumps(rules) -> str:
    return json.dumps([r.to_json() for r in rules], ensure_ascii=False, indent=1)


def loads(text: str) -> list[Rule]:
    return [Rule.from_json(d) for d in json.loads(text)]


_RUNTIME_ATTRS = {"ai", "air_orders", "_obs_cache", "_france_cap_date", "_started_justifications",
                  "_panzer_upgraded", "_last_law_switch", "_rules_date", "fired", "_fired_once", "_last_fired",
                  "rules"}


class RuleDrivenPlayer(Player):
    """Joueur dont la stratégie est modifiée par des règles lues sur l'observation.

    Un patch est appliqué par re-validation complète (un `Player` modèle est construit avec la stratégie fusionnée),
    puis les liaisons internes (`choose_law`, `choose_research`, …) sont recopiées : `update_strategy` seul ne
    rebrancherait pas ces méthodes (elles sont choisies à la construction)."""

    def __init__(self, ai, strategy=None, rules=(), tag="GER"):
        super().__init__(ai, strategy)
        self.rules = list(rules)
        errs = validate_rules(self.rules, tag)
        if errs:
            raise ValueError("règles illégales : " + "; ".join(errs))
        self.fired: list[tuple[str, str]] = []       # (date ISO, id de règle) : journal des déclenchements
        self._fired_once: set[str] = set()
        self._last_fired: dict[str, dt.date] = {}
        self._rules_date = None

    def _tick(self, w):
        """Évalue les règles une fois par jour. `observe` n'est appelé par Player que si une règle réactive existe :
        le moteur appelle ces points d'entrée chaque jour, ils servent donc de déclencheur."""
        if self._rules_date != w.date:
            self._rules_date = w.date
            self._apply_rules(w, self.observe(w))

    def choose_construction(self, w, country, queued):
        self._tick(w)
        return super().choose_construction(w, country, queued)

    def choose_production(self, w, country):
        self._tick(w)
        return super().choose_production(w, country)

    def scheduled_justifications(self, w, tag="GER"):
        self._tick(w)
        return super().scheduled_justifications(w, tag)

    def scheduled_wars(self, w):
        self._tick(w)
        return super().scheduled_wars(w)

    def _apply_rules(self, w, snap):
        for r in self.rules:
            if r.once and r.id in self._fired_once:
                continue
            last = self._last_fired.get(r.id)
            if last is not None and (w.date - last).days < r.cooldown_days:
                continue
            if all(holds(c, snap) for c in r.when):
                self.apply_patch(r.then)
                self._fired_once.add(r.id)
                self._last_fired[r.id] = w.date
                self.fired.append((w.date.isoformat(), r.id))

    def apply_patch(self, patch: dict):
        merged = dict(self.strategy)
        merged.update(patch)
        model = Player(None, merged)      # lève si le patch est illégal pour le joueur
        for name, val in vars(model).items():
            if name in _RUNTIME_ATTRS:
                continue
            if getattr(val, "__self__", None) is model and hasattr(val, "__func__"):
                val = types.MethodType(val.__func__, self)
            setattr(self, name, val)
        for name in [n for n in vars(self) if n not in vars(model) and n not in _RUNTIME_ATTRS]:
            delattr(self, name)           # liaison qui n'existe plus avec la nouvelle stratégie
        self.strategy = dict(model.strategy)
