"""Exemple chiffré : nouveauté ν et distance du schéma entre politiques archivées."""
import json, sys
sys.path.insert(0, ".")
from hoi import schema
slots = schema.build_slots()
tsr = json.load(open("output/tree_search_results.json", encoding="utf-8"))
best = max(tsr["cvar_ranking"], key=lambda r: r["cvar_objective"])
worst_b = tsr["cvar_ranking"][1]
base = json.load(open("output/strat_default.json", encoding="utf-8"))
if "strategy" in base: base = base["strategy"]
def d_slot(s, a, b):
    if s.kind in ("bool", "choice"):
        return 0.0 if a == b else 1.0
    if a is None or b is None:
        return 0.0 if a is b else 1.0
    lo, hi = s.domain
    return abs(float(a) - float(b)) / (hi - lo) if hi > lo else 0.0
def dist(v, w):
    tot = 0.0; diff = []
    for s in slots:
        x, y = v.get(s.name, s.default), w.get(s.name, s.default)
        d = d_slot(s, x, y)
        if d > 1e-9: diff.append((s.name, s.kind, x, y, round(d, 3)))
        tot += d
    return tot, diff
vb = schema.slot_values(best["strategy"]); v2 = schema.slot_values(worst_b["strategy"]); v0 = {}
out = {"n_slots": len(slots), "kinds": {k: sum(1 for s in slots if s.kind == k) for k in ("choice", "weight", "bool", "real")}}
nb, db = dist(vb, v0); n2, d2 = dist(v2, v0); dbb, _ = dist(vb, v2)
out["nu_best_vs_default"] = nb; out["n_changed_best"] = len(db)
out["nu_second_vs_default"] = n2; out["n_changed_second"] = len(d2)
out["dist_best_second"] = dbb; out["mean_dist_best_second"] = dbb / len(slots)
out["top_changes_best"] = sorted(db, key=lambda t: -t[4])[:8]
json.dump(out, open("output/examples_schema.json", "w"), indent=1, default=str)
print(json.dumps(out, indent=1, default=str))
