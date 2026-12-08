"""Dates de capitulation et États allemands : Athena (IA pure, historique) contre les deux parties du jeu déjà enregistrées."""
import sys
sys.path.insert(0, ".")
from hoi.optimise import run
from hoi.progress import Progress

if __name__ == "__main__":
    with Progress("war_timing", "Dates de guerre Athena vs jeu", kind="athena", detail="IA pure, 1936→1941-01, graine 104729") as pr:
        pr.stage("partie", 1, "partie")
        r = run(({}, 104729, "1941-01-01", True))
        pr.step()
    print("capitulations :", [(e["date"], e["loser"], e.get("victor")) for e in r["capitulations"]])
    print("series fin :", r["series"][-1])
