"""Lance le jeu avec le seul mod de mesure, en silence, et garde les relevés (accord de l'auteur, 16/12/2026).

    python tools/run_probe.py [--lab no_dice] [--no-dice] [--until 1936-02-14] [--timeout 420]

Mêmes garde-fous que tools/run_hoi4_telemetry.py : bureau Windows séparé, sans son, `dlc_load.json` rendu tel quel, mod
retiré du dossier Documents à la fin. Écrit output/probe/<nom>.log (les lignes PROBE) et <nom>.csv."""
import argparse
import json
import os
import shutil
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import gamedata as g
from tools import game_guard, lab_mod, probe_read, sandbox_mod


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--no-dice", action="store_true")
    ap.add_argument("--lab", choices=lab_mod.SWITCHES, help="monde de laboratoire (tools/lab_mod.py) avec cet interrupteur")
    ap.add_argument("--until", default="1936-02-14")
    ap.add_argument("--timeout", type=int, default=420)
    a = ap.parse_args()
    name = "lab_" + a.lab if a.lab else "no_dice" if a.no_dice else "dice"
    out = os.path.join(ROOT, "output", "probe")
    os.makedirs(out, exist_ok=True)
    doc = os.path.expanduser(r"~\Documents\Paradox Interactive\Hearts of Iron IV")
    exe = os.path.join(g.path(), "hoi4.exe")
    game_guard.check_can_launch(doc)
    mod_dir = os.path.join(doc, "mod", "athena_probe")
    mod_file = mod_dir + ".mod"
    shutil.rmtree(mod_dir, ignore_errors=True)
    replace = ""
    if a.lab:
        lab_mod.build(mod_dir, a.lab)
        replace = "".join('replace_path="%s"\n' % p for p in lab_mod.REPLACE)
        shutil.copy2(os.path.join(mod_dir, "cells.json"), os.path.join(out, name + ".cells.json"))
    else:
        sandbox_mod.build(mod_dir, a.no_dice, auto=True)
    with open(mod_file, "w", encoding="utf-8") as f:
        f.write('name="Athena Probe"\nsupported_version="1.20.*"\npath="mod/athena_probe"\n' + replace)
    dlc = os.path.join(doc, "dlc_load.json")
    log = os.path.join(doc, "logs", "game.log")
    game_guard.backup_dlc(doc)
    proc, silent = None, {}
    try:
        data = json.loads(open(dlc, encoding="utf-8-sig").read())
        data["enabled_mods"] = ["mod/athena_probe.mod"]
        with open(dlc, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
        if os.path.exists(log):
            os.remove(log)
        game_guard.mark_launched()
        proc = game_guard.HiddenProcess([exe, "-hands_off", "-start_speed=4", "-nolauncher", "-nosound"], cwd=g.path())
        game_guard.hide_game_windows(proc.pid, stats=silent)
        t0, last = time.monotonic(), None
        while time.monotonic() - t0 < a.timeout:
            time.sleep(3)
            date, rows = None, 0
            if os.path.exists(log):
                with open(log, encoding="utf-8", errors="replace") as f:
                    lines = [line for line in f if "PROBE|" in line]
                rows, read = len(lines), probe_read.read(lines)
                date = read[-1][0] if read else None
            if (date, rows) != last:
                print(f"[{time.monotonic() - t0:5.1f}s] date={date} PROBE={rows}", flush=True)
                last = (date, rows)
            if date is not None and date >= a.until.replace("-", "."):
                break
            if proc.poll() is not None:
                print("le jeu s'est arrêté, code", proc.returncode)
                break
    finally:
        if proc is not None and proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                proc.kill()
        game_guard.release_dlc(doc)
        shutil.rmtree(mod_dir, ignore_errors=True)
        if os.path.exists(mod_file):
            os.remove(mod_file)
        if os.path.exists(log):
            shutil.copy2(log, os.path.join(out, name + ".log"))
        print("silence :", silent)
    with open(os.path.join(out, name + ".log"), encoding="utf-8", errors="replace") as f:
        rows = probe_read.read(f)
    with open(os.path.join(out, name + ".csv"), "w", encoding="utf-8") as f:
        f.write("date;pays;rang;organisation;force\n" + "".join(";".join(map(str, r)) + "\n" for r in rows))
    print(len(rows), "relevés")


if __name__ == "__main__":
    main()
