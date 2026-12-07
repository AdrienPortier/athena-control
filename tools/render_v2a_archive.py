"""Archive V2-A (Pass 1 + Pass 2) results, render 4-panel comparison plot, and render HD video for #1 winner."""
import datetime as dt
import json
import os
import pickle
import shutil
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
from hoi.world import Settings


def render_v2a_chart(p2_eps, out_png):
    top12 = p2_eps[:12]
    fig, axes = plt.subplots(2, 2, figsize=(16, 10.4), dpi=140)
    fig.patch.set_facecolor("#faf9f5")
    fig.suptitle(
        "Athena V2-A (GER) — Bilan 120 stratégies (Pass 1) → Top 36 (Pass 2 @ 1943-06)",
        fontsize=15, fontweight="bold", color="#1e1e1c", y=0.985,
    )
    fig.text(
        0.5, 0.952,
        "Optimum estimé actuel : #1 arch_14_growth_mil_j1_clean (Croiss · Mil J1 · 0 raff. · fer de lance : Z=0,330 · 883 usines · SOV tombée 1942-07)",
        ha="center", fontsize=9.4, color="#2f5a3a", fontweight="bold",
    )

    # Panel 1: Top 12 scores Z colored by economy (Growth vs 4YP)
    ax = axes[0, 0]
    ax.set_facecolor("#ffffff")
    xs = np.arange(len(top12))
    zs = [e["z"] for e in top12]
    cols = ["#1b9e77" if e["strategy"].get("economy") == "growth" else "#d95f02" for e in top12]
    ax.bar(xs, zs, color=cols, alpha=0.88, width=0.62)
    for i, e in enumerate(top12):
        cap_tag = "+".join(k for k in ("ENG", "SOV") if k in (e.get("capitulations") or {}))
        lbl = f"{e['z']:.3f}" + (f"\n({cap_tag})" if cap_tag else "")
        ax.text(i, e["z"] + 0.008, lbl, ha="center", va="bottom", fontsize=7.8, fontweight="bold")
    ax.set_xticks(xs)
    ax.set_xticklabels([e["name"].replace("arch_", "A").replace("_growth_mil_j1_clean", "_G_MilJ1")[:18] for e in top12], rotation=28, ha="right", fontsize=8)
    ax.set_ylim(0, max(zs) + 0.08)
    ax.set_ylabel("Score Paix Victorieuse Z (1943-06)")
    ax.set_title("1. Top 12 stratégies (vert = Croissance · orange = Plan de 4 ans)", fontweight="bold", fontsize=11)
    ax.grid(axis="y", color="#e5e4df")

    # Panel 2: Casualties vs Factories scatter (Pareto view on Pass 2!)
    ax = axes[0, 1]
    ax.set_facecolor("#ffffff")
    surv = [e for e in p2_eps if e.get("survived")]
    for e in surv:
        fx = e["final_x"]
        c = "#1b9e77" if e["strategy"].get("economy") == "growth" else "#d95f02"
        sz = 120 if e["name"] == top12[0]["name"] else 48
        mk = "*" if e["name"] == top12[0]["name"] else "o"
        ax.scatter(fx["casualties_k"], fx["total_factories"], color=c, s=sz, marker=mk, alpha=0.85, edgecolor="#222", lw=0.6)
    for e in top12[:6]:
        fx = e["final_x"]
        ax.annotate(e["name"][:16], (fx["casualties_k"], fx["total_factories"]), textcoords="offset points", xytext=(5, 4), fontsize=7.8, fontweight="bold")
    ax.set_xlabel("Pertes humaines GER (milliers) — plus bas = meilleur")
    ax.set_ylabel("Usines totales à 1943-06 — plus haut = meilleur")
    ax.set_title("2. Compromis Pertes vs Puissance industrielle (aperçu Pareto)", fontweight="bold", fontsize=11)
    ax.grid(True, color="#e5e4df")

    # Panel 3: Top 12 VP progress ENG & SOV + factories
    ax = axes[1, 0]
    ax.set_facecolor("#ffffff")
    vp_eng = [100.0 * e["final_x"].get("vp_prog_eng", 0.0) for e in top12]
    vp_sov = [100.0 * e["final_x"].get("vp_prog_sov", 0.0) for e in top12]
    facs = [e["final_x"].get("total_factories", 0.0) for e in top12]
    ax.bar(xs - 0.18, vp_eng, width=0.34, color="#2b6cb0", label="VP ENG (%)")
    ax.bar(xs + 0.18, vp_sov, width=0.34, color="#c53030", label="VP SOV (%)")
    ax.set_xticks(xs)
    ax.set_xticklabels([e["name"][:16] for e in top12], rotation=28, ha="right", fontsize=8)
    ax.set_ylabel("Progression VP (%)")
    ax2 = ax.twinx()
    ax2.plot(xs, facs, color="#2f855a", marker="s", lw=2, label="Usines totales (1943-06)")
    ax2.set_ylabel("Usines totales", color="#2f855a")
    h1, l1 = ax.get_legend_handles_labels()
    h2, l2 = ax2.get_legend_handles_labels()
    ax.legend(h1 + h2, l1 + l2, fontsize=8, loc="upper right", frameon=True)
    ax.set_title("3. Avancée ENG / SOV & capacité industrielle (Top 12)", fontweight="bold", fontsize=11)
    ax.grid(axis="y", color="#e5e4df")

    # Panel 4: Casualties comparison on Top 12 (showing micro-lever impact)
    ax = axes[1, 1]
    ax.set_facecolor("#ffffff")
    deads = [e["final_x"].get("casualties_k", 0.0) for e in top12]
    exchs = [e["strategy"].get("attack_exchange_ratio", 1.0) for e in top12]
    ax.bar(xs, deads, color="#c53030", alpha=0.78, width=0.58)
    for i, (dk, ex) in enumerate(zip(deads, exchs)):
        ax.text(i, dk + 20, f"{dk:.0f}k\n(ex={ex:.1f})", ha="center", va="bottom", fontsize=7.5)
    ax.set_xticks(xs)
    ax.set_xticklabels([e["name"][:16] for e in top12], rotation=28, ha="right", fontsize=8)
    ax.set_ylim(0, max(deads) + 220)
    ax.set_ylabel("Pertes GER à 1943-06 (milliers)")
    ax.set_title("4. Pertes humaines & seuil d'échange micro (ex)", fontweight="bold", fontsize=11)
    ax.grid(axis="y", color="#e5e4df")

    plt.tight_layout(rect=[0, 0, 1, 0.94])
    fig.savefig(out_png, dpi=140, facecolor=fig.get_facecolor())
    plt.close(fig)
    print(f"Saved V2-A chart: {out_png}", flush=True)


def record_and_render_winner(winner, end_iso, seed, archive_dir):
    name = winner["name"]
    strat = winner["strategy"]
    end_date = dt.date.fromisoformat(end_iso)
    pkl_path = os.path.join(archive_dir, f"{name}_frames.pickle")
    order_json = os.path.join(archive_dir, f"{name}_focus_tech.json")
    mp4_arch = os.path.join(archive_dir, f"athena_v2a_{name}_HD_sub20Mo.mp4")
    mp4_main = os.path.join(OUTPUT, f"athena_v2a_{name}_HD_sub20Mo.mp4")

    print(f"[Record] Simulating #1 `{name}` (seed={seed}, 1936-01 -> {end_iso}, war_stride=1)...", flush=True)
    t0 = time.perf_counter()
    w = new_world(Settings(seed=seed, historical=True, player="GER"), journal=True)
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
        war_tick = war and (last is None or (w.date - last).days >= 1)
        if last is None or war_tick or w.date.day == 1:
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
        if ger.capitulated or not w.owned.get("GER"):
            break

    focuses = sorted([(str(d), n) for n, d in ger.done.items() if d.year > 1935])
    with open(order_json, "w", encoding="utf-8") as f:
        json.dump({"name": name, "focuses": focuses, "techs": techs}, f, ensure_ascii=False, indent=2)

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
        policy=dict(kind="athena_v2a_best", mode="historical", label=f"Athena V2-A ({name})"),
        aliases={t_k: (c.cosmetic or c.original_tag, c.government) for t_k, c in w.countries.items() if c.original_tag != t_k},
        region_of={p: r for r, ps in dashboard.air_regions().items() for p in ps},
        provinces=dict(w.c.provinces), land=set(geo.land), centre=dict(geo.centre),
        journal=list(w.journal.rows), ethiopia=theatre_eth,
        regions={r: (float(x), float(y)) for r, (x, y) in engine.theatre.air.centre.items()},
    )
    with open(pkl_path, "wb") as f:
        pickle.dump(rec_data, f, protocol=pickle.HIGHEST_PROTOCOL)
    print(f"[Record] Done in {time.perf_counter()-t0:.1f}s ({len(frames)} frames). Rendering 1080p (< 18.5 Mo) on 2 workers...", flush=True)

    code = (
        "import sys; sys.path.insert(0, %r); "
        "from hoi import dashboard; "
        "dashboard.video(%r, %r, seconds=140, hold=3, peace_repeat=4, fast_preview=False, workers=2, max_mb=18.5)"
    ) % (SIM_DIR, pkl_path, mp4_arch)
    subprocess.run([sys.executable, "-c", code], cwd=SIM_DIR, check=True)
    shutil.copy2(mp4_arch, mp4_main)
    if os.path.exists(pkl_path):
        os.remove(pkl_path)
    print(f"[Video] Saved {mp4_main} ({os.path.getsize(mp4_main)/1e6:.2f} Mo)", flush=True)


def main():
    if os.environ.get("PYTHONHASHSEED") != "0":
        env = dict(os.environ, PYTHONHASHSEED="0")
        sys.exit(subprocess.call([sys.executable, *sys.argv], env=env))
    archive_dir = os.path.join(OUTPUT, "archive_v2a_scalar")
    os.makedirs(archive_dir, exist_ok=True)
    prog_src = os.path.join(OUTPUT, "athena_v2_ger_progress.json")
    prog_dst = os.path.join(archive_dir, "athena_v2a_pass2_snapshot.json")
    shutil.copy2(prog_src, prog_dst)

    # Clean up temporary checkpoint cache
    ckpt_dir = os.path.join(SIM_DIR, "cache", "v2_checkpoints")
    if os.path.exists(ckpt_dir):
        shutil.rmtree(ckpt_dir, ignore_errors=True)

    with open(prog_dst, encoding="utf-8") as f:
        data = json.load(f)
    p2_eps = sorted(data["pass2"], key=lambda e: -e["z"])

    chart_arch = os.path.join(archive_dir, "athena_v2a_comparaison.png")
    chart_main = os.path.join(OUTPUT, "athena_v2a_comparaison.png")
    render_v2a_chart(p2_eps, chart_arch)
    shutil.copy2(chart_arch, chart_main)

    winner = p2_eps[0]
    record_and_render_winner(winner, end_iso="1943-06-01", seed=104729, archive_dir=archive_dir)


if __name__ == "__main__":
    main()
