"""Typed policy grammar H over `hoi.choices.REGISTRY` and `hoi.view.snapshot`.

Replaces the coupled [0,1]^42 encoding for exploit discovery and multi-phase strategies:
- `base`: legal subset of choices from `hoi.choices.REGISTRY` (defaults from `player.DEFAULT`)
- `rules`: conditional `ReactiveRule(when, then)` evaluated strictly on `view.snapshot`
  so early-game outcomes (e.g. tension, capitulations, factories, focuses) couple cleanly
  to mid/late-game production, doctrine, law, and war decisions.
"""
from __future__ import annotations

import copy
import datetime as dt
import json
from dataclasses import dataclass, field
from typing import Any, Mapping, Sequence

from .choices import REGISTRY, for_country
from .player import DEFAULT

ALLOWED_OPS = frozenset({"==", "!=", "<", "<=", ">", ">=", "in", "not_in"})

# Allowed observable paths on `view.snapshot(w, tag)`:
#   date (ISO string), tension (float 0..1),
#   me.factories, me.political_power, me.stability, me.war_support, me.divisions, me.focuses, me.wargoals,
#   country.<TAG>.capitulated, country.<TAG>.factories, country.<TAG>.divisions,
#   country.<TAG>.wargoal_on_me, country.<TAG>.justifying_on_me
ME_FIELDS = frozenset({
    "factories", "political_power", "stability", "war_support",
    "divisions", "focuses", "wargoals", "ideas",
})
COUNTRY_FIELDS = frozenset({
    "capitulated", "factories", "divisions", "wargoal_on_me",
    "justifying_on_me", "government", "focuses",
})

# Strategy keys that a reactive rule is allowed to patch dynamically at runtime
PATCHABLE_KEYS = frozenset({
    "civ_until", "ussr_date", "production", "production_weights", "air_share", "armor_share",
    "trade_law_peace", "trade_law_war", "economy_law_target", "conscription_law_cap",
    "advisor_focus", "advisors", "focus_priorities", "create_agency", "occupation_law",
    "coastal_garrison_share", "neutral_threat_floor", "attack_exchange_ratio",
    "armor_spearhead", "spearhead_concentration", "min_attack_ready", "tactical_doctrine",
    "adaptive_production_gain", "use_paradrops", "paradrop_share", "paradrop_air_threshold",
    "manual_justifications",
})

# High-leverage exploit & macro keys exposed prominently to the LLM prompt
EXPLOIT_KEYS = (
    "economy", "civ_until", "focus_priorities", "manual_justifications",
    "early_justify_target", "early_justify_date", "ussr_date",
    "use_paradrops", "paradrop_share", "paradrop_air_threshold", "special_forces_focus",
    "create_agency", "agency_start_year", "intel_priorities",
    "production_weights", "production_schedule", "air_share", "armor_share",
    "trade_law_peace", "trade_law_war", "economy_law_target", "conscription_law_cap",
    "tactical_doctrine", "spearhead_concentration", "attack_exchange_ratio",
    "advisors", "advisor_focus",
)


@dataclass(frozen=True)
class Predicate:
    field: str
    op: str
    value: Any

    def to_dict(self) -> dict[str, Any]:
        return {"field": self.field, "op": self.op, "value": self.value}

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "Predicate":
        return cls(field=str(data["field"]), op=str(data["op"]), value=data["value"])


@dataclass(frozen=True)
class ReactiveRule:
    name: str
    when: tuple[Predicate, ...]
    then: dict[str, Any]
    once: bool = True

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "when": [p.to_dict() for p in self.when],
            "then": copy.deepcopy(self.then),
            "once": bool(self.once),
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "ReactiveRule":
        raw_when = data.get("when", ())
        preds = tuple(Predicate.from_dict(p) for p in raw_when)
        return cls(
            name=str(data.get("name", "rule")),
            when=preds,
            then=dict(data.get("then", {})),
            once=bool(data.get("once", True)),
        )


@dataclass
class PolicyProgram:
    name: str = "baseline"
    country: str = "GER"
    base: dict[str, Any] = field(default_factory=dict)
    rules: list[ReactiveRule] = field(default_factory=list)
    rationale: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "country": self.country,
            "base": copy.deepcopy(self.base),
            "rules": [r.to_dict() for r in self.rules],
            "rationale": self.rationale,
        }

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), sort_keys=True, ensure_ascii=False)

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "PolicyProgram":
        if not isinstance(data, Mapping):
            raise ValueError("PolicyProgram must be a mapping")
        rules = [
            r if isinstance(r, ReactiveRule) else ReactiveRule.from_dict(r)
            for r in (data.get("rules") or ())
        ]
        return cls(
            name=str(data.get("name", "candidate")),
            country=str(data.get("country", "GER")),
            base=dict(data.get("base") or {}),
            rules=rules,
            rationale=str(data.get("rationale", "")),
        )


def _valid_field_path(path: str) -> bool:
    if path in ("date", "tension"):
        return True
    parts = path.split(".")
    if len(parts) == 2 and parts[0] == "me" and parts[1] in ME_FIELDS:
        return True
    if len(parts) == 3 and parts[0] == "country":
        tag, attr = parts[1], parts[2]
        return len(tag) == 3 and tag.isalpha() and tag.isupper() and attr in COUNTRY_FIELDS
    return False


def _validate_choice_value(key: str, val: Any, allowed: Mapping[str, Any], prefix: str) -> list[str]:
    errs: list[str] = []
    if key not in allowed:
        return [f"{prefix}: unknown or disallowed choice '{key}'"]
    choice = allowed[key]
    if val is None:
        if not choice.nullable:
            errs.append(f"{prefix}.{key}: cannot be None")
        return errs
    if choice.kind == "enum" and choice.domain and val not in choice.domain:
        errs.append(f"{prefix}.{key}: {val!r} not in {choice.domain}")
    elif choice.kind == "bool" and not isinstance(val, bool):
        errs.append(f"{prefix}.{key}: expected bool, got {type(val).__name__}")
    elif choice.kind == "int":
        if isinstance(val, bool) or not isinstance(val, int):
            errs.append(f"{prefix}.{key}: expected int")
        elif choice.domain and not (choice.domain[0] <= val <= choice.domain[1]):
            errs.append(f"{prefix}.{key}: {val} outside {choice.domain}")
    elif choice.kind == "float":
        if isinstance(val, bool) or not isinstance(val, (int, float)):
            errs.append(f"{prefix}.{key}: expected float")
        elif choice.domain and not (choice.domain[0] <= float(val) <= choice.domain[1]):
            errs.append(f"{prefix}.{key}: {val} outside {choice.domain}")
    elif choice.kind == "date":
        if not isinstance(val, str):
            errs.append(f"{prefix}.{key}: expected ISO date string")
        else:
            try:
                dt.date.fromisoformat(val)
            except ValueError:
                errs.append(f"{prefix}.{key}: invalid ISO date {val!r}")
    elif choice.kind == "list" and (isinstance(val, (str, bytes)) or not isinstance(val, Sequence)):
        errs.append(f"{prefix}.{key}: expected list")
    elif choice.kind == "map" and not isinstance(val, Mapping):
        errs.append(f"{prefix}.{key}: expected mapping")
    return errs


def validate_rules(rules: Sequence[Any], country: str = "GER") -> list[str]:
    """Validate a sequence of reactive rules (either `ReactiveRule` or raw dicts)."""
    errs: list[str] = []
    allowed = for_country(country)
    if isinstance(rules, (str, bytes)) or not isinstance(rules, Sequence):
        return ["rules must be a sequence"]
    for i, raw in enumerate(rules):
        try:
            rule = raw if isinstance(raw, ReactiveRule) else ReactiveRule.from_dict(raw)
        except Exception as exc:
            errs.append(f"rules[{i}]: malformed rule ({exc})")
            continue
        if not rule.when:
            errs.append(f"rules[{i}]: 'when' must contain at least one predicate")
        for j, pred in enumerate(rule.when):
            if not _valid_field_path(pred.field):
                errs.append(f"rules[{i}].when[{j}]: invalid observable field {pred.field!r}")
            if pred.op not in ALLOWED_OPS:
                errs.append(f"rules[{i}].when[{j}]: invalid operator {pred.op!r}")
        if not rule.then:
            errs.append(f"rules[{i}]: 'then' must patch at least one strategy key")
        for k, v in rule.then.items():
            if k not in PATCHABLE_KEYS:
                errs.append(f"rules[{i}].then.{k}: key is not runtime-patchable")
            else:
                errs.extend(_validate_choice_value(k, v, allowed, f"rules[{i}].then"))
    return errs


def validate(program: PolicyProgram | Mapping[str, Any]) -> list[str]:
    """Return a list of validation errors (empty list = valid policy program)."""
    try:
        prog = program if isinstance(program, PolicyProgram) else PolicyProgram.from_dict(program)
    except Exception as exc:
        return [f"invalid program structure: {exc}"]
    errs: list[str] = []
    allowed = for_country(prog.country)
    for k, v in prog.base.items():
        if k == "reactive_rules":
            errs.append("base.reactive_rules: use top-level 'rules' instead of raw reactive_rules")
            continue
        errs.extend(_validate_choice_value(k, v, allowed, "base"))
    errs.extend(validate_rules(prog.rules, country=prog.country))
    return errs


def _read_snapshot_field(snap: Mapping[str, Any], path: str) -> Any:
    if path == "date":
        d = snap.get("date")
        return d.isoformat() if hasattr(d, "isoformat") else str(d)
    if path == "tension":
        return float(snap.get("tension", 0.0))
    parts = path.split(".")
    if parts[0] == "me":
        return snap.get("me", {}).get(parts[1])
    if parts[0] == "country":
        c = snap.get("countries", {}).get(parts[1])
        if c is None:
            return None
        val = c.get(parts[2])
        # Ranged intel tuples (low, high) -> conservative midpoint for threshold predicates
        if isinstance(val, tuple) and len(val) == 2 and all(isinstance(x, (int, float)) for x in val):
            return 0.5 * (val[0] + val[1])
        return val
    return None


def evaluate_predicate(snap: Mapping[str, Any], pred: Predicate | Mapping[str, Any]) -> bool:
    p = pred if isinstance(pred, Predicate) else Predicate.from_dict(pred)
    obs = _read_snapshot_field(snap, p.field)
    if obs is None:
        return False
    op, target = p.op, p.value
    if op == "==":
        return obs == target
    if op == "!=":
        return obs != target
    if op == "in":
        if isinstance(obs, (set, frozenset, list, tuple)):
            return target in obs
        return obs in target
    if op == "not_in":
        if isinstance(obs, (set, frozenset, list, tuple)):
            return target not in obs
        return obs not in target
    try:
        if op == "<":
            return obs < target
        if op == "<=":
            return obs <= target
        if op == ">":
            return obs > target
        if op == ">=":
            return obs >= target
    except TypeError:
        return False
    return False


def evaluate_rule(snap: Mapping[str, Any], rule: ReactiveRule | Mapping[str, Any]) -> bool:
    r = rule if isinstance(rule, ReactiveRule) else ReactiveRule.from_dict(rule)
    return all(evaluate_predicate(snap, p) for p in r.when)


def to_player_strategy(program: PolicyProgram | Mapping[str, Any]) -> dict[str, Any]:
    """Convert a validated `PolicyProgram` into a strategy dict accepted by `hoi.player.Player`."""
    prog = program if isinstance(program, PolicyProgram) else PolicyProgram.from_dict(program)
    errs = validate(prog)
    if errs:
        raise ValueError("Invalid PolicyProgram:\n- " + "\n- ".join(errs))
    strat = copy.deepcopy(DEFAULT)
    for k, v in prog.base.items():
        strat[k] = copy.deepcopy(v)
    if prog.rules:
        rr = dict(strat.get("reactive_rules") or {})
        rr["program_rules"] = [r.to_dict() for r in prog.rules]
        strat["reactive_rules"] = rr
    return strat


def default_program(country: str = "GER") -> PolicyProgram:
    return PolicyProgram(
        name="baseline_growth",
        country=country,
        base={
            "economy": "growth",
            "civ_until": "1937-07-01",
            "production": "ai",
            "use_paradrops": False,
            "tactical_doctrine": "broad_front",
        },
        rules=[],
        rationale="Baseline historical economic growth strategy.",
    )


def diff_programs(a: PolicyProgram, b: PolicyProgram) -> dict[str, Any]:
    """Summarize structural differences between two policy programs."""
    all_keys = sorted(set(a.base) | set(b.base))
    base_diff = {
        k: {"before": a.base.get(k), "after": b.base.get(k)}
        for k in all_keys
        if a.base.get(k) != b.base.get(k)
    }
    return {
        "base_changes": base_diff,
        "rules_before": len(a.rules),
        "rules_after": len(b.rules),
    }


def schema_prompt(country: str = "GER") -> str:
    """Compact grammar specification injected into the local LLM prompt."""
    allowed = for_country(country)
    lines = [
        f"PolicyProgram JSON schema for {country}:",
        '{"name": str, "country": "GER", "rationale": str, "base": {...}, "rules": [{"name": str, "once": true, "when": [{"field": str, "op": str, "value": any}], "then": {...}}]}',
        "Key choices in `base` (all optional; omitted keys use baseline):",
    ]
    for k in EXPLOIT_KEYS:
        if k in allowed:
            c = allowed[k]
            dom = f" domain={c.domain}" if c.domain else ""
            lines.append(f"  - {k} ({c.kind}{dom}): {c.doc or c.group}")
    lines.append("Observable fields in `when`: date, tension, me.{factories,political_power,stability,war_support,divisions,focuses,wargoals}, country.<TAG>.{capitulated,factories,divisions,wargoal_on_me,justifying_on_me}")
    lines.append("Operators in `when`: ==, !=, <, <=, >, >=, in, not_in")
    lines.append("Patchable keys in `then`: " + ", ".join(sorted(PATCHABLE_KEYS)))
    return "\n".join(lines)
