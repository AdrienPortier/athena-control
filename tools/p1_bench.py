"""Lot P1 : chronomètre une campagne courte et donne une empreinte du résultat (porte GB : même empreinte avant/après)."""
import hashlib, json, sys, time
sys.path.insert(0, ".")
from hoi.optimise import run

PSI = json.loads(sys.argv[sys.argv.index("--psi") + 1]) if "--psi" in sys.argv else None
if PSI is not None:
    from hoi import psi as _psi
    from hoi.engine import Engine
    _start = Engine.start
    def _wrapped(self, *a, **k):
        r = _start(self, *a, **k)
        _psi.apply(self, PSI)
        return r
    Engine.start = _wrapped
END = sys.argv[1] if len(sys.argv) > 1 else "1938-01-01"
t = time.perf_counter()
r = run(({}, 104729, END, True))
wall = time.perf_counter() - t
def clean(x):
    if isinstance(x, dict): return {k: clean(v) for k, v in sorted(x.items(), key=lambda kv: str(kv[0])) if "time" not in str(k) and "wall" not in str(k)}
    if isinstance(x, (list, tuple)): return [clean(v) for v in x]
    if isinstance(x, float): return round(x, 9)
    return re.sub(r" at 0x[0-9a-f]+", "", x) if isinstance(x, str) else (x if isinstance(x, (int, bool, type(None))) else re.sub(r" at 0x[0-9a-f]+", "", repr(x)))
import re
if "--dump" in sys.argv: json.dump(clean(r), open(sys.argv[sys.argv.index("--dump")+1], "w"), indent=1, sort_keys=True, default=str)
h = hashlib.sha256(json.dumps(clean(r), sort_keys=True, default=str).encode()).hexdigest()[:16]
print(f"BENCH end={END} wall={wall:.1f}s hash={h}")
