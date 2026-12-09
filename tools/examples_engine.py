"""Exemples chiffrés du papier tirés des sorties archivées (sans lancer le jeu)."""
import json, sys
sys.path.insert(0, ".")
from hoi.objective_ger import ObjectiveGer, mean_cvar, _unit
from hoi.value_learner import campaign_quality, major_conquest_score
obj = ObjectiveGer()
d = json.load(open("output/tree_search_results.json", encoding="utf-8"))
eps = {}
for e in d["episodes"]:
    eps.setdefault(e["name"], []).append(e)
res = {}
def decompose(e):
    fx = e["final_x"]
    ct = _unit(fx.get("focus_tree_conquest", 0.0))
    cm = _unit(major_conquest_score(fx, tag="GER"))
    q = _unit(campaign_quality(fx))
    z = 0.10*ct + 0.45*cm + 0.15*q
    return dict(name=e["name"], seed=e["seed"], c_tree=ct, c_maj=cm, q=q, z_no_peace=z, z_archived=e["z"],
                survived=e["survived"], capitulations=e["capitulations"], score_recomputed=obj.score_features(fx, e["survived"], None, 0) )
best = max(d["cvar_ranking"], key=lambda r: r["cvar_objective"])
res["best_name"] = best["name"]
res["best_episodes"] = [decompose(e) for e in eps.get(best["name"], [])]
res["baseline"] = {k: d["baseline_cvar"][k] for k in ("z_values","mean_z","cvar_objective")}
res["best"] = {k: best[k] for k in ("z_values","mean_z","cvar_objective")}
res["J_eta"] = {str(eta): mean_cvar(best["z_values"], eta, 0.25) for eta in (0.0, 0.3, 0.6, 1.0)}
res["J_eta_baseline"] = {str(eta): mean_cvar(d["baseline_cvar"]["z_values"], eta, 0.25) for eta in (0.0, 0.3, 0.6, 1.0)}
json.dump(res, open("output/examples_engine.json", "w"), indent=1)
print(json.dumps(res, indent=1)[:3500])
fx = eps[best["name"]][0]["final_x"] if eps.get(best["name"]) else {}
print(sorted(fx)[:40])
