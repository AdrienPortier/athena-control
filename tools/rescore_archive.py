"""Re-note les parties archivées avec l'objectif courant (ObjectiveGer) à partir des faits finaux stockés."""
import json, sys, statistics as st
sys.path.insert(0, ".")
from hoi.objective_ger import ObjectiveGer, mean_cvar
o = ObjectiveGer()
d = json.load(open("output/tree_search_results.json", encoding="utf-8"))
by = {}
for e in d["episodes"]:
    z = o.score_features(e["final_x"], e["survived"], None, 0.0)   # aucune paix totale dans ces parties
    by.setdefault(e["name"], []).append((e["seed"], e["z"], z))
rows = []
for n, v in by.items():
    zo = [a[1] for a in v]; zn = [a[2] for a in v]
    rows.append(dict(name=n, k=len(v), old_mean=st.mean(zo), new_mean=st.mean(zn), old_J=mean_cvar(zo), new_J=mean_cvar(zn)))
old_rank = [r["name"] for r in sorted(rows, key=lambda r: -r["old_J"])]
new_rank = [r["name"] for r in sorted(rows, key=lambda r: -r["new_J"])]
allz = [(a[1], a[2]) for v in by.values() for a in v]
import numpy as np
x = np.array([a for a, b in allz]); y = np.array([b for a, b in allz])
from scipy.stats import spearmanr
out = dict(n_episodes=len(allz), n_policies=len(rows), mean_diff=float((y - x).mean()), min_diff=float((y - x).min()), max_diff=float((y - x).max()),
           pearson=float(np.corrcoef(x, y)[0, 1]), spearman=float(spearmanr(x, y).correlation),
           rank_same=old_rank == new_rank, old_top3=old_rank[:3], new_top3=new_rank[:3], rows=rows)
json.dump(out, open("output/rescore_archive.json", "w"), indent=1)
print({k: v for k, v in out.items() if k != "rows"})
for r in sorted(rows, key=lambda r: -r["new_J"])[:8]: print(r)
