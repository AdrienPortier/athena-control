"""Generate Figure for Experiment 7 (planted exploits on Forge, 20 seeds) from output/exp_vi6_forge.json.

    python tools/exp_vi6_figure.py   # writes docs/figures/exp_vi6_forge.png
"""
from __future__ import annotations

import json
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_PATH = os.path.join(ROOT, "output", "exp_vi6_forge.json")
OUT_PATH = os.path.join(ROOT, "docs", "figures", "exp_vi6_forge.png")

BLUE, RED, GREY, INK, GREEN = "#2a6fb0", "#c0392b", "#7f8c8d", "#333333", "#1e8449"
ORANGE, PURPLE, TEAL = "#d35400", "#7d3c98", "#16a085"

plt.rcParams.update({
    "font.size": 9.5,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.grid": True,
    "grid.color": "#e6e6e6",
    "grid.linewidth": 0.6,
    "axes.edgecolor": "#999999",
})


def main() -> int:
    with open(DATA_PATH, encoding="utf-8") as f:
        data = json.load(f)

    seeds = int(data.get("seeds", 20))
    budget = float(data.get("budget", 256))

    methods = [
        ("random", "Random", GREY),
        ("tree", "Rollout tree", BLUE),
        ("cmaes", "CMA-ES", PURPLE),
        ("bo", "Bayesian opt.", ORANGE),
        ("archive_only", "Archive only", TEAL),
        ("qd_structured", "Archive + coupled", GREEN),
    ]
    geoms = [
        ("discrete_rare", "Case A:\nrare choice + threshold"),
        ("multiphase", "Case B:\nearly loss + late switch"),
    ]

    fig, axes = plt.subplots(1, 2, figsize=(11.4, 3.9))
    x = np.arange(len(geoms))
    width = 0.135

    # Panel (a): Discovery rate over 20 seeds
    ax = axes[0]
    for i, (mkey, mlabel, color) in enumerate(methods):
        vals = [100.0 * data[gkey][mkey]["found_rate"] for gkey, _ in geoms]
        offset = (i - 2.5) * width
        bars = ax.bar(x + offset, vals, width=width * 0.90, color=color, label=mlabel, alpha=0.9)
        for b, v in zip(bars, vals):
            ax.text(
                b.get_x() + b.get_width() / 2.0,
                v + 2.0,
                f"{v:.0f}",
                ha="center",
                va="bottom",
                fontsize=7.2,
                color=INK,
            )
    ax.axhline(100.0, color=INK, ls=":", lw=0.9)
    ax.set_xticks(x)
    ax.set_xticklabels([glabel for _, glabel in geoms], fontsize=9)
    ax.set_ylim(0, 118)
    ax.set_ylabel(f"discovery rate across {seeds} seeds (%)")
    ax.set_title(f"(a) Exploit discovery rate at budget {int(budget)}", fontsize=10)

    # Panel (b): Median evaluations to first hit
    ax = axes[1]
    for i, (mkey, mlabel, color) in enumerate(methods):
        meds = [data[gkey][mkey]["median_first_hit"] for gkey, _ in geoms]
        vals = [m if m is not None else budget for m in meds]
        offset = (i - 2.5) * width
        bars = ax.bar(x + offset, vals, width=width * 0.90, color=color, label=mlabel, alpha=0.9)
        for b, m in zip(bars, meds):
            if m is None:
                b.set_hatch("///")
                b.set_alpha(0.35)
                b.set_edgecolor(color)
                ax.text(
                    b.get_x() + b.get_width() / 2.0,
                    budget + 6.0,
                    f">{int(budget)}",
                    ha="center",
                    va="bottom",
                    fontsize=6.8,
                    color=RED,
                )
            else:
                ax.text(
                    b.get_x() + b.get_width() / 2.0,
                    m + 5.0,
                    f"{m:.0f}",
                    ha="center",
                    va="bottom",
                    fontsize=7.2,
                    color=INK,
                )
    ax.axhline(budget, color=RED, ls="--", lw=1.0)
    ax.set_xticks(x)
    ax.set_xticklabels([glabel for _, glabel in geoms], fontsize=9)
    ax.set_ylim(0, 295)
    ax.set_ylabel("median evaluations to first hit")
    ax.set_title("(b) Evaluations to first hit (hatched = not found)", fontsize=10)

    handles, labels = axes[0].get_legend_handles_labels()
    fig.suptitle("Takeaway: Rollout trees miss both exploits (0%); the archive unlocks Case B (60%), and coupled edits reach 100% 3x faster.",
                 fontsize=9.8, fontweight="bold", y=1.01)
    fig.legend(handles, labels, loc="lower center", ncol=6, fontsize=8.3, frameon=False, bbox_to_anchor=(0.5, -0.05))
    fig.tight_layout()
    os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)
    fig.savefig(OUT_PATH, dpi=160, bbox_inches="tight")
    plt.close(fig)
    print("wrote", OUT_PATH)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
