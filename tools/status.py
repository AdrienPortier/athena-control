"""Tableau de suivi en terminal.  python tools/status.py [--watch] [--dir state/progress]"""
import argparse
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from hoi.progress import fmt_dur, load_all, stale  # noqa: E402


def bar(f: float, w: int = 28) -> str:
    k = int(round(min(max(f, 0), 1) * w))
    return "[" + "#" * k + "." * (w - k) + f"] {100 * f:5.1f} %"


def render(recs: list[dict]) -> str:
    if not recs:
        return "Aucune exécution suivie."
    lines = []
    for r in recs:
        st = "MORT?" if stale(r) else r["status"]
        lines.append(f"{r['run_id']}  ·  {r['title']}  ·  {st}")
        lines.append(f"  type  : {r.get('kind_label', 'non précisé')}" + (f" — {r['detail']}" if r.get("detail") else ""))
        lines.append(f"  étape : {r['stage'] or '-'}  ({r['stage_done']}/{r['stage_total']} {r['unit']})")
        lines.append(f"  global: {bar(r['global_fraction'])}  ({r.get('bar_basis', '')})")
        e = r["eta"]
        if e.get("mean_s") is not None:
            lines.append(f"  temps : écoulé {fmt_dur(r['elapsed_s'])} · restant ≈ {fmt_dur(e['mean_s'])}"
                         f" ({fmt_dur(e.get('low_s'))} à {fmt_dur(e.get('high_s'))}) · fin vers {r['eta_clock'][11:16] if r['eta_clock'] else '?'}")
            lines.append(f"  base  : {e['basis']}")
        else:
            lines.append(f"  temps : écoulé {fmt_dur(r['elapsed_s'])} · restant : pas encore de mesure")
        if r.get("game"):
            g = r["game"]
            where = "date de jeu HOI4" if r.get("kind") in ("hoi4", "mixte") else "date simulée (moteur)"
            alive = f" · instance HOI4 {'vivante' if g['instance_alive'] else 'ARRÊTÉE'}" if r.get("kind") in ("hoi4", "mixte") else ""
            lines.append(f"  {where} : {g['current']} → {g['end']}{alive}")
        if r.get("results"):
            lines.append("  résultats provisoires : " + ", ".join(f"{k}={v}" for k, v in r["results"].items()))
        if r["status"] == "running" and r["idle_s"] > 120:
            lines.append(f"  ! aucun progrès depuis {fmt_dur(r['idle_s'])}")
        for a in r["alerts"][-3:]:
            lines.append(f"  ! {a['level']}: {a['message']}")
        lines.append("")
    return "\n".join(lines)


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--watch", action="store_true")
    ap.add_argument("--dir", default=None)
    a = ap.parse_args()
    while True:
        out = render(load_all(a.dir))
        if a.watch:
            print("\033[2J\033[H" + out, flush=True)
            time.sleep(2)
        else:
            print(out)
            return


if __name__ == "__main__":
    main()
