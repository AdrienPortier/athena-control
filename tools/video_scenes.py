"""Deux scènes animées pour la vidéo (MP4 1280x720, 24 img/s) : la boucle à deux étapes, l'arbre à dates de coupe aléatoires.
    python tools/video_scenes.py      -> docs/social/video/scene_loop.mp4, scene_tree.mp4
Les dates de coupe viennent de hoi.rollout_tree.cut_date ; les scores de l'arbre sont illustratifs (étiquetés comme tels)."""
import os, sys, datetime
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.animation import FuncAnimation, FFMpegWriter
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from hoi.rollout_tree import cut_date

matplotlib.rcParams["animation.ffmpeg_path"] = os.environ.get("FFMPEG", "ffmpeg")
INK, BLUE, RED, GREY, GREEN = "#1f2937", "#1d4ed8", "#b91c1c", "#6b7280", "#15803d"
OUT = "docs/social/video"; os.makedirs(OUT, exist_ok=True)
FPS = 24


def fade(t, t0, d=0.6):
    return float(np.clip((t - t0) / d, 0, 1))


def save(fig, draw, seconds, name):
    anim = FuncAnimation(fig, lambda n: draw(n / FPS), frames=int(seconds * FPS), interval=1000 / FPS)
    anim.save(f"{OUT}/{name}", writer=FFMpegWriter(fps=FPS, bitrate=2500))
    print("ecrit", name, os.path.getsize(f"{OUT}/{name}") // 1024, "Ko")


# ----------------------------- scène 1 : la boucle -----------------------------
fig, ax = plt.subplots(figsize=(12.8, 7.2), dpi=100)


def box(x, y, w, h, title, lines, edge, fill, a):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.15", fc=fill, ec=edge, lw=2.5, alpha=a))
    ax.text(x + w / 2, y + h - 0.45, title, ha="center", va="center", fontsize=20, fontweight="bold", color=edge, alpha=a)
    for i, t in enumerate(lines):
        ax.text(x + w / 2, y + h - 1.15 - 0.5 * i, t, ha="center", va="center", fontsize=11, color=INK, alpha=a)


def loop_draw(t):
    ax.clear(); ax.set_xlim(0, 16); ax.set_ylim(0, 9); ax.axis("off")
    ax.text(8, 8.3, "Choosing a strategy through an audited simulator", ha="center", fontsize=26, fontweight="bold", color=INK)
    a = fade(t, 0.5); box(0.4, 4.2, 4.5, 2.9, "Athena", ["fast simulator, seconds per game", "rebuilt from the game's script files", "searches thousands of policies"], BLUE, "#eff6ff", a)
    a2 = fade(t, 3.0); box(5.75, 4.2, 4.5, 2.9, "The game", ["closed source, about 1 hour a game", "only scores can be observed", "a few policies are audited"], RED, "#fef2f2", a2)
    a3 = fade(t, 6.0); box(11.1, 4.2, 4.5, 2.9, "Calibration", ["adjusts the engine constants", "so that Athena ranks the audited", "policies as the game does"], GREEN, "#f0fdf4", a3)
    a4 = fade(t, 2.2)
    if a4 > 0:
        ax.add_patch(FancyArrowPatch((4.95, 5.6), (5.7, 5.6), arrowstyle="-|>", mutation_scale=26, lw=3, color=INK, alpha=a4))
        ax.text(5.32, 7.5, "candidates", ha="center", fontsize=14, color=INK, alpha=a4)
    a5 = fade(t, 5.2)
    if a5 > 0:
        ax.add_patch(FancyArrowPatch((10.3, 5.6), (11.05, 5.6), arrowstyle="-|>", mutation_scale=26, lw=3, color=INK, alpha=a5))
        ax.text(10.68, 7.5, "scores", ha="center", fontsize=14, color=INK, alpha=a5)
    a6 = fade(t, 8.0, 1.2)
    if a6 > 0:
        ax.plot([13.35, 13.35], [4.15, 3.2], color=GREEN, lw=3, alpha=a6); ax.plot([13.35, 2.65], [3.2, 3.2], color=GREEN, lw=3, alpha=a6)
        ax.add_patch(FancyArrowPatch((2.65, 3.2), (2.65, 4.15), arrowstyle="-|>", mutation_scale=26, lw=3, color=GREEN, alpha=a6))
        ax.text(8, 3.2, "corrected simulator, next iteration", ha="center", va="center", fontsize=15, color=GREEN, alpha=a6, bbox=dict(fc="white", ec="none", pad=3))
    a7 = fade(t, 10.5, 1.0)
    if a7 > 0:
        ax.add_patch(FancyBboxPatch((2.2, 0.6), 11.6, 1.7, boxstyle="round,pad=0.02,rounding_size=0.15", fc="#f9fafb", ec=GREY, lw=2, alpha=a7))
        ax.text(8, 1.75, "Guarantee", ha="center", fontsize=15, fontweight="bold", color=INK, alpha=a7)
        ax.text(8, 1.05, r"loss of the returned policy  $\leq\;2\,\delta_{\mathrm{rank}}$", ha="center", fontsize=24, color=INK, alpha=a7)


save(fig, loop_draw, 14, "scene_loop.mp4")

# ----------------------------- scène 2 : l'arbre à dates de coupe aléatoires -----------------------------
fig, ax = plt.subplots(figsize=(12.8, 7.2), dpi=100)
D0, T = datetime.date(1936, 1, 1), datetime.date(1945, 6, 1)
days = lambda iso: (datetime.date.fromisoformat(iso) - D0).days
span = days(T.isoformat())
phase = ["1937-07-01", "1939-08-01", "1941-01-01"]
rng = np.random.default_rng(4)
ys0 = 5.0
lvl = [dict(date=0, y=ys0)]                   # noeud retenu de chaque niveau (la racine au niveau 0)
kids, keep = [], []
spread = {1: 1.1, 2: 0.8, 3: 0.55}
for k, base in enumerate(phase, 1):
    par = lvl[-1]; cur = []
    for c in range(4):
        d = max(days(cut_date(base, 90, f"n{k}{c}", 7, None)), par["date"] + 30)
        cur.append(dict(date=d, y=par["y"] + (c - 1.5) * spread[k], score=float(rng.uniform(0.35, 0.75)), parent=par))
    kids.append(cur); best = int(np.argmax([n["score"] for n in cur])); keep.append(best); lvl.append(cur[best])


def x(d): return 0.6 + 14.4 * d / span


def tree_draw(t):
    ax.clear(); ax.set_xlim(0, 16); ax.set_ylim(0, 9); ax.axis("off")
    ax.text(8, 8.65, "Rollout-scored tree with random cut dates", ha="center", fontsize=25, fontweight="bold", color=INK)
    ax.plot([0.6, 15.0], [1.4, 1.4], color=GREY, lw=2); ax.text(0.6, 0.9, "1936", color=GREY, fontsize=14); ax.text(15.0, 0.9, "deadline", color=GREY, fontsize=14, ha="right")
    for yr in range(1937, 1945):
        xx = x(days(f"{yr}-01-01")); ax.plot([xx, xx], [1.33, 1.47], color=GREY, lw=1)
    t0 = [0, 1.0, 5.5, 10.0]
    for k, base in enumerate(phase, 1):
        a = fade(t, t0[k] - 0.6, 0.6)
        if a > 0:
            ax.axvspan(x(days(base) - 90), x(days(base) + 90), ymin=0.18, ymax=0.84, color="#fde68a", alpha=0.35 * a, lw=0)
            ax.text(x(days(base)), 7.55, "window of" + chr(10) + "cut dates", ha="center", fontsize=11, color="#92400e", alpha=a)
    ax.scatter([x(0)], [ys0], s=190, color=INK, zorder=5)
    for k in range(1, 4):
        for c, nd in enumerate(kids[k - 1]):
            a = fade(t, t0[k] + 0.2 * c, 0.5)
            if a <= 0: continue
            par = nd["parent"]; px, py = x(par["date"]), par["y"]
            nx, ny = x(nd["date"]), nd["y"]
            kept = c == keep[k - 1]; col = GREEN if (kept and t > t0[k] + 3.2) else BLUE
            ax.plot([px, nx], [py, ny], color=col, lw=3.2 if col == GREEN else 1.6, alpha=a)
            ax.scatter([nx], [ny], s=120, color=col, zorder=5, alpha=a)
            ra = fade(t, t0[k] + 1.6 + 0.2 * c, 0.6)
            if ra > 0:
                ax.plot([nx, x(span)], [ny, ny], color=col, lw=1.1, ls=":", alpha=0.6 * ra)
                ax.text(x(span) + 0.08, ny, f"{nd['score']:.2f}", fontsize=11, color=col, va="center", alpha=ra)
    ra = fade(t, 13.0, 0.8)
    if ra > 0:
        ax.text(8, 2.4, "the best node (green) is expanded; the final path is replayed from the start on fresh seeds", ha="center", fontsize=14, color=GREEN, alpha=ra)
    ax.text(15.9, 0.0, "dotted line: rollouts to the deadline" + chr(10) + "number: mean score (illustrative)", ha="right", va="bottom", fontsize=11, color=GREY)


save(fig, tree_draw, 16, "scene_tree.mp4")

# ----------------------------- scène 3 : autres jeux -----------------------------
fig, ax = plt.subplots(figsize=(12.8, 7.2), dpi=100)
ROWS = [("Other grand-strategy games", "plain-text script files", "the game, played slowly"),
        ("Civilization series", "rules as data and scripts", "the game"),
        ("StarCraft II", "unit data; engine closed", "the game, official interface"),
        ("Command: Modern Operations", "platform and weapon database", "the game"),
        ("Board and tabletop wargames", "written rules", "human play"),
        ("Professional campaign models", "fine and aggregated models", "the high-resolution model")]


def games_draw(t):
    ax.clear(); ax.set_xlim(0, 16); ax.set_ylim(0, 9); ax.axis("off")
    ax.text(8, 8.5, "Which other war games have the structure?", ha="center", fontsize=25, fontweight="bold", color=INK)
    a = fade(t, 0.4)
    for x0, h in ((0.6, "Game"), (5.6, "Readable rules"), (10.4, "Authoritative evaluator")):
        ax.text(x0, 7.6, h, fontsize=15, fontweight="bold", color=BLUE, alpha=a)
    ax.plot([0.5, 15.5], [7.3, 7.3], color=BLUE, lw=2, alpha=a)
    for i, (g, r, e) in enumerate(ROWS):
        ai = fade(t, 1.2 + 1.3 * i, 0.6)
        y = 6.65 - 0.82 * i
        ax.text(0.6, y, g, fontsize=12.5, color=INK, alpha=ai, va="center"); ax.text(5.6, y, r, fontsize=12.5, color=INK, alpha=ai, va="center"); ax.text(10.4, y, e, fontsize=12.5, color=INK, alpha=ai, va="center")
        ax.plot([0.5, 15.5], [y - 0.47, y - 0.47], color="#e5e7eb", lw=1, alpha=ai)
    af = fade(t, 9.8, 0.8)
    if af > 0:
        ax.add_patch(FancyBboxPatch((0.6, 0.3), 14.8, 1.2, boxstyle="round,pad=0.02,rounding_size=0.12", fc="#f9fafb", ec=GREY, lw=2, alpha=af))
        ax.text(8, 1.05, "Needed: readable rules, a slow authoritative evaluator, a score, a policy that can be written down.", ha="center", fontsize=12.5, color=INK, alpha=af)
        ax.text(8, 0.6, "Table of candidates from public descriptions of the games; none was tested.", ha="center", fontsize=12, color=GREY, alpha=af)


save(fig, games_draw, 12, "scene_games.mp4")
