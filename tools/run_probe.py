"""Lance le jeu avec le seul mod de mesure, en silence, et garde les relevés (accord de l'auteur, 16/12/2026).

    python tools/run_probe.py [--step0] [--lab no_dice] [--no-dice] [--until 1936-02-14] [--timeout 420]

Mêmes garde-fous que tools/run_hoi4_telemetry.py : bureau Windows séparé, sans son, `dlc_load.json` rendu tel quel, mod
retiré du dossier Documents à la fin. Écrit output/probe/<nom>.log (les lignes PROBE) et <nom>.csv."""
import argparse
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import gamedata as g
from tools import game_guard, lab_lines, lab_mod, probe_read, record_tokens, sandbox_mod, step0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--no-dice", action="store_true")
    ap.add_argument("--lab", choices=lab_mod.SWITCHES, help="monde de laboratoire (tools/lab_mod.py) avec cet interrupteur")
    ap.add_argument("--until", default="1936-02-14")
    ap.add_argument("--timeout", type=int, default=420)
    ap.add_argument("--step0", action="store_true", help="voies d'observation (tools/step0.py)")
    ap.add_argument("--pairs", nargs="+", metavar="AAAA.M.J", help="avec --step0 : une paire de sauvegardes après chaque jour")
    ap.add_argument("--name", help="nom des fichiers écrits dans output/probe")
    ap.add_argument("--lab-lines", type=int, metavar="GRAINE", help="injecter des chaînes de production tirées au sort")
    ap.add_argument("--all", type=int, metavar="N", help="journaliser aussi les N modificateurs les plus employés")
    a = ap.parse_args()
    name = a.name or ("step0" if a.step0 else "lab_" + a.lab if a.lab else "no_dice" if a.no_dice else "dice")
    out = os.path.join(ROOT, "output", "probe")
    os.makedirs(out, exist_ok=True)
    doc = os.path.expanduser(r"~\Documents\Paradox Interactive\Hearts of Iron IV")
    exe = os.path.join(g.path(), "hoi4.exe")
    game_guard.check_can_launch(doc)
    mod_dir = os.path.join(doc, "mod", "athena_probe")
    mod_file = mod_dir + ".mod"
    shutil.rmtree(mod_dir, ignore_errors=True)
    replace = ""
    if a.step0:
        if a.all:
            step0.TOKENS += tuple(t for t in record_tokens.top(a.all) if t not in step0.TOKENS)
        a.until = step0.build(mod_dir, a.pairs)
        if a.lab_lines is not None:
            with open(os.path.join(mod_dir, "common", "on_actions", "zz_athena_lab.txt"), "w", encoding="utf-8") as f:
                f.write(lab_lines.script(a.lab_lines, lab_lines.countries()))
            os.makedirs(os.path.join(mod_dir, "common", "ideas"), exist_ok=True)
            with open(os.path.join(mod_dir, "common", "ideas", "zz_athena_lab.txt"), "w", encoding="utf-8") as f:
                f.write(lab_lines.ideas())
        replace = 'replace_path="tests"\n'
    elif a.lab:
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
    proc, silent, started = None, {}, time.time()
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
                with open(log, "rb") as f:                      # la fin suffit : le journal d'une partie longue est gros
                    f.seek(max(0, os.path.getsize(log) - 200000))
                    text = f.read().decode("utf-8", errors="replace")
                rows = text.count("ATHENA|") if a.step0 else text.count("PROBE|")
                dates = re.findall(r"\[(\d{4}\.\d\d\.\d\d)\.\d\d\]", text[-4000:])
                date = dates[-1] if dates else None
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
        keep = [(log, name + ".log"), (os.path.join(doc, "logs", "error.log"), name + ".error.log")]
        tests = glob.glob(os.path.join(doc, "logs", "tests", "tests_*.log"))
        keep += [(p, name + ".tests.log") for p in sorted(tests, key=os.path.getmtime)[-1:]]
        for source, copy in keep:
            if os.path.exists(source) and os.path.getmtime(source) >= started:
                shutil.copy2(source, os.path.join(out, copy))
        shutil.rmtree(mod_dir, ignore_errors=True)
        if os.path.exists(mod_file):
            os.remove(mod_file)
        moved, left, folder = game_guard.release_dlc(doc)
        print("silence :", silent)
        print("fichiers écrits par la partie, mis de côté dans", folder, ":", moved)
        print("fichiers changés et laissés tels quels :", left)
    if a.step0:
        step0.LOG, step0.TESTS_LOG = os.path.join(out, name + ".log"), os.path.join(out, name + ".tests.log")
        step0.report(os.path.join(folder, "save games"))
        return
    with open(os.path.join(out, name + ".log"), encoding="utf-8", errors="replace") as f:
        rows = probe_read.read(f)
    with open(os.path.join(out, name + ".csv"), "w", encoding="utf-8") as f:
        f.write("date;pays;rang;organisation;force\n" + "".join(";".join(map(str, r)) + "\n" for r in rows))
    print(len(rows), "relevés")


if __name__ == "__main__":
    main()
