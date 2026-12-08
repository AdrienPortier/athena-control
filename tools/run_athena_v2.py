"""Autonomous V2 multi-fidelity runner for Athena (country-agnostic via --tag).

Runs:
  1. 4-pass checkpointed funnel (120 -> 36 -> 16 -> Portfolio Top 5 + Baseline x 4 seeds)
  2. Portfolio & Horizon-Calibration 4-panel chart: output/athena_v2_<tag>_comparaison.png
  3. Single recording pass of CVaR-winning strategy -> pickle + focus/tech log
  4. Portfolio & chronological Markdown guide: output/guide_athena_v2_<tag>.md
  5. Fresh-subprocess Full HD 1080p (< 20 Mo, workers=2) video: output/athena_v2_<tag>_best_HD_sub20Mo.mp4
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
from hoi.athena_v2 import DEFAULT_VAL_SEEDS, run_funnel_v2
from hoi.engine import Engine
from hoi.player import Player
from hoi.plots import OUTPUT
from hoi.setup import new_world
from hoi.world import Settings


def render_v2_chart(results_path, out_png):
    with open(results_path, encoding="utf-8") as f:
        data = json.load(f)

    tag = data.get("tag", "GER")
    p1 = data.get("pass1_summary", [])
    p3 = data.get("pass3_summary", [])
    port = data.get("cvar_portfolio", [])
    base = data.get("baseline_cvar")

    fig, axes = plt.subplots(2, 2, figsize=(16, 10.4), dpi=140)
    fig.patch.set_facecolor("#faf9f5")
    fig.suptitle(
        f"Athena V2 ({tag}) — Entonnoir 120 stratégies, Portefeuille par horizon & Validation CVaR",
        fontsize=15, fontweight="bold", color="#1e1e1c", y=0.985,
    )
    mae_txt = f"MAE prédiction date de paix = {data.get('portfolio_date_mae_months')} mois" if data.get("portfolio_date_mae_months") is not None else ""
    fig.text(
        0.5, 0.952,
        f"Objectif Paix Victorieuse (paix ≥ 0,85 · guerre ≤ 0,80 · incl. USA, industrie, pertes) · {mae_txt}",
        ha="center", fontsize=9.2, color="#444440", style="italic",
    )

    # Panel 1: Pass 1 screening distribution (Archetypes vs LHD)
    ax = axes[0, 0]
    ax.set_facecolor("#ffffff")
    arch_z = [e["z"] for e in p1 if e["name"].startswith("arch_")]
    lhd_z = [e["z"] for e in p1 if e["name"].startswith("lhd_")]
    p3_z = [e["z"] for e in p3]
    groups = [("Pass 1\nArchétypes", arch_z, "#d95f02"), ("Pass 1\nSobol/LHD", lhd_z, "#3182ce"), ("Pass 3\nLong Horizon", p3_z, "#2e9e4f")]
    for idx, (lbl, zs, col) in enumerate(groups):
        if not zs:
            continue
        jit = np.linspace(-0.22, 0.22, len(zs)) if len(zs) > 1 else np.array([0.0])
        ax.scatter(np.full(len(zs), idx) + jit, zs, color=col, alpha=0.75, s=36, edgecolor="#222220", lw=0.5, zorder=3)
        ax.hlines(np.mean(zs), idx - 0.28, idx + 0.28, colors=col, lw=2.4, zorder=4)
        ax.text(idx, max(zs) + 0.025, f"max {max(zs):.3f}\n(n={len(zs)})", ha="center", va="bottom", fontsize=8.5, fontweight="bold")
    ax.set_xticks(range(len(groups)))
    ax.set_xticklabels([g[0] for g in groups], fontsize=9.5, fontweight="bold")
    ax.set_ylim(0, 1.08)
    ax.set_ylabel("Score Paix Victorieuse Z ∈ [0, 1]")
    ax.set_title("1. Progression de l'entonnoir (Pass 1 criblage → Pass 3 générés)", fontweight="bold", fontsize=11)
    ax.grid(axis="y", color="#e5e4df")

    # Panel 2: Multi-seed CVaR Portfolio vs Baseline
    ax = axes[0, 1]
    ax.set_facecolor("#ffffff")
    rows = []
    if base:
        rows.append(("Baseline IA", base, "#6b7280"))
    for rank, r in enumerate(port, 1):
        col = "#2e9e4f" if rank == 1 else "#3182ce"
        rows.append((f"#{rank} {r['name'][:16]}\n[{r['niche']}]", r, col))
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
                ax.scatter(np.full(len(zs), i) + np.linspace(-0.12, 0.12, len(zs)), zs, color="#111111", s=24, zorder=5)
            ax.text(i + w_bar / 2, r["cvar_objective"] + 0.018, f"{r['cvar_objective']:.3f}", ha="center", va="bottom", fontsize=8, fontweight="bold")
        ax.set_xticks(xs)
        ax.set_xticklabels([lbl for lbl, _, _ in rows], rotation=18, ha="right", fontsize=8)
        ax.set_ylim(0, min(1.08, max(means + cvars + [0.6]) + 0.15))
        ax.legend(fontsize=8.5, loc="upper left", frameon=True)
    ax.set_ylabel("Score sur 4 graines premières")
    ax.set_title("2. Portefeuille hors échantillon (4 graines : moyenne vs CVaR)", fontweight="bold", fontsize=11)
    ax.grid(axis="y", color="#e5e4df")

    # Panel 3: Casualties vs Factories trade-off across Pass 3 + Portfolio
    ax = axes[1, 0]
    ax.set_facecolor("#ffffff")
    if port:
        xs = np.arange(len(port))
        deads = [r["mean_casualties_k"] for r in port]
        facs = [r["mean_factories"] for r in port]
        ax.bar(xs, deads, width=0.45, color="#c53030", alpha=0.78, label="Pertes moyennes (milliers)")
        ax.set_xticks(xs)
        ax.set_xticklabels([r["name"][:18] for r in port], rotation=22, ha="right", fontsize=8.5)
        ax.set_ylabel("Pertes humaines (milliers)", color="#c53030")
        ax2 = ax.twinx()
        ax2.plot(xs, facs, color="#2f855a", marker="s", lw=2.2, label="Usines finales moyennes")
        ax2.set_ylabel("Usines totales finales", color="#2f855a")
        h1, l1 = ax.get_legend_handles_labels()
        h2, l2 = ax2.get_legend_handles_labels()
        ax.legend(h1 + h2, l1 + l2, fontsize=8, loc="upper right", frameon=True)
    ax.set_title("3. Sobriété en pertes & puissance industrielle (Portefeuille 4 graines)", fontweight="bold", fontsize=11)
    ax.grid(axis="y", color="#e5e4df")

    # Panel 4: Top 10 ValueModel features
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
    r2_txt = f"RMSE={cv.get('oof_rmse', 0):.3f} · ρ={cv.get('oof_episode_spearman', 0):+.2f}" if "oof_rmse" in cv else ""
    ax.set_title(f"4. Facteurs clés prédits par V_φ(x_t, t)  ({r2_txt})", fontweight="bold", fontsize=11)
    ax.grid(axis="x", color="#e5e4df")

    plt.tight_layout(rect=[0, 0, 1, 0.94])
    fig.savefig(out_png, dpi=140, facecolor=fig.get_facecolor())
    plt.close(fig)
    print(f"Saved V2 chart: {out_png}", flush=True)


def record_best_v2(results_path, pickle_path, order_json, seed=104729, war_stride=1):
    with open(results_path, encoding="utf-8") as f:
        data = json.load(f)

    tag = data.get("tag", "GER")
    best_name = data["best_name"]
    strat = data["best_strategy"]
    end_iso = data["horizons"]["pass3"]
    end_date = dt.date.fromisoformat(end_iso)
    historical = data.get("mode", "historical") == "historical"

    print(f"[Record V2 · {tag}] Simulating winner `{best_name}` (seed={seed}, 1936-01 -> {end_iso}, war_stride={war_stride})...", flush=True)
    t0 = time.perf_counter()
    w = new_world(Settings(seed=seed, historical=historical, player=tag), journal=True)
    ai = AI(w)
    engine = Engine(w, ai, {tag: Player(ai, strat)})
    engine.start()

    geo = engine.theatre.geo
    theatre_eth = dashboard.east_africa(w, geo)
    frames, last = [], None
    me = w.countries[tag]
    seen_techs = set(getattr(me, "techs", ()))
    techs = []
    had_major_war = False

    while w.date < end_date:
        engine.day()
        for t_name in sorted(getattr(me, "techs", seen_techs) - seen_techs):
            techs.append((str(w.date), t_name))
            seen_techs.add(t_name)
        enemies = w.enemies(tag)
        war = bool(enemies)
        if any(w.is_major(e) for e in enemies):
            had_major_war = True
        if tag == "GER":
            all_req_down = all(not w.exists(t) or w.countries[t].capitulated for t in ("POL", "FRA", "ENG", "SOV"))
        else:
            all_req_down = True
        peace_won = had_major_war and not enemies and not me.capitulated and all_req_down
        war_tick = war and (last is None or (w.date - last).days >= max(1, int(war_stride)))
        if last is None or war_tick or w.date.day == 1 or peace_won:
            ctrl = dict(engine.theatre.ctrl)
            troops = {}
            for t_k, c in w.countries.items():
                for d in c.divisions:
                    p = d.get("province")
                    if p is not None and not d.get("sea"):
                        cur = troops.get(p)
                        troops[p] = (t_k, (cur[1] if cur and cur[0] == t_k else 0) + 1)
            now = dashboard.state(w)
            now["air"] = dashboard.air_state(w)
            now["battles"] = dashboard.battles_state(w, tag)
            now["armor"] = dashboard.armor_positions(w)
            now["navy"] = dashboard.naval_state(w, tag)
            now["enemy_intel"] = dashboard.enemy_intel_state(w, tag)
            now["ethiopia"] = w.at_war("ITA", "ETH") and dict(
                ITA=w.countries["ITA"].casualties, ETH=w.countries["ETH"].casualties
            )
            frames.append((w.date, ctrl, troops, animate.sides(w), now))
            last = w.date
            if w.date.day == 1 and w.date.month == 1:
                print(f"  sim date: {w.date}", flush=True)
        if peace_won or me.capitulated or not w.owned.get(tag):
            break

    focuses = sorted([(str(d), n) for n, d in me.done.items() if d.year > 1935])
    with open(order_json, "w", encoding="utf-8") as f:
        json.dump({"name": best_name, "tag": tag, "focuses": focuses, "techs": techs}, f, ensure_ascii=False, indent=2)

    names = animate.french_names()
    factions = {
        f.id: next(
            (animate.FACTION_NAMES[kind] for t_k, kind in (("GER", "axis"), ("ENG", "allies"), ("SOV", "comintern")) if t_k in f.members),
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
        policy=dict(kind="athena_v2_best", mode=data["mode"], label=f"Athena V2 ({best_name})"),
        aliases={t_k: (c.cosmetic or c.original_tag, c.government) for t_k, c in w.countries.items() if c.original_tag != t_k},
        region_of={p: r for r, ps in dashboard.air_regions().items() for p in ps},
        provinces=dict(w.c.provinces), land=set(geo.land), centre=dict(geo.centre),
        journal=list(w.journal.rows), ethiopia=theatre_eth,
        regions={r: (float(x), float(y)) for r, (x, y) in engine.theatre.air.centre.items()},
    )
    with open(pickle_path, "wb") as f:
        pickle.dump(rec_data, f, protocol=pickle.HIGHEST_PROTOCOL)
    print(f"[Record V2] Done in {time.perf_counter()-t0:.1f}s: {len(frames)} frames, {len(focuses)} focuses, {len(techs)} techs.", flush=True)


def export_v2_guide(results_path, order_path, out_md):
    with open(results_path, encoding="utf-8") as f:
        data = json.load(f)
    with open(order_path, encoding="utf-8") as f:
        order = json.load(f)

    tag = data.get("tag", "GER")
    strat = data["best_strategy"]
    pw = strat.get("production_weights") or {}
    tot_w = sum(pw.values()) or 1.0
    base = data.get("baseline_cvar")

    lines = [
        f"# Guide Athena V2 ({tag}) — Portefeuille par horizon & Championne (`{data['best_name']}`)",
        "",
        f"> **Campagne V2** : {data['counts']['pass1']} stratégies en Pass 1 → {data['counts']['pass2']} en Pass 2 → {data['counts']['pass3']} en Pass 3 → validation CVaR sur 4 graines premières `{data['val_seeds']}`. MAE prédiction date de paix : **`{data.get('portfolio_date_mae_months')}` mois**.",
        "",
        "## 1. Portefeuille hors échantillon (4 graines premières)",
        "| Stratégie | Niche | E[Z] | CVaR (0,25) | Taux paix | Pertes moy. | Usines moy. | Date prévue (MAE) |",
        "| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |",
    ]
    if base:
        lines.append(
            f"| Baseline IA | `baseline` | `{base['mean_z']:.4f}` | `{base['cvar_objective']:.4f}` | `{base['peace_rate']:.0%}` | `{base['mean_casualties_k']:.0f}k` | `{base['mean_factories']:.0f}` | `{base['predicted_peace_month']}m` ({base['date_mae_months']}m) |"
        )
    for rank, r in enumerate(data.get("cvar_portfolio", []), 1):
        star = " ★" if rank == 1 else ""
        lines.append(
            f"| **#{rank} `{r['name']}`{star}** | `{r['niche']}` | `{r['mean_z']:.4f}` | **`{r['cvar_objective']:.4f}`** | `{r['peace_rate']:.0%}` | `{r['mean_casualties_k']:.0f}k` | `{r['mean_factories']:.0f}` | `{r['predicted_peace_month']}m` ({r['date_mae_months']}m) |"
        )

    lines += [
        "",
        f"## 2. Directives complètes de la championne (`{data['best_name']}`)",
        f"- **Économie** : `{strat.get('economy')}` | **Civil jusqu'au** : `{strat.get('civ_until')}` | **Raffineries** : `{strat.get('refineries')}` | **Chantiers navals** : `{strat.get('dockyards_build')}`",
        f"- **Micro-opérationnel** : `attack_exchange_ratio = {strat.get('attack_exchange_ratio')}`, `armor_spearhead = {strat.get('armor_spearhead')}`, `min_attack_ready = {strat.get('min_attack_ready')}`",
        f"- **Occupation & renseignement** : agence = `{strat.get('create_agency')}`, loi d'occupation = `{strat.get('occupation_law')}`, garnisons côtières = `{100*(strat.get('coastal_garrison_share') or 0):.0f} %`, garde neutre = `{100*(strat.get('neutral_threat_floor') or 0):.0f} %`",
        f"- **Blindés & navals** : `upgrade_panzer_to_medium = {strat.get('upgrade_panzer_to_medium')}`, `upgrade_panzer_to_heavy = {strat.get('upgrade_panzer_to_heavy')}`, `nav_bomber_cap = {strat.get('nav_bomber_cap')}`, `ussr_date = {strat.get('ussr_date')}`",
        "",
        "## 3. Répartition cible des usines militaires",
        "| Équipement | Part cible |",
        "| :--- | :---: |",
    ]
    for k, v in sorted(pw.items(), key=lambda x: -x[1]):
        if v > 0:
            lines.append(f"| `{k}` | **{100.0 * v / tot_w:.1f} %** |")

    lines += ["", "## 4. Calendrier chronologique (Focus & Recherches — graine 104729)", ""]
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
    print(f"Saved V2 guide: {out_md}", flush=True)


def render_video_subprocess(pickle_path, out_mp4, max_mb=18.5, workers=2):
    code = (
        "import sys; sys.path.insert(0, %r); "
        "from hoi import dashboard; "
        "print('[Video V2] Rendering 1080p (< %s Mo) on %d workers...', flush=True); "
        "dashboard.video(%r, %r, seconds=160, hold=3, peace_repeat=4, fast_preview=False, workers=%d, max_mb=%s); "
        "print('[Video V2] Render complete:', %r, flush=True)"
    ) % (SIM_DIR, max_mb, workers, pickle_path, out_mp4, workers, max_mb, out_mp4)
    subprocess.run([sys.executable, "-c", code], cwd=SIM_DIR, check=True)


def main():
    if os.environ.get("PYTHONHASHSEED") != "0":
        env = dict(os.environ, PYTHONHASHSEED="0")
        sys.exit(subprocess.call([sys.executable, *sys.argv], env=env))
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", default="GER")
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--n-pass1", type=int, default=120)
    ap.add_argument("--n-keep2", type=int, default=24)
    ap.add_argument("--n-gen2", type=int, default=12)
    ap.add_argument("--n-keep3", type=int, default=10)
    ap.add_argument("--n-gen3", type=int, default=6)
    ap.add_argument("--n-val", type=int, default=5)
    ap.add_argument("--pass1-end", default="1941-01-01")
    ap.add_argument("--pass2-end", default="1943-06-01")
    ap.add_argument("--pass3-end", default="1947-01-01")
    ap.add_argument("--seed", type=int, default=104729)
    ap.add_argument("--search-seed", type=int, default=202612)
    ap.add_argument("--val-seeds", type=int, nargs="*", default=None)
    ap.add_argument("--psi", default=None, help="Path to calibrated_psi.json")
    ap.add_argument("--domain-randomize", action="store_true", help="Domain-randomize psi in Pass 4 CVaR")
    ap.add_argument("--no-video", action="store_true", help="Skip 1080p video rendering")
    ap.add_argument("--skip-search", action="store_true")
    ns = ap.parse_args()

    t0 = time.perf_counter()
    tl = ns.tag.lower()
    results_path = os.path.join(OUTPUT, f"athena_v2_{tl}_results.json")
    chart_png = os.path.join(OUTPUT, f"athena_v2_{tl}_comparaison.png")
    pickle_path = os.path.join(OUTPUT, f"athena_v2_{tl}_best_frames.pickle")
    order_json = os.path.join(OUTPUT, f"athena_v2_{tl}_ordre_focus_tech.json")
    guide_md = os.path.join(OUTPUT, f"guide_athena_v2_{tl}.md")
    video_mp4 = os.path.join(OUTPUT, f"athena_v2_{tl}_best_HD_sub20Mo.mp4")

    if not ns.skip_search:
        run_funnel_v2(
            tag=ns.tag,
            workers=ns.workers,
            n_pass1=ns.n_pass1,
            n_keep2=ns.n_keep2,
            n_gen2=ns.n_gen2,
            n_keep3=ns.n_keep3,
            n_gen3=ns.n_gen3,
            n_val_portfolio=ns.n_val,
            pass1_end=ns.pass1_end,
            pass2_end=ns.pass2_end,
            pass3_end=ns.pass3_end,
            historical=True,
            seed=ns.seed,
            search_seed=ns.search_seed,
            val_seeds=tuple(ns.val_seeds) if ns.val_seeds else DEFAULT_VAL_SEEDS,
            psi_path=ns.psi,
            domain_randomize=ns.domain_randomize,
        )

    render_v2_chart(results_path, chart_png)
    record_best_v2(results_path, pickle_path, order_json, seed=ns.seed, war_stride=1)
    export_v2_guide(results_path, order_json, guide_md)
    if not ns.no_video:
        render_video_subprocess(pickle_path, video_mp4, max_mb=18.5, workers=2)

    size_mb = os.path.getsize(video_mp4) / (1024 * 1024) if os.path.exists(video_mp4) else 0.0
    print(f"[ALL V2 DONE · {ns.tag}] Total elapsed: {(time.perf_counter() - t0)/60.0:.1f} min | Video: {size_mb:.2f} Mo", flush=True)


if __name__ == "__main__":
    main()
