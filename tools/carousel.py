"""Carrousel LinkedIn : 7 pages carrées (1080 x 1080) -> docs/social/carousel_01..07.png et docs/social/carousel.pdf.
    python tools/carousel.py
Les chiffres de la page 6 sont ceux du tableau des runs du papier (jeu synthétique de contrôle)."""
import os
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.patches import FancyBboxPatch

INK, BLUE, RED, GREY, GREEN = "#1f2937", "#1d4ed8", "#b91c1c", "#6b7280", "#15803d"
OUT = "docs/social"; os.makedirs(OUT, exist_ok=True)
FOOT = "Adrien Portier  |  github.com/AdrienPortier/athena-control"
figs = []


def page(n, title, kicker=None):
    fig = plt.figure(figsize=(10.8, 10.8), dpi=100, facecolor="white")
    ax = fig.add_axes([0, 0, 1, 1]); ax.set_xlim(0, 10.8); ax.set_ylim(0, 10.8); ax.axis("off")
    ax.add_patch(plt.Rectangle((0, 10.55), 10.8, 0.25, color=BLUE, lw=0))
    if kicker: ax.text(0.7, 10.2, kicker, fontsize=17, color=GREY, va="center")
    ax.text(0.7, 9.75, title, fontsize=34, fontweight="bold", color=INK, va="top", linespacing=1.25)
    ax.text(0.7, 0.5, FOOT, fontsize=14, color=GREY, va="center"); ax.text(10.1, 0.5, f"{n}/7", fontsize=14, color=GREY, ha="right", va="center")
    figs.append(fig); return fig, ax


def body(ax, lines, y=7.3, size=24, gap=0.95, color=INK):
    for i, t in enumerate(lines):
        ax.text(0.7, y - gap * i, t, fontsize=size, color=color, va="center", linespacing=1.3)


# 1 titre
fig, ax = page(1, "How much do you lose\nby optimizing in a\nsimulator that is wrong?", "Research note")
body(ax, ["A closed-source strategy game, a fast copy of it,", "and a loss that can be bounded.", "", "A short walk through the idea  →"], y=6.0, size=26)
ax.add_patch(FancyBboxPatch((0.7, 1.3), 9.4, 1.1, boxstyle="round,pad=0.02,rounding_size=0.15", fc="#eff6ff", ec=BLUE, lw=2))
ax.text(5.4, 1.85, r"loss of the returned policy  $\leq\;2\,\delta_{\mathrm{rank}}$", fontsize=28, ha="center", va="center", color=INK)

# 2 problème
fig, ax = page(2, "The problem")
for x, name, sub, col, fill in [(0.7, "The game", "closed source\nabout 1 hour per game\nonly scores are visible", RED, "#fef2f2"), (5.7, "Athena", "rebuilt from the script files\nseconds per game\nimperfect", BLUE, "#eff6ff")]:
    ax.add_patch(FancyBboxPatch((x, 4.4), 4.4, 3.2, boxstyle="round,pad=0.02,rounding_size=0.15", fc=fill, ec=col, lw=3))
    ax.text(x + 2.2, 7.0, name, fontsize=30, fontweight="bold", color=col, ha="center", va="center")
    ax.text(x + 2.2, 5.5, sub, fontsize=21, color=INK, ha="center", va="center", linespacing=1.5)
body(ax, ["We want a good strategy for the game.", "We can only search at scale in Athena.", "How much is lost by trusting Athena?"], y=3.3, size=25)

# 3 boucle
fig, ax = page(3, "The method: two loops")
img = plt.imread("docs/figures/hero_two_loops.png")
ax2 = fig.add_axes([0.02, 0.30, 0.96, 0.46]); ax2.imshow(img); ax2.axis("off")
body(ax, ["Search in Athena, audit a few policies in the game,", "correct the simulator, repeat."], y=2.7, size=24)

# 4 classement
fig, ax = page(4, "Only the ranking matters")
axp = fig.add_axes([0.1, 0.36, 0.8, 0.40]); axp.axis("off")
xs = np.linspace(0, 1, 60); game = 0.55 + 0.35 * np.sin(2.2 * xs) * np.exp(-xs); athena = game - 0.22
axp.plot(xs, game, color=RED, lw=4, label="value in the game"); axp.plot(xs, athena, color=BLUE, lw=4, label="Athena, wrong by a constant")
axp.axvline(xs[int(np.argmax(game))], color=GREEN, lw=2, ls="--"); axp.legend(fontsize=17, frameon=False, loc="lower left")
axp.text(xs[int(np.argmax(game))] + 0.02, 0.98, "same best policy", color=GREEN, fontsize=18, va="top", transform=axp.get_xaxis_transform())
body(ax, ["Athena is far off in value, yet it picks the same policy.", "What counts is the discrepancy up to any", "increasing change of scale:  δ_rank."], y=2.75, size=22, gap=0.7)
ax.text(10.1, 7.65, "illustration", fontsize=14, color=GREY, ha="right")

# 5 résultat
fig, ax = page(5, "The result")
ax.add_patch(FancyBboxPatch((0.7, 5.9), 9.4, 1.4, boxstyle="round,pad=0.02,rounding_size=0.15", fc="#eff6ff", ec=BLUE, lw=3))
ax.text(5.4, 6.6, r"loss  $\leq\;2\,\delta_{\mathrm{rank}}\;\leq\;2\,\delta$", fontsize=40, ha="center", va="center", color=INK)
body(ax, ["δ : largest gap in value (the classical bound).", "δ_rank : half the largest ranking inversion.", "It is computed in closed form from the audits.", "", "An audit set of n games per policy gives", "a bound that holds with probability 1 − δ."], y=4.9, size=21, gap=0.62)

# 6 test
fig, ax = page(6, "Tested against a known truth")
axb = fig.add_axes([0.16, 0.36, 0.78, 0.36])
vals = [0.0265, 0.0047, 0.0087, 0.0059, 0.0080]; labs = ["Athena\nuncalibrated", "run 1", "run 2", "run 3", "run 4"]
axb.bar(labs, vals, color=[GREY, BLUE, BLUE, BLUE, BLUE]); axb.set_ylabel("error on policies\nnever audited", fontsize=17); axb.tick_params(labelsize=15)
for s in ("top", "right"): axb.spines[s].set_visible(False)
body(ax, ["A copy of the engine with secret constants:", "the calibrated simulator predicts unplayed policies", "3 to 6 times better."], y=2.35, size=20, gap=0.55)

# 7 limites
fig, ax = page(7, "What remains")
body(ax, ["• The certificate is correct but vacuous at the budgets used:", "   a useful one needs hundreds of games per audit.", "• No audit in the real game yet: the results concern", "   the method, not whether Athena is the game.", "• Next: search methods, opposing players, other war games.", "", "Paper and code: github.com/AdrienPortier/athena-control"], y=7.4, size=22, gap=0.85)

with PdfPages(f"{OUT}/carousel.pdf") as pdf:
    for i, f in enumerate(figs, 1):
        f.savefig(f"{OUT}/carousel_{i:02d}.png", facecolor="white"); pdf.savefig(f, facecolor="white")
print("ok", len(figs))
