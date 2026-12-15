"""Generate Figure for Experiment VI.6 (planted exploits on Forge) from output/exp_vi6_forge.json.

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
ORANGE = "#d35400"

plt.rcParams.update({
    "font.size": 10,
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

    methods = [
        ("random", "Random", GREY),
        ("tree", "Rollout tree", BLUE),
        ("bo", "Bayesian opt.", ORANGE),
        ("qd_structured", "QD + coupled", GREEN),
    ]
    geoms = [
        ("discrete_rare", "Geometry A:\nrare discrete + threshold"),
        ("multiphase", "Geometry B:\nmulti-phase sacrifice + switch"),
    ]

    fig, axes = plt.subplots(1, 2, figsize=(11.2, 4.1))
    x = np.arange(len(geoms))
    width = 0.19

    # Panel (a): Discovery rate over 10 seeds
    ax = axes[0]
    for i, (mkey, mlabel, color) in enumerate(methods):
        vals = [100.0 * data[gkey][mkey]["found_rate"] for gkey, _ in geoms]
        offset = (i - 1.5) * width
        bars = ax.bar(x + offset, vals, width=width * 0.92, color=color, label=mlabel, alpha=0.9)
        for b, v in zip(bars, vals):
            ax.text(
                b.get_x() + b.get_width() / 2.0,
                v + 2.0,
                f"{v:.0f}%",
                ha="center",
                va="bottom",
                fontsize=8,
                color=INK,
            )
    ax.axhline(100.0, color=INK, ls=":", lw=0.9)
    ax.set_xticks(x)
    ax.set_xticklabels([glabel for _, glabel in geoms], fontsize=9)
    ax.set_ylim(0, 118)
    ax.set_ylabel("discovery rate across 10 seeds (%)")
    ax.set_title("(a) Exploit discovery rate at budget 256\n(100% = exploit found on every seed)", fontsize=10)

    # Panel (b): Median evaluations to first hit (budget cap = 256)
    ax = axes[1]
    budget = 256.0
    for i, (mkey, mlabel, color) in enumerate(methods):
        meds = [data[gkey][mkey]["median_first_hit"] for gkey, _ in geoms]
        vals = [m if m is not None else budget for m in meds]
        offset = (i - 1.5) * width
        bars = ax.bar(
            x + offset,
            vals,
            width=width * 0.92,
            color=color,
            label=mlabel,
            alpha=0.9,
        )
        for b, m in zip(bars, meds):
            if m is None:
                b.set_hatch("///")
                b.set_alpha(0.35)
                b.set_edgecolor(color)
                ax.text(
                    b.get_x() + b.get_width() / 2.0,
                    budget + 6.0,
                    ">256",
                    ha="center",
                    va="bottom",
                    fontsize=7.8,
                    color=RED,
                )
            else:
                ax.text(
                    b.get_x() + b.get_width() / 2.0,
                    m + 5.0,
                    f"{m:.0f}",
                    ha="center",
                    va="bottom",
                    fontsize=8,
                    color=INK,
                )
    ax.axhline(budget, color=RED, ls="--", lw=1.0, label="budget limit (256)")
    ax.set_xticks(x)
    ax.set_xticklabels([glabel for _, glabel in geoms], fontsize=9)
    ax.set_ylim(0, 295)
    ax.set_ylabel("median evaluations to first hit")
    ax.set_title("(b) Evaluations to first exploit hit\n(lower is faster; hatched = not found in budget)", fontsize=10)

    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="lower center", ncol=4, fontsize=9, frameon=False, bbox_to_anchor=(0.5, -0.04))
    fig.text(
        0.5,
        -0.10,
        "Experiment VI.6 on Forge (budget = 256 evaluations, 10 seeds per geometry). "
        "QD + coupled uses a behavioral archive with coupled early-late mutations (Forge analogue of the LLM operator on H).",
        ha="center",
        fontsize=8,
        color=GREY,
    )
    fig.tight_layout()
    os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)
    fig.savefig(OUT_PATH, dpi=160, bbox_inches="tight")
    plt.close(fig)
    print("wrote", OUT_PATH)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
