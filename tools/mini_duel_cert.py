"""Lot H (fin) : certificat de perte à partir de duels seuls (Prop. duelcert) contre certificat à partir des scores, même nombre de parties.
K candidats proposés par Athena (petit jeu) ; Athena choisit a_hat ; le certificat borne J(meilleur candidat) - J(a_hat)."""
import os, sys, json, itertools
import numpy as np
from scipy.stats import norm
from multiprocessing import Pool
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from hoi.mini_war import _run
STAR = np.array([1.8, 2.0, 1.8]); SD = 0.05; K = 6; GAM = 0.05; NS = [20, 80, 320]


def one(args):
    n, rep = args
    r = np.random.default_rng(rep)
    psi = STAR + r.uniform(-0.2, 0.2, 3)
    U = r.uniform(size=(2000, 5)); ja = _run(U, 0.6 * psi[0], 0.2 * psi[1], 2.0 * psi[2]); u0 = U[np.argmax(ja)]
    P = np.clip(u0 + 0.15 * r.normal(size=(300, 5)), 0, 1); jaP = _run(P, 0.6 * psi[0], 0.2 * psi[1], 2.0 * psi[2])
    C = P[np.argsort(-jaP)[:K]]; mu = _run(C, 0.6 * STAR[0], 0.2 * STAR[1], 2.0 * STAR[2]); ah = 0    # Athena choisit le premier
    loss = float(mu.max() - mu[ah])
    # duels : n duels par paire, une partie de chaque côté ; marges simultanées de Hoeffding sur les M = K(K-1)/2 probabilités
    M = K * (K - 1) // 2; td = np.sqrt(np.log(2 * M / GAM) / (2 * n)); cert_d = 0.0; wins = {}
    for i, j in itertools.combinations(range(K), 2):
        zi = np.clip(mu[i] + SD * r.normal(size=n), 0, 1); zj = np.clip(mu[j] + SD * r.normal(size=n), 0, 1)
        w = float(np.mean(zi > zj)); wins[(i, j)] = w; wins[(j, i)] = 1 - w
    for b in range(K):
        if b == ah: continue
        p_up = min(wins[(b, ah)] + td, 1.0)
        cert_d = max(cert_d, np.sqrt(2) * SD * norm.ppf(p_up) if p_up < 1 else np.inf)
    cert_d = max(cert_d, 0.0)
    # scores : chaque candidat joue n (K-1) parties (le même nombre que dans les duels) ; marge sous-gaussienne simultanée
    G = n * (K - 1); est = np.array([np.mean(np.clip(m + SD * r.normal(size=G), 0, 1)) for m in mu])
    ts = SD * np.sqrt(2 * np.log(2 * K / GAM) / G); cert_s = float(max(0.0, (est.max() - est[ah]) + 2 * ts))
    return dict(n=n, rep=rep, loss=loss, cert_duel=float(cert_d), cert_score=cert_s, ok_d=bool(loss <= cert_d + 1e-12), ok_s=bool(loss <= cert_s + 1e-12),
                gap_best=float(np.sort(mu)[-1] - np.sort(mu)[-2]))


if __name__ == "__main__":
    with Pool(4) as P: R = P.map(one, [(n, s) for n in NS for s in range(200)])
    json.dump(R, open("output/mini/duel_cert.json", "w"))
    for n in NS:
        A = [x for x in R if x["n"] == n]
        print(f"n={n} duels/pair ({n*(K-1)} games/policy): loss mean {np.mean([x['loss'] for x in A]):.4f} max {np.max([x['loss'] for x in A]):.4f}; "
              f"cert duel median {np.median([x['cert_duel'] for x in A]):.4f} cover {np.mean([x['ok_d'] for x in A]):.3f}; "
              f"cert score median {np.median([x['cert_score'] for x in A]):.4f} cover {np.mean([x['ok_s'] for x in A]):.3f}")
    import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(7.5, 4.3)); G = [n * (K - 1) for n in NS]
    for key, c, lab in (("cert_duel", "#d95f02", "certificate from duels only (Prop. duel certificate)"), ("cert_score", "#2471a3", "certificate from scores, same games"), ("loss", "k", "loss actually incurred (mean)")):
        v = [np.median([x[key] for x in R if x["n"] == n]) if key != "loss" else np.mean([x[key] for x in R if x["n"] == n]) for n in NS]
        ax.plot(G, v, "o-" if key != "loss" else "s--", color=c, lw=2, ms=6, label=lab)
    ax.axhline(0, color="k", lw=1); ax.set_xscale("log"); ax.set_yscale("symlog", linthresh=1e-3); ax.set_xticks(G); ax.set_xticklabels(G)
    ax.set_xlabel("games per candidate policy (log scale)"); ax.set_ylabel("bound on the loss of Athena's choice\n(median over 200 runs; lower = tighter)")
    ax.set_title("Certificate from duels only against certificate from scores, 6 candidates, small game", fontsize=10); ax.legend(fontsize=8); ax.grid(alpha=0.3, which="both")
    fig.tight_layout(); fig.savefig("docs/figures/mini_duel_cert.png", dpi=150)
