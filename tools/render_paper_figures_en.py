"""Generate all three publication-grade English figures for docs/paper_outline.tex."""
import datetime as dt
import json
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np

SIM_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FIG_DIR = os.path.join(SIM_DIR, "docs", "figures")
os.makedirs(FIG_DIR, exist_ok=True)


def render_fig_v2a():
    path = os.path.join(SIM_DIR, "output", "archive_v2a_scalar", "athena_v2a_pass2_snapshot.json")
    with open(path, encoding="utf-8") as f:
        p2 = json.load(f)["pass2"]
    p2 = sorted(p2, key=lambda e: -float(e["z"]))
    top12 = p2[:12]

    fig, axes = plt.subplots(2, 2, figsize=(16, 10.2), dpi=150)
    fig.patch.set_facecolor("#faf9f5")
    fig.suptitle(
        "Athena V2-A (GER) — Multi-Fidelity Funnel Benchmark (120 Pass-1 → 36 Pass-2 at 1943-06)",
        fontsize=14.8, fontweight="bold", color="#1e1e1c", y=0.985,
    )
    fig.text(
        0.5, 0.952,
        "Top policy: #1 arch_14_growth_mil_j1_clean (Economic Growth · Mil Day-1 · Armored Spearhead: Z = 0.330 · 883 factories · SOV capitulated 1942-07)",
        ha="center", fontsize=9.6, color="#2f5a3a", fontweight="bold",
    )

    # Panel 1: Top 12 scores Z colored by economic branch
    ax = axes[0, 0]
    ax.set_facecolor("#ffffff")
    xs = np.arange(len(top12))
    cols = ["#1baf7a" if e["strategy"].get("economy") == "growth" else "#2a78d6" for e in top12]
    ax.barh(xs, [e["z"] for e in top12], color=cols, height=0.68)
    ax.set_yticks(xs)
    ax.set_yticklabels([e["name"][:28] for e in top12], fontsize=8.2)
    ax.invert_yaxis()
    ax.set_xlabel("Bolza Trajectory Score Z (1943-06)", fontsize=9)
    ax.set_title("1. Top-12 Pass-2 Policies (Green = Economic Growth, Blue = 4YP)", fontsize=10.5, fontweight="bold")
    ax.grid(axis="x", ls=":", alpha=0.5)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)

    # Panel 2: Factories vs Casualties Pareto scatter
    ax = axes[0, 1]
    ax.set_facecolor("#ffffff")
    for e in p2:
        fx = e.get("final_x") or {}
        fac = float(fx.get("total_factories", fx.get("factories", 0.0)))
        dead = float(fx.get("casualties_k", 0.0))
        eco = e["strategy"].get("economy", "ai")
        c = "#1baf7a" if eco == "growth" else "#2a78d6"
        ax.scatter(dead, fac, s=55, color=c, alpha=0.82, edgecolors="#1e1e1c", lw=0.5)
    for e in p2[:4]:
        fx = e.get("final_x") or {}
        ax.annotate(e["name"][:20], (fx.get("casualties_k", 0), fx.get("total_factories", fx.get("factories", 0))),
                    fontsize=7.5, xytext=(5, 4), textcoords="offset points")
    ax.set_xlabel("German Casualties (thousands)", fontsize=9)
    ax.set_ylabel("Total Controlled Factories (1943-06)", fontsize=9)
    ax.set_title("2. Industrial Mass vs. Casualty Trade-off (36 Pass-2 Policies)", fontsize=10.5, fontweight="bold")
    ax.grid(True, ls=":", alpha=0.5)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)

    # Panel 3: Score distribution by economic branch
    ax = axes[1, 0]
    ax.set_facecolor("#ffffff")
    g_z = [e["z"] for e in p2 if e["strategy"].get("economy") == "growth"]
    a_z = [e["z"] for e in p2 if e["strategy"].get("economy") != "growth"]
    bp = ax.boxplot([a_z, g_z], tick_labels=["Four-Year Plan (4YP)", "Economic Growth"], patch_artist=True, widths=0.45)
    for patch, col in zip(bp["boxes"], ["#2a78d6", "#1baf7a"]):
        patch.set_facecolor(col)
        patch.set_alpha(0.65)
    ax.set_ylabel("Score Z (1943-06)", fontsize=9)
    ax.set_title("3. Score Distribution by Economic Branch", fontsize=10.5, fontweight="bold")
    ax.grid(axis="y", ls=":", alpha=0.5)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)

    # Panel 4: Effect of offensive exchange ratio on casualties
    ax = axes[1, 1]
    ax.set_facecolor("#ffffff")
    ex = [float(e["strategy"].get("attack_exchange_ratio") or 1.0) for e in p2]
    de = [float((e.get("final_x") or {}).get("casualties_k", 0.0)) for e in p2]
    sp = [bool(e["strategy"].get("armor_spearhead")) for e in p2]
    ax.scatter([x for x, s in zip(ex, sp) if not s], [y for y, s in zip(de, sp) if not s],
               color="#eb6834", s=55, alpha=0.8, label="Broad infantry assaults")
    ax.scatter([x for x, s in zip(ex, sp) if s], [y for y, s in zip(de, sp) if s],
               color="#4a3aa7", s=65, marker="D", alpha=0.85, label="Armored spearhead")
    ax.set_xlabel("Offensive Exchange Ratio Threshold (attack_exchange_ratio)", fontsize=9)
    ax.set_ylabel("German Casualties (thousands)", fontsize=9)
    ax.set_title("4. Impact of Micro-Operational Casualty Levers", fontsize=10.5, fontweight="bold")
    ax.legend(frameon=False, fontsize=8.5)
    ax.grid(True, ls=":", alpha=0.5)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)

    plt.tight_layout(rect=[0.01, 0.01, 0.99, 0.94])
    out = os.path.join(FIG_DIR, "fig_v2a_comparaison.png")
    fig.savefig(out, dpi=150)
    plt.close(fig)
    print("Saved:", out)


def render_fig_v2b():
    path = os.path.join(SIM_DIR, "output", "athena_v2_ger_results.json")
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    port = data.get("cvar_portfolio", [])
    base = data.get("baseline_cvar")
    p3 = data.get("pass3_summary", [])

    fig, axes = plt.subplots(2, 2, figsize=(16, 10.2), dpi=150)
    fig.patch.set_facecolor("#faf9f5")
    fig.suptitle(
        "Athena V2-B (GER) — Multi-Seed CVaR Portfolio, Pareto Front & Horizon Calibration (1936–1944)",
        fontsize=14.8, fontweight="bold", color="#1e1e1c", y=0.985,
    )
    fig.text(
        0.5, 0.952,
        "4-Pass Funnel (80 → 30 → 16 → 20 CVaR runs on prime seeds {104729, 224737, 350377, 479909}) · α = 0.25, η = 0.30",
        ha="center", fontsize=9.6, color="#555550",
    )

    # Panel 1: Mean vs CVaR bar chart
    ax = axes[0, 0]
    ax.set_facecolor("#ffffff")
    items = list(port) + ([base] if base else [])
    names = [it["name"] for it in items]
    means = [float(it.get("mean_z", 0.0)) for it in items]
    cvars = [float(it.get("cvar_objective", it.get("cvar_z", 0.0))) for it in items]
    xs = np.arange(len(items))
    w = 0.36
    ax.bar(xs - w / 2, means, width=w, color="#2a78d6", label="Mean E[Z]")
    ax.bar(xs + w / 2, cvars, width=w, color="#1baf7a", label="Mean–CVaR J(θ)")
    ax.set_xticks(xs)
    ax.set_xticklabels(names, rotation=18, ha="right", fontsize=8.5)
    ax.set_ylabel("Objective Value", fontsize=9)
    ax.set_title("1. Out-of-Sample Multi-Seed CVaR Portfolio vs. Baseline", fontsize=10.5, fontweight="bold")
    ax.legend(frameon=False, fontsize=8.5)
    ax.grid(axis="y", ls=":", alpha=0.5)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)

    # Panel 2: Per-seed dispersion (boxplot / dots)
    ax = axes[0, 1]
    ax.set_facecolor("#ffffff")
    for idx, it in enumerate(items):
        zs = it.get("z_values") or it.get("seed_scores") or [it.get("mean_z", 0.0)]
        ax.scatter([idx] * len(zs), zs, s=55, color="#4a3aa7", alpha=0.8, zorder=3)
        ax.hlines(it.get("cvar_objective", it.get("cvar_z", 0.0)), idx - 0.25, idx + 0.25, color="#d03b3b", lw=2.4, zorder=4,
                  label="J_CVaR" if idx == 0 else None)
    ax.set_xticks(range(len(items)))
    ax.set_xticklabels(names, rotation=18, ha="right", fontsize=8.5)
    ax.set_ylabel("Per-Seed Score Z", fontsize=9)
    ax.set_title("2. Seed Dispersion & Downside Tail Filtering", fontsize=10.5, fontweight="bold")
    ax.legend(frameon=False, fontsize=8.5)
    ax.grid(axis="y", ls=":", alpha=0.5)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)

    # Panel 3: Pass-3 Pareto trade-off (Factories vs Casualties)
    ax = axes[1, 0]
    ax.set_facecolor("#ffffff")
    for e in p3:
        fx = e.get("final_x") or {}
        fac = float(fx.get("total_factories", fx.get("factories", 0.0)))
        dead = float(fx.get("casualties_k", 0.0))
        col = "#1baf7a" if e.get("peace_month") is not None else "#2a78d6"
        ax.scatter(dead, fac, s=60, color=col, alpha=0.85, edgecolors="#1e1e1c", lw=0.5)
        if e.get("name") in ("gen3_03", "gen3_04", "meta_25_space_marines", "gen3_06"):
            ax.annotate(e["name"], (dead, fac), fontsize=7.8, xytext=(5, 4), textcoords="offset points")
    ax.set_xlabel("German Casualties (thousands)", fontsize=9)
    ax.set_ylabel("Total Controlled Factories (1944-06)", fontsize=9)
    ax.set_title("3. Pass-3 Pareto Trade-off (Green = Peace Reached, Blue = Ongoing War)", fontsize=10.5, fontweight="bold")
    ax.grid(True, ls=":", alpha=0.5)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)

    # Panel 4: War-end date MAE across portfolio
    ax = axes[1, 1]
    ax.set_facecolor("#ffffff")
    maes = [float(it.get("date_mae_months") or 0.0) for it in port]
    p_names = [it["name"] for it in port]
    bars = ax.barh(range(len(port)), maes, color="#eb6834", height=0.55)
    ax.set_yticks(range(len(port)))
    ax.set_yticklabels(p_names, fontsize=8.8)
    ax.invert_yaxis()
    ax.set_xlabel("War-End Horizon Prediction MAE (months)", fontsize=9)
    ax.set_title("4. Surrogate Horizon Calibration Error (MAE_date)", fontsize=10.5, fontweight="bold")
    for b, v in zip(bars, maes):
        ax.text(v + 0.4, b.get_y() + b.get_height() / 2, f"{v:.1f} mo", va="center", fontsize=8.5)
    ax.grid(axis="x", ls=":", alpha=0.5)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)

    plt.tight_layout(rect=[0.01, 0.01, 0.99, 0.94])
    out = os.path.join(FIG_DIR, "fig_v2b_comparaison.png")
    fig.savefig(out, dpi=150)
    plt.close(fig)
    print("Saved:", out)


def render_fig_decisions():
    with open(os.path.join(SIM_DIR, "output", "gen3_04_decisions_trace.json"), encoding="utf-8") as f:
        recs = json.load(f)["records"]
    with open(os.path.join(SIM_DIR, "output", "athena_v2_ger_results.json"), encoding="utf-8") as f:
        res = json.load(f)
    strat = next(it["strategy"] for it in res["pass3_summary"] if it.get("name") == "gen3_04")

    dates = [dt.date.fromisoformat(r["date"]) for r in recs]
    at_war = [bool(r["at_war"]) for r in recs]

    ECO = [("civilian_economy", "Civilian Eco."), ("low_economic_mobilisation", "Early Mob."),
           ("partial_economic_mobilisation", "Partial Mob."), ("war_economy", "War Economy"),
           ("tot_economic_mobilisation", "Total Mob.")]
    TRD = [("free_trade", "Free Trade"), ("export_focus", "Export Focus"),
           ("limited_exports", "Limited Exp."), ("autarkic_economy", "Autarky"),
           ("closed_economy", "Closed Eco.")]
    MAN = [("volunteer_only", "Volunteer Only"), ("limited_conscription", "Limited Consc."),
           ("extensive_conscription", "Extensive Consc."), ("service_by_requirement", "Service by Req."),
           ("all_adults_serve", "All Adults Serve")]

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

    fig, axes = plt.subplots(3, 3, figsize=(20, 13), dpi=150)
    fig.patch.set_facecolor("#faf9f5")
    fig.suptitle("Athena V2-B (GER) — Grouped Decision Variables Over Time (gen3_04 · 1936–1944)", fontsize=15.5, fontweight="bold", color="#1e1e1c", y=0.985)
    fig.text(0.5, 0.958, "Recorded effective control variables u_t grouped by family (seed 0, PYTHONHASHSEED=0) · Shaded spans = active war", ha="center", fontsize=10, color="#555550")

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

    ax = axes[0, 0]
    sax(ax, "1. Economy Law")
    ax.step(dates, enc([r["economy_law"] for r in recs], ECO), where="post", color="#2a78d6", lw=2.3)
    ax.set_yticks(range(len(ECO)))
    ax.set_yticklabels([l for _, l in ECO], fontsize=8)
    ax.set_ylim(-0.3, len(ECO) - 0.5)

    ax = axes[0, 1]
    sax(ax, "2. Trade Law")
    ax.step(dates, enc([r["trade_law"] for r in recs], TRD), where="post", color="#eb6834", lw=2.3)
    ax.set_yticks(range(len(TRD)))
    ax.set_yticklabels([l for _, l in TRD], fontsize=8)
    ax.set_ylim(-0.3, len(TRD) - 0.5)

    ax = axes[0, 2]
    sax(ax, "3. Conscription Law (Occupation: Secret Police)")
    ax.step(dates, enc([r["manpower_law"] for r in recs], MAN), where="post", color="#4a3aa7", lw=2.3)
    ax.set_yticks(range(len(MAN)))
    ax.set_yticklabels([l for _, l in MAN], fontsize=8)
    ax.set_ylim(-0.3, len(MAN) - 0.5)

    ax = axes[1, 0]
    sax(ax, "4. Military Production: Ground & Armor (factories)")
    for key, lbl, col in [
        ("mil_tank", "Tanks", "#7d0d18"),
        ("mil_inf", "Infantry Eq.", "#2a78d6"),
        ("mil_art", "Artillery", "#eb6834"),
        ("mil_aa_at", "AA + AT", "#4a3aa7"),
        ("mil_sup", "Support Eq.", "#008300"),
        ("mil_mot", "Motorized", "#eda100"),
    ]:
        ax.step(dates, [r[key] for r in recs], where="post", color=col, lw=2.0, label=lbl)
    ax.legend(frameon=False, fontsize=8, loc="upper left", ncol=2)
    ax.set_ylabel("Military Factories", fontsize=8.5)

    ax = axes[1, 1]
    sax(ax, "5. Military Production: Air Force (factories)")
    ax.step(dates, [r["mil_ftr"] for r in recs], where="post", color="#2a78d6", lw=2.2, label="Fighters")
    ax.step(dates, [r["mil_cas"] for r in recs], where="post", color="#e87ba4", lw=2.2, label="Close Air Support (CAS)")
    ax.fill_between(dates, [r["mil_ftr"] for r in recs], step="post", color="#2a78d6", alpha=0.10)
    ax.fill_between(dates, [r["mil_cas"] for r in recs], step="post", color="#e87ba4", alpha=0.12)
    ax.legend(frameon=False, fontsize=8.5, loc="upper left")
    ax.set_ylabel("Military Factories", fontsize=8.5)

    ax = axes[1, 2]
    sax(ax, "6. Relative Share of Military Factories (%)")
    air_s = np.array([100.0 * (r["mil_ftr"] + r["mil_cas"]) / max(1, r["mil"]) for r in recs])
    arm_s = np.array([100.0 * (r["mil_tank"] + r["mil_mot"]) / max(1, r["mil"]) for r in recs])
    inf_s = np.array([100.0 * (r["mil_inf"] + r["mil_art"] + r["mil_sup"] + r["mil_aa_at"]) / max(1, r["mil"]) for r in recs])
    oth_s = np.maximum(0.0, 100.0 - air_s - arm_s - inf_s)
    ax.stackplot(
        dates, air_s, inf_s, arm_s, oth_s,
        labels=["Air (Fighters+CAS)", "Inf./Art./Sup./AA", "Armor & Mot.", "Other (Bombers/Nav.)"],
        colors=["#2a78d6", "#1baf7a", "#7d0d18", "#b8b6ae"], alpha=0.75,
    )
    ax.set_ylim(0, 100)
    ax.legend(frameon=False, fontsize=7.8, loc="lower left", ncol=2)

    ax = axes[2, 0]
    sax(ax, "7. Division Training Queue (divisions in training)")
    ax.step(dates, [r["training"] for r in recs], where="post", color="#eda100", lw=2.1)
    ax.fill_between(dates, [r["training"] for r in recs], step="post", color="#eda100", alpha=0.16)
    ax.set_ylabel("Divisions in Training", fontsize=8.5)

    # Panel 8: Horizontal color bars ONLY (no vertical connecting lines!)
    ax = axes[2, 1]
    sax(ax, "8. Active National Focus Branch")
    b_cols = ["#2a78d6", "#e87ba4", "#7d0d18", "#1baf7a", "#d03b3b", "#555550"]
    branches = [fcat(r["focus"]) for r in recs]
    for i in range(len(dates) - 1):
        b = branches[i]
        ax.hlines(b, dates[i], dates[i + 1], colors=b_cols[b], lw=5.5)
    ax.set_yticks([0, 1, 2, 3, 4, 5])
    ax.set_yticklabels(["Economy / 4YP", "Air Force", "Army / Armor", "Navy", "Diplo / War", "Other / Polit."], fontsize=8)
    ax.set_ylim(-0.5, 5.5)

    ax = axes[2, 2]
    ax.set_facecolor("#ffffff")
    ax.axis("off")
    ax.set_title("9. Fixed Strategic Parameters (θ of gen3_04)", fontsize=10.5, fontweight="bold", color="#1e1e1c", pad=6)
    sup_str = ", ".join(strat.get("inf_support") or [])
    lines_txt = [
        f"• Economy branch: {strat.get('economy')} (4YP) · civ_until: {strat.get('civ_until')}",
        f"• Refineries: {strat.get('refineries')} (from {strat.get('refineries_from')}) · Dockyards: {strat.get('dockyards_build')}",
        f"• Occupation: {strat.get('occupation_law')} · Intel Agency: {strat.get('create_agency')}",
        f"• Attack posture: exchange ≥ {strat.get('attack_exchange_ratio')} · ready ≥ {strat.get('min_attack_ready')}",
        f"• Armored spearhead: {strat.get('armor_spearhead')} · Paradrops: {strat.get('use_paradrops')}",
        f"• Coastal garrison: {int(100 * (strat.get('coastal_garrison_share') or 0))}% · Neutral floor: {strat.get('neutral_threat_floor')}",
        f"• Inf. support: {sup_str}",
        f"• Panzer upgrade: med={strat.get('upgrade_panzer_to_medium')}, heavy={strat.get('upgrade_panzer_to_heavy')}",
        f"• Research priorities: {strat.get('research_priorities')}",
        f"• Law policy (V2-B): {strat.get('law_priorities')} (vanilla AI fallback)",
    ]
    ax.text(
        0.02, 0.94, "\n".join(lines_txt), transform=ax.transAxes, va="top", ha="left",
        fontsize=8.5, color="#1e1e1c", linespacing=1.55,
        bbox=dict(boxstyle="round,pad=0.6", facecolor="#f4f3ee", edgecolor="#d5d3cb"),
    )

    plt.tight_layout(rect=[0.01, 0.01, 0.99, 0.948])
    out = os.path.join(FIG_DIR, "fig_gen3_04_decisions.png")
    fig.savefig(out, dpi=150)
    plt.close(fig)
    print("Saved:", out)


if __name__ == "__main__":
    render_fig_v2a()
    render_fig_v2b()
    render_fig_decisions()
