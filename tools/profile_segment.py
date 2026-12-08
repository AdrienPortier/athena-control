# Usage: python tools/profile_segment.py <athena_dir>  (cProfile of 1939-09 -> 1940-03 from a tree checkpoint)
import cProfile, pstats, pickle, sys, time, datetime as dt, collections, os
ATH = sys.argv[1]; sys.path.insert(0, ATH)
eng = pickle.load(open(ATH + "/cache/continuous_tree/ger_p1_01_HOL_p2_03.pkl", "rb"))
w = eng.w; end = dt.date(1940, 3, 1); start = w.date
pr = cProfile.Profile(); t = time.perf_counter(); pr.enable()
while w.date < end:
    eng.day()
pr.disable(); wall = time.perf_counter() - t
st = pstats.Stats(pr); tot = st.total_tt
mods = collections.Counter()
for (fn, ln, name), (cc, nc, tt, ct, callers) in st.stats.items():
    key = os.path.basename(fn) if "hoi" in fn.replace("\\", "/").split("/")[-2:-1] + [""] or fn.endswith(".py") and "/hoi/" in fn.replace("\\", "/") else "(stdlib/numpy/C)"
    mods[key] += tt
print("segment", start, "->", w.date, "wall(profiled) %.0fs" % wall, "total_tt %.0fs" % tot)
for k, v in mods.most_common(14): print("  %-22s %5.1f%%  %6.1fs" % (k, 100 * v / tot, v))
print("--- top functions by own time")
rows = sorted(st.stats.items(), key=lambda kv: -kv[1][2])[:18]
for (fn, ln, name), (cc, nc, tt, ct, _) in rows:
    print("  %5.1f%% %6.1fs  calls=%-9d %s:%s %s" % (100 * tt / tot, tt, nc, os.path.basename(fn), ln, name))
