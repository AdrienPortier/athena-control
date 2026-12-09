"""Comparatif avant/après la correction du gap to the optimum (vrai optimum, recherche réelle dans Athena).
Avant : output/mini/before_gapfix/*.json ; après : output/mini/*.json. Écrit output/mini/gapfix/compare.md."""
import json, os
import numpy as np
B, A = "output/mini/before_gapfix", "output/mini"
L = []
def load(d, f):
    p = os.path.join(d, f)
    return json.load(open(p)) if os.path.exists(p) else None
def last(rows, k): return [r["rows"][-1][k] for r in rows]
def line(name, fb, fa, key, sel, agg=np.median):
    vb, va = load(B, fb), load(A, fa)
    def v(R):
        if R is None: return "—"
        R = R["R"] if isinstance(R, dict) and "R" in R else R
        x = [r for r in R if sel(r)]
        return f"{agg(last(x, key)):.4f} (n={len(x)})" if x else "—"
    L.append(f"| {name} | {key} | {v(vb)} | {v(va)} |")
def freed(name, fb, fa, kt, mode="auto"):
    def v(R):
        if R is None: return "—"
        R = R["R"] if isinstance(R, dict) and "R" in R else R
        x = [r for r in R if r["kt"] == kt and r.get("mode", "auto") == mode]
        if not x: return "—"
        f = [r["freed"] for r in x]
        return f"freed {sum(q is not None for q in f)}/{len(f)}, psi4 {sum(q is not None and q[0] == 'p4' for q in f)}"
    L.append(f"| {name} | step 4, kt={kt} | {v(load(B, fb))} | {v(load(A, fa))} |")
L += ["| expérience | quantité | avant | après |", "|---|---|---|---|"]
for kt in (0.0, 0.2):
    for m in ("none", "auto"):
        for k in ("err", "regret"):
            line(f"Exp. 13 base, kt={kt}, {m}", "repair.json", "repair.json", k, lambda r, kt=kt, m=m: r["kt"] == kt and r["mode"] == m)
    freed("Exp. 13 base (corr.)", "repair.json", "repair.json", kt)
    freed("Exp. 13 calibrated thr.", "repair_cal.json", "repair_cal.json", kt)
    for f in ("repair_holdout_fit_3.json", "repair_holdout_ls_3.json", "repair_holdout_fit_6.json", "repair_holdout_cv_3.json"):
        fb = f if os.path.exists(os.path.join(B, f)) else {"repair_holdout_fit_3.json": "repair_holdout.json", "repair_holdout_cv_3.json": "repair_holdout_cv.json"}.get(f, f)
        freed(f"Exp. 13 {f[15:-5]}", fb, f, kt)
        line(f"Exp. 13 {f[15:-5]}, kt={kt}", fb, f, "regret", lambda r, kt=kt: r["kt"] == kt)
for kt in (0.0, 0.2):
    for ru in ("random", "farthest point", "most sensitive to psi"):
        for k in ("err", "regret"):
            line(f"Exp. 10 active, kt={kt}, {ru}", "active.json", "active.json", k, lambda r, kt=kt, ru=ru: r["kt"] == kt and r.get("rule") == ru)
    for m in ("scores", "duels"):
        for k in ("err", "drank", "regret"):
            line(f"Exp. 11 duels, kt={kt}, {m}", "duels.json", "duels.json", k, lambda r, kt=kt, m=m: r["kt"] == kt and r.get("mode") == m)
for c in ("minimax", "rank"):
    for p in (False, True):
        for k in ("regret", "err", "drank"):
            line(f"Exp. 9 paired loop, {c}, paired={p}", "paired_loop.json", "paired_loop.json", k, lambda r, c=c, p=p: r["crit"] == c and r["paired"] == p)
for kt in (0.0, 0.2):
    for c in ("worst-case", "least squares"):
        for nA in (3, 6, 12, 24):
            for k in ("err", "regret"):
                line(f"Exp. 6 split, kt={kt}, {c}, {nA} audits", "split.json", "split.json", k, lambda r, kt=kt, c=c, nA=nA: r["kt"] == kt and r["crit"] == c and r["nA"] == nA, np.mean if k == "regret" else np.median)
open("output/mini/gapfix/compare.md", "w", encoding="utf-8").write("\n".join(L) + "\n"); print("\n".join(L))
