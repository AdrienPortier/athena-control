"""Diagnostic figures for the v1 continuous checkpointed tree (paper, English labels).

Inputs
  docs/engine_evolution/continuous_tree_ger_results.json   (beam history + held-out CVaR replay)
  docs/engine_evolution/continuous_tree_v1_nodes.json      (every phase-1..3 node, rebuilt from checkpoints)
  docs/engine_evolution/continuous_tree_v1_replay.json     (best path replayed with nominal psi on 4 seeds)
  output/athena_v2_ger_results.json                        (V2-C pass-3 in-sample vs held-out portfolio)

Outputs (docs/figures/)
  tree_v1_actual.png         the tree as it was actually grown (all 66 segments)
  tree_v1_overfitting.png    in-sample (search seed) vs held-out score
  heldout_seed_scores.png    per-seed held-out scores, paired differences vs the AI baseline
"""
import json
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.colors import LinearSegmentedColormap, Normalize
from matplotlib.lines import Line2D

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EVO = os.path.join(ROOT, "docs", "engine_evolution")
FIG = os.path.join(ROOT, "docs", "figures")

INK, INK2, GRID = "#191919", "#666666", "#e6e6e6"
BLUE, ORANGE, AQUA, YELLOW = "#257de0", "#f47230", "#00b894", "#f2a600"
CRIT = "#dc3c3d"
SEQ = LinearSegmentedColormap.from_list("blue_seq", ["#cce3fd", "#84b9f3", "#338ced", "#1b64be", "#0e3d7e"])

plt.rcParams.update({
    "font.size": 9, "axes.edgecolor": INK2, "axes.labelcolor": INK, "xtick.color": INK2, "ytick.color": INK2,
    "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.6,
    "legend.frameon": False, "savefig.dpi": 220,
})

PHASE_END = ["1938-01", "1939-09", "1941-06", "1944-06"]


def _load(p):
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def _parent(nid):
    i = nid.rfind("_p")
    return nid[:i] if i > 0 else "root"


def tree_figure(res, nodes):
    by_id = {n["id"]: n for n in nodes}
    beam_ids = {b["node_id"] for h in res["phase_history"] for b in h["beam"]}
    # phase-4 leaves: only the beam survivors were logged; the other 9 children are known not to have survived
    p3_beam = [b["node_id"] for b in res["phase_history"][2]["beam"]]
    for h_b in res["phase_history"][3]["beam"]:
        by_id[h_b["node_id"]] = {"id": h_b["node_id"], "depth": 4, "survived": True, "z": h_b["z"],
                                 "metrics": h_b["metrics"], "caps": h_b["caps"]}
    for par in p3_beam:
        for j in range(3):
            nid = f"{par}_p4_{j:02d}"
            by_id.setdefault(nid, {"id": nid, "depth": 4, "survived": False, "z": 0.0, "metrics": {}, "caps": {}})

    best = res["best_name"]
    # y layout: leaves of each depth ordered by parent then by own id, centred column by column
    ypos = {}
    for d in (1, 2, 3, 4):
        ids = sorted([k for k, v in by_id.items() if v["depth"] == d],
                     key=lambda k: (-ypos.get(_parent(k), 0.0), k))
        n = len(ids)
        for i, k in enumerate(ids):
            ypos[k] = (n - 1) / 2.0 - i
    norm = Normalize(0.0, 0.45)

    fig, ax = plt.subplots(figsize=(11.5, 7.2))
    ax.grid(False)
    for k, v in by_id.items():
        p = _parent(k)
        x0, y0 = (0, 0.0) if p == "root" else (by_id[p]["depth"], ypos[p])
        on_best = best.startswith(k)
        ax.plot([x0, v["depth"]], [y0, ypos[k]], color=ORANGE if on_best else "#b0b0b0",
                lw=2.4 if on_best else 0.6, zorder=2 if on_best else 1)
    for k, v in by_id.items():
        x, y = v["depth"], ypos[k]
        if not v["survived"]:
            ax.scatter(x, y, marker="x", s=36, color=CRIT, lw=1.6, zorder=3)
            continue
        inbeam = k in beam_ids
        ax.scatter(x, y, s=70 if inbeam else 34, color=SEQ(norm(v["z"])), edgecolors=INK if inbeam else "white",
                   linewidths=1.4 if inbeam else 0.6, zorder=3)
    ax.scatter(0, 0, s=70, color=INK, zorder=3)
    ax.annotate("1936-01-01", (0, 0), xytext=(-20, -16), textcoords="offset points", color=INK2)
    # direct labels on the beam
    for k in beam_ids:
        v = by_id[k]
        parts = k.split("_p")
        root_lab = parts[0].replace("p1_", "")
        root_lab = root_lab.split("_")[1] + " rush" if "_" in root_lab else "no-rush #" + root_lab
        lab = root_lab if v["depth"] == 1 else root_lab.split()[0] + " / " + "/".join("p" + q for q in parts[1:])
        ax.annotate(f"{lab}  Z={v['z']:.2f}", (v["depth"], ypos[k]), xytext=(7, -3),
                    textcoords="offset points", fontsize=7, color=INK)
    ax.set_xticks([0, 1, 2, 3, 4])
    ax.set_xticklabels(["root"] + [f"Phase {i+1}\nends {d}" for i, d in enumerate(PHASE_END)])
    ax.set_yticks([])
    ax.spines["left"].set_visible(False)
    ax.set_xlim(-0.3, 5.3)
    sm = plt.cm.ScalarMappable(cmap=SEQ, norm=norm)
    cb = fig.colorbar(sm, ax=ax, fraction=0.025, pad=0.01)
    cb.set_label("In-sample score $\\bar Z$ at node (search seed 104729, $\\hat{\\psi}_0$)", color=INK2)
    handles = [Line2D([], [], marker="o", ls="", mfc="#84b9f3", mec=INK, mew=1.4, ms=8, label="kept in beam (B=4)"),
               Line2D([], [], marker="o", ls="", mfc="#84b9f3", mec="white", ms=6, label="pruned"),
               Line2D([], [], marker="x", ls="", color=CRIT, mew=1.6, ms=7, label="Germany capitulated (in-sample)"),
               Line2D([], [], color=ORANGE, lw=2.4, label="path returned by the tree (held-out $J$ = 0.074)")]
    ax.legend(handles=handles, loc="lower left", fontsize=8)
    n_lineage = len({k.split("_p2")[0] for k in p3_beam})
    ax.set_title(f"Continuous tree v1 as actually grown: 18 + 20 + 16 + 12 = 66 segments on one seed. "
                 f"From phase 3 on, the beam holds {n_lineage} phase-1 lineage.", color=INK, fontsize=10, loc="left")
    fig.tight_layout()
    fig.savefig(os.path.join(FIG, "tree_v1_actual.png"))
    plt.close(fig)


def overfit_figure(res, v2, replay):
    held = {r["name"]: r for r in v2["cvar_portfolio"]}
    p3 = {r["name"]: r["z"] for r in v2["pass3_summary"]}
    leaves = {b["node_id"]: b["z"] for b in res["phase_history"][3]["beam"]}
    tree_held = {r["name"]: r for r in res["cvar_summary"]}
    fig, ax = plt.subplots(figsize=(6.4, 5.0))
    ax.plot([0, 0.55], [0, 0.55], color=INK2, lw=0.8, ls="--")
    ax.annotate("no optimism", (0.47, 0.49), color=INK2, fontsize=7, rotation=38)
    for name, r in held.items():
        if name in p3:
            ax.scatter(p3[name], r["mean_z"], s=60, color=BLUE, edgecolors="white", lw=1.5, zorder=3)
            off = (-8, 6) if name.startswith("arch_13") else (6, -2)
            ax.annotate(name, (p3[name], r["mean_z"]), xytext=off, textcoords="offset points", fontsize=7, color=INK,
                        ha="right" if name.startswith("arch_13") else "left")
    for name, r in tree_held.items():
        if name in leaves:
            ax.scatter(leaves[name], r["mean_z"], s=60, color=ORANGE, edgecolors="white", lw=1.5, zorder=3, marker="s")
            ax.annotate("tree " + name[-5:], (leaves[name], r["mean_z"]), xytext=(6, -2), textcoords="offset points", fontsize=7, color=INK)
    if replay:
        zs = [r["z"] for r in replay if r["name"].startswith("nominal")]
        lf = leaves.get(res["best_name"])
        if zs and lf is not None:
            ax.scatter(lf, float(np.mean(zs)), s=60, color=AQUA, edgecolors="white", lw=1.5, zorder=3, marker="D")
            ax.annotate("same path, 4 seeds, nominal $\\psi$", (lf, float(np.mean(zs))), xytext=(-150, 8),
                        textcoords="offset points", fontsize=7, color=INK)
    handles = [Line2D([], [], marker="o", ls="", color=BLUE, ms=7, label="V2-C finalists (pass 3 → 4 seeds, random $\\psi$)"),
               Line2D([], [], marker="s", ls="", color=ORANGE, ms=7, label="Tree v1 leaves (1 seed → 4 seeds, random $\\psi$)")]
    if replay:
        handles.append(Line2D([], [], marker="D", ls="", color=AQUA, ms=7, label="Tree v1 best path (4 seeds, nominal $\\psi$)"))
    ax.legend(handles=handles, loc="upper left", fontsize=7)
    ax.set_xlim(0.25, 0.55)
    ax.set_ylim(-0.02, 0.55)
    ax.set_xlabel("In-sample score used for selection (seed 104729, $\\hat\\psi_0$)")
    ax.set_ylabel("Held-out mean $E[\\bar Z_T]$ (4 seeds)")
    ax.set_title("Selecting on one seed is optimistic", loc="left", color=INK, fontsize=10)
    fig.tight_layout()
    fig.savefig(os.path.join(FIG, "tree_v1_overfitting.png"))
    plt.close(fig)


def seed_figure(res, v2):
    rows = [(r["name"], r["z_values"]) for r in v2["cvar_portfolio"]]
    rows.append(("01_baseline_ai", v2["baseline_cvar"]["z_values"]))
    rows += [("tree " + r["name"][-11:], r["z_values"]) for r in res["cvar_summary"] if r["name"] != "01_baseline_ai"]
    base = np.array(v2["baseline_cvar"]["z_values"])
    seed_cols = [BLUE, ORANGE, AQUA, YELLOW]
    seeds = v2["val_seeds"]
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(11, 4.4), gridspec_kw={"width_ratios": [1.25, 1]})
    for i, (name, zs) in enumerate(rows):
        for s, z in enumerate(zs):
            a1.scatter(z, i + (s - 1.5) * 0.09, s=34, color=seed_cols[s], edgecolors="white", lw=1, zorder=3)
        zs = np.array(zs)
        j = 0.7 * zs.mean() + 0.3 * zs.min()
        a1.plot([j, j], [i - 0.3, i + 0.3], color=INK, lw=2)
    a1.set_yticks(range(len(rows)))
    a1.set_yticklabels([r[0] for r in rows], fontsize=8)
    a1.invert_yaxis()
    a1.set_xlabel("Held-out $\\bar Z_T$ per seed (dots); black bar = $J_{CVaR}$ = 0.7 mean + 0.3 min")
    a1.legend(handles=[Line2D([], [], marker="o", ls="", color=c, ms=6, label=str(s)) for c, s in zip(seed_cols, seeds)],
              title="seed", fontsize=7, title_fontsize=7, loc="center left", bbox_to_anchor=(0.24, 0.45))
    a1.set_title("With 4 seeds, CVaR$_{0.25}$ is the single worst seed", loc="left", color=INK, fontsize=10)
    # paired differences vs baseline with a t interval (n=4)
    t975 = 3.182
    names, means, half = [], [], []
    for name, zs in rows:
        if name == "01_baseline_ai":
            continue
        d = np.array(zs) - base
        names.append(name)
        means.append(d.mean())
        half.append(t975 * d.std(ddof=1) / np.sqrt(len(d)))
    y = np.arange(len(names))
    a2.axvline(0, color=INK2, lw=0.8)
    a2.errorbar(means, y, xerr=half, fmt="o", color=BLUE, ecolor=INK2, elinewidth=1.2, capsize=3, ms=6)
    a2.set_yticks(y)
    a2.set_yticklabels(names, fontsize=8)
    a2.invert_yaxis()
    a2.set_xlabel("Paired diff. vs AI baseline (mean, 95% t-int., n=4)")
    a2.set_title("No policy significantly beats the AI baseline", loc="left", color=INK, fontsize=10)
    fig.tight_layout()
    fig.savefig(os.path.join(FIG, "heldout_seed_scores.png"))
    plt.close(fig)


def main():
    res = _load(os.path.join(EVO, "continuous_tree_ger_results.json"))
    nodes = _load(os.path.join(EVO, "continuous_tree_v1_nodes.json"))
    v2 = _load(os.path.join(ROOT, "output", "athena_v2_ger_results.json"))
    rp = os.path.join(EVO, "continuous_tree_v1_replay.json")
    replay = _load(rp) if os.path.exists(rp) else None
    os.makedirs(FIG, exist_ok=True)
    tree_figure(res, nodes)
    overfit_figure(res, v2, replay)
    seed_figure(res, v2)
    print("figures written to", FIG)


if __name__ == "__main__":
    main()
