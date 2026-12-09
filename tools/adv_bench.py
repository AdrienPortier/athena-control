"""R4 : adversaires et humains sur boîte noire. J(u, β) = 0.9 exp(−Σ a_i (u_i − c_i − β d_i)²/D) : le comportement β de l'adversaire déplace l'optimum.
Ensemble de comportements ℬ_m = m valeurs de β dans [0,1] ; « humains » β_h ∈ [0,1] (dans la plage) et β_h ∈ (1, 1.5] (hors plage).
Politiques : θ_hist (optimale contre le comportement historique β0=0), θ_moy (moyenne sur ℬ_m), θ_rob (max-min sur ℬ_m).
Mesure : valeur contre l'humain le pire, et la borne J_H(θ,β_h) ≥ J^rob(θ) − ε_ℬ de la Prop. « Guarantee against an unmodelled human »."""
import json, numpy as np
from scipy.optimize import minimize
D, REPS = 4, 30
def mk(rep):
    r = np.random.default_rng(300 + rep)
    return r.uniform(1, 4, D), r.uniform(0.25, 0.75, D), r.choice([-1, 1], D) * r.uniform(0.3, 0.5, D)
def J(u, b, par):
    a, c, d = par
    return 0.9 * np.exp(-np.sum(a * (u - c - b * d) ** 2) / D)
def opt(f, rep, starts=8):
    r = np.random.default_rng(rep); best = None
    for u0 in r.uniform(size=(starts, D)):
        o = minimize(lambda u: -f(u), u0, bounds=[(0, 1)] * D, method="L-BFGS-B")
        if best is None or o.fun < best.fun: best = o
    return best.x
out = {}
for m in (2, 3, 5, 9):
    B = np.linspace(0, 1, m); rows = []
    for rep in range(REPS):
        par = mk(rep)
        mu = np.array([0.5 ** i for i in range(m)]); mu /= mu.sum()      # μ : l'IA historique (β proche de 0) est la plus probable
        th = {"hist": opt(lambda u: J(u, 0.0, par), rep),
              "moy": opt(lambda u: float(np.dot(mu, [J(u, b, par) for b in B])), rep),
              "rob": opt(lambda u: -np.max([-J(u, b, par) for b in B]) if False else min(J(u, b, par) for b in B), rep, 16)}
        hin = np.linspace(0, 1, 101); hout = np.linspace(1.0, 1.5, 51)
        row = {}
        for k, u in th.items():
            jr = min(J(u, b, par) for b in B)
            eps = max(min(abs(J(u, bh, par) - J(u, b, par)) for b in B) for bh in hin)
            worst_in = min(J(u, bh, par) for bh in hin); worst_out = min(J(u, bh, par) for bh in hout)
            row[k] = dict(J_rob=jr, eps=eps, worst_in=worst_in, worst_out=worst_out, bound_ok=bool(worst_in >= jr - eps - 1e-9), mean_in=float(np.mean([J(u, bh, par) for bh in hin])), J_mu=float(np.dot(mu, [J(u, b, par) for b in B])), J_hist=J(u, 0.0, par))
        rows.append(row)
    out[m] = {k: {f: float(np.mean([r[k][f] for r in rows])) for f in rows[0][k]} for k in ("hist", "moy", "rob")}
json.dump(out, open("output/adv_bench.json", "w"), indent=1); print(json.dumps(out, indent=1))
