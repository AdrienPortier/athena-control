"""Exhaustive decision-variable recorder and long vertical time-aligned decision sheet renderer.

Standard deliverable for every simulation (no video unless explicitly requested):
- Captures every time-varying decision variable u_t (all 4 laws, trade imports/exports,
  construction queue by building type, all 16 military production lines, active research
  slots by domain, divisions in training, hired advisors, national focus branch, intel
  agency/operatives/operations).
- Renders a tall, single-column figure whose horizontal time axis spans the entire
  document, grouping similar variables (e.g. all ground/armor/air military allocations)
  into clean multi-curve panels plus a summary table of all fixed strategy parameters theta.
"""
import collections
import datetime as dt
import json
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np

from hoi import characters

ECO_LEVELS = [
    ("civilian_economy", "Éco. civile"),
    ("low_economic_mobilisation", "Mob. faible"),
    ("partial_economic_mobilisation", "Mob. partielle"),
    ("war_economy", "Éco. guerre"),
    ("tot_economic_mobilisation", "Mob. totale"),
    ("totaler_krieg_economy", "Guerre totale"),
]
TRADE_LEVELS = [
    ("free_trade", "Libre-échange"),
    ("export_focus", "Prior. export"),
    ("limited_exports", "Exp. limitées"),
    ("autarkic_economy", "Autarcie"),
    ("closed_economy", "Éco. fermée"),
]
MAN_LEVELS = [
    ("volunteer_only", "Volontaires"),
    ("limited_conscription", "Service court"),
    ("extensive_conscription", "Consc. étendue"),
    ("service_by_requirement", "Service oblig."),
    ("all_adults_serve", "Tous adultes"),
    ("scraping_the_barrel", "Derniers hommes"),
]
EQUIP_ALL = (
    "infantry_equipment", "artillery_equipment", "support_equipment",
    "anti_air_equipment", "anti_tank_equipment", "rocket_artillery_equipment",
    "motorized_equipment", "mechanized_equipment",
    "light_tank_chassis", "medium_tank_chassis", "heavy_tank_chassis",
    "small_plane_airframe", "small_plane_cas_airframe",
    "small_plane_naval_bomber_airframe", "medium_plane_airframe",
    "large_plane_airframe", "transport_plane_equipment",
)


def _research_domain(tech_name):
    s = (tech_name or "").lower()
    if any(k in s for k in ("industr", "construct", "excavat", "synth", "oil", "rubber", "electr", "radar", "comput", "radio", "dispersed", "concentrated", "tool")):
        return "industry"
    if any(k in s for k in ("tank", "armor", "motor", "mech", "panzer", "chassis")):
        return "armor"
    if any(k in s for k in ("air", "plane", "fighter", "cas", "bomber", "engine", "range", "wing", "bomb", "cannon")):
        return "air"
    if any(k in s for k in ("infantry", "weapons", "artillery", "anti_air", "anti_tank", "support", "engineer", "recon", "logistics", "maintenance", "rocket", "paratroop", "marine", "mountain")):
        return "ground"
    return "navy_other"


def _focus_branch(name):
    s = (name or "").lower()
    if any(k in s for k in ("year", "autark", "goring", "kdf", "autobahn", "rubber", "steel", "coal", "factory", "ford", "eco", "industr", "volksw", "reichswork", "growth", "currency", "tax", "price")):
        return 0
    if any(k in s for k in ("air", "luft", "cas", "fighter", "bomber", "fallschirm", "rocket")):
        return 1
    if any(k in s for k in ("army", "panzer", "heer", "wehrmacht", "doctrine", "armor", "tank", "motor")):
        return 2
    if any(k in s for k in ("navy", "kriegsmarine", "u_boat", "plan_z", "trade_interdiction", "ship")):
        return 3
    if any(k in s for k in ("anschluss", "sudeten", "czech", "danzig", "molotov", "poland", "benelux", "weser", "yugo", "greece", "ussr", "barbarossa", "rhineland", "reassert", "alliance", "axis")):
        return 4
    return 5


def snapshot_decisions(w, tag="GER"):
    """Capture every time-varying decision variable u_t for `tag` on the current date."""
    c = w.countries[tag]
    laws = {}
    adv_tokens = characters.defs().advisors
    advisors_hired = 0
    for idea in c.ideas:
        slot = w.c.ideas.get(idea, (None,))[0]
        if slot in ("economy", "trade_laws", "mobilization_laws"):
            laws[slot] = idea
        if idea in adv_tokens:
            advisors_hired += 1

    lines = collections.Counter()
    for ln in c.lines:
        lines[ln["item"]] += ln["factories"]

    q_counts = collections.Counter(b.get("kind", "other") for b in getattr(c, "construction", ()))
    res_counts = collections.Counter(_research_domain(r.get("tech", "")) for r in getattr(c, "research", ()))

    intel_st = getattr(c, "intel", None) or {}
    agency_on = 1 if intel_st.get("agency") else 0
    operatives = len(intel_st.get("operatives", ()))
    ops_active = len(intel_st.get("operations", ()))

    rec = {
        "date": w.date.isoformat(),
        "at_war": bool(w.enemies(tag)),
        "economy_law": laws.get("economy", ""),
        "trade_law": laws.get("trade_laws", ""),
        "manpower_law": laws.get("mobilization_laws", ""),
        "occupation_law": getattr(c, "occupation_law", "") or "",
        "import_civs": int(c.eco.get("import_civs", 0)),
        "export_civs": int(c.eco.get("export_civs", 0)),
        "q_civ": int(q_counts.get("industrial_complex", 0)),
        "q_mil": int(q_counts.get("arms_factory", 0)),
        "q_ref": int(q_counts.get("synthetic_refinery", 0)),
        "q_dock": int(q_counts.get("dockyard", 0)),
        "mil_total": int(c.eco.get("mil", 0)),
        "lines": {k: int(lines.get(k, 0)) for k in EQUIP_ALL},
        "res_industry": int(res_counts.get("industry", 0)),
        "res_armor": int(res_counts.get("armor", 0)),
        "res_air": int(res_counts.get("air", 0)),
        "res_ground": int(res_counts.get("ground", 0)),
        "res_navy_other": int(res_counts.get("navy_other", 0)),
        "training": len(c.training),
        "advisors_hired": advisors_hired,
        "agency_on": agency_on,
        "operatives": operatives,
        "ops_active": ops_active,
        "focus": c.focus or "",
    }
    return rec


def _enc(vals, levels):
    keys = [k for k, _ in levels]
    return [keys.index(v) if v in keys else -1 for v in vals]


def render_decision_sheet(records, strategy, out_png, title="Fiche complète des variables de décision"):
    """Render a long vertical figure with shared horizontal time axis covering every decision variable."""
    dates = [dt.date.fromisoformat(r["date"]) for r in records]
    at_war = [bool(r["at_war"]) for r in records]

    n_panels = 11
    fig, axes = plt.subplots(
        n_panels + 1, 1, figsize=(18, 30), dpi=135,
        gridspec_kw={"height_ratios": [1.0, 1.15, 1.0, 1.15, 1.35, 1.25, 1.35, 1.15, 1.1, 1.1, 1.0, 1.35]},
    )
    fig.patch.set_facecolor("#faf9f5")
    fig.suptitle(title, fontsize=16, fontweight="bold", color="#1e1e1c", y=0.992)
    fig.text(
        0.5, 0.980,
        "Axe horizontal commun = temps simulé · Toutes les variables de décision u_t regroupées par famille · Zones roses = guerre active",
        ha="center", fontsize=10.2, color="#555550",
    )

    def sax(ax, subtitle, show_xlabel=False):
        ax.set_facecolor("#ffffff")
        ax.set_title(subtitle, fontsize=10.8, fontweight="bold", color="#1e1e1c", loc="left", pad=5)
        ax.grid(True, ls=":", alpha=0.45, color="#c8c6be")
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
        ax.tick_params(labelsize=8.5)
        ax.set_xlim(dates[0], dates[-1])
        ax.xaxis.set_major_locator(mdates.YearLocator(1))
        ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
        if not show_xlabel:
            ax.tick_params(labelbottom=False)
        in_w, sd = False, None
        for d, wf in zip(dates, at_war):
            if wf and not in_w:
                sd, in_w = d, True
            elif not wf and in_w:
                ax.axvspan(sd, d, color="#e34948", alpha=0.07, lw=0)
                in_w = False
        if in_w:
            ax.axvspan(sd, dates[-1], color="#e34948", alpha=0.07, lw=0)

    # 1. Economy law
    ax = axes[0]
    sax(ax, "1. Loi d'économie (boucle fermée bidirectionnelle)")
    ax.step(dates, _enc([r["economy_law"] for r in records], ECO_LEVELS), where="post", color="#2a78d6", lw=2.3)
    ax.set_yticks(range(len(ECO_LEVELS)))
    ax.set_yticklabels([l for _, l in ECO_LEVELS], fontsize=8)
    ax.set_ylim(-0.3, len(ECO_LEVELS) - 0.5)

    # 2. Trade law + import/export civs
    ax = axes[1]
    sax(ax, "2. Loi commerciale (gauche) & Usines civiles en imports / exports (droite)")
    ax.step(dates, _enc([r["trade_law"] for r in records], TRADE_LEVELS), where="post", color="#eb6834", lw=2.4, label="Loi commerciale")
    ax.set_yticks(range(len(TRADE_LEVELS)))
    ax.set_yticklabels([l for _, l in TRADE_LEVELS], fontsize=8)
    ax.set_ylim(-0.3, len(TRADE_LEVELS) - 0.5)
    ax2 = ax.twinx()
    ax2.step(dates, [r["import_civs"] for r in records], where="post", color="#d03b3b", lw=1.6, ls="--", label="Civ. imports")
    ax2.step(dates, [r["export_civs"] for r in records], where="post", color="#2e9e4f", lw=1.6, ls=":", label="Civ. exports")
    ax2.set_ylabel("Usines civiles (commerce)", fontsize=8.5, color="#555550")
    ax2.spines["top"].set_visible(False)
    ax2.tick_params(labelsize=8)
    ax2.legend(frameon=False, fontsize=8.2, loc="upper right")

    # 3. Conscription law (+ occupation law noted)
    ax = axes[2]
    occ_used = next((r["occupation_law"] for r in records if r.get("occupation_law")), strategy.get("occupation_law") or "défaut IA")
    sax(ax, f"3. Loi de conscription (bidirectionnelle) · Loi d'occupation : {occ_used}")
    ax.step(dates, _enc([r["manpower_law"] for r in records], MAN_LEVELS), where="post", color="#4a3aa7", lw=2.3)
    ax.set_yticks(range(len(MAN_LEVELS)))
    ax.set_yticklabels([l for _, l in MAN_LEVELS], fontsize=8)
    ax.set_ylim(-0.3, len(MAN_LEVELS) - 0.5)

    # 4. Construction queue (all building types together)
    ax = axes[3]
    sax(ax, "4. File de construction civile (chantiers actifs par type de bâtiment)")
    for key, lbl, col in [
        ("q_civ", "Usines civiles", "#2a78d6"),
        ("q_mil", "Usines militaires", "#d03b3b"),
        ("q_ref", "Raffineries synth.", "#8c564b"),
        ("q_dock", "Chantiers navals", "#1baf7a"),
    ]:
        ax.step(dates, [r[key] for r in records], where="post", color=col, lw=2.0, label=lbl)
    ax.set_ylabel("Projets en file", fontsize=8.5)
    ax.legend(frameon=False, fontsize=8.5, loc="upper right", ncol=4)

    # 5. ALL Ground military allocations
    ax = axes[4]
    sax(ax, "5. Allocations militaires — Terrestre (usines assignées par ligne)")
    for key, lbl, col in [
        ("infantry_equipment", "Infanterie", "#2a78d6"),
        ("artillery_equipment", "Artillerie", "#eb6834"),
        ("support_equipment", "Soutien", "#008300"),
        ("anti_air_equipment", "DCA", "#4a3aa7"),
        ("anti_tank_equipment", "Antichars", "#8c564b"),
        ("rocket_artillery_equipment", "Lance-roquettes", "#e87ba4"),
    ]:
        vals = [r["lines"].get(key, 0) for r in records]
        if max(vals) > 0:
            ax.step(dates, vals, where="post", color=col, lw=2.0, label=lbl)
    ax.set_ylabel("Usines mil.", fontsize=8.5)
    ax.legend(frameon=False, fontsize=8.5, loc="upper left", ncol=6)

    # 6. ALL Armor & Motorized military allocations
    ax = axes[5]
    sax(ax, "6. Allocations militaires — Blindés & Motorisés (usines assignées par ligne)")
    for key, lbl, col in [
        ("light_tank_chassis", "Chars légers", "#eda100"),
        ("medium_tank_chassis", "Chars moyens", "#7d0d18"),
        ("heavy_tank_chassis", "Chars lourds", "#1e1e1c"),
        ("motorized_equipment", "Camions (mot.)", "#1baf7a"),
        ("mechanized_equipment", "Semi-chenillés", "#2a78d6"),
    ]:
        vals = [r["lines"].get(key, 0) for r in records]
        if max(vals) > 0:
            ax.step(dates, vals, where="post", color=col, lw=2.0, label=lbl)
    ax.set_ylabel("Usines mil.", fontsize=8.5)
    ax.legend(frameon=False, fontsize=8.5, loc="upper left", ncol=5)

    # 7. ALL Air military allocations
    ax = axes[6]
    sax(ax, "7. Allocations militaires — Aérien (usines assignées par ligne)")
    for key, lbl, col in [
        ("small_plane_airframe", "Chasseurs", "#2a78d6"),
        ("small_plane_cas_airframe", "Appui au sol (CAS)", "#e87ba4"),
        ("small_plane_naval_bomber_airframe", "Bomb. navals", "#1baf7a"),
        ("medium_plane_airframe", "Bomb. moyens", "#eb6834"),
        ("large_plane_airframe", "Bomb. strat.", "#7d0d18"),
        ("transport_plane_equipment", "Transports", "#4a3aa7"),
    ]:
        vals = [r["lines"].get(key, 0) for r in records]
        if max(vals) > 0:
            ax.step(dates, vals, where="post", color=col, lw=2.1, label=lbl)
    ax.set_ylabel("Usines mil.", fontsize=8.5)
    ax.legend(frameon=False, fontsize=8.5, loc="upper left", ncol=6)

    # 8. Stacked relative share of military production (%)
    ax = axes[7]
    sax(ax, "8. Répartition relative de l'ensemble des usines militaires (%)")
    air_keys = ("small_plane_airframe", "small_plane_cas_airframe", "small_plane_naval_bomber_airframe",
                "medium_plane_airframe", "large_plane_airframe", "transport_plane_equipment")
    arm_keys = ("light_tank_chassis", "medium_tank_chassis", "heavy_tank_chassis", "motorized_equipment", "mechanized_equipment")
    gnd_keys = ("infantry_equipment", "artillery_equipment", "support_equipment", "anti_air_equipment",
                "anti_tank_equipment", "rocket_artillery_equipment")
    air_s = np.array([100.0 * sum(r["lines"].get(k, 0) for k in air_keys) / max(1, r["mil_total"]) for r in records])
    gnd_s = np.array([100.0 * sum(r["lines"].get(k, 0) for k in gnd_keys) / max(1, r["mil_total"]) for r in records])
    arm_s = np.array([100.0 * sum(r["lines"].get(k, 0) for k in arm_keys) / max(1, r["mil_total"]) for r in records])
    oth_s = np.maximum(0.0, 100.0 - air_s - gnd_s - arm_s)
    ax.stackplot(
        dates, air_s, gnd_s, arm_s, oth_s,
        labels=["Aérien", "Terrestre (Inf./Art./Sout./DCA/AT)", "Blindés & Motorisés", "Autres / Trains"],
        colors=["#2a78d6", "#1baf7a", "#7d0d18", "#b8b6ae"], alpha=0.75,
    )
    ax.set_ylim(0, 100)
    ax.set_ylabel("% usines mil.", fontsize=8.5)
    ax.legend(frameon=False, fontsize=8.5, loc="lower left", ncol=4)

    # 9. Active research slots by domain
    ax = axes[8]
    sax(ax, "9. Slots de recherche actifs par domaine")
    for key, lbl, col in [
        ("res_industry", "Industrie / Électro.", "#2a78d6"),
        ("res_ground", "Infanterie / Art. / Sout.", "#008300"),
        ("res_armor", "Blindés / Mot.", "#7d0d18"),
        ("res_air", "Aérien", "#e87ba4"),
        ("res_navy_other", "Naval / Autre", "#8c564b"),
    ]:
        ax.step(dates, [r[key] for r in records], where="post", color=col, lw=1.9, label=lbl)
    ax.set_ylabel("Slots actifs", fontsize=8.5)
    ax.legend(frameon=False, fontsize=8.5, loc="upper right", ncol=5)

    # 10. Training + Advisors + Intel operatives
    ax = axes[9]
    sax(ax, "10. Entraînement (divisions en formation), Conseillers embauchés & Agents de renseignement")
    ax.step(dates, [r["training"] for r in records], where="post", color="#eda100", lw=2.1, label="Divisions en formation")
    ax.step(dates, [r["advisors_hired"] for r in records], where="post", color="#2a78d6", lw=2.0, label="Conseillers embauchés")
    ax.step(dates, [r["operatives"] for r in records], where="post", color="#4a3aa7", lw=1.9, ls="--", label="Agents renseignement")
    ax.set_ylabel("Effectif / Nb", fontsize=8.5)
    ax.legend(frameon=False, fontsize=8.5, loc="upper left", ncol=3)

    # 11. Active National Focus branch (horizontal segments only, no vertical connecting bars)
    ax = axes[10]
    sax(ax, "11. Branche de Priorité nationale active", show_xlabel=True)
    b_cols = ["#2a78d6", "#e87ba4", "#7d0d18", "#1baf7a", "#d03b3b", "#555550"]
    branches = [_focus_branch(r["focus"]) for r in records]
    for idx_b in range(len(dates) - 1):
        b = branches[idx_b]
        ax.hlines(b, dates[idx_b], dates[idx_b + 1], colors=b_cols[b], lw=6.0)
    ax.set_yticks([0, 1, 2, 3, 4, 5])
    ax.set_yticklabels(["Économie / 4YP", "Aérien", "Armée / Chars", "Marine", "Diplo / Guerre", "Autre / Polit."], fontsize=8)
    ax.set_ylim(-0.5, 5.5)

    # 12. Fixed strategy parameters summary table
    ax = axes[11]
    ax.set_facecolor("#ffffff")
    ax.axis("off")
    ax.set_title("12. Récapitulatif de tous les paramètres stratégiques de la politique θ", fontsize=11, fontweight="bold", color="#1e1e1c", loc="left", pad=6)
    col1 = [
        f"• Économie : {strategy.get('economy')} · civ_until : {strategy.get('civ_until')}",
        f"• Raffineries : {strategy.get('refineries')} (dès {strategy.get('refineries_from')}) · Silos : {strategy.get('silos')} · Chantiers : {strategy.get('dockyards_build')}",
        f"• Commerce (boucle fermée) : paix={strategy.get('trade_law_peace')} · guerre={strategy.get('trade_law_war')} · seuil imports={strategy.get('trade_import_civ_ratio')}",
        f"• Loi éco cible : {strategy.get('economy_law_target')} (plancher mob. totale={strategy.get('tot_mob_min_manpower_k')}k)",
        f"• Conscription : plafond={strategy.get('conscription_law_cap')} · seuil={strategy.get('conscription_trigger_k')}k",
        f"• Occupation : {strategy.get('occupation_law')} · Conseillers : {strategy.get('advisor_focus')}",
        f"• Doctrines : terre={strategy.get('land_doctrine')} · air={strategy.get('air_doctrine')} · mer={strategy.get('naval_doctrine')} ({strategy.get('naval_mix')})",
    ]
    col2 = [
        f"• Tactique manœuvre/encerclement : {strategy.get('tactical_doctrine')} · Fer de lance : {strategy.get('armor_spearhead')}",
        f"• Posture d'attaque : ratio ≥ {strategy.get('attack_exchange_ratio')} · prête ≥ {strategy.get('min_attack_ready')} · Parachutages : {strategy.get('use_paradrops')}",
        f"• Garnison côtière : {strategy.get('coastal_garrison_share')} · Menace neutre : {strategy.get('neutral_threat_floor')}",
        f"• Templates : soutien={strategy.get('inf_support')} · extra={strategy.get('inf_line_extra')} · SF={strategy.get('special_forces_focus')}",
        f"• Upgrades : moy={strategy.get('upgrade_panzer_to_medium')}, lourd={strategy.get('upgrade_panzer_to_heavy')}, méca={strategy.get('upgrade_mot_to_mech')}",
        f"• Prod adaptative (déficits) : gain={strategy.get('adaptive_production_gain')} · Entraînement : cap={strategy.get('training_cap_factor')}, blindés={strategy.get('armor_training_weight')}",
        f"• Agence rens. : {strategy.get('create_agency')} · Recherche : {strategy.get('research_priorities')}",
    ]
    ax.text(0.01, 0.92, "\n".join(col1), transform=ax.transAxes, va="top", ha="left", fontsize=8.8, color="#1e1e1c", linespacing=1.55,
            bbox=dict(boxstyle="round,pad=0.6", facecolor="#f4f3ee", edgecolor="#d5d3cb"))
    ax.text(0.51, 0.92, "\n".join(col2), transform=ax.transAxes, va="top", ha="left", fontsize=8.8, color="#1e1e1c", linespacing=1.55,
            bbox=dict(boxstyle="round,pad=0.6", facecolor="#f4f3ee", edgecolor="#d5d3cb"))

    plt.tight_layout(rect=[0.01, 0.005, 0.99, 0.974])
    fig.savefig(out_png, dpi=135)
    plt.close(fig)
    return out_png
