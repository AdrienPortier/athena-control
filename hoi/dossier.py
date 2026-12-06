"""Player action dossier, branch divergence tree, and deterministic replay verification.

Extracts chronological player/diplomatic actions from World.journal.rows, builds a prefix/branch
tree across simulated trajectories, exports French Markdown + structured JSON dossiers, and
verifies exact bit-for-bit replay from an exported dossier.
"""
from collections.abc import Mapping
import datetime as dt
import json
import os
from pathlib import Path
import re

from . import optimise
from .player import DEFAULT, Player
from .trajectories import wilson

SCHEMA = "hoi4_player_dossier"
VERSION = 1
REPLAY_FIELDS = ("date", "done", "focus", "factories", "equipment", "divisions", "wars", "journal_rows")
_INVOLVED_DOMAINS = frozenset({"diplomacy", "war", "peace"})


def _mentions_tag(tag, *fields):
    pattern = re.compile(rf"(?<![A-Z0-9_]){re.escape(tag)}(?![A-Z0-9_])")
    for field in fields:
        if field is not None and pattern.search(str(field)):
            return True
    return False


def _as_str(value):
    return "" if value is None else str(value)


def extract_player_actions(w, tag="GER"):
    """Extract chronological action dicts for `tag` (plus diplomatic/war events involving `tag`)."""
    world = getattr(w, "w", w)
    rows = getattr(getattr(world, "journal", None), "rows", ())
    actions = []
    for row in rows:
        date = row[0]
        who = row[1]
        domain = row[2]
        action = row[3]
        obj = row[4] if len(row) > 4 else ""
        cause = row[5] if len(row) > 5 else ""
        if who == tag or (domain in _INVOLVED_DOMAINS and _mentions_tag(tag, obj, cause)):
            actions.append({
                "date": str(date),
                "who": str(who),
                "domain": str(domain),
                "action": str(action),
                "target": _as_str(obj),
                "detail": _as_str(cause),
            })
    return actions


def _event_key(action):
    return (
        action["date"],
        action["who"],
        action["domain"],
        action["action"],
        action["target"],
        action["detail"],
    )


def _format_event_label(action):
    if action is None:
        return "<fin>"
    base = f"{action['date']} {action['who']} {action['domain']}:{action['action']}"
    if action["target"]:
        base += f" -> {action['target']}"
    if action["detail"]:
        base += f" ({action['detail']})"
    return base


def _normalize_trajectory_events(traj, tag):
    events = []
    raw_actions = traj.get("actions")
    if raw_actions is not None:
        for item in raw_actions:
            if isinstance(item, Mapping):
                events.append({
                    "date": str(item.get("date", "")),
                    "who": str(item.get("who", tag)),
                    "domain": str(item.get("domain", "")),
                    "action": str(item.get("action", "")),
                    "target": _as_str(item.get("target", "")),
                    "detail": _as_str(item.get("detail", "")),
                })
            else:
                # Tuple/sequence fallback compatible with journal rows
                events.append({
                    "date": str(item[0]),
                    "who": str(item[1]),
                    "domain": str(item[2]),
                    "action": str(item[3]),
                    "target": _as_str(item[4] if len(item) > 4 else ""),
                    "detail": _as_str(item[5] if len(item) > 5 else ""),
                })
    else:
        for date, name in sorted(
            ((str(entry[0]), str(entry[1])) for entry in (traj.get("focuses") or ())),
        ):
            events.append({
                "date": date,
                "who": tag,
                "domain": "focus",
                "action": "complete",
                "target": name,
                "detail": "",
            })

    seen_caps = {
        (e["date"], e["who"], e["target"])
        for e in events
        if e["domain"] == "war" and e["action"] == "capitulation"
    }
    for cap in traj.get("capitulations") or ():
        if isinstance(cap, Mapping):
            date = str(cap["date"])
            loser = str(cap["loser"])
            victor = str(cap["victor"])
            credited = cap.get("credited")
            detail = "credited" if credited is True else ("non_credited" if credited is False else "")
        else:
            date, loser, victor = str(cap[0]), str(cap[1]), str(cap[2])
            detail = ""
        if (date, loser, victor) not in seen_caps:
            seen_caps.add((date, loser, victor))
            events.append({
                "date": date,
                "who": loser,
                "domain": "war",
                "action": "capitulation",
                "target": victor,
                "detail": detail,
            })

    events.sort(key=lambda e: e["date"])
    return events


def _outcome_entry(traj):
    obj = traj.get("objective") or {}
    return {
        "seed": traj.get("seed"),
        "mode": traj.get("mode"),
        "won": bool(obj.get("won", False)),
        "survived": bool(obj.get("survived", traj.get("survived", False))),
        "victory_date": obj.get("victory_date"),
    }


def _summarize_outcomes(items):
    entries = [_outcome_entry(item["traj"]) for item in items]
    victory_dates = sorted(e["victory_date"] for e in entries if e["victory_date"])
    return {
        "total": len(entries),
        "wins": sum(1 for e in entries if e["won"]),
        "survived": sum(1 for e in entries if e["survived"]),
        "victory_dates": victory_dates,
    }


def _build_node(items, depth, branch_points):
    if not items:
        return None
    min_len = min(len(item["events"]) for item in items)
    prefix = []
    idx = depth
    while idx < min_len:
        first_key = _event_key(items[0]["events"][idx])
        if all(_event_key(item["events"][idx]) == first_key for item in items[1:]):
            prefix.append(items[0]["events"][idx])
            idx += 1
        else:
            break

    seeds = [item["traj"].get("seed") for item in items]
    outcomes = _summarize_outcomes(items)

    # Check if all trajectories end at idx (leaf)
    if all(len(item["events"]) == idx for item in items):
        return {
            "prefix": prefix,
            "seeds": seeds,
            "outcomes": outcomes,
            "branch_point": None,
            "children": [],
        }

    # Group trajectories by their next event at idx (or None if a trajectory ended early)
    groups = {}
    for item in items:
        ev = item["events"][idx] if idx < len(item["events"]) else None
        key = None if ev is None else _event_key(ev)
        if key not in groups:
            groups[key] = {"event": ev, "items": []}
        groups[key]["items"].append(item)

    if len(groups) == 1:
        # Should not happen because while-loop stops only at min_len or mismatch,
        # but guard in case min_len == max_len.
        return {
            "prefix": prefix,
            "seeds": seeds,
            "outcomes": outcomes,
            "branch_point": None,
            "children": [],
        }

    # Sort branches deterministically: dated events chronologically, <fin> last
    ordered_groups = sorted(
        groups.values(),
        key=lambda g: (1, ()) if g["event"] is None else (0, _event_key(g["event"])),
    )
    dates = [g["event"]["date"] for g in ordered_groups if g["event"] is not None and g["event"]["date"]]
    bp_date = min(dates) if dates else None
    distinct_kinds = {
        f"{g['event']['domain']}:{g['event']['action']}" if g["event"] is not None else "<fin>"
        for g in ordered_groups
    }
    decision = next(iter(distinct_kinds)) if len(distinct_kinds) == 1 else " / ".join(sorted(distinct_kinds))
    event_desc = f"{decision} ({len(ordered_groups)} branches)"

    branches_meta = []
    children = []
    for grp in ordered_groups:
        ev = grp["event"]
        sub_items = grp["items"]
        label = _format_event_label(ev)
        branches_meta.append({
            "key": label,
            "event": ev,
            "seeds": [it["traj"].get("seed") for it in sub_items],
            "count": len(sub_items),
            "outcomes": _summarize_outcomes(sub_items),
            "seed_outcomes": [_outcome_entry(it["traj"]) for it in sub_items],
        })
        child = _build_node(sub_items, idx + (0 if ev is None else 1), branch_points)
        children.append({
            "branch_key": label,
            "branch_event": ev,
            **child,
        })

    bp_entry = {
        "date": bp_date,
        "depth": idx,
        "prefix_length": idx,
        "event": event_desc,
        "decision": decision,
        "branches": branches_meta,
    }
    branch_points.append(bp_entry)

    return {
        "prefix": prefix,
        "seeds": seeds,
        "outcomes": outcomes,
        "branch_point": {"date": bp_date, "event": event_desc, "decision": decision},
        "children": children,
    }


def build_branch_tree(trajectories, tag="GER"):
    """Build a prefix and divergence tree across multiple simulated trajectories."""
    trajs = list(trajectories or ())
    if not trajs:
        return {
            "tag": tag,
            "trajectory_count": 0,
            "seeds": [],
            "common_prefix": [],
            "branch_points": [],
            "tree": None,
        }

    items = [{"traj": t, "events": _normalize_trajectory_events(t, tag)} for t in trajs]
    branch_points = []
    root = _build_node(items, 0, branch_points)
    branch_points.sort(key=lambda bp: (bp["date"] or "", bp["depth"]))
    return {
        "tag": tag,
        "trajectory_count": len(trajs),
        "seeds": [t.get("seed") for t in trajs],
        "common_prefix": root["prefix"] if root else [],
        "branch_points": branch_points,
        "tree": root,
    }


def _normalize_held_out(held_out):
    if held_out is None:
        return None
    if "summary" in held_out:
        summary = dict(held_out["summary"])
        seeds = list(held_out.get("seeds", []))
    else:
        summary = dict(held_out)
        seeds = list(held_out.get("seeds", []))
    trials = summary.get("trials", len(seeds))
    wins = summary.get("wins", 0)
    if "victory_frequency" not in summary and trials:
        summary["victory_frequency"] = wins / trials
    if "wilson_95" not in summary:
        low, high = wilson(wins, trials)
        summary["wilson_95"] = [low, high]
    else:
        summary["wilson_95"] = list(summary["wilson_95"])
    if "score" in summary and isinstance(summary["score"], tuple):
        summary["score"] = list(summary["score"])
    out = {"seeds": seeds, "summary": summary}
    if "results" in held_out:
        out["results"] = [_clean_trajectory(r) for r in held_out["results"]]
    return out


def _clean_trajectory(traj, *, actions=None):
    cleaned = {}
    for k, v in traj.items():
        if k in ("world", "engine"):
            continue
        cleaned[k] = v
    if actions is not None and "actions" not in cleaned:
        cleaned["actions"] = list(actions)
    return cleaned


def _format_value(value):
    if value is None:
        return "—"
    if isinstance(value, (dict, list)):
        return json.dumps(value, ensure_ascii=False)
    return str(value)


def _render_markdown(payload):
    mode_fr = "historique" if payload["mode"] == "historical" else "non historique"
    strategy = payload["strategy"]
    trajs = payload["trajectories"]
    held_out = payload["held_out"]
    ablation = payload["ablation"]
    tree = payload["branch_tree"]
    actions_by_seed = payload["actions_by_seed"]

    lines = [
        "# Dossier de stratégie joueur (GER)",
        "",
        f"- **Mode** : {mode_fr} (`{payload['mode']}`)",
        f"- **Trajectoires simulées** : {len(trajs)}",
        "",
        "## Stratégie retenue",
        "",
        "| Paramètre | Valeur | Défaut |",
        "|---|---|---|",
    ]
    for name in sorted(strategy):
        val = strategy[name]
        default_val = DEFAULT.get(name)
        lines.append(f"| `{name}` | `{_format_value(val)}` | `{_format_value(default_val)}` |")

    lines.extend(["", "## Validation hors échantillon (intervalle de Wilson à 95 %)", ""])
    if held_out is not None:
        summary = held_out["summary"]
        trials = summary.get("trials", len(held_out.get("seeds", [])))
        wins = summary.get("wins", 0)
        freq = summary.get("victory_frequency", 0.0)
        low, high = summary.get("wilson_95", [0.0, 1.0])
        seeds_str = ", ".join(str(s) for s in held_out.get("seeds", [])) or "—"
        lines.extend([
            f"- **Graines hors échantillon** : {seeds_str}",
            f"- **Victoires** : {wins} / {trials} ({freq:.1%})",
            f"- **Intervalle de Wilson à 95 %** : [{low:.1%}, {high:.1%}] (`[{low:.4f}, {high:.4f}]`)",
        ])
    else:
        lines.append("Aucune validation hors échantillon fournie.")

    lines.extend(["", "## Étude d'ablation marginale", ""])
    if ablation:
        lines.extend([
            "| Paramètre | Valeur retenue | Valeur de référence | Fréquence avec | Fréquence sans | Verdict |",
            "|---|---|---|---:|---:|---|",
        ])
        for row in ablation:
            f_with = row.get("victory_freq_with")
            f_without = row.get("victory_freq_without")
            fw_str = f"{f_with:.1%}" if f_with is not None else "—"
            fwo_str = f"{f_without:.1%}" if f_without is not None else "—"
            lines.append(
                f"| `{row.get('param', '')}` | `{_format_value(row.get('with_value'))}` | "
                f"`{_format_value(row.get('without_value'))}` | {fw_str} | {fwo_str} | "
                f"**{row.get('verdict', 'indécis')}** |"
            )
    else:
        lines.append("Aucune étude d'ablation marginale fournie.")

    lines.extend(["", "## Trajectoires et points de divergence", ""])
    if trajs:
        lines.extend([
            "| Graine | Mode | Victoire | Survie | Date de victoire | Capitulations |",
            "|---:|---|---|---|---|---|",
        ])
        for t in trajs:
            obj = t.get("objective") or {}
            caps = t.get("capitulations") or []
            caps_str = ", ".join(
                f"{c['loser']}→{c['victor']} ({c['date']})" if isinstance(c, Mapping)
                else f"{c[1]}→{c[2]} ({c[0]})"
                for c in caps
            ) or "—"
            lines.append(
                f"| {t.get('seed', '—')} | {t.get('mode', payload['mode'])} | "
                f"{'oui' if obj.get('won') else 'non'} | "
                f"{'oui' if obj.get('survived', t.get('survived')) else 'non'} | "
                f"{obj.get('victory_date') or '—'} | {caps_str} |"
            )
        lines.append("")

    common = tree.get("common_prefix") or []
    bps = tree.get("branch_points") or []
    lines.append(f"- **Actions en préfixe commun** : {len(common)}")
    lines.append(f"- **Points de divergence détectés** : {len(bps)}")
    if bps:
        lines.append("")
        for i, bp in enumerate(bps, start=1):
            lines.append(f"### Point de divergence {i} — {bp.get('date') or '—'} (`{bp.get('decision')}`)")
            lines.append("")
            for br in bp.get("branches", []):
                seeds_list = ", ".join(str(s) for s in br["seeds"])
                out = br["outcomes"]
                lines.append(
                    f"- **{br['key']}** : graines `[{seeds_list}]` "
                    f"({out['wins']}/{out['total']} victoires)"
                )
            lines.append("")

    lines.extend(["## Carnet chronologique des actions", ""])
    if actions_by_seed:
        for seed_key in sorted(actions_by_seed, key=lambda s: (len(str(s)), str(s))):
            acts = actions_by_seed[seed_key]
            lines.extend([
                f"### Graine {seed_key} ({len(acts)} actions)",
                "",
            ])
            if acts:
                lines.extend([
                    "| Date | Acteur | Domaine | Action | Cible | Détail |",
                    "|---|---|---|---|---|---|",
                ])
                for act in acts:
                    lines.append(
                        f"| {act['date']} | {act['who']} | {act['domain']} | "
                        f"{act['action']} | {act['target'] or '—'} | {act['detail'] or '—'} |"
                    )
            else:
                lines.append("Aucune action enregistrée.")
            lines.append("")
    else:
        lines.append("Aucune action enregistrée.")

    lines.extend(["## Limites et hypothèses", ""])
    for lim in payload["limitations"]:
        lines.append(f"- {lim}")
    lines.append("")
    return "\n".join(lines)


def _write_text_atomic(path, content):
    target = Path(path)
    if target.parent:
        target.parent.mkdir(parents=True, exist_ok=True)
    tmp = Path(str(target) + ".tmp")
    tmp.write_text(content, encoding="utf-8")
    os.replace(tmp, target)


def export_dossier(md_path, json_path, strategy, trajectories, *, ablation_rows=None,
                   held_out=None, mode="historical", limitations=None):
    """Write structured JSON and French Markdown dossiers summarizing strategy, outcomes, and actions."""
    historical = optimise.mode_of(mode)
    mode_str = "historical" if historical else "non_historical"
    normalized_strategy = dict(Player(None, strategy).strategy)

    trajs_list = list(trajectories or ())
    actions_by_seed = {}
    cleaned_trajs = []
    for idx, traj in enumerate(trajs_list):
        seed_val = traj.get("seed", idx)
        if traj.get("actions") is not None:
            acts = _normalize_trajectory_events({"actions": traj["actions"]}, "GER")
        elif traj.get("world") is not None:
            acts = extract_player_actions(traj["world"], tag="GER")
        else:
            acts = _normalize_trajectory_events(traj, "GER")
        actions_by_seed[str(seed_val)] = acts
        cleaned_trajs.append(_clean_trajectory(traj, actions=acts))

    branch_tree = build_branch_tree(cleaned_trajs, tag="GER")
    held_out_clean = _normalize_held_out(held_out)
    ablation_clean = [dict(row) for row in (ablation_rows or ())]
    lims = list(optimise.LIMITATIONS) if limitations is None else list(limitations)

    payload = {
        "schema": SCHEMA,
        "version": VERSION,
        "mode": mode_str,
        "historical": historical,
        "strategy": normalized_strategy,
        "held_out": held_out_clean,
        "ablation": ablation_clean,
        "branch_tree": branch_tree,
        "trajectories": cleaned_trajs,
        "actions_by_seed": actions_by_seed,
        "limitations": lims,
    }

    _write_text_atomic(json_path, json.dumps(payload, ensure_ascii=False, indent=2))
    _write_text_atomic(md_path, _render_markdown(payload))
    return payload


def snapshot_state(engine, tag="GER"):
    """Capture a comparable state snapshot dict from a running/finished Engine."""
    w = engine.w
    country = w.countries[tag]
    divisions = [
        {
            "template": d["template"],
            "province": d["province"],
            "experience": d["experience"],
            "held": dict(sorted(d["held"].items())),
        }
        for d in country.divisions
    ]
    factories = {
        "total": w.factories(tag),
        "civ": w.factories(tag, ("industrial_complex",)),
        "mil": w.factories(tag, ("arms_factory",)),
        "dock": w.factories(tag, ("dockyard",)),
    }
    return {
        "date": str(w.date),
        "done": {str(k): str(v) for k, v in sorted(country.done.items())},
        "focus": country.focus,
        "factories": factories,
        "equipment": dict(sorted(country.equipment.items())),
        "divisions": divisions,
        "wars": sorted(tuple(sorted(pair)) for pair in w.wars),
        "journal_rows": list(w.journal.rows),
        "world": w,
        "engine": engine,
    }


def _load_dossier(dossier_or_path):
    if isinstance(dossier_or_path, (str, os.PathLike)):
        with open(dossier_or_path, encoding="utf-8") as fh:
            data = json.load(fh)
    elif isinstance(dossier_or_path, Mapping):
        data = dict(dossier_or_path)
    else:
        raise TypeError("dossier_or_path must be a mapping or file path")
    if "schema" in data and data["schema"] != SCHEMA:
        raise ValueError(f"Unsupported dossier schema: {data['schema']!r}")
    if "strategy" not in data or not isinstance(data["strategy"], Mapping):
        raise ValueError("Dossier is missing a valid 'strategy' mapping")
    return data


def replay_from_dossier(dossier_or_path, seed, end, *, historical=None):
    """Reload a dossier (dict or JSON path) and replay a fresh Engine run from 1936-01-01 to `end`."""
    if isinstance(seed, bool) or not isinstance(seed, int):
        raise ValueError("seed must be an integer")
    end_date = dt.date.fromisoformat(end) if isinstance(end, str) else end
    dossier = _load_dossier(dossier_or_path)
    strategy = dict(dossier["strategy"])

    if historical is not None:
        hist = optimise.mode_of(historical)
    elif "historical" in dossier and isinstance(dossier["historical"], bool):
        hist = dossier["historical"]
    else:
        hist = optimise.mode_of(dossier.get("mode", "historical"))

    from .ai import AI
    from .engine import Engine
    from .setup import new_world
    from .world import Settings

    w = new_world(Settings(seed=seed, historical=hist, player="GER"))
    ai = AI(w)
    policy_ger = Player(ai, strategy)
    engine = Engine(w, ai, {"GER": policy_ger})
    engine.start()
    engine.run_until(end_date)
    return snapshot_state(engine, tag="GER")


def _as_snapshot(run):
    if hasattr(run, "w") and hasattr(run, "policies"):
        return snapshot_state(run)
    return run


def _describe_diff(key, val_a, val_b):
    if isinstance(val_a, Mapping) and isinstance(val_b, Mapping):
        keys_a, keys_b = set(val_a), set(val_b)
        missing = sorted(keys_a - keys_b)
        extra = sorted(keys_b - keys_a)
        changed = [k for k in sorted(keys_a & keys_b) if val_a[k] != val_b[k]]
        parts = []
        if missing:
            parts.append(f"missing_in_b={missing[:5]}")
        if extra:
            parts.append(f"extra_in_b={extra[:5]}")
        if changed:
            sample = ", ".join(f"{k}: {val_a[k]!r} != {val_b[k]!r}" for k in changed[:3])
            parts.append(f"changed=[{sample}]")
        return f"{key}: " + "; ".join(parts)
    if isinstance(val_a, list) and isinstance(val_b, list):
        first = next((i for i, (x, y) in enumerate(zip(val_a, val_b)) if x != y), None)
        if first is not None:
            return (
                f"{key}: len=({len(val_a)}, {len(val_b)}), "
                f"first diff at index {first}: {val_a[first]!r} != {val_b[first]!r}"
            )
        return f"{key}: len mismatch ({len(val_a)} != {len(val_b)})"
    return f"{key}: {val_a!r} != {val_b!r}"


def verify_replay(run_a, run_b):
    """Verify strict identity across core state snapshot fields; raise AssertionError with exact diff."""
    snap_a = _as_snapshot(run_a)
    snap_b = _as_snapshot(run_b)
    diffs = []
    for key in REPLAY_FIELDS:
        if key not in snap_a or key not in snap_b:
            diffs.append(f"{key}: missing key in {'run_a' if key not in snap_a else 'run_b'}")
            continue
        if snap_a[key] != snap_b[key]:
            diffs.append(_describe_diff(key, snap_a[key], snap_b[key]))
    if diffs:
        raise AssertionError("Replay mismatch:\n  " + "\n  ".join(diffs))
    return True
