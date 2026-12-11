"""Lot I : trois illustrations (résultats A, B, C ; décaler ne change pas le classement ; parties nécessaires au certificat)."""
import numpy as np, matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

# 1. décaler ou déformer de façon croissante ne change pas le choix
x = np.linspace(0, 1, 400); jh = 0.55 + 0.3 * np.exp(-((x - 0.62) / 0.16) ** 2) - 0.1 * x
shift = jh + 0.2; warp = 0.2 + 0.75 * (jh - 0.4) ** 0.5; wrong = jh + 0.35 * np.exp(-((x - 0.25) / 0.08) ** 2)
fig, ax = plt.subplots(1, 3, figsize=(12, 3.6), sharey=True)
for a, ja, tt, ok in zip(ax, (shift, warp, wrong), ("Athena = game + 0.2", "Athena = increasing distortion of the game", "Athena wrong in one region"), (True, True, False)):
    tt += f"\nlargest value error {np.max(np.abs(ja - jh)):.2f}, rank error " + ("0" if ok else "> 0")
    a.plot(x, jh, color="k", lw=2, label="game $J_H$"); a.plot(x, ja, color="#2471a3", lw=2, label="Athena $J_A$")
    ih, ia = np.argmax(jh), np.argmax(ja)
    a.axvline(x[ih], color="k", ls=":", lw=1.2); a.axvline(x[ia], color="#2471a3", ls="--", lw=1.2)
    a.set_title(tt, fontsize=9); a.set_xlabel("strategy (one dimension for the picture)")
    loss = jh[ih] - jh[ia]
    a.text(0.02, 0.05, f"loss of Athena's choice: {loss:.2f}", transform=a.transAxes, fontsize=8, color="#c0392b" if loss > 1e-3 else "k")
ax[0].set_ylabel("value"); ax[0].legend(fontsize=8, loc="upper left")
fig.suptitle("Only the order matters: dotted, the best strategy of the game; dashed, the strategy Athena prefers", fontsize=10)
fig.tight_layout(); fig.savefig("docs/figures/rank_shift.png", dpi=150); plt.close(fig)

# 2. parties nécessaires par audit pour une marge t, Hoeffding contre sous-gaussienne
t = np.linspace(0.01, 0.3, 200); K, g, s = 36, 0.05, 0.14
nh = np.log(2 * K / g) / (2 * t ** 2); ns = 2 * s ** 2 * np.log(2 * K / g) / t ** 2
fig, ax = plt.subplots(figsize=(7, 4))
ax.plot(t, nh, color="#c0392b", lw=2, label="Hoeffding margin (scores in [0,1] only)")
ax.plot(t, ns, color="#2471a3", lw=2, label="sub-Gaussian margin, $\\sigma = 0.14$ (an assumption)")
ax.axhline(50, color="k", ls=":", lw=1.2); ax.text(0.012, 55, "50 games per audit", ha="left", fontsize=8)
ax.set_yscale("log"); ax.set_xlabel("margin $t$ on every audited value (36 audits, confidence 95%)"); ax.set_ylabel("games needed per audit (log scale)")
ax.set_title("Games per audit needed for a margin $t$, with and without the variance assumption", fontsize=10); ax.legend(fontsize=8); ax.grid(alpha=0.3, which="major")
ax.yaxis.set_major_formatter(__import__("matplotlib.ticker", fromlist=["x"]).FuncFormatter(lambda v, _: f"{v:g}"))
fig.tight_layout(); fig.savefig("docs/figures/certificate_games.png", dpi=150); plt.close(fig)

# 3. schéma des résultats A, B, C
fig, ax = plt.subplots(figsize=(12, 2.6)); ax.axis("off"); ax.set_xlim(0, 12); ax.set_ylim(0, 2.6)
boxes = [(0.2, "A. Transfer by rank", "loss of Athena's choice\n<= 2 delta_rank\n(only the order of Athena matters)", "#eaf2f8"),
         (4.2, "B. Certificate from audits", "n games per audited policy\n=> loss <= computable bound\nwith probability 1 - gamma", "#fdf2e9"),
         (8.2, "C. Convergence of the loop", "audit, recalibrate, search again\n=> loss -> 2 nu\n(nu: what no calibration can fix)", "#eafaf1")]
for x0, title, txt, c in boxes:
    ax.add_patch(FancyBboxPatch((x0, 0.3), 3.6, 2.7, boxstyle="round,pad=0.05", fc=c, ec="k", lw=1.2))
    ax.text(x0 + 1.8, 2.0, title, ha="center", fontsize=11, weight="bold"); ax.text(x0 + 1.8, 1.25, txt, ha="center", va="center", fontsize=9.5)
for x0 in (3.85, 7.85):
    ax.annotate("", xy=(x0 + 0.3, 1.4), xytext=(x0, 1.4), arrowprops=dict(arrowstyle="->", lw=1.5))
ax.text(6, 0.08, "A says what to measure (the order), B how many games make it reliable, C what repeating the loop buys.", ha="center", fontsize=9, style="italic")
fig.tight_layout(); fig.savefig("docs/figures/results_abc.png", dpi=150); plt.close(fig)
print("ok")
