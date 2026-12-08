"""N2 : compare, état par état, les bâtiments d'Athena au 1936-01-01 avec le dump du jeu (output/hoi4_states_1936.log)."""
import re, sys, collections
sys.path.insert(0, ".")
from hoi.setup import new_world
from hoi.world import Settings

G = collections.defaultdict(lambda: {"civ": 0, "mil": 0, "dock": 0, "cores": set()})
for l in open("output/hoi4_states_1936.log", encoding="utf-8", errors="ignore"):
    m = re.search(r"ATHENA_ST_B\|(\d+)\|(civ|mil|dock)>(\d)", l)
    if m:
        s = G[int(m[1])]; s[m[2]] = max(s[m[2]], int(m[3]) + 1)
    m = re.search(r"ATHENA_ST_B\|(\d+)\|core=(\w+)", l)
    if m:
        G[int(m[1])]["cores"].add(m[2])
seen = {int(m[1]) for l in open("output/hoi4_states_1936.log", encoding="utf-8", errors="ignore") for m in [re.search(r"ATHENA_ST\|(\d+)\|", l)] if m}
w = new_world(Settings(seed=1, historical=True), journal=False)
tot = collections.Counter()
for t in ("ENG", "FRA", "JAP", "USA", "GER"):
    for s in sorted(w.owned[t]):
        b = w.states[s].buildings
        a = {"civ": int(b.get("industrial_complex", 0)), "mil": int(b.get("arms_factory", 0)), "dock": int(b.get("dockyard", 0))}
        g = G[s] if s in seen else None
        if g is None:
            print(t, s, "absent du dump du jeu (propriétaire différent ?)"); continue
        for k in ("civ", "mil", "dock"):
            if min(g[k], 5) != min(a[k], 5):
                core = "core" if t in w.states[s].cores else "NONCORE"
                print(t, s, k, "Athena", a[k], "jeu>=", g[k], core)
                tot[(t, k)] += a[k] - g[k]
print(dict(tot))
