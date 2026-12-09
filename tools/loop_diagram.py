"""Schéma de la boucle à deux phases (section des deux boucles)."""
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch
fig, ax = plt.subplots(figsize=(11, 6)); ax.set_xlim(0, 11); ax.set_ylim(0, 6.3); ax.axis("off")
def box(x, y, w, h, title, body, col):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.06,rounding_size=0.15", fc=col, ec="#333", lw=1.2))
    ax.text(x + w / 2, y + h - 0.28, title, ha="center", va="top", fontsize=10.5, weight="bold")
    ax.text(x + w / 2, y + h - 0.68, body, ha="center", va="top", fontsize=8.6)
def arrow(a, b, txt="", off=(0, 0.15), rad=0.0):
    ax.add_patch(FancyArrowPatch(a, b, arrowstyle="-|>", mutation_scale=16, lw=1.4, color="#333", connectionstyle=f"arc3,rad={rad}"))
    if txt: ax.text((a[0] + b[0]) / 2 + off[0], (a[1] + b[1]) / 2 + off[1], txt, ha="center", fontsize=8.3, style="italic")
box(0.2, 2.9, 3.2, 1.9, "1. Search in Athena", "fast simulator, constants psi_k\nfinds the best policy and\na few others (free: no game played)", "#d6eaf8")
box(3.9, 2.9, 3.2, 1.9, "2. Audit in the game", "the slow black box: each chosen\npolicy is played n times;\nonly its mean score is seen", "#fdebd0")
box(7.6, 2.9, 3.2, 1.9, "3. Recalibrate psi", "change psi so that Athena\nreproduces all audits so far\n(worst-case, penalized or rank)", "#d5f5e3")
box(3.9, 0.25, 3.2, 1.9, "4. Extend, if needed", "if the residuals stay above the noise,\nfree a frozen constant or\nrepair the code of Athena", "#f5eef8")
arrow((3.4, 3.85), (3.9, 3.85), "policies", (0, 0.18)); arrow((7.1, 3.85), (7.6, 3.85), "scores", (0, 0.18))
arrow((9.2, 2.9), (7.1, 1.4), "residual stays\nabove noise", (0.55, -0.15), rad=-0.15)
arrow((3.9, 1.2), (1.8, 2.9), "", rad=-0.15)
arrow((9.2, 4.8), (1.8, 4.8), "", rad=0.2); ax.text(5.5, 5.35, "next iteration k+1 with the new psi", ha="center", fontsize=8.6, style="italic")
fig.text(0.5, 0.01, "One iteration = steps 1 to 3. Budget = number of games played in the game (step 2 only). Result = the policy Athena prefers at the end; gap to the optimum = best game value minus its game value.", ha="center", fontsize=8)
plt.tight_layout(rect=(0, 0.04, 1, 1)); plt.savefig("docs/figures/loop_diagram.png", dpi=130)
