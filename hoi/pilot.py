"""Compilateur de politique vers HOI4 : paquet `athena_pilot` (PLAN_BOUCLE_AUTONOME §C, lot V3-4).

Ce module GÉNÈRE un paquet de script et sait lire son journal d'exécution. Il ne lance jamais le jeu.
Cinq familles de choix sont compilées (lois, ordre de focus, déclaration de guerre à l'URSS, raffineries) ; la
production militaire n'est PAS compilée (risque principal, voir `not_compiled`). Chaque action porte une fidélité
déclarée (`exact`, `approx`) et la raison de l'approximation ; le journal du jeu permet de mesurer la fidélité réelle.

Les noms d'effets et de déclencheurs utilisés sont vérifiés contre la documentation fournie par le jeu
(`documentation/effects_documentation.md`, `triggers_documentation.md`) quand l'installation est présente.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import re
from dataclasses import dataclass, field

TAG_LOG = "ATHENAPILOT"
START = dt.date(1936, 1, 2)

LAW_KEYS = ("economy_law_target", "trade_law_peace", "conscription_law_cap")


@dataclass(frozen=True)
class PilotAction:
    id: str
    date: str                 # date ISO prévue d'exécution
    kind: str                 # law | focus | war | refinery
    body: str                 # script d'effet exécuté dans la portée du pays
    effects: tuple            # noms d'effets utilisés (pour la vérification)
    triggers: tuple = ()
    fidelity: str = "exact"   # exact | approx
    why: str = ""


def _plus(date: dt.date, days: int) -> str:
    return (date + dt.timedelta(days=days)).isoformat()


def compile_strategy(strategy: dict, tag: str = "GER", horizon: str = "1948-01-01") -> tuple[list[PilotAction], list[dict]]:
    """Renvoie (actions, non_compilé). `non_compilé` liste ce que la politique demande et que le paquet ne fait pas."""
    acts: list[PilotAction] = []
    skipped: list[dict] = []

    # lois : appliquées au début (le moteur les fait évoluer selon des seuils ; ici cible statique)
    for key in LAW_KEYS:
        v = strategy.get(key)
        if v:
            acts.append(PilotAction(
                f"law_{key}", START.isoformat(), "law", f"add_ideas = {v}", ("add_ideas",), (),
                "approx", "cible statique ; le moteur Athena applique la loi progressivement selon des seuils"))
    if strategy.get("trade_law_war"):
        skipped.append({"key": "trade_law_war", "reason": "dépend de l'entrée en guerre : règle réactive à compiler"})

    # ordre des focus : un focus toutes les 70 jours
    for i, f in enumerate(strategy.get("focus_priorities") or []):
        d = START + dt.timedelta(days=70 * i)
        acts.append(PilotAction(
            f"focus_{i:02d}_{f}", d.isoformat(), "focus",
            f"if = {{ limit = {{ NOT = {{ has_completed_focus = {f} }} }} complete_national_focus = {f} }}",
            ("complete_national_focus",), ("has_completed_focus",), "approx",
            "complétion instantanée : ignore la durée du focus et ses prérequis réels"))

    # guerre contre l'URSS
    if strategy.get("ussr_date"):
        acts.append(PilotAction(
            "war_SOV", strategy["ussr_date"], "war",
            "declare_war_on = { target = SOV type = annex_everything }", ("declare_war_on",), (), "exact",
            "la déclaration peut être refusée par le jeu si les conditions de guerre ne sont pas remplies"))

    # raffineries : N constructions, une par jour à partir de `refineries_from`
    n = strategy.get("refineries")
    if n:
        d0 = dt.date.fromisoformat(strategy.get("refineries_from") or START.isoformat())
        for k in range(int(n)):
            acts.append(PilotAction(
                f"refinery_{k:02d}", (d0 + dt.timedelta(days=k)).isoformat(), "refinery",
                "random_owned_state = { limit = { free_building_slots = { building = synthetic_refinery size > 0 include_locked = yes } } "
                "add_building_construction = { type = synthetic_refinery level = 1 instant_build = no } }",
                ("random_owned_state", "add_building_construction"), ("free_building_slots",), "approx",
                "choix de la province au hasard parmi celles ayant un emplacement libre"))

    # ce qui n'est pas compilé
    if strategy.get("production_weights") or strategy.get("production_schedule"):
        skipped.append({"key": "production_weights/production_schedule",
                        "reason": "répartition de la production non compilée : fidélité à mesurer, risque principal"})
    for key in ("research_priorities", "advisors", "advisor_focus", "tactical_doctrine", "air_share", "armor_share"):
        if strategy.get(key):
            skipped.append({"key": key, "reason": "non compilé dans cette version"})
    return acts, skipped


# -- génération du paquet ----------------------------------------------------------------


def _date_trigger(iso: str) -> str:
    d = dt.date.fromisoformat(iso) - dt.timedelta(days=1)
    return f"date > {d.year}.{d.month}.{d.day}"


def render_on_actions(actions: list[PilotAction], tag: str = "GER") -> str:
    blocks = []
    for a in actions:
        flag = f"ap_{re.sub(r'[^A-Za-z0-9_]', '_', a.id)}"
        blocks.append(
            f"\t\t\tif = {{\n\t\t\t\tlimit = {{ {_date_trigger(a.date)} NOT = {{ has_global_flag = {flag} }} }}\n"
            f"\t\t\t\tset_global_flag = {flag}\n"
            f"\t\t\t\t{a.body}\n"
            f"\t\t\t\tlog = \"{TAG_LOG}|[GetDateText]|{a.id}|executed\"\n\t\t\t}}\n")
    return ("# Généré par hoi/pilot.py : NE PAS ÉDITER À LA MAIN.\n"
            "on_actions = {\n\ton_daily = {\n\t\teffect = {\n\t\t\tif = {\n"
            f"\t\t\t\tlimit = {{ tag = {tag} }}\n" + "".join(blocks).replace("\t\t\t", "\t\t\t\t", 0) +
            "\t\t\t}\n\t\t}\n\t}\n}\n")


def write_package(actions, skipped, out_dir: str, tag: str = "GER", name: str = "athena_pilot") -> dict:
    os.makedirs(os.path.join(out_dir, "common", "on_actions"), exist_ok=True)
    with open(os.path.join(out_dir, "descriptor.mod"), "w", encoding="utf-8") as f:
        f.write(f'version="1.0"\ntags={{\n\t"Utilities"\n}}\nname="{name}"\nsupported_version="1.20.*"\n')
    with open(os.path.join(out_dir, "common", "on_actions", f"{name}.txt"), "w", encoding="utf-8") as f:
        f.write(render_on_actions(actions, tag))
    manifest = {"tag": tag, "actions": [a.__dict__ | {"effects": list(a.effects), "triggers": list(a.triggers)}
                                        for a in actions], "not_compiled": skipped}
    with open(os.path.join(out_dir, "manifest.json"), "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=1)
    return manifest


# -- vérification contre la documentation du jeu ------------------------------------------


def documented_names(doc_dir: str) -> tuple[set, set]:
    """Noms d'effets et de déclencheurs documentés par le jeu (titres « ## nom »)."""
    def heads(fn):
        path = os.path.join(doc_dir, fn)
        if not os.path.exists(path):
            return None
        with open(path, encoding="utf-8", errors="replace") as f:
            return {m.group(1) for m in re.finditer(r"^## ([A-Za-z0-9_]+)\s*$", f.read(), re.M)}
    return heads("effects_documentation.md"), heads("triggers_documentation.md")


STRUCTURAL_EFFECTS = {"if", "random_owned_state", "log", "set_global_flag"}
STRUCTURAL_TRIGGERS = {"NOT", "date", "has_global_flag", "tag"}


def check_against_docs(actions, doc_dir: str) -> list[str]:
    effects, triggers = documented_names(doc_dir)
    if effects is None or triggers is None:
        return ["documentation du jeu introuvable : vérification impossible"]
    errs = []
    for a in actions:
        for e in a.effects:
            if e not in effects and e not in STRUCTURAL_EFFECTS:
                errs.append(f"{a.id}: effet non documenté : {e}")
        for t in a.triggers:
            if t not in triggers and t not in STRUCTURAL_TRIGGERS:
                errs.append(f"{a.id}: déclencheur non documenté : {t}")
    return errs


# -- journal d'exécution et fidélité -------------------------------------------------------

_MONTHS = {m: i for i, m in enumerate(["January", "February", "March", "April", "May", "June", "July", "August",
                                       "September", "October", "November", "December"], 1)}
_LINE = re.compile(re.escape(TAG_LOG) + r"\|([^|]+)\|([^|]+)\|([^|\r\n]+)")


def parse_game_date(text: str) -> dt.date | None:
    text = text.strip()
    try:
        return dt.date.fromisoformat(text)
    except ValueError:
        pass
    m = re.search(r"(\d{1,2}) ([A-Za-z]+),? (\d{4})", text)      # « 12:00, 3 January, 1936 »
    if m and m.group(2) in _MONTHS:
        return dt.date(int(m.group(3)), _MONTHS[m.group(2)], int(m.group(1)))
    return None


def parse_log(lines) -> dict[str, dt.date]:
    """id d'action -> date d'exécution observée (première occurrence)."""
    seen: dict[str, dt.date] = {}
    for line in lines:
        m = _LINE.search(line)
        if not m:
            continue
        d = parse_game_date(m.group(1))
        if d is not None and m.group(3).strip() == "executed":
            seen.setdefault(m.group(2).strip(), d)
    return seen


def fidelity(actions, observed: dict[str, dt.date], tolerance_days: int = 7, up_to: str | None = None) -> dict:
    """Part des actions prévues (jusqu'à `up_to`) exécutées à ± `tolerance_days` jours de la date planifiée."""
    limit = dt.date.fromisoformat(up_to) if up_to else None
    due = [a for a in actions if limit is None or dt.date.fromisoformat(a.date) <= limit]
    ok, late, missing = [], [], []
    for a in due:
        d = observed.get(a.id)
        if d is None:
            missing.append(a.id)
        elif abs((d - dt.date.fromisoformat(a.date)).days) <= tolerance_days:
            ok.append(a.id)
        else:
            late.append(a.id)
    n = len(due)
    return {"n_planned": n, "n_on_time": len(ok), "n_off_time": len(late), "n_missing": len(missing),
            "fidelity": (len(ok) / n if n else float("nan")), "missing": missing, "off_time": late,
            "by_kind": {k: _share(due, ok, k) for k in sorted({a.kind for a in due})}}


def _share(due, ok, kind):
    ids = [a.id for a in due if a.kind == kind]
    return {"planned": len(ids), "on_time": sum(1 for i in ids if i in ok)}
