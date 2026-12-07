"""Grouped multi-curve plot of ALL recorded decision variables for gen3_04 (1936-1944)."""
import datetime as dt
import json
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np

SIM_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TRACE_PATH = os.path.join(SIM_DIR, "output", "gen3_04_decisions_trace.json")
RESULTS_PATH = os.path.join(SIM_DIR, "output", "athena_v2_ger_results.json")
OUT_PNG = os.path.join(SIM_DIR, "output", "athena_v2_gen3_04_decisions_grouped.png")

ECO = [
    ("civilian_economy", "Éco. civile"),
    ("low_economic_mobilisation", "Mob. faible"),
    ("partial_economic_mobilisation", "Mob. partielle"),
    ("war_economy", "Éco. guerre"),
    ("tot_economic_mobilisation", "Mob. totale"),
]
TRD = [
    ("free_trade", "Libre-échange"),
    ("export_focus", "Prior. export"),
    ("limited_exports", "Exp. limitées"),
    ("autarkic_economy", "Autarcie"),
    ("closed_economy", "Éco. fermée"),
]
MAN = [
    ("volunteer_only", "Volontaires"),
    ("limited_conscription", "Service court"),
    ("extensive_conscription", "Consc. étendue"),
    ("service_by_requirement", "Service oblig."),
    ("all_adults_serve", "Tous adultes"),
]


def enc(vals, lvls):
    ks = [k for k, _ in lvls]
    return [ks.index(v) if v in ks else -1 for v in vals]


def fcat(name):
    s = (name or "").lower()
    if any(k in s for k in ("year", "autark", "goring", "kdf", "autobahn", "rubber", "steel", "coal", "factory", "ford", "eco", "industr", "volksw", "reichswork")):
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


def main():
    with open(TRACE_PATH, "r", encoding="utf-8") as f:
        recs = json.load(f)["records"]
    with open(RESULTS_PATH, "r", encoding="utf-8") as f:
        res = json.load(f)
    strat = next(it["strategy"] for it in res["pass3_summary"] if it.get("name") == "gen3_04")

    dates = [dt.date.fromisoformat(r["date"]) for r in recs]
    at_war = [bool(r["at_war"]) for r in recs]

    fig, axes = plt.subplots(3, 3, figsize=(20, 13), dpi=140)
    fig.patch.set_facecolor("#faf9f5")
    fig.suptitle("Athena V2 — Variables de décision regroupées par famille (gen3_04 · GER · 1936–1944)", fontsize=15.5, fontweight="bold", color="#1e1e1c", y=0.985)
    fig.text(0.5, 0.958, "Toutes les décisions enregistrées regroupées par thème · Zones roses = guerre active", ha="center", fontsize=10, color="#555550")

    def sax(ax, title):
        ax.set_facecolor("#ffffff")
        ax.set_title(title, fontsize=10.5, fontweight="bold", color="#1e1e1c", pad=6)
        ax.grid(True, ls=":", alpha=0.45, color="#c8c6be")
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
        ax.tick_params(labelsize=8.2)
        in_w, sd = False, None
        for d, wf in zip(dates, at_war):
            if wf and not in_w:
                sd, in_w = d, True
            elif not wf and in_w:
                ax.axvspan(sd, d, color="#e34948", alpha=0.07, lw=0)
                in_w = False
        if in_w:
            ax.axvspan(sd, dates[-1], color="#e34948", alpha=0.07, lw=0)
        ax.xaxis.set_major_locator(mdates.YearLocator(2))
        ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))

    # 1. Loi d'économie
    ax = axes[0, 0]
    sax(ax, "1. Loi d'économie")
    ax.step(dates, enc([r["economy_law"] for r in recs], ECO), where="post", color="#2a78d6", lw=2.3)
    ax.set_yticks(range(len(ECO)))
    ax.set_yticklabels([l for _, l in ECO], fontsize=8)
    ax.set_ylim(-0.3, len(ECO) - 0.5)

    # 2. Loi commerciale
    ax = axes[0, 1]
    sax(ax, "2. Loi commerciale")
    ax.step(dates, enc([r["trade_law"] for r in recs], TRD), where="post", color="#eb6834", lw=2.3)
    ax.set_yticks(range(len(TRD)))
    ax.set_yticklabels([l for _, l in TRD], fontsize=8)
    ax.set_ylim(-0.3, len(TRD) - 0.5)

    # 3. Loi de conscription
    ax = axes[0, 2]
    sax(ax, "3. Loi de conscription (+ occupation : Secret Police)")
    ax.step(dates, enc([r["manpower_law"] for r in recs], MAN), where="post", color="#4a3aa7", lw=2.3)
    ax.set_yticks(range(len(MAN)))
    ax.set_yticklabels([l for _, l in MAN], fontsize=8)
    ax.set_ylim(-0.3, len(MAN) - 0.5)

    # 4. ALL Ground + Armored military allocations on one chart
    ax = axes[1, 0]
    sax(ax, "4. Allocations militaires : Terrestre & Blindés (usines)")
    for key, lbl, col in [
        ("mil_tank", "Chars", "#7d0d18"),
        ("mil_inf", "Infanterie", "#2a78d6"),
        ("mil_art", "Artillerie", "#eb6834"),
        ("mil_aa_at", "DCA + AT", "#4a3aa7"),
        ("mil_sup", "Soutien", "#008300"),
        ("mil_mot", "Camions (mot.)", "#eda100"),
    ]:
        ax.step(dates, [r[key] for r in recs], where="post", color=col, lw=2.0, label=lbl)
    ax.legend(frameon=False, fontsize=8, loc="upper left", ncol=2)
    ax.set_ylabel("Usines militaires", fontsize=8.5)

    # 5. ALL Air military allocations on one chart
    ax = axes[1, 1]
    sax(ax, "5. Allocations militaires : Aérien (usines)")
    ax.step(dates, [r["mil_ftr"] for r in recs], where="post", color="#2a78d6", lw=2.2, label="Chasseurs")
    ax.step(dates, [r["mil_cas"] for r in recs], where="post", color="#e87ba4", lw=2.2, label="Appui au sol (CAS)")
    ax.fill_between(dates, [r["mil_ftr"] for r in recs], step="post", color="#2a78d6", alpha=0.10)
    ax.fill_between(dates, [r["mil_cas"] for r in recs], step="post", color="#e87ba4", alpha=0.12)
    ax.legend(frameon=False, fontsize=8.5, loc="upper left")
    ax.set_ylabel("Usines militaires", fontsize=8.5)

    # 6. Stacked relative share of ALL military allocations
    ax = axes[1, 2]
    sax(ax, "6. Répartition relative de toutes les usines militaires (%)")
    air_s = np.array([100.0 * (r["mil_ftr"] + r["mil_cas"]) / max(1, r["mil"]) for r in recs])
    arm_s = np.array([100.0 * (r["mil_tank"] + r["mil_mot"]) / max(1, r["mil"]) for r in recs])
    inf_s = np.array([100.0 * (r["mil_inf"] + r["mil_art"] + r["mil_sup"] + r["mil_aa_at"]) / max(1, r["mil"]) for r in recs])
    oth_s = np.maximum(0.0, 100.0 - air_s - arm_s - inf_s)
    ax.stackplot(
        dates, air_s, inf_s, arm_s, oth_s,
        labels=["Aérien (Chass.+CAS)", "Inf./Art./Sout./DCA", "Blindés & Mot.", "Autres (bomb./nav.)"],
        colors=["#2a78d6", "#1baf7a", "#7d0d18", "#b8b6ae"], alpha=0.75,
    )
    ax.set_ylim(0, 100)
    ax.legend(frameon=False, fontsize=7.8, loc="lower left", ncol=2)

    # 7. Divisions in training
    ax = axes[2, 0]
    sax(ax, "7. Décision d'entraînement (divisions en formation)")
    ax.step(dates, [r["training"] for r in recs], where="post", color="#eda100", lw=2.1)
    ax.fill_between(dates, [r["training"] for r in recs], step="post", color="#eda100", alpha=0.16)
    ax.set_ylabel("Divisions en formation", fontsize=8.5)

    # 8. Active National Focus branch timeline
    ax = axes[2, 1]
    sax(ax, "8. Branche de Priorité nationale active")
    ax.step(dates, [fcat(r["focus"]) for r in recs], where="post", color="#1e1e1c", lw=1.9)
    ax.set_yticks([0, 1, 2, 3, 4, 5])
    ax.set_yticklabels(["Économie / 4YP", "Aérien", "Armée / Chars", "Marine", "Diplo / Guerre", "Autre / Polit."], fontsize=8)
    ax.set_ylim(-0.4, 5.4)

    # 9. Summary table of ALL constant strategic parameters theta
    ax = axes[2, 2]
    ax.set_facecolor("#ffffff")
    ax.axis("off")
    ax.set_title("9. Paramètres stratégiques fixes (θ de gen3_04)", fontsize=10.5, fontweight="bold", color="#1e1e1c", pad=6)
    sup_str = ", ".join(strat.get("inf_support") or [])
    lines_txt = [
        f"• Branche éco : {strat.get('economy')} (Plan 4 ans) · civ_until : {strat.get('civ_until')}",
        f"• Raffineries : {strat.get('refineries')} (dès {strat.get('refineries_from')}) · Chantiers : {strat.get('dockyards_build')}",
        f"• Occupation : {strat.get('occupation_law')} · Agence rens. : {strat.get('create_agency')}",
        f"• Posture attaque : ratio ≥ {strat.get('attack_exchange_ratio')} · prête ≥ {strat.get('min_attack_ready')}",
        f"• Fer de lance blindé : {strat.get('armor_spearhead')} · Parachutages : {strat.get('use_paradrops')}",
        f"• Garnison côtière : {int(100 * (strat.get('coastal_garrison_share') or 0))}% · Menace neutre : {strat.get('neutral_threat_floor')}",
        f"• Soutien inf. : {sup_str}",
        f"• Upgrade Panzer : moy={strat.get('upgrade_panzer_to_medium')}, lourd={strat.get('upgrade_panzer_to_heavy')}",
        f"• Priorités recherche : {strat.get('research_priorities')}",
        f"• Lois (gen3_04) : {strat.get('law_priorities')} (délégué IA vanilla)",
    ]
    ax.text(
        0.02, 0.94, "\n".join(lines_txt), transform=ax.transAxes, va="top", ha="left",
        fontsize=8.5, color="#1e1e1c", linespacing=1.55,
        bbox=dict(boxstyle="round,pad=0.6", facecolor="#f4f3ee", edgecolor="#d5d3cb"),
    )

    plt.tight_layout(rect=[0.01, 0.01, 0.99, 0.948])
    fig.savefig(OUT_PNG, dpi=140)
    plt.close(fig)
    print("Saved:", OUT_PNG)


if __name__ == "__main__":
    main()
