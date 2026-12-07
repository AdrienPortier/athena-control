"""Generate all visuals for the best Athena learned-value strategy (r4_earlier_mil_switch):
  1. output/athena_iterations_comparaison.png  (from value_learning_brief.json, instant)
  2. output/athena_optimale_1936_1943.mp4 + _fin.png  (single Engine run -> video)
  3. output/athena_arbre_focus_tech.png + .mp4        (HOI4 horizontal focus tree + research order)
"""
import argparse
import datetime as dt
import json
import os
import pickle
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from hoi import animate, dashboard, opti_visuals
from hoi.ai import AI
from hoi.engine import Engine
from hoi.player import Player
from hoi.plots import OUTPUT
from hoi.setup import new_world
from hoi.world import Settings


def render_iterations_chart(brief_path, out_png):
    """Compare all evaluated iterations up to the temporary optimum in chronological order."""
    with open(brief_path, encoding="utf-8") as f:
        data = json.load(f)

    # Restore exact chronological order: Phase 1 (01..08), then Phase 4 in UCB order (r3, then r4)
    eps = data["episodes"]
    phase1 = sorted([e for e in eps if e["name"][:2].isdigit()], key=lambda e: e["name"])
    ucb_order = {r["name"]: idx for idx, r in enumerate(data.get("short_candidates", []))}
    phase4 = sorted([e for e in eps if not e["name"][:2].isdigit()], key=lambda e: ucb_order.get(e["name"], 99))
    ordered = phase1 + phase4

    n = len(ordered)
    xs = np.arange(1, n + 1)
    def _strat_label(name, strat, idx=None):
        eco = "Croiss" if strat.get("economy") == "growth" else "4YP"
        sw = (strat.get("civ_until") or "1937-07-01")[2:7]
        pw = strat.get("production_weights")
        if not pw:
            mil = "IA"
        else:
            f_w = pw.get("small_plane_airframe", 0) + pw.get("small_plane_cas_airframe", 0)
            nav_w = pw.get("small_plane_naval_bomber_airframe", 0)
            pz_w = pw.get("medium_tank_chassis", 0)
            inf_w = pw.get("infantry_equipment", 0) + pw.get("artillery_equipment", 0)
            if nav_w >= 1.4 or (strat.get("dockyards_build") or 0) >= 12:
                mil = "Air+Mer"
            elif pz_w >= 3.0:
                mil = "Pz3+"
            elif inf_w >= 5.5:
                mil = "Inf+Art"
            elif f_w >= 6.0:
                mil = "Air++"
            else:
                mil = "Air+Pz3"
        extras = []
        if strat.get("occupation_law") == "harsh_quotas":
            extras.append("Harsh")
        elif strat.get("create_agency"):
            extras.append("Collab")
        if (strat.get("coastal_garrison_share") or 0) >= 0.12:
            extras.append("Côte")
        if strat.get("ussr_date"):
            extras.append("U" + strat["ussr_date"][2:4])
        if name.startswith("r"):
            extras.append("UCB★" if name == data.get("best_name") else "UCB")
        tail = mil + ("+" + "+".join(extras) if extras else "")
        prefix = f"{idx:02d} " if idx is not None else ""
        return f"{prefix}{eco} | {sw} | {tail}"

    short_names = [_strat_label(e["name"], e["strategy"], i + 1) for i, e in enumerate(ordered)]
    zs = [e["z"] for e in ordered]
    best_cum = np.maximum.accumulate(zs)
    vp_eng = [100.0 * e["final_x"]["vp_prog_eng"] for e in ordered]
    vp_sov = [100.0 * e["final_x"]["vp_prog_sov"] for e in ordered]
    fighters = [e["final_x"]["fighters"] / 1000.0 for e in ordered]
    cas = [e["final_x"]["cas_planes"] / 1000.0 for e in ordered]
    mil = [e["final_x"]["mil"] for e in ordered]
    core_lost = [e["final_x"]["core_provinces_lost"] for e in ordered]

    end_lbl = data.get("full_end", "1945-06-01")[:7]
    fig, axes = plt.subplots(2, 2, figsize=(16, 10.4), dpi=140)
    fig.patch.set_facecolor("#faf9f5")
    fig.suptitle(
        f"Athena (athena-control) — Comparaison des itérations jusqu'à l'optimum temporaire (1936 → {end_lbl})",
        fontsize=15, fontweight="bold", color="#1e1e1c", y=0.985,
    )
    fig.text(
        0.5, 0.952,
        "Calcul de Z (Bolza) : 0 si défaite GER · 1 si victoire/domination · sinon Z = 0,70·s(x_T) + 0,30·moy_guerre(s),  s = 0,50·P_VP + 0,25·p_mil + 0,25·p_ind",
        ha="center", fontsize=9.2, color="#444440", style="italic",
    )

    # Panel 1: Terminal score Z_n vs cumulative best max_{k<=n} Z_k
    ax = axes[0, 0]
    ax.set_facecolor("#ffffff")
    colors = ["#4c78a8" if i < len(phase1) else "#2e9e4f" for i in range(n)]
    ax.bar(xs, zs, color=colors, alpha=0.75, width=0.55, label="Score terminal Z (itération n)")
    ax.step(xs, best_cum, where="mid", color="#d03b3b", lw=2.5, marker="o", label="Meilleur score cumulé (k ≤ n)")
    ax.axhline(zs[0], color="#666660", ls="--", lw=1.2, label=f"Référence IA ({zs[0]:.3f})")
    ax.axvline(len(phase1) + 0.5, color="#8a5a00", ls=":", lw=1.5)
    ax.text(len(phase1) + 0.65, 0.57, "Phase 4\n(UCB V_φ)", fontsize=8.5, color="#8a5a00", fontweight="bold")
    for x_i, z_i in zip(xs, zs):
        ax.text(x_i, z_i + 0.015, f"{z_i:.3f}", ha="center", va="bottom", fontsize=8, fontweight="bold")
    ax.set_ylim(0, 0.64)
    ax.set_xticks(xs)
    ax.set_xticklabels(short_names, rotation=28, ha="right", fontsize=8)
    ax.set_ylabel("Score terminal pur Z ∈ [0, 1]")
    ax.set_title("1. Progression vers l'optimum (Phase 1 criblage → Phase 4 UCB)", fontweight="bold", fontsize=11)
    ax.grid(axis="y", color="#e5e4df")
    ax.legend(fontsize=8, loc="lower left", frameon=True)

    # Panel 2: VP progress on ENG & SOV + core provinces lost
    ax = axes[0, 1]
    ax.set_facecolor("#ffffff")
    w_bar = 0.35
    ax.bar(xs - w_bar / 2, vp_eng, width=w_bar, color="#2b6cb0", label="VP Royaume-Uni pris (%)")
    ax.bar(xs + w_bar / 2, vp_sov, width=w_bar, color="#c53030", label="VP URSS pris (%)")
    ax.axvline(len(phase1) + 0.5, color="#8a5a00", ls=":", lw=1.5)
    for x_i, cl in zip(xs, core_lost):
        if cl > 0:
            ax.text(x_i, max(vp_eng[x_i - 1], vp_sov[x_i - 1]) + 1.2, f"-{int(cl)} cœur",
                    ha="center", fontsize=7.5, color="#9b2c2c", fontweight="bold")
    ax.set_xlim(0.35, n + 0.65)
    ax.set_ylim(0, max(35.0, max(vp_eng + vp_sov) + 7.0))
    ax.set_xticks(xs)
    ax.set_xticklabels(short_names, rotation=28, ha="right", fontsize=8)
    ax.set_ylabel("Progression en points de victoire (%)")
    ax.set_title(f"2. Avancée réelle sur ENG / SOV à {end_lbl} (et pertes cœur GER)", fontweight="bold", fontsize=11)
    ax.grid(axis="y", color="#e5e4df")
    ax.legend(fontsize=8.5, loc="upper left", frameon=True)

    # Panel 3: Air power (Fighters + CAS) & military factories at 1943-01
    ax = axes[1, 0]
    ax.set_facecolor("#ffffff")
    ax.bar(xs - 0.18, fighters, width=0.35, color="#3182ce", label="Chasseurs (milliers)")
    ax.bar(xs + 0.18, cas, width=0.35, color="#dd6b20", label="Appui aérien CAS (milliers)")
    ax.axvline(len(phase1) + 0.5, color="#8a5a00", ls=":", lw=1.5)
    ax.set_xticks(xs)
    ax.set_xticklabels(short_names, rotation=28, ha="right", fontsize=8)
    ax.set_ylabel("Avions en stock (milliers)")
    ax2 = ax.twinx()
    ax2.plot(xs, mil, color="#2f855a", marker="s", lw=2, label="Usines militaires (axe droit)")
    ax2.set_ylabel(f"Usines militaires ({end_lbl})", color="#2f855a")
    ax.set_title(f"3. Aviation tactique & capacité industrielle à {end_lbl}", fontweight="bold", fontsize=11)
    ax.grid(axis="y", color="#e5e4df")
    h1, l1 = ax.get_legend_handles_labels()
    h2, l2 = ax2.get_legend_handles_labels()
    ax.legend(h1 + h2, l1 + l2, fontsize=8, loc="upper left", frameon=True)

    # Panel 4: Phase 3 short-horizon UCB ranking by V_phi OR top learned features when n_refine=0
    ax = axes[1, 1]
    ax.set_facecolor("#ffffff")
    sc = data.get("short_candidates") or []
    cv0, cv1 = data["cv_metrics_initial"], data["cv_metrics_final"]
    if sc:
        s_names = [_strat_label(r["name"], r["strategy"]) for r in sc]
        v_means = [r["v_mean"] for r in sc]
        v_stds = [r["v_std"] for r in sc]
        ucbs = [r["ucb"] for r in sc]
        ys = np.arange(len(sc))
        bar_cols = ["#2e9e4f" if i < 2 else "#718096" for i in range(len(sc))]
        ax.barh(ys, v_means, xerr=v_stds, color=bar_cols, alpha=0.82, height=0.55, capsize=4, label="V_hat ± σ (1941-07)")
        ax.scatter(ucbs, ys, color="#d03b3b", zorder=5, s=45, label="Score UCB = V_hat + 0,5 σ")
        ax.invert_yaxis()
        ax.set_yticks(ys)
        ax.set_yticklabels(s_names, fontsize=8.5)
        ax.set_xlim(0, 0.62)
        ax.set_xlabel("Valeur prédite par V_φ à mi-parcours (1941-07)")
        ax.set_title(
            f"4. Sélection UCB par V_φ (CV GroupKFold : ρ {cv0['oof_episode_spearman']:+.2f} → {cv1['oof_episode_spearman']:+.2f})",
            fontweight="bold", fontsize=10.5,
        )
        ax.legend(fontsize=8, loc="lower right", frameon=True)
    else:
        top_f = (data.get("top_features") or [])[:8]
        f_names = [r["feature"] for r in top_f]
        imps = [r["gbdt_importance"] for r in top_f]
        lin = [r["linear_coef"] for r in top_f]
        ys = np.arange(len(top_f))
        cols = ["#2e9e4f" if c >= 0 else "#c53030" for c in lin]
        ax.barh(ys, imps, color=cols, alpha=0.85, height=0.55)
        ax.invert_yaxis()
        ax.set_yticks(ys)
        ax.set_yticklabels(f_names, fontsize=8.5)
        ax.set_xlabel("Importance GBDT (vert = effet linéaire +, rouge = -)")
        ax.set_title(
            f"4. Variables apprises par V_φ (CV GroupKFold : RMSE={cv1['oof_rmse']:.3f}, ρ={cv1['oof_episode_spearman']:+.2f})",
            fontweight="bold", fontsize=10.0,
        )
    ax.grid(axis="x", color="#e5e4df")

    plt.tight_layout(rect=[0, 0, 1, 0.935])
    fig.savefig(out_png, dpi=150)
    plt.close(fig)
    print(f"Saved iterations chart: {out_png}", flush=True)


def run_best_video_and_tree(brief_path, fast_preview=True, war_stride=3, keep_pickle=False, seconds=140):
    """Single Engine pass for best strategy -> dashboard video."""
    with open(brief_path, encoding="utf-8") as f:
        data = json.load(f)

    best_name = data["best_name"]
    strategy = data["best_strategy"]
    end = dt.date.fromisoformat(data["full_end"])
    seed = int(data["seed"])
    historical = data["mode"] == "historical"

    w = new_world(Settings(seed=seed, historical=historical, player="GER"), journal=True)
    ai = AI(w)
    policy = Player(ai, strategy)
    engine = Engine(w, ai, {"GER": policy})
    engine.start()

    # Reuse dashboard recording structures in a single simulation pass
    geo = engine.theatre.geo
    theatre_eth = dashboard.east_africa(w, geo)
    frames, last = [], None
    ger = w.countries["GER"]
    seen_techs = set(getattr(ger, "techs", ()))
    techs = []

    print(f"[Sim] Running {best_name} once up to {end} (seed={seed})...", flush=True)
    while w.date < end:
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
        if majors_down:
            break

    focuses = sorted([(str(d), n) for n, d in ger.done.items() if d.year > 1935])
    print(f"[Sim] Done at {w.date}: {len(frames)} frames, {len(focuses)} focuses, {len(techs)} techs.", flush=True)

    # Save chronological focus & research log JSON for inspection
    order_path = os.path.join(OUTPUT, "athena_optimale_ordre_focus_tech.json")
    with open(order_path, "w", encoding="utf-8") as f:
        json.dump({"name": best_name, "focuses": focuses, "techs": techs}, f, ensure_ascii=False, indent=2)

    # 2. Render dashboard video & remove temporary pickle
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
        frames=frames, events=events, end=end,
        policy=dict(kind="learned_value_best", mode=data["mode"], label=f"Athena V_phi ({best_name})"),
        aliases={t: (c.cosmetic or c.original_tag, c.government) for t, c in w.countries.items() if c.original_tag != t},
        region_of={p: r for r, ps in dashboard.air_regions().items() for p in ps},
        provinces=dict(w.c.provinces), land=set(geo.land), centre=dict(geo.centre),
        journal=list(w.journal.rows), ethiopia=theatre_eth,
        regions={r: (float(x), float(y)) for r, (x, y) in engine.theatre.air.centre.items()},
    )
    tmp_pkl = os.path.join(OUTPUT, "athena_optimale_1936_1943.pickle")
    mp4_path = os.path.join(OUTPUT, "athena_optimale_1936_1943.mp4")
    with open(tmp_pkl, "wb") as f:
        pickle.dump(rec_data, f, protocol=pickle.HIGHEST_PROTOCOL)
    try:
        dashboard.video(tmp_pkl, mp4_path, seconds=seconds, hold=3, peace_repeat=4, fast_preview=fast_preview, max_mb=9.5 if fast_preview else None)
    finally:
        if not keep_pickle and os.path.exists(tmp_pkl):
            os.remove(tmp_pkl)
    print(f"[Video] Saved {mp4_path} ({os.path.getsize(mp4_path) / 1e6:.1f} MB)", flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--brief", default=os.path.join(OUTPUT, "value_learning_brief.json"))
    ap.add_argument("--chart-only", action="store_true")
    ap.add_argument("--hq", action="store_true", help="Full HD 1080p day-by-day wartime render")
    ap.add_argument("--keep-pickle", action="store_true", help="Keep recorded pickle for instant re-renders")
    ns = ap.parse_args()
    render_iterations_chart(ns.brief, os.path.join(OUTPUT, "athena_iterations_comparaison.png"))
    if not ns.chart_only:
        run_best_video_and_tree(
            ns.brief,
            fast_preview=not ns.hq,
            war_stride=1 if ns.hq else 3,
            keep_pickle=ns.keep_pickle,
            seconds=160 if ns.hq else 140,
        )
