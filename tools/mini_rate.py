"""Expérience 14 : vitesse de l'erreur de prédiction en fonction du nombre de parties (petit jeu, nu = 0, moindres carrés)."""
import os, sys, json, numpy as np
from multiprocessing import Pool
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mini_split as ms
ms.IT = 40
def job(s):
    ms.IT = 40; return ms.run((0.0, "least squares", 6, s))
if __name__ == "__main__":
    if os.environ.get("REPLOT") != "1":
        with Pool(4) as P: R = P.map(job, range(20))
        json.dump(R, open("output/mini/rate.json", "w"))
    R = json.load(open("output/mini/rate.json"))
    E = np.array([[r["err"] for r in x["rows"]] for x in R]); B = 120 * np.arange(1, 41)
    med = np.median(E, 0); sl = np.polyfit(np.log(B[4:]), np.log(med[4:]), 1)[0]
    print("slope", sl, "err at 600", med[4], "at 4800", med[-1])
    fig, ax = plt.subplots(figsize=(7, 4.5))
    ax.fill_between(B, np.percentile(E, 25, 0), np.percentile(E, 75, 0), color="#2471a3", alpha=0.15)
    ax.plot(B, med, "o-", color="#2471a3", ms=3, lw=2, label=f"measured (median of 20 runs), fitted slope {sl:.2f}")
    for p_, c, lab in ((-0.5, "k", "slope -1/2 (parametric rate)"), (-1 / 7, "#c0392b", "slope -1/7 (Prop. 5.10, D = 5)")):
        ax.plot(B, med[4] * (B / B[4]) ** p_, "--", color=c, lw=1.5, label=lab)
    ax.set_xscale("log"); ax.set_yscale("log"); ax.set_xlabel("total games B played in the game (log scale)"); ax.set_ylabel("prediction error on 400 unplayed policies\n(mean |game - Athena|, log scale)")
    ax.set_title("Rate of the prediction error, small game, nu = 0, least squares", fontsize=10); ax.legend(fontsize=8); ax.grid(alpha=0.3, which="both")
    fig.tight_layout(); fig.savefig("../docs/figures/mini_rate.png" if os.getcwd().endswith("tools") else "docs/figures/mini_rate.png", dpi=150)
