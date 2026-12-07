"""Autonomous overnight optimization & deliverable pipeline for Athena.

Stages:
  1. Day-1 full-decision tree search (24 Stage-1 + 18 Stage-2 UCB branches)
     + Stage-3 multi-seed CVaR validation (Top 3 finalists + Baseline AI on 4 prime seeds).
  2. Comparison figure: output/athena_overnight_comparaison.png
  3. Single recording pass of CVaR-winning strategy -> pickle + end screenshot + focus/tech log
  4. Chronological Markdown guide: output/guide_athena_optimal.md
  5. Separate-process Full HD (< 20 Mo, workers=2) video render: output/athena_overnight_best_HD_sub20Mo.mp4
"""
import argparse
import datetime as dt
import json
import os
import pickle
import subprocess
import sys
import time

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

SIM_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, SIM_DIR)

from hoi import animate, dashboard
from hoi.ai import AI
from hoi.engine import Engine
from hoi.player import Player
from hoi.plots import OUTPUT
from hoi.setup import new_world
from hoi.tree_search import DEFAULT_VAL_SEEDS, run_tree_search
from hoi.world import Settings


TRUNK_LABELS = {
    "trunk_4yp_mil36": "4YP · Mil J1",
    "trunk_4yp_civ36": "4YP · Civ 36",
    "trunk_growth_mil36": "Croiss · Mil J1",
    "trunk_growth_civ36": "Croiss · Civ 36",
}
TRUNK_COLORS = {
    "trunk_4yp_mil36": "#d95f02",
    "trunk_4yp_civ36": "#e7298a",
    "trunk_growth_mil36": "#1b9e77",
    "trunk_growth_civ36": "#7570b3",
}


def render_overnight_chart(results_path, out_png):
    with open(results_path, encoding="utf-8") as f:
        data = json.load(f)

    eps = data["episodes"]
    end_lbl = data.get("full_end", "1945-06-01")[:7]

    fig, axes = plt.subplots(2, 2, figsize=(16, 10.4), dpi=140)
    fig.patch.set_facecolor("#faf9f5")
    fig.suptitle(
        f"Athena (athena-control) — Campagne d'optimisation Day-1 & validation CVaR (1936 → {end_lbl})",
        fontsize=15, fontweight="bold", color="#1e1e1c", y=0.985,
    )
    fig.text(
        0.5, 0.952,
        "Objectif Bolza–CVaR : Z = 0,70·s(x_T) + 0,30·moy_guerre(s) · J_CVaR = 0,70·E[Z] + 0,30·CVaR_0,25(Z) sur 4 graines premières",
        ha="center", fontsize=9.2, color="#444440", style="italic",
    )

    # Panel 1: Score Z by strategic family (boxplot/strip + max)
    ax = axes[0, 0]
    ax.set_facecolor("#ffffff")
    tids = list(TRUNK_LABELS.keys())
    for idx, tid in enumerate(tids):
        zs = [e["z"] for e in eps if e.get("trunk_id") == tid]
        if not zs:
            continue
        jitter = np.linspace(-0.18, 0.18, len(zs)) if len(zs) > 1 else np.array([0.0])
        ax.scatter(
            np.full(len(zs), idx) + jitter, zs,
            color=TRUNK_COLORS[tid], alpha=0.82, s=46, edgecolor="#222220", lw=0.6, zorder=3,
        )
        ax.hlines(np.mean(zs), idx - 0.28, idx + 0.28, colors=TRUNK_COLORS[tid], lw=2.4, zorder=4)
        ax.text(idx, max(zs) + 0.025, f"max {max(zs):.3f}\n(n={len(zs)})", ha="center", va="bottom", fontsize=8.5, fontweight="bold")
    if data.get("baseline_cvar"):
        bz = data["baseline_cvar"]["mean_z"]
        ax.axhline(bz, color="#666660", ls="--", lw=1.3, label=f"Baseline IA (moy. 4 graines = {bz:.3f})")
        ax.legend(fontsize=8.5, loc="lower right", frameon=True)
    ax.set_xticks(range(len(tids)))
    ax.set_xticklabels([TRUNK_LABELS[t] for t in tids], fontsize=9.5, fontweight="bold")
    ax.set_ylim(0, min(1.08, max([e["z"] for e in eps] + [0.6]) + 0.14))
    ax.set_ylabel("Score Bolza Z ∈ [0, 1]")
    ax.set_title("1. Scores par famille stratégique (Stage 1 + Allocation UCB)", fontweight="bold", fontsize=11)
    ax.grid(axis="y", color="#e5e4df")

    # Panel 2: Multi-seed CVaR validation (Baseline vs Top 3)
    ax = axes[0, 1]
    ax.set_facecolor("#ffffff")
    rows = []
    if data.get("baseline_cvar"):
        rows.append(("Baseline IA", data["baseline_cvar"], "#6b7280"))
    for rank, r in enumerate(data.get("cvar_ranking", []), 1):
        lbl = f"#{rank} {r['name']}"
        col = "#2e9e4f" if rank == 1 else "#3182ce"
        rows.append((lbl, r, col))
    if rows:
        xs = np.arange(len(rows))
        means = [r["mean_z"] for _, r, _ in rows]
        cvars = [r["cvar_objective"] for _, r, _ in rows]
        cols = [c for _, _, c in rows]
        w_bar = 0.34
        ax.bar(xs - w_bar / 2, means, width=w_bar, color=cols, alpha=0.55, label="Moyenne E[Z]")
        ax.bar(xs + w_bar / 2, cvars, width=w_bar, color=cols, alpha=0.92, label="Score moyenne-CVaR (0,25)")
        for i, (_, r, _) in enumerate(rows):
            zs = r.get("z_values", [])
            if zs:
                ax.scatter(np.full(len(zs), i) + np.linspace(-0.12, 0.12, len(zs)), zs,
                           color="#111111", s=26, zorder=5)
            ax.text(i + w_bar / 2, r["cvar_objective"] + 0.018, f"{r['cvar_objective']:.3f}",
                    ha="center", va="bottom", fontsize=8.5, fontweight="bold")
        ax.set_xticks(xs)
        ax.set_xticklabels([lbl for lbl, _, _ in rows], rotation=16, ha="right", fontsize=8.5)
        ax.set_ylim(0, min(1.08, max(means + cvars + [0.6]) + 0.14))
        ax.legend(fontsize=8.5, loc="upper left", frameon=True)
    ax.set_ylabel("Score sur 4 graines premières")
    ax.set_title("2. Validation hors échantillon (4 graines : moyenne vs CVaR)", fontweight="bold", fontsize=11)
    ax.grid(axis="y", color="#e5e4df")

    # Panel 3: Top 10 branches — VP progress & MIL factories
    ax = axes[1, 0]
    ax.set_facecolor("#ffffff")
    top10 = eps[:10]
    xs = np.arange(len(top10))
    vp_eng = [100.0 * e["final_x"].get("vp_prog_eng", 0.0) for e in top10]
    vp_sov = [100.0 * e["final_x"].get("vp_prog_sov", 0.0) for e in top10]
    mil = [e["final_x"].get("mil", 0.0) for e in top10]
    ax.bar(xs - 0.18, vp_eng, width=0.34, color="#2b6cb0", label="VP ENG pris (%)")
    ax.bar(xs + 0.18, vp_sov, width=0.34, color="#c53030", label="VP SOV pris (%)")
    ax.set_xticks(xs)
    ax.set_xticklabels([e["name"].replace("trunk_", "") for e in top10], rotation=28, ha="right", fontsize=8)
    ax.set_ylabel("Progression VP (%)")
    ax2 = ax.twinx()
    ax2.plot(xs, mil, color="#2f855a", marker="s", lw=2, label="Usines militaires (fin)")
    ax2.set_ylabel("Usines militaires", color="#2f855a")
    h1, l1 = ax.get_legend_handles_labels()
    h2, l2 = ax2.get_legend_handles_labels()
    ax.legend(h1 + h2, l1 + l2, fontsize=8, loc="upper right", frameon=True)
    ax.set_title("3. Top 10 branches : avancée ENG/SOV & capacité industrielle", fontweight="bold", fontsize=11)
    ax.grid(axis="y", color="#e5e4df")

    # Panel 4: Top 10 learned ValueModel features
    ax = axes[1, 1]
    ax.set_facecolor("#ffffff")
    feats = (data.get("top_features") or [])[:10]
    if feats:
        f_names = [f["feature"] if isinstance(f, dict) else f[0] for f in feats][::-1]
        f_vals = [f["gbdt_importance"] if isinstance(f, dict) else f[1] for f in feats][::-1]
        ax.barh(range(len(f_names)), f_vals, color="#4c78a8", alpha=0.88)
        ax.set_yticks(range(len(f_names)))
        ax.set_yticklabels(f_names, fontsize=8.5)
        ax.set_xlabel("Importance relative (GBDT)")
    cv = data.get("cv_metrics") or {}
    r2_txt = (
        f"RMSE={cv.get('oof_rmse', 0):.3f} · ρ={cv.get('oof_episode_spearman', 0):+.2f}"
        if "oof_rmse" in cv
        else ""
    )
    ax.set_title(f"4. Facteurs clés prédits par V_φ(x_t, t)  ({r2_txt})", fontweight="bold", fontsize=11)
    ax.grid(axis="x", color="#e5e4df")

    plt.tight_layout(rect=[0, 0, 1, 0.94])
    fig.savefig(out_png, dpi=140, facecolor=fig.get_facecolor())
    plt.close(fig)
    print(f"Saved chart: {out_png}", flush=True)


def record_best_trajectory(results_path, pickle_path, order_json, seed=104729, war_stride=1):
    with open(results_path, encoding="utf-8") as f:
        data = json.load(f)

    best_name = data["best_name"]
    strat = data["best_strategy"]
    end_iso = data.get("full_end", "1945-06-01")
    end_date = dt.date.fromisoformat(end_iso)
    historical = data.get("mode", "historical") == "historical"

    print(f"[Record] Simulating winner `{best_name}` (seed={seed}, 1936-01 -> {end_iso}, war_stride={war_stride})...", flush=True)
    t0 = time.perf_counter()
    w = new_world(Settings(seed=seed, historical=historical, player="GER"), journal=True)
    ai = AI(w)
    engine = Engine(w, ai, {"GER": Player(ai, strat)})
    engine.start()

    geo = engine.theatre.geo
    theatre_eth = dashboard.east_africa(w, geo)
    frames, last = [], None
    ger = w.countries["GER"]
    seen_techs = set(getattr(ger, "techs", ()))
    techs = []

    while w.date < end_date:
        engine.day()
        for t_name in sorted(getattr(ger, "techs", seen_techs) - seen_techs):
            techs.append((str(w.date), t_name))
            seen_techs.add(t_name)
        war = bool(w.enemies("GER"))
        majors_down = (
            all(w.countries[t].capitulated or not w.exists(t) for t in ("ENG", "SOV"))
            and all(w.countries[e].capitulated or not w.is_major(e) for e in w.enemies("GER"))
        )
        war_tick = war and (last is None or (w.date - last).days >= max(1, int(war_stride)))
        if last is None or war_tick or w.date.day == 1 or majors_down:
            ctrl = dict(engine.theatre.ctrl)
            troops = {}
            for tag, c in w.countries.items():
                for d in c.divisions:
                    p = d.get("province")
                    if p is not None and not d.get("sea"):
                        cur = troops.get(p)
                        troops[p] = (tag, (cur[1] if cur and cur[0] == tag else 0) + 1)
            now = dashboard.state(w)
            now["air"] = dashboard.air_state(w)
            now["battles"] = dashboard.battles_state(w, "GER")
            now["armor"] = dashboard.armor_positions(w)
            now["navy"] = dashboard.naval_state(w, "GER")
            now["enemy_intel"] = dashboard.enemy_intel_state(w, "GER")
            now["ethiopia"] = w.at_war("ITA", "ETH") and dict(
                ITA=w.countries["ITA"].casualties, ETH=w.countries["ETH"].casualties
            )
            frames.append((w.date, ctrl, troops, animate.sides(w), now))
            last = w.date
            if w.date.day == 1 and w.date.month == 1:
                print(f"  sim date: {w.date}", flush=True)
        if majors_down or ger.capitulated or not w.owned.get("GER"):
            break

    focuses = sorted([(str(d), n) for n, d in ger.done.items() if d.year > 1935])
    with open(order_json, "w", encoding="utf-8") as f:
        json.dump({"name": best_name, "focuses": focuses, "techs": techs}, f, ensure_ascii=False, indent=2)

    names = animate.french_names()
    factions = {
        f.id: next(
            (animate.FACTION_NAMES[kind] for tag, kind in (("GER", "axis"), ("ENG", "allies"), ("SOV", "comintern")) if tag in f.members),
            "faction de " + names.get(f.leader, f.leader),
        )
        for f in w.factions.values()
    }
    events = [
        (r[0], animate.EVENTS[r[3]].format(names.get(r[1], r[1]), factions.get(r[4], names.get(r[4], r[4]))))
        for r in w.journal.rows if r[3] in animate.EVENTS
    ]
    rec_data = dict(
        frames=frames, events=events, end=end_date,
        policy=dict(kind="learned_value_best", mode=data["mode"], label=f"Athena V_phi ({best_name})"),
        aliases={t: (c.cosmetic or c.original_tag, c.government) for t, c in w.countries.items() if c.original_tag != t},
        region_of={p: r for r, ps in dashboard.air_regions().items() for p in ps},
        provinces=dict(w.c.provinces), land=set(geo.land), centre=dict(geo.centre),
        journal=list(w.journal.rows), ethiopia=theatre_eth,
        regions={r: (float(x), float(y)) for r, (x, y) in engine.theatre.air.centre.items()},
    )
    with open(pickle_path, "wb") as f:
        pickle.dump(rec_data, f, protocol=pickle.HIGHEST_PROTOCOL)
    print(f"[Record] Done in {time.perf_counter() - t0:.1f}s: {len(frames)} frames, {len(focuses)} focuses, {len(techs)} techs.", flush=True)


def export_overnight_guide(results_path, order_path, out_md):
    with open(results_path, encoding="utf-8") as f:
        data = json.load(f)
    with open(order_path, encoding="utf-8") as f:
        order = json.load(f)

    strat = data["best_strategy"]
    pw = strat.get("production_weights") or {}
    tot_w = sum(pw.values()) or 1.0
    b_cvar = data.get("baseline_cvar") or {}
    top_cvar = (data.get("cvar_ranking") or [{}])[0]

    eco_lbl = (
        "Priorité à la croissance économique (`growth`, sans bons MEFO)"
        if strat.get("economy") == "growth"
        else "Plan de 4 ans (`ai`, bons MEFO + saisie d'or)"
    )

    lines = [
        f"# Guide chronologique Athena — Stratégie optimale (`{data['best_name']}`)",
        "",
        f"> **Statut** : issu de la campagne d'optimisation nocturne Day-1 (`1936 -> {data['full_end']}`, `n = {len(data['episodes'])}` branches + validation CVaR sur 4 graines premières `{data.get('val_seeds')}`). Non encore validé dans `hoi4.exe`.",
        "",
        "## 1. Performance hors échantillon (4 graines premières)",
        "| Stratégie | Moyenne E[Z] | Score moyenne-CVaR (α=0,25, η=0,30) | Scores par graine |",
        "| :--- | :---: | :---: | :--- |",
    ]
    if b_cvar:
        lines.append(f"| Baseline IA (`01_baseline_ai`) | `{b_cvar['mean_z']:.4f}` | `{b_cvar['cvar_objective']:.4f}` | `{b_cvar['z_values']}` |")
    for rank, r in enumerate(data.get("cvar_ranking", []), 1):
        star = " ★" if rank == 1 else ""
        lines.append(f"| **#{rank} `{r['name']}`{star}** | `{r['mean_z']:.4f}` | **`{r['cvar_objective']:.4f}`** | `{r['z_values']}` |")

    lines += [
        "",
        "## 2. Directives macro permanentes (actives dès le 1er janvier 1936)",
        f"- **Branche économique** : {eco_lbl}",
        f"- **Construction** : usines civiles jusqu'au **`{strat.get('civ_until')}`**, **`{strat.get('refineries')}` raffineries**, **`{strat.get('dockyards_build')}` chantiers navals**.",
        f"- **Blindés** : passage `Panzer-Division` en chars moyens = **`{strat.get('upgrade_panzer_to_medium')}`**.",
        f"- **Bombardiers navals** : plafond de stock (`nav_bomber_cap`) = **`{strat.get('nav_bomber_cap')}`**.",
        f"- **Renseignement & occupation** : agence = **`{strat.get('create_agency')}`**, loi d'occupation = **`{strat.get('occupation_law')}`**.",
        f"- **Fronts & sécurité** : garnisons côtières = **`{100.0 * (strat.get('coastal_garrison_share') or 0):.0f} %`**, garde frontière neutre = **`{100.0 * (strat.get('neutral_threat_floor') or 0):.0f} %`**.",
        f"- **Calendrier URSS** : `ussr_date` = **`{strat.get('ussr_date')}`** (`None` = déclenchement IA).",
        f"- **Priorités recherche** : `{strat.get('research_priorities')}`.",
        f"- **Priorités lois** : `{strat.get('law_priorities')}`.",
        "",
        "## 3. Répartition cible des usines militaires",
        "| Équipement | Part cible |",
        "| :--- | :---: |",
    ]
    for k, v in sorted(pw.items(), key=lambda x: -x[1]):
        if v > 0:
            lines.append(f"| `{k}` | **{100.0 * v / tot_w:.1f} %** |")

    lines += ["", "## 4. Calendrier chronologique (Focus nationaux & Recherches — graine 104729)", ""]
    events = sorted([(d, "FOCUS", n) for d, n in order["focuses"]] + [(d, "TECH", n) for d, n in order["techs"]])
    cur_year = None
    for d, kind, name in events:
        yr = d[:4]
        if yr != cur_year:
            cur_year = yr
            lines += [f"### {yr}", "| Date | Type | Action |", "| :--- | :---: | :--- |"]
        badge = "**Focus terminé**" if kind == "FOCUS" else "Recherche terminée"
        lines.append(f"| `{d}` | {badge} | `{name}` |")

    with open(out_md, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    print(f"Saved guide: {out_md}", flush=True)


def render_video_subprocess(pickle_path, out_mp4, max_mb=18.5, workers=2):
    """Render Full HD (< 20 Mo) video in a fresh Python process with workers=2 to avoid Windows pagefile OOM."""
    code = (
        "import sys; sys.path.insert(0, %r); "
        "from hoi import dashboard; "
        "print('[Video] Rendering 1080p (< %s Mo) on %d workers...', flush=True); "
        "dashboard.video(%r, %r, seconds=160, hold=3, peace_repeat=4, fast_preview=False, workers=%d, max_mb=%s); "
        "print('[Video] Render complete:', %r, flush=True)"
    ) % (SIM_DIR, max_mb, workers, pickle_path, out_mp4, workers, max_mb, out_mp4)
    res = subprocess.run([sys.executable, "-c", code], cwd=SIM_DIR, check=True)
    return res.returncode


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--branches-per-trunk", type=int, default=6)
    ap.add_argument("--refine-branches", type=int, default=18)
    ap.add_argument("--full-end", default="1945-06-01")
    ap.add_argument("--seed", type=int, default=104729)
    ap.add_argument("--search-seed", type=int, default=202612)
    ap.add_argument("--skip-search", action="store_true")
    ns = ap.parse_args()

    t0 = time.perf_counter()
    results_path = os.path.join(OUTPUT, "tree_search_results.json")
    chart_png = os.path.join(OUTPUT, "athena_overnight_comparaison.png")
    pickle_path = os.path.join(OUTPUT, "athena_overnight_best_frames.pickle")
    order_json = os.path.join(OUTPUT, "athena_overnight_ordre_focus_tech.json")
    guide_md = os.path.join(OUTPUT, "guide_athena_optimal.md")
    video_mp4 = os.path.join(OUTPUT, "athena_overnight_best_HD_sub20Mo.mp4")

    if not ns.skip_search:
        run_tree_search(
            workers=ns.workers,
            branches_per_trunk=ns.branches_per_trunk,
            refine_branches=ns.refine_branches,
            full_end=ns.full_end,
            historical=True,
            seed=ns.seed,
            search_seed=ns.search_seed,
            val_seeds=DEFAULT_VAL_SEEDS,
            day1=True,
        )

    render_overnight_chart(results_path, chart_png)
    record_best_trajectory(results_path, pickle_path, order_json, seed=ns.seed, war_stride=1)
    export_overnight_guide(results_path, order_json, guide_md)
    render_video_subprocess(pickle_path, video_mp4, max_mb=18.5, workers=2)

    size_mb = os.path.getsize(video_mp4) / (1024 * 1024) if os.path.exists(video_mp4) else 0.0
    print(f"[ALL DONE] Total elapsed: {(time.perf_counter() - t0)/60.0:.1f} min | Video: {size_mb:.2f} Mo", flush=True)


if __name__ == "__main__":
    main()
