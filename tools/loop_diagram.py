"""Schéma de la boucle en quatre étapes (Figure 1 du papier, section « The method »).

    python tools/loop_diagram.py     # écrit docs/figures/loop_diagram.png
"""
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

INK, MUTED = "#2b2b2b", "#6b6b6b"
fig, ax = plt.subplots(figsize=(11, 5.6)); ax.set_xlim(0, 11); ax.set_ylim(0, 6.05); ax.axis("off")


def box(x, y, w, h, title, body, fc, ec=INK, lw=1.2, tag=None):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.05,rounding_size=0.14", fc=fc, ec=ec, lw=lw))
    ax.text(x + w / 2, y + h - 0.22, title, ha="center", va="top", fontsize=11.5, weight="bold", color=INK)
    ax.text(x + w / 2, y + h - 0.66, body, ha="center", va="top", fontsize=9.3, color=INK, linespacing=1.35)
    if tag:
        ax.text(x + w / 2, y + 0.14, tag, ha="center", va="bottom", fontsize=8.6, style="italic", color=MUTED)


def arrow(a, b, txt="", off=(0, 0.14), rad=0.0, color=INK, ls="-"):
    ax.add_patch(FancyArrowPatch(a, b, arrowstyle="-|>", mutation_scale=15, lw=1.4, color=color, ls=ls,
                                 connectionstyle=f"arc3,rad={rad}"))
    if txt:
        ax.text((a[0] + b[0]) / 2 + off[0], (a[1] + b[1]) / 2 + off[1], txt, ha="center", fontsize=9, style="italic", color=MUTED)


W, H, Y = 3.0, 2.0, 2.4
box(0.2, Y, W, H, "1. Search in Athena",
    "with the current constants $\\hat\\psi_k$,\nfind candidate strategies $\\mathcal{C}_k$\nand Athena's favourite $\\hat\\theta_k$", "#dbe9f6",
    tag="fast: no game played")
box(4.0, Y, W, H, "2. Audit in the game",
    "play $\\hat\\theta_k$ and a few strategies\nthat are good for Athena and far\nfrom earlier audits, $n$ games each", "#fbe3c8",
    ec="#b9770e", lw=2.0, tag="slow: the only step that costs games")
box(7.8, Y, W, H, "3. Calibrate",
    "choose $\\hat\\psi_{k+1}$ so that Athena\nreproduces all audits so far\n(least squares, small penalty)", "#d9f0e0",
    tag="fast")
box(4.0, 0.15, W, 1.5, "4. Extend, if needed",
    "residuals above the noise twice:\nfree the frozen constant that best\npredicts held-out audits, or fix the code", "#ece4f3")

arrow((3.25, Y + 1.15), (3.95, Y + 1.15), "strategies", (0, 0.13))
arrow((7.05, Y + 1.15), (7.75, Y + 1.15), "scores", (0, 0.13))
arrow((9.3, Y - 0.05), (7.05, 0.95), "$R_k$ above\nthe threshold", (0.85, -0.2), rad=-0.12, color=MUTED, ls="--")
arrow((3.95, 0.9), (1.7, Y - 0.05), "larger model", (-0.8, -0.25), rad=-0.12, color=MUTED, ls="--")
arrow((9.3, Y + H + 0.05), (1.7, Y + H + 0.05), "", rad=0.2)
ax.text(5.5, 5.72, "next iteration, with the new constants $\\hat\\psi_{k+1}$", ha="center", fontsize=9.5, style="italic", color=MUTED)

fig.text(0.5, 0.012, "One iteration = steps 1 to 3; step 4 only when the residuals stay above the noise. "
         "Budget $B$ = games played in step 2. Answer = Athena's last favourite $\\hat\\theta_k$.",
         ha="center", fontsize=8.8, color=MUTED)
plt.tight_layout(rect=(0, 0.035, 1, 1)); plt.savefig("docs/figures/loop_diagram.png", dpi=200)
