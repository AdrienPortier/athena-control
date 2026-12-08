"""Differential & metamorphic validation of Athena against native HOI4 saves and telemetry logs.

Supports two native HOI4 data sources:
  1. `game.log` lines emitted by `tools/athena_telemetry_mod/` (`ATHENA|date|tag|civ=...|...`)
  2. Plain-text `.hoi4` savegames (`save_as_binary=no` in HOI4 `settings.txt`)

Usage (from sim/):
  python tools/validate_hoi4.py --log <path/to/game.log> --end 1939-08-01
  python tools/validate_hoi4.py --save <path/to/init_1936.hoi4>
"""
import argparse
import collections
import datetime as dt
import json
import os
import re
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np

SIM_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, SIM_DIR)

from hoi import calibration, forces, fuel, modifiers
from hoi.engine import Engine
from hoi.setup import new_world
from hoi.world import Settings

MAJORS = ("GER", "FRA", "ENG", "SOV", "ITA", "USA", "JAP")
LINE_RE = re.compile(r"ATHENA[12]?\|([^|]+)\|([A-Z]{3})\|(.+)")
KV_RE = re.compile(r"([a-z_]+)=([-+]?\d+(?:\.\d+)?)")
ALL_FIELDS = (
    "civ", "mil", "dock", "free_civ",
    "mp", "pp", "stab", "ws", "cp",
    "divs", "ships", "casualties", "war",
    "steel", "alu", "rubber", "oil", "tungsten", "chromium",
    "fuel", "fuel_ratio", "xp_army", "xp_air", "xp_navy",
    "states", "surrender",
)


def _parse_hoi4_date(raw):
    """Parse HOI4 date strings like '1936.1.1', ' 12:00, 1 January, 1936', or '1936-01-01'."""
    s = re.sub(r"^\d{1,2}:\d{2},\s*", "", raw.strip())
    m = re.match(r"(\d{4})[.\-/](\d{1,2})[.\-/](\d{1,2})", s)
    if m:
        return dt.date(int(m[1]), int(m[2]), int(m[3]))
    for fmt in ("%d %B, %Y", "%B %d, %Y", "%d %b, %Y", "%Y.%m.%d"):
        try:
            return dt.datetime.strptime(s, fmt).date()
        except ValueError:
            pass
    return None


def parse_game_log(log_path):
    """Parse ATHENA / ATHENA1 / ATHENA2 monthly telemetry lines from HOI4 logs/game.log."""
    merged = collections.defaultdict(lambda: collections.defaultdict(dict))
    with open(log_path, "r", encoding="utf-8", errors="replace") as f:
        for line in f:
            m = LINE_RE.search(line)
            if not m:
                continue
            day = _parse_hoi4_date(m[1])
            tag = m[2]
            if day is None or tag not in MAJORS:
                continue
            d_iso = day.isoformat()
            row = merged[tag][d_iso]
            row["date"] = d_iso
            for k, v in KV_RE.findall(m[3]):
                row[k] = float(v)
    out = {}
    for tag, by_date in merged.items():
        out[tag] = [by_date[d] for d in sorted(by_date)]
    return out


def parse_hoi4_save(save_path, tags=MAJORS):
    """Fast streaming parser for plain-text .hoi4 saves (`save_as_binary=no`)."""
    date_str = None
    out = {}
    target_set = set(tags)
    in_countries = False
    cur_tag = None
    depth = 0
    tag_depth = None
    buf = []

    with open(save_path, "r", encoding="utf-8", errors="replace") as f:
        for line in f:
            if date_str is None and line.startswith("date="):
                m = re.search(r'"(\d{4}\.\d{1,2}\.\d{1,2})', line)
                if m:
                    date_str = _parse_hoi4_date(m[1]).isoformat()
            if not in_countries:
                if line.startswith("countries={"):
                    in_countries = True
                    depth = 1
                continue
            opens = line.count("{")
            closes = line.count("}")
            if cur_tag is None and depth == 1:
                m = re.match(r"^\t([A-Z]{3})=\{", line)
                if m and m[1] in target_set:
                    cur_tag = m[1]
                    tag_depth = depth
                    buf = [line]
            elif cur_tag is not None:
                buf.append(line)
            depth += opens - closes
            if cur_tag is not None and depth == tag_depth:
                text = "".join(buf)
                def _num(pat):
                    mm = re.search(pat, text)
                    return float(mm[1]) if mm else 0.0
                out[cur_tag] = [{
                    "date": date_str or "1936-01-01",
                    "pp": _num(r"political_power=([-+]?\d+(?:\.\d+)?)"),
                    "stab": _num(r"stability=([-+]?\d+(?:\.\d+)?)"),
                    "ws": _num(r"war_support=([-+]?\d+(?:\.\d+)?)"),
                    "mp": _num(r"manpower=([-+]?\d+(?:\.\d+)?)") / 1000.0,
                    "casualties": _num(r"casualties=([-+]?\d+(?:\.\d+)?)") / 1000.0,
                }]
                cur_tag = None
                buf = []
            if depth <= 0:
                break
    return out


def collect_athena_trajectory(dates_by_tag, seed=0, historical=True, psi=None):
    """Run Athena and sample the exact same dates & variables as HOI4 telemetry."""
    all_dates = sorted({dt.date.fromisoformat(r["date"]) for rows in dates_by_tag.values() for r in rows})
    if not all_dates:
        return {}
    end = all_dates[-1]
    want = set(all_dates)

    w = new_world(Settings(seed=seed, historical=historical), journal=False)
    if psi:
        calibration.apply(w, psi)
    eng = Engine(w)
    eng.start()

    out = collections.defaultdict(list)

    def _snap():
        d_iso = w.date.isoformat()
        for tag in MAJORS:
            if tag not in w.countries:
                continue
            c = w.countries[tag]
            kept = c.eco.get("kept") or {}
            imps = c.eco.get("imports") or {}
            need = c.eco.get("needed") or {}
            def _net_res(rname):
                return round(float(kept.get(rname, 0) + imps.get(rname, 0) - need.get(rname, 0)), 1)
            f_stk = fuel.stock(w, c)
            f_cap = max(1.0, fuel.capacity(w, c))
            out[tag].append({
                "date": d_iso,
                "civ": float(c.eco.get("civ", 0)),
                "mil": float(c.eco.get("mil", 0)),
                "dock": float(c.eco.get("dock", 0)),
                "free_civ": float(c.eco.get("free", 0)),
                "mp": round(forces.manpower_free(w, c) / 1000.0, 2),
                "pp": round(float(c.political_power), 2),
                "stab": round(float(modifiers.stability(w, c)), 4),
                "ws": round(float(modifiers.war_support(w, c)), 4),
                "cp": round(float(c.command_power), 2),
                "divs": float(len(c.divisions)),
                "ships": round(float(sum(c.fleet.values())), 1),
                "casualties": round(float(c.casualties) / 1000.0, 2),
                "war": 1.0 if w.enemies(tag) else 0.0,
                "steel": _net_res("steel"),
                "alu": _net_res("aluminium"),
                "rubber": _net_res("rubber"),
                "oil": _net_res("oil"),
                "tungsten": _net_res("tungsten"),
                "chromium": _net_res("chromium"),
                "fuel": round(f_stk / 1000.0, 2),
                "fuel_ratio": round(f_stk / f_cap, 4),
                "xp_army": round(float(c.xp.get("army", 0.0)), 2),
                "xp_air": round(float(c.xp.get("air", 0.0)), 2),
                "xp_navy": round(float(c.xp.get("navy", 0.0)), 2),
                "states": float(len(w.owned.get(tag, ()))),
                "surrender": round(float((eng.theatre.surrender(tag) if hasattr(eng.theatre, "surrender") else 0.0) or 0.0), 4),
            })

    if w.date in want:
        _snap()
    while w.date < end:
        eng.day()
        if w.date in want:
            _snap()
    return dict(out)


def compare_trajectories(athena_traj, hoi4_traj, fields=ALL_FIELDS):
    """Compute per-tag, per-field relative errors and PASS/WARN/FAIL status across all 26 state metrics."""
    report = {}
    unit_scale = {"stab", "ws", "fuel_ratio", "surrender", "war"}
    loose_tol = {"casualties", "xp_army", "xp_air", "xp_navy", "pp", "cp"}
    med_tol = {"divs", "mp", "ships", "fuel", "steel", "alu", "rubber", "oil", "tungsten", "chromium", "states", "free_civ"}
    for tag in MAJORS:
        if tag not in hoi4_traj or tag not in athena_traj:
            continue
        a_map = {r["date"]: r for r in athena_traj[tag]}
        h_map = {r["date"]: r for r in hoi4_traj[tag]}
        common = sorted(set(a_map) & set(h_map))
        if not common:
            continue
        tag_rep = {}
        for fld in fields:
            errs = []
            for d in common:
                if fld not in h_map[d] or fld not in a_map[d]:
                    continue
                hv = float(h_map[d][fld])
                av = float(a_map[d][fld])
                denom = 1.0 if fld in unit_scale else max(1.0, abs(hv))
                errs.append(abs(av - hv) / denom)
            if errs:
                mean_rel = float(np.mean(errs))
                max_rel = float(np.max(errs))
                tol = 0.25 if fld in loose_tol else 0.10 if fld in med_tol else 0.05
                status = "PASS" if mean_rel <= tol else ("WARN" if mean_rel <= 2.0 * tol else "FAIL")
                tag_rep[fld] = {"mean_rel_err": round(mean_rel, 4), "max_rel_err": round(max_rel, 4), "status": status}
        report[tag] = tag_rep
    return report


def plot_validation(athena_traj, hoi4_traj, out_png, tag="GER"):
    """Plot side-by-side Athena vs HOI4 curves for key macro/military indicators."""
    a_rows = athena_traj.get(tag, [])
    h_rows = hoi4_traj.get(tag, [])
    if not a_rows or not h_rows:
        return
    a_d = [dt.date.fromisoformat(r["date"]) for r in a_rows]
    h_d = [dt.date.fromisoformat(r["date"]) for r in h_rows]

    fig, axes = plt.subplots(2, 3, figsize=(16, 9), dpi=140)
    fig.patch.set_facecolor("#faf9f5")
    fig.suptitle(f"Differential Validation — Athena (White-Box) vs. HOI4 (Black-Box) [{tag}]", fontsize=14, fontweight="bold")
    specs = [
        ("civ", "Civilian Factories"),
        ("mil", "Military Factories"),
        ("dock", "Dockyards"),
        ("divs", "Deployed Divisions"),
        ("casualties", "Cumulative Casualties (k)"),
        ("stab", "Stability"),
    ]
    for ax, (fld, lbl) in zip(axes.flat, specs):
        ax.set_facecolor("#ffffff")
        ax.plot(h_d, [r.get(fld, 0) for r in h_rows], color="#1e1e1c", lw=2.2, label="HOI4 (Oracle)")
        ax.plot(a_d, [r.get(fld, 0) for r in a_rows], color="#2a78d6", lw=2.0, ls="--", label="Athena (White-Box)")
        ax.set_title(lbl, fontsize=10.5, fontweight="bold")
        ax.grid(True, ls=":", alpha=0.5)
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
        ax.legend(frameon=False, fontsize=8.5)
        ax.xaxis.set_major_locator(mdates.YearLocator(1))
        ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))

    plt.tight_layout(rect=[0.01, 0.01, 0.99, 0.94])
    fig.savefig(out_png, dpi=140)
    plt.close(fig)
    print("Saved validation plot:", out_png)


def record_iteration(report, label, log_file="", history_path=None):
    """Append a validation snapshot to docs/engine_evolution/calibration_history.json with delta vs previous."""
    import subprocess
    if history_path is None:
        history_path = os.path.join(SIM_DIR, "docs", "engine_evolution", "calibration_history.json")
    os.makedirs(os.path.dirname(history_path), exist_ok=True)
    history = []
    if os.path.exists(history_path):
        with open(history_path, "r", encoding="utf-8") as f:
            history = json.load(f)

    try:
        commit = subprocess.check_output(["git", "rev-parse", "--short", "HEAD"], cwd=SIM_DIR, text=True).strip()
    except Exception:
        commit = "unknown"

    all_errs, all_pass, all_tot = [], 0, 0
    ger_errs, ger_pass, ger_tot = [], 0, 0
    ger_fields = {}
    for tag, fields in report.items():
        for fld, info in fields.items():
            e = float(info["mean_rel_err"])
            st = info["status"]
            all_errs.append(min(2.0, e))
            all_tot += 1
            if st == "PASS":
                all_pass += 1
            if tag == "GER":
                ger_errs.append(min(2.0, e))
                ger_tot += 1
                if st == "PASS":
                    ger_pass += 1
                ger_fields[fld] = {"err": round(e, 4), "status": st}

    med_all = round(float(np.median(all_errs)) if all_errs else 0.0, 4)
    mean_all = round(float(np.mean(all_errs)) if all_errs else 0.0, 4)
    med_ger = round(float(np.median(ger_errs)) if ger_errs else 0.0, 4)
    mean_ger = round(float(np.mean(ger_errs)) if ger_errs else 0.0, 4)

    prev = history[-1] if history else None
    entry = {
        "iter": len(history),
        "timestamp": dt.datetime.now().isoformat(timespec="seconds"),
        "commit": commit,
        "label": label,
        "log_file": os.path.basename(log_file) if log_file else "",
        "all_pass": all_pass,
        "all_total": all_tot,
        "all_median_err": med_all,
        "all_mean_err_clipped": mean_all,
        "ger_pass": ger_pass,
        "ger_total": ger_tot,
        "ger_median_err": med_ger,
        "ger_mean_err_clipped": mean_ger,
        "delta_vs_prev": {
            "all_pass": all_pass - prev["all_pass"],
            "all_mean_err_clipped": round(mean_all - prev["all_mean_err_clipped"], 4),
            "ger_pass": ger_pass - prev["ger_pass"],
            "ger_mean_err_clipped": round(mean_ger - prev["ger_mean_err_clipped"], 4),
        } if prev else None,
        "ger_fields": ger_fields,
    }
    history.append(entry)
    with open(history_path, "w", encoding="utf-8") as f:
        json.dump(history, f, indent=2)
    print(f"Archived calibration iter {entry['iter']} ({label}): GER {ger_pass}/{ger_tot} PASS (mean_clipped={mean_ger}), ALL {all_pass}/{all_tot} PASS (mean_clipped={mean_all})")
    return entry


def main():
    ap = argparse.ArgumentParser(description="Validate Athena against native HOI4 logs or text saves.")
    ap.add_argument("--log", help="Path to HOI4 logs/game.log with ATHENA|... telemetry")
    ap.add_argument("--save", help="Path to plain-text .hoi4 savegame (save_as_binary=no)")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--psi", help="Optional calibrated_psi.json path")
    ap.add_argument("--record-iter", help="Archive this validation run under the given iteration label")
    ap.add_argument("--out", default=os.path.join(SIM_DIR, "output", "validation_report.json"))
    args = ap.parse_args()

    if args.log:
        hoi4_traj = parse_game_log(args.log)
    elif args.save:
        hoi4_traj = parse_hoi4_save(args.save)
    else:
        raise SystemExit("Specify --log <game.log> or --save <file.hoi4>")

    psi, _ = calibration.load_calibrated(args.psi) if args.psi else (None, None)
    athena_traj = collect_athena_trajectory(hoi4_traj, seed=args.seed, historical=True, psi=psi)
    report = compare_trajectories(athena_traj, hoi4_traj)
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)
    if args.record_iter:
        record_iteration(report, args.record_iter, log_file=args.log or args.save or "")
    else:
        print(json.dumps(report, indent=2))
    plot_validation(athena_traj, hoi4_traj, os.path.join(SIM_DIR, "output", "validation_athena_vs_hoi4.png"))


if __name__ == "__main__":
    main()
