"""Figures du papier, redessinées pour être lisibles seules : titres en clair, axes explicites, légendes complètes."""
import json, glob, os
import numpy as np
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
plt.rcParams.update({"font.size": 10, "axes.titlesize": 10, "axes.labelsize": 9, "legend.fontsize": 8})
OUT = "docs/figures"; os.makedirs(OUT, exist_ok=True)
BLUE, RED, GREEN, GRAY, ORANGE = "#2471a3", "#c0392b", "#27ae60", "#7f8c8d", "#e67e22"

# ---------- 1. banc générique : convergence (3 colonnes x 2 lignes) ----------
def generic_convergence():
    R = json.load(open("output/generic/results.json"))
    dims = sorted({r["D"] for r in R}); nus = sorted({r["nu"] for r in R})
    col = {3: "tab:blue", 6: "tab:orange", 12: "tab:green"}
    fig, ax = plt.subplots(2, 3, figsize=(14, 8), sharex=True)
    heads = (("psi_err", "Error on the engine constants\n(largest |estimate - true value|; lower is better)"),
             ("sup_disc", "Prediction error of Athena\non 1500 policies never played in the game\n(largest |game value - Athena value|)"),
             ("regret", "Gap to the optimum G* of the policy returned\n(best value in the game - value of the returned policy;\n0 = optimal)"))
    for j, (key, title) in enumerate(heads):
        for i, nu in enumerate(nus):
            a = ax[i][j]
            for D in dims:
                rs = [r for r in R if r["D"] == D and r["nu"] == nu]
                M = np.array([[x[key] for x in r["rows"]] for r in rs]); ks = np.arange(M.shape[1])
                a.plot(ks, np.median(M, 0), "o-", color=col[D], label=f"{D} policy parameters")
                a.fill_between(ks, np.percentile(M, 25, 0), np.percentile(M, 75, 0), color=col[D], alpha=.15)
                if key == "regret":
                    a.axhline(np.median([r["regret_nocal"] for r in rs]), color=col[D], ls="--", lw=1)
                    a.axhline(np.median([r["regret_direct"] for r in rs]), color=col[D], ls=":", lw=1.6)
            if key == "sup_disc" and nu > 0: a.axhline(nu, color="k", ls="--", lw=1, label="floor nu: unavoidable model error")
            if key != "regret" or True: a.axhline(0, color="k", lw=0.8)
            a.set_title(title if i == 0 else "", fontsize=9); a.grid(alpha=.25)
            if i == 1: a.set_xlabel("iteration k (each iteration = 300 games in the black box)")
            a.legend(fontsize=7, loc="upper right")
        ax[0][j].set_ylabel("nu = 0: simulator can match the game" if j == 0 else "")
        ax[1][j].set_ylabel("nu = 0.05: simulator off by 0.05 whatever its constants" if j == 0 else "")
    from matplotlib.lines import Line2D
    fig.legend(handles=[Line2D([], [], color="k", ls="--", lw=1), Line2D([], [], color="k", ls=":", lw=1.6), Line2D([], [], color="k", lw=1)],
               labels=["gap to the optimum with NO calibration (Athena left at its starting constants)", "gap to the optimum of a direct search in the game with the same number of games",
                       "solid: the method; band = quartiles over 20 repetitions"], loc="lower center", ncol=3, fontsize=8)
    plt.tight_layout(rect=(0, 0.04, 1, 1)); plt.savefig(f"{OUT}/generic_convergence.png", dpi=110); plt.close()

# ---------- 2. R2a : pire cas contre pénalisé ----------
def r2a():
    R = {c: json.load(open(f"output/generic_r2a/{c}.json")) for c in ("minimax", "ridge")}
    fig, ax = plt.subplots(1, 3, figsize=(14, 4.4))
    col = {"minimax": RED, "ridge": BLUE}; nm = {"minimax": "worst-case criterion", "ridge": "penalized criterion"}
    for c, res in R.items():
        for nu, ls in ((0.0, "-"), (0.05, "--")):
            rr = [r for r in res if abs(r["nu"] - nu) < 1e-9]
            if not rr: continue
            g = np.array([x["games"] for x in rr[0]["rows"]])
            for j, key in enumerate(("psi_err", "sup_disc", "regret")):
                M = np.array([[x[key] for x in r["rows"]] for r in rr])
                ax[j].plot(g, np.median(M, 0), ls, color=col[c], label=f"{nm[c]}, nu={nu}")
                ax[j].fill_between(g, np.percentile(M, 25, 0), np.percentile(M, 75, 0), color=col[c], alpha=0.10)
    for a, t in zip(ax, ("Error on the engine constants\n(largest |estimate - true value|)", "Prediction error of Athena on 1500 unplayed policies\n(largest |game value - Athena value|)",
                         "Gap to the optimum G* of the policy returned\n(best value in the game - value of the returned policy)")):
        a.set_xlabel("games played in the black box so far"); a.set_title(t); a.grid(alpha=.3)
    ax[0].axhline(0, color="k", lw=0.8); ax[0].text(3550, 0.012, "0 = constants recovered exactly", ha="right", fontsize=7)
    ax[1].axhline(0.05, color="k", ls=":", lw=1.2); ax[1].text(3550, 0.057, "floor for nu = 0.05: unavoidable even with perfect constants", ha="right", fontsize=7)
    ax[1].axhline(0, color="k", lw=0.8); ax[1].text(3550, 0.008, "floor for nu = 0: perfect prediction", ha="right", fontsize=7)
    dr = float(np.median([r["regret_direct"] for res in R.values() for r in res if abs(r["nu"]) < 1e-9]))
    ax[2].axhline(0, color="k", lw=0.8); ax[2].axhline(dr, color="k", ls=":", lw=1.2); ax[2].text(3550, dr + 0.004, "gap to the optimum of a direct search in the game, same games", ha="right", fontsize=7)
    ax[2].text(3550, 0.008, "0 = optimal policy found", ha="right", fontsize=7)
    ax[0].legend(); fig.text(0.5, 0.005, "Lower is better in all three panels; black lines are the reference. Median over 10 repetitions; bands: quartiles. nu = unavoidable model error of the simulator (0 or 0.05)." + chr(10) + "Prediction error = largest gap between the game value and the Athena value over 1500 policies never played. Gap to the optimum G* = best game value minus game value of the returned policy.", ha="center", fontsize=7)
    plt.tight_layout(rect=(0, 0.08, 1, 1)); plt.savefig(f"{OUT}/r2a_penalized.png", dpi=125); plt.close()

# ---------- 3. R2b : vitesse ----------
def r2b():
    b = json.load(open("output/generic_r2b/ridge.json"))
    fig, ax = plt.subplots(1, 2, figsize=(12, 4.4))
    for D, col in ((3, "#1f77b4"), (6, "#2ca02c"), (12, "#d62728")):
        rr = [r for r in b if r["D"] == D]
        g = np.array([x["games"] for x in rr[0]["rows"]], float)
        M = np.array([[x["sup_disc"] for x in r["rows"]] for r in rr]); ex = np.maximum(np.median(M, 0) - 0.05, 1e-4)
        ax[0].loglog(g, ex, color=col, label=f"{D} policy parameters")
        ax[0].loglog(g, ex[0] * (g / g[0]) ** (-1.0 / (D + 2)), color=col, ls=":", lw=1, alpha=0.8)
        R = np.array([[x["regret"] for x in r["rows"]] for r in rr]); ax[1].semilogx(g, np.median(R, 0), color=col, label=f"{D} policy parameters")
    ax[0].set_title("Prediction error of Athena on unplayed policies,\nabove the unavoidable floor nu = 0.05 (log-log)")
    ax[0].set_xlabel("games played in the black box so far (log scale)"); ax[0].set_ylabel("largest |game value - Athena value| minus 0.05")
    ax[1].set_title("Gap to the optimum G* of the policy returned\n(best value in the game - value of the returned policy)"); ax[1].set_xlabel("games played in the black box so far (log scale)")
    for a in ax: a.grid(alpha=.3, which="both"); a.legend()
    fig.text(0.5, 0.005, "Median over 6 repetitions, nu = 0.05, penalized criterion. Solid: measured. Dotted (same colour): reference, the decrease B^(-1/(D+2)) predicted by the theory, started at the first measured point.\n"
                         "Prediction error = largest gap between game value and Athena value over unplayed policies; gap to the optimum = best game value minus game value of the returned policy. The solid curves flatten after about 1500 games.", ha="center", fontsize=7)
    plt.tight_layout(rect=(0, 0.08, 1, 1)); plt.savefig(f"{OUT}/r2b_rate.png", dpi=125); plt.close()

# ---------- 4. R5 : les runs sur le jeu synthétique de contrôle ----------
def r5():
    runs = [("1. grid search,\n3 games/audit", "output/h2/nu0/truth.json"), ("2. penalized,\n10 games/audit", "output/h2/nu0_ridge/truth.json"),
            ("3. audits chosen\nfor sensitivity", "output/h2/nu0_ridge_excite/truth.json"), ("4. Athena score\naveraged on 3 seeds", "output/h2/nu0_ridge_ja3/truth.json"),
            ("5. penalty scaled\nto measured noise", "output/h2/nu0_ridge_sd0.0043/truth.json")]
    runs = [(n, f) for n, f in runs if os.path.exists(f)]
    T = [json.load(open(f)) for _, f in runs]; x = np.arange(len(T))
    fig, ax = plt.subplots(1, 2, figsize=(13, 4.6))
    ec = [t["psi_error"]["industry.speed_civ"] for t in T]; em = [t["psi_error"]["industry.speed_mil"] for t in T]
    ax[0].bar(x - 0.2, ec, 0.4, color=RED, label="parameter 1 (true value 1.25)"); ax[0].bar(x + 0.2, em, 0.4, color=BLUE, label="parameter 2 (true value 1.15)")
    ax[0].axhline(0, color="k", lw=.8); ax[0].set_ylabel("estimate - true value (0 = recovered exactly)")
    ax[0].set_title("How well the method recovers the two hidden engine constants\n(4 iterations, 4 audits each; calibration run on the hidden engine)")
    mae = [t["unaudited"]["mae_hat"] for t in T]; base = [t["unaudited"]["mae_one"] for t in T]
    ax[1].bar(x - 0.2, base, 0.4, color=GRAY, label="Athena with the starting constants (no calibration)"); ax[1].bar(x + 0.2, mae, 0.4, color=GREEN, label="Athena with the calibrated constants")
    for xi, m, b in zip(x, mae, base): ax[1].text(xi + 0.2, m + 0.0006, f"x{b / m:.1f}", ha="center", fontsize=8)
    ax[1].set_ylabel("mean |game value - Athena value|"); ax[1].set_title("Prediction error on 10 policies never played in the hidden engine\n(lower is better; xN = reduction compared with no calibration)")
    for a in ax: a.set_xticks(x); a.set_xticklabels([n.replace(' ', chr(10), 1) if len(n) > 22 and chr(10) not in n else n for n, _ in runs], fontsize=7.5); a.legend(fontsize=8); a.grid(alpha=.25, axis="y")
    plt.tight_layout(); plt.savefig(f"{OUT}/r5_runs.png", dpi=125); plt.close()

# ---------- 5. balayage d'identifiabilité ----------
def identif():
    s = json.load(open("output/examples/identif_sweep.json")); m = np.array(s["mean"])
    fig, ax = plt.subplots(figsize=(8, 4.6))
    for i in range(m.shape[0]): ax.plot(s["civ"], m[i], "o-", ms=4, label=f"policy {i + 1}")
    ax.axvspan(1.12, 1.25, color=ORANGE, alpha=0.15); ax.text(1.185, ax.get_ylim()[0] + 0.002, "the two values the\nmethod could not tell apart", ha="center", fontsize=8)
    ax.set_xlabel("parameter 1 of the engine"); ax.set_ylabel("score of the policy in the engine (6 games each, mean)")
    ax.set_title("Is parameter 1 detectable? Yes: the score changes by 0.005 to 0.012\nbetween 1.12 and 1.25, for a noise of only 0.0013 (mean of 10 games)")
    ax.legend(fontsize=7, ncol=2); ax.grid(alpha=.3); plt.tight_layout(); plt.savefig(f"{OUT}/identif_sweep.png", dpi=125); plt.close()

# ---------- 6. certificat contre gap to the optimum ----------
def cert():
    c = json.load(open("output/generic_r2b/summary.json"))["r2c"]; ks = list(c); x = np.arange(len(ks))
    lab = [f"{k.split('_')[0].replace('D', '')} policy parameters,\nnu = {k.split('nu')[1]}" for k in ks]
    fig, ax = plt.subplots(figsize=(8, 4.6))
    ax.bar(x - 0.2, [c[k]["cert_median"] for k in ks], 0.4, color=RED, label="certificate: bound announced by the method (median)")
    ax.bar(x + 0.2, [c[k]["regret_median"] for k in ks], 0.4, color=GREEN, label="gap to the optimum actually measured (median)")
    ax.axhline(1, color="k", ls="--"); ax.text(len(ks) - 0.5, 1.03, "1 = the whole range of possible scores: a bound above it says nothing", ha="right", fontsize=8)
    ax.set_xticks(x); ax.set_xticklabels(lab, fontsize=8); ax.set_ylabel("loss with respect to the best policy of the game")
    ax.set_title("The certificate is correct but empty: it announces a loss above 1.5,\nwhile the loss actually observed is below 0.03"); ax.legend(fontsize=8, loc="upper center", bbox_to_anchor=(0.5, -0.17)); ax.grid(alpha=.25, axis="y")
    for xi, k in zip(x, ks): ax.text(xi + 0.2, c[k]["regret_median"] + 0.02, f"{c[k]['regret_median']:.3f}", ha="center", fontsize=8); ax.text(xi - 0.2, c[k]["cert_median"] + 0.02, f"{c[k]['cert_median']:.2f}", ha="center", fontsize=8)
    fig.text(0.5, 0.005, "Certificate = 2 x (largest audited gap game / Athena + statistical margin): guaranteed upper bound on the loss." + chr(10) + "Gap to the optimum G* = best game value minus game value of the policy returned. Reference: dashed line at 1 (whole range of scores);" + chr(10) + "a useful certificate would sit close to the green bars.", ha="center", fontsize=7)
    plt.tight_layout(rect=(0, 0.1, 1, 1)); plt.savefig(f"{OUT}/certificate.png", dpi=125); plt.close()

# ---------- 7. adversaires ----------
def adv():
    a = json.load(open("output/adv_bench.json"))["5"]; lab = ["hist", "moy", "rob"]; w = 0.27
    fig, ax = plt.subplots(figsize=(9, 4.8))
    for j, (k, c, nm) in enumerate((("J_hist", GRAY, "against the historical opponent"), ("worst_in", BLUE, "against the worst opponent within the assumed range"),
                                    ("worst_out", RED, "against the worst opponent outside the assumed range"))):
        v = [a[l][k] for l in lab]; ax.bar(np.arange(3) + (j - 1) * w, v, w, color=c, label=nm)
        for xi, vi in zip(np.arange(3) + (j - 1) * w, v): ax.text(xi, vi + 0.01, f"{vi:.2f}", ha="center", fontsize=7)
    ax.set_xticks(range(3)); ax.set_xticklabels(["policy optimised against\nthe historical opponent", "policy optimised against\nthe average of the range", "robust policy\n(best worst case in the range)"], fontsize=8)
    top = a["hist"]["J_hist"]; ax.axhline(top, color="k", ls=":", lw=1.2); ax.text(2.45, top + 0.012, "reference: best score reachable against the historical opponent", ha="right", fontsize=7)
    ax.set_ylabel("score of the policy (higher is better; reference = dotted line)"); ax.set_ylim(0, 1.05)
    ax.set_title("Price and benefit of robustness against an uncertain human opponent\n(5 opponent types; synthetic benchmark)"); ax.legend(fontsize=8, loc="upper center", bbox_to_anchor=(0.5, -0.2), ncol=1); ax.grid(alpha=.25, axis="y")
    plt.tight_layout(); plt.savefig(f"{OUT}/adversary.png", dpi=125); plt.close()

if __name__ == "__main__":
    for f in (generic_convergence, r2a, r2b, r5, identif, cert, adv): f(); print("ok", f.__name__)
