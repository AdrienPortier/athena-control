"""Rejeu en temps de guerre : reprise (pickle) et ψ None vs ψ0 donnent-ils la même empreinte ?

Part d'un checkpoint de guerre existant (cache/continuous_tree) et avance de N jours de trois façons.
"""
import copy, datetime as dt, hashlib, pickle, sys

sys.path.insert(0, ".")
from hoi import calibration
from hoi.progress import Progress


def fp(e):
    w = e.w
    st = (w.date.isoformat(), str(w.rng.getstate() if hasattr(w.rng, "getstate") else w.rng.bit_generator.state),
          sorted((t, round(c.casualties, 6), len(c.divisions)) for t, c in w.countries.items()),
          sorted((i, s.owner, s.controller) for i, s in w.states.items()))
    return hashlib.md5(repr(st).encode()).hexdigest()


def run(e, days):
    end = e.w.date + dt.timedelta(days=days)
    while e.w.date < end:
        e.day()
    return fp(e)


def main(path, days=20):
    base = pickle.load(open(path, "rb"))
    out = {}
    with Progress("wartime_replay", "Rejeu en temps de guerre", kind="athena",
                  detail=f"{days} jours depuis {base.w.date}, {len(base.w.wars)} guerres") as pr:
        pr.stage("variantes", 4, "variantes")
        a = pickle.loads(pickle.dumps(base)); out["continu"] = run(a, days); pr.step()
        a2 = pickle.loads(pickle.dumps(base)); out["continu_bis"] = run(a2, days); pr.step()
        b = pickle.loads(pickle.dumps(base)); b = pickle.loads(pickle.dumps(b)); out["reprise"] = run(b, days); pr.step()
        c = pickle.loads(pickle.dumps(base)); calibration.apply(c.w, dict(calibration.DEFAULT_PSI)); out["psi0"] = run(c, days); pr.step()
    out["deterministe"] = out["continu"] == out["continu_bis"]
    out["reprise_ok"] = out["continu"] == out["reprise"]
    out["psi0_ok"] = out["continu"] == out["psi0"]
    print(out)
    return out


if __name__ == "__main__":
    main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 20)
