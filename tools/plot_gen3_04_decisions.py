"""Plot 20 decision & control variables over time for the gen3_04 campaign (1936-1944)."""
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
OUT_PNG = os.path.join(SIM_DIR, "output", "athena_v2_gen3_04_20_decisions.png")

ECO_LEVELS = [
    ("civilian_economy", "Éco. civile"),
    ("low_economic_mobilisation", "Mob. faible"),
    ("partial_economic_mobilisation", "Mob. partielle"),
    ("war_economy", "Éco. de guerre"),
    ("tot_economic_mobilisation", "Mob. totale"),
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
]


def _encode_step(vals, levels):
    keys = [k for k, _ in levels]
    out = []
    for v in vals:
        out.append(keys.index(v) if v in keys else -1)
    return out


def main():
    with open(TRACE_PATH, "r", encoding="utf-8") as f:
        data = json.load(f)
    recs = data["records"]
    dates = [dt.date.fromisoformat(r["date"]) for r in recs]

    fig, axes = plt.subplots(5, 4, figsize=(20, 15.5), dpi=140, sharex=True)
    fig.patch.set_facecolor("#faf9f5")
    fig.suptitle(
        "Athena V2 — Évolution de 20 variables de décision & contrôle au cours du temps (gen3_04 · GER · 1936–1944)",
        fontsize=15.5, fontweight="bold", color="#1e1e1c", y=0.985,
    )
    fig.text(
        0.5, 0.962,
        "Trajectoire exacte de la partie gen3_04 (seed 0, PYTHONHASHSEED=0) · Zones ombrées = période de guerre active",
        ha="center", fontsize=10, color="#555550",
    )

    at_war = [bool(r["at_war"]) for r in recs]

    def style_ax(ax, title):
        ax.set_facecolor("#ffffff")
        ax.set_title(title, fontsize=9.8, fontweight="bold", color="#1e1e1c", pad=5)
        ax.grid(True, linestyle=":", alpha=0.45, color="#c8c6be")
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
        ax.tick_params(labelsize=8)
        # Shade wartime spans
        in_w, start_d = False, None
        for d, wflag in zip(dates, at_war):
            if wflag and not in_w:
                start_d, in_w = d, True
            elif not wflag and in_w:
                ax.axvspan(start_d, d, color="#e34948", alpha=0.07, lw=0)
                in_w = False
        if in_w:
            ax.axvspan(start_d, dates[-1], color="#e34948", alpha=0.07, lw=0)

    # 1. Economy law
    ax = axes[0, 0]
    style_ax(ax, "1. Loi d'économie")
    ax.step(dates, _encode_step([r["economy_law"] for r in recs], ECO_LEVELS), where="post", color="#2a78d6", lw=2.2)
    ax.set_yticks(range(len(ECO_LEVELS)))
    ax.set_yticklabels([lbl for _, lbl in ECO_LEVELS], fontsize=7.5)
    ax.set_ylim(-0.3, len(ECO_LEVELS) - 0.5)

    # 2. Trade law
    ax = axes[0, 1]
    style_ax(ax, "2. Loi commerciale")
    ax.step(dates, _encode_step([r["trade_law"] for r in recs], TRADE_LEVELS), where="post", color="#eb6834", lw=2.2)
    ax.set_yticks(range(len(TRADE_LEVELS)))
    ax.set_yticklabels([lbl for _, lbl in TRADE_LEVELS], fontsize=7.5)
    ax.set_ylim(-0.3, len(TRADE_LEVELS) - 0.5)

    # 3. Conscription law
    ax = axes[0, 2]
    style_ax(ax, "3. Loi de conscription")
    ax.step(dates, _encode_step([r["manpower_law"] for r in recs], MAN_LEVELS), where="post", color="#4a3aa7", lw=2.2)
    ax.set_yticks(range(len(MAN_LEVELS)))
    ax.set_yticklabels([lbl for _, lbl in MAN_LEVELS], fontsize=7.5)
    ax.set_ylim(-0.3, len(MAN_LEVELS) - 0.5)

    # 4. Political power
    ax = axes[0, 3]
    style_ax(ax, "4. Pouvoir politique (PP)")
    ax.plot(dates, [r["pp"] for r in recs], color="#1e1e1c", lw=1.8)
    ax.fill_between(dates, [r["pp"] for r in recs], color="#1e1e1c", alpha=0.10)

    # 5. Stability & War support
    ax = axes[1, 0]
    style_ax(ax, "5. Stabilité & Soutien de guerre (%)")
    ax.plot(dates, [100 * r["stability"] for r in recs], color="#2e9e4f", lw=1.8, label="Stabilité")
    ax.plot(dates, [100 * r["war_support"] for r in recs], color="#d03b3b", lw=1.8, label="Soutien guerre")
    ax.set_ylim(0, 105)
    ax.legend(frameon=False, fontsize=7.5, loc="lower right")

    # 6. Free manpower
    ax = axes[1, 1]
    style_ax(ax, "6. Main-d'œuvre libre (milliers)")
    ax.plot(dates, [r["manpower_k"] for r in recs], color="#4a3aa7", lw=1.9)
    ax.fill_between(dates, [r["manpower_k"] for r in recs], color="#4a3aa7", alpha=0.14)

    # 7. Civ factories & Consumer goods
    ax = axes[1, 2]
    style_ax(ax, "7. Usines civiles & Biens de conso")
    ax.plot(dates, [r["civ"] for r in recs], color="#2a78d6", lw=1.9, label="Civiles tot.")
    ax.plot(dates, [r["consumer"] for r in recs], color="#eda100", lw=1.6, ls="--", label="Biens conso")
    ax.legend(frameon=False, fontsize=7.5, loc="upper left")

    # 8. Free civilian factories available for construction (civ - consumer)
    ax = axes[1, 3]
    style_ax(ax, "8. Usines civiles libres (construction)")
    free_civ = [max(0, r["civ"] - r["consumer"]) for r in recs]
    ax.plot(dates, free_civ, color="#eb6834", lw=1.9)
    ax.fill_between(dates, free_civ, color="#eb6834", alpha=0.16)

    # 9. Military factories & Dockyards
    ax = axes[2, 0]
    style_ax(ax, "9. Usines militaires & Chantiers navals")
    ax.plot(dates, [r["mil"] for r in recs], color="#d03b3b", lw=1.9, label="Militaires")
    ax.plot(dates, [r["dock"] for r in recs], color="#1baf7a", lw=1.8, label="Chantiers")
    ax.legend(frameon=False, fontsize=7.5, loc="upper left")

    # 10. Military share of total industry (%)
    ax = axes[2, 1]
    style_ax(ax, "10. Part militaire de l'industrie (%)")
    mil_sh = [100.0 * r["mil"] / max(1, r["civ"] + r["mil"] + r["dock"]) for r in recs]
    ax.plot(dates, mil_sh, color="#d03b3b", lw=1.9)
    ax.fill_between(dates, mil_sh, color="#d03b3b", alpha=0.14)
    ax.set_ylim(0, 100)

    # 11. Air share of military factories (%)
    ax = axes[2, 2]
    style_ax(ax, "11. Part aérienne des usines mil. (%)")
    air_sh = [100.0 * (r["mil_ftr"] + r["mil_cas"]) / max(1, r["mil"]) for r in recs]
    ax.plot(dates, air_sh, color="#2a78d6", lw=1.9)
    ax.fill_between(dates, air_sh, color="#2a78d6", alpha=0.14)
    ax.set_ylim(0, 100)

    # 12. Production line: Infantry equipment
    ax = axes[2, 3]
    style_ax(ax, "12. Usines mil. : Équip. d'infanterie")
    ax.plot(dates, [r["mil_inf"] for r in recs], color="#2a78d6", lw=1.9)
    ax.fill_between(dates, [r["mil_inf"] for r in recs], color="#2a78d6", alpha=0.15)

    # 13. Production lines: Artillery & Support
    ax = axes[3, 0]
    style_ax(ax, "13. Usines mil. : Artillerie & Soutien")
    ax.plot(dates, [r["mil_art"] for r in recs], color="#eb6834", lw=1.8, label="Artillerie")
    ax.plot(dates, [r["mil_sup"] for r in recs], color="#008300", lw=1.8, label="Soutien")
    ax.legend(frameon=False, fontsize=7.5, loc="upper left")

    # 14. Production lines: AA/AT & Motorized
    ax = axes[3, 1]
    style_ax(ax, "14. Usines mil. : DCA/AT & Camions")
    ax.plot(dates, [r["mil_aa_at"] for r in recs], color="#4a3aa7", lw=1.8, label="DCA + AT")
    ax.plot(dates, [r["mil_mot"] for r in recs], color="#eda100", lw=1.8, label="Camions")
    ax.legend(frameon=False, fontsize=7.5, loc="upper left")

    # 15. Production lines: Tanks
    ax = axes[3, 2]
    style_ax(ax, "15. Usines mil. : Chars (tous types)")
    ax.plot(dates, [r["mil_tank"] for r in recs], color="#7d0d18", lw=1.9)
    ax.fill_between(dates, [r["mil_tank"] for r in recs], color="#7d0d18", alpha=0.15)

    # 16. Production lines: Fighters & CAS
    ax = axes[3, 3]
    style_ax(ax, "16. Usines mil. : Chasseurs & CAS")
    ax.plot(dates, [r["mil_ftr"] for r in recs], color="#2a78d6", lw=1.9, label="Chasseurs")
    ax.plot(dates, [r["mil_cas"] for r in recs], color="#e87ba4", lw=1.8, label="CAS")
    ax.legend(frameon=False, fontsize=7.5, loc="upper left")

    # 17. Divisions deployed & in training
    ax = axes[4, 0]
    style_ax(ax, "17. Divisions déployées & en formation")
    ax.plot(dates, [r["divs"] for r in recs], color="#4a3aa7", lw=1.9, label="Déployées")
    ax.plot(dates, [r["training"] for r in recs], color="#eda100", lw=1.6, label="En formation")
    ax.legend(frameon=False, fontsize=7.5, loc="upper left")

    # 18. Cumulative technologies completed
    ax = axes[4, 1]
    style_ax(ax, "18. Technologies recherchées (cumul)")
    ax.plot(dates, [r["techs_done"] for r in recs], color="#1baf7a", lw=2.0)
    ax.fill_between(dates, [r["techs_done"] for r in recs], color="#1baf7a", alpha=0.14)

    # 19. Fuel reserve
    ax = axes[4, 2]
    style_ax(ax, "19. Réserve de carburant (milliers)")
    ax.plot(dates, [r["fuel_k"] for r in recs], color="#2e9e4f", lw=1.9)
    ax.fill_between(dates, [r["fuel_k"] for r in recs], color="#2e9e4f", alpha=0.15)

    # 20. Fuel net balance & active enemies
    ax = axes[4, 3]
    style_ax(ax, "20. Bilan carburant/j & Nb ennemis")
    fn = [r["fuel_net"] / 1000.0 for r in recs]
    ax.axhline(0, color="#888880", lw=0.9, ls="--")
    ax.plot(dates, fn, color="#2a78d6", lw=1.6, label="Bilan carb. (k/j)")
    ax2 = ax.twinx()
    ax2.step(dates, [r["n_enemies"] for r in recs], where="post", color="#d03b3b", lw=1.4, alpha=0.85, label="Ennemis")
    ax2.tick_params(labelsize=7.5, colors="#d03b3b")
    ax2.spines["top"].set_visible(False)
    ax.legend(frameon=False, fontsize=7.2, loc="upper left")
    ax2.legend(frameon=False, fontsize=7.2, loc="upper right")

    for ax in axes[-1]:
        ax.xaxis.set_major_locator(mdates.YearLocator(2))
        ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))

    plt.tight_layout(rect=[0.01, 0.01, 0.99, 0.952])
    fig.savefig(OUT_PNG, dpi=140)
    plt.close(fig)
    print("Saved 20-panel plot:", OUT_PNG)


if __name__ == "__main__":
    main()
