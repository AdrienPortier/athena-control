"""Lot C : comparaisons appariées (graines communes). Bruit : choc d'ennemi E*exp(0.2 z) et choc sur l'exposant a (non monotone), tirés par partie. Première version (choc E seul) : rho=0.9997, comparaison triviale, abandonnée.
Intuition à la main : deux politiques a, b, écart vrai g. Non apparié : Var(diff)=2 s^2/n ; apparié : 2 s^2 (1-rho)/n, rho = corrélation des scores sous le même choc.
Si rho~0.9, la variance de la différence est divisée par 5 ; si rho~0, rien ne change. Référence théorique : P(bon ordre) = Phi(g sqrt(n)/sd_diff)."""
import os, sys
import numpy as np
from math import erf, sqrt
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from hoi.mini_war import _run
STAR = (1.8, 2.0, 1.8); SIG = 0.2
Phi = lambda x: 0.5 * (1 + erf(x / sqrt(2)))
def score(u, z):
    z = np.asarray(z); z2 = np.cos(7.0 * z + 1.0)  # second shock, deterministic function of the same draw: hits the exponent a, non-monotone
    return _run(np.asarray(u), 0.6 * STAR[0] * np.exp(0.5 * z2), 0.2 * STAR[1], 2.0 * STAR[2] * np.exp(SIG * z))
r = np.random.default_rng(3)
pairs = []
while len(pairs) < 200:
    a, b = r.uniform(size=5), r.uniform(size=5); z = r.normal(size=4000)
    ma, mb = score(a, z).mean(), score(b, z).mean(); g = abs(ma - mb)
    if 0.005 < g < 0.08: pairs.append((a, b, g, ma > mb))
ns = (1, 2, 5, 10, 20, 50, 100, 200)
def correct(paired, n, reps=300):
    out = []
    for a, b, g, ab in pairs[:100]:
        c = 0
        for _ in range(reps // 3):
            za = r.normal(size=n); zb = za if paired else r.normal(size=n)
            c += ((score(a, za).mean() > score(b, zb).mean()) == ab)
        out.append(c / (reps // 3))
    return float(np.mean(out))
# rho et sd_diff mesurés sur les paires
rho = []; sdd_p = []; sdd_u = []
for a, b, g, ab in pairs[:100]:
    z = r.normal(size=3000); sa, sb = score(a, z), score(b, z); rho.append(np.corrcoef(sa, sb)[0, 1]); sdd_p.append(np.std(sa - sb)); sdd_u.append(sqrt(np.var(sa) + np.var(sb)))
gaps = np.array([p[2] for p in pairs[:100]]); sp, su = np.array(sdd_p), np.array(sdd_u)
print("rho median", np.median(rho), "sd diff paired", np.median(sp), "unpaired", np.median(su), flush=True)
cp = [correct(True, n) for n in ns]; cu = [correct(False, n) for n in ns]
tp = [float(np.mean([Phi(g * sqrt(n) / s) for g, s in zip(gaps, sp)])) for n in ns]; tu = [float(np.mean([Phi(g * sqrt(n) / s) for g, s in zip(gaps, su)])) for n in ns]
print(list(zip(ns, np.round(cu, 3), np.round(cp, 3))), flush=True)
fig, ax = plt.subplots(figsize=(8, 5.2))
ax.plot(ns, cu, "o-", color="#7f8c8d", label="unpaired (independent shocks)"); ax.plot(ns, cp, "o-", color="#2471a3", label="paired (same shock for both policies)")
ax.plot(ns, tu, "--", color="#7f8c8d", lw=1.2, label="Gaussian prediction, unpaired"); ax.plot(ns, tp, "--", color="#2471a3", lw=1.2, label="Gaussian prediction, paired")
ax.axhline(1.0, color="k", lw=0.8); ax.axhline(0.5, color="gray", ls=":", lw=1); ax.text(ns[-1], 0.51, "0.5 = coin toss", ha="right", fontsize=7)
ax.set_xscale("log"); ax.set_ylim(0.45, 1.02); ax.grid(alpha=.25, which="both"); ax.set_xlabel("games per policy n (log scale)"); ax.set_ylabel("probability of ranking the two policies correctly\n(1 = always right)")
ax.set_title(f"Paired comparison of two policies (median correlation rho = {np.median(rho):.2f})", fontsize=10); ax.legend(fontsize=8, loc="center right")
fig.text(0.5, 0.005, "100 pairs of random policies with true gap between 0.005 and 0.08; shock = enemy strength x exp(0.2 z) and exponent a x exp(0.5 cos(7z+1))" + chr(10) + "100 draws per pair and point.", ha="center", fontsize=7)
plt.tight_layout(rect=(0, 0.03, 1, 1)); plt.savefig("docs/figures/mini_paired.png", dpi=120)
