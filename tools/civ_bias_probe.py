"""Sonde du biais d'usines civiles : politique minimale (IA pure) contre 4 raffineries, trajectoire 1936."""
import sys
from concurrent.futures import ProcessPoolExecutor
sys.path.insert(0, ".")


def f(strat):
    from hoi.optimise import run
    s = run((strat, 104729, "1937-02-01", True))["series"]
    return [(x["date"][:7], x["civ"], x["mil"], x["divisions"]) for x in s if x["date"][5:7] in ("06", "10", "12", "01")]


if __name__ == "__main__":
    cases = [("IA pure", {}), ("4 raffineries", {"refineries": 4, "refineries_from": "1936-03-01"})]
    with ProcessPoolExecutor(2) as ex:
        for (n, _), out in zip(cases, ex.map(f, [c[1] for c in cases])):
            print(n, out)
