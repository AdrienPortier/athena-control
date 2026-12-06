"""Export a chronological Markdown playbook from a simulated Athena strategy."""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from hoi.plots import OUTPUT


def export_guide(brief_path, order_path, out_path):
    with open(brief_path, encoding="utf-8") as f:
        brief = json.load(f)
    with open(order_path, encoding="utf-8") as f:
        order = json.load(f)

    strat = brief["best_strategy"]
    pw = strat["production_weights"]
    tot_w = sum(pw.values()) or 1.0
    lines = [
        f"# Brouillon de guide chronologique — Stratégie Athena (`{brief['best_name']}`)",
        "",
        f"> **Statut** : brouillon exploratoire issu du cycle bref (`1936 -> {brief['full_end']}`, `seed={brief['seed']}`, `Z = {brief['best_z']:.3f}` vs `0,401` baseline IA). Non validé dans `hoi4.exe`.",
        "",
        "## 1. Directives macro permanentes",
        f"- **Branche économique** : `{strat['economy']}` (*Prioritize Economic Growth* -> sortie rapide des bons MEFO).",
        f"- **Construction** : usines civiles jusqu'au **`{strat['civ_until']}`**, puis **`{strat['refineries']}` raffineries synthétiques** et bascule totale en **usines militaires**.",
        "- **Lois prioritaires** : `war_economy` dès que possible, puis `extensive_conscription`.",
        "- **Blindés** : passer `Panzer-Division` en **`medium_armor`** (Panzer III) dès que `basic_medium_tank_chassis` est débloqué.",
        "- **Priorités de recherche** : `industry` (×2,5), `armor` (×2,5), `air_equipment` (×2,0).",
        "",
        "## 2. Répartition cible des usines militaires",
        "| Équipement | Part des usines militaires |",
        "| :--- | :---: |",
    ]
    for k, v in sorted(pw.items(), key=lambda x: -x[1]):
        lines.append(f"| `{k}` | **{100.0 * v / tot_w:.1f} %** |")

    lines += ["", "## 3. Calendrier chronologique (Focus nationaux & Recherches — 1936 à 1942)", ""]
    events = sorted([(d, "FOCUS", n) for d, n in order["focuses"]] + [(d, "TECH", n) for d, n in order["techs"]])
    cur_year = None
    for d, kind, name in events:
        yr = d[:4]
        if yr != cur_year:
            cur_year = yr
            lines += [f"### {yr}", "| Date | Type | Action |", "| :--- | :---: | :--- |"]
        badge = "**Focus terminé**" if kind == "FOCUS" else "Recherche terminée"
        lines.append(f"| `{d}` | {badge} | `{name}` |")

    with open(out_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    print(f"Saved {out_path}: {len(order['focuses'])} focuses, {len(order['techs'])} techs")


if __name__ == "__main__":
    export_guide(
        os.path.join(OUTPUT, "value_learning_brief.json"),
        os.path.join(OUTPUT, "athena_optimale_ordre_focus_tech.json"),
        os.path.join(OUTPUT, "guide_brouillon_athena.md"),
    )
