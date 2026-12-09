"""Image d'en-tête du dépôt : la boucle à deux étapes, la garantie et deux résultats. Écrit docs/figures/hero_two_loops.png."""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

INK, BLUE, RED, GREY, GREEN = "#1f2937", "#1d4ed8", "#b91c1c", "#6b7280", "#15803d"
fig, ax = plt.subplots(figsize=(14, 6.2), dpi=130)
ax.set_xlim(0, 14); ax.set_ylim(0, 6.2); ax.axis("off")


def box(x, y, w, h, title, lines, edge, fill="#ffffff"):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.12", fc=fill, ec=edge, lw=2))
    ax.text(x + w / 2, y + h - 0.32, title, ha="center", va="center", fontsize=13.5, fontweight="bold", color=edge)
    for i, t in enumerate(lines):
        ax.text(x + w / 2, y + h - 0.82 - 0.38 * i, t, ha="center", va="center", fontsize=10, color=INK)


def arrow(p, q, label, rad=0.0, color=INK, dy=0.0):
    ax.add_patch(FancyArrowPatch(p, q, arrowstyle="-|>", mutation_scale=18, lw=2, color=color, connectionstyle=f"arc3,rad={rad}"))
    ax.text((p[0] + q[0]) / 2, (p[1] + q[1]) / 2 + dy, label, ha="center", va="center", fontsize=10, color=color,
            bbox=dict(fc="white", ec="none", pad=1.5))


ax.text(7, 5.88, "Choosing a strategy through an audited simulator", ha="center", fontsize=18, fontweight="bold", color=INK)
ax.text(7, 5.52, "How much value is lost by optimizing in a fast, imperfect copy of a slow closed-source game, and can the loss be certified?",
        ha="center", fontsize=10.8, color=GREY)

box(0.4, 2.7, 3.5, 2.1, "Athena", ["fast simulator, seconds per game", "rebuilt from the game's script files", "searches thousands of policies"], BLUE, "#eff6ff")
box(5.25, 2.7, 3.5, 2.1, "The game", ["closed source, about 1 hour a game", "only scores can be observed", "a few policies are audited"], RED, "#fef2f2")
box(10.1, 2.7, 3.5, 2.1, "Calibration", ["adjusts the engine constants", "so that Athena ranks the audited", "policies as the game does"], GREEN, "#f0fdf4")
arrow((3.95, 3.75), (5.2, 3.75), "candidates", dy=0.3)
arrow((8.8, 3.75), (10.05, 3.75), "scores", dy=0.3)
ax.plot([11.85, 11.85], [2.68, 2.15], color=GREEN, lw=2); ax.plot([11.85, 2.15], [2.15, 2.15], color=GREEN, lw=2)
ax.add_patch(FancyArrowPatch((2.15, 2.15), (2.15, 2.68), arrowstyle="-|>", mutation_scale=18, lw=2, color=GREEN))
ax.text(7, 2.15, "corrected simulator, next iteration", ha="center", va="center", fontsize=10, color=GREEN, bbox=dict(fc="white", ec="none", pad=2))
ax.add_patch(FancyBboxPatch((0.4, 0.2), 6.6, 1.1, boxstyle="round,pad=0.02,rounding_size=0.1", fc="#f9fafb", ec=GREY, lw=1.4))
ax.text(3.7, 0.98, "Guarantee", ha="center", fontsize=11.5, fontweight="bold", color=INK)
ax.text(3.7, 0.52, r"loss of the returned policy  $\leq\;2\,\delta_{\mathrm{rank}}$", ha="center", fontsize=14, color=INK)
ax.add_patch(FancyBboxPatch((7.3, 0.2), 6.3, 1.1, boxstyle="round,pad=0.02,rounding_size=0.1", fc="#f9fafb", ec=GREY, lw=1.4))
ax.text(10.45, 0.98, "Tested on a copy of the engine with secret constants", ha="center", fontsize=11.5, fontweight="bold", color=INK)
ax.text(10.45, 0.52, "unplayed policies predicted 3 to 6 times better", ha="center", fontsize=11.5, color=INK)
ax.text(7, 1.65, r"$\delta_{\mathrm{rank}}$: discrepancy between Athena and the game up to any increasing change of scale (half the largest ranking inversion)",
        ha="center", fontsize=10, color=GREY)

fig.savefig("docs/figures/hero_two_loops.png", bbox_inches="tight", facecolor="white")
print("ok")
