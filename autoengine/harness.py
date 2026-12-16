"""Lance le jeu caché, éventuellement depuis une sauvegarde, et rend les sauvegardes qu'il a écrites.

Toute partie passe par tools/game_guard.py : sauvegardes et réglages du joueur copiés avant, remis après.

    run(name, days, load=None, edit=None)
        days : jours « AAAA.M.J » après lesquels le jeu écrit une paire de sauvegardes (mécanisme des tests du jeu)
        load : chemin d'une sauvegarde à charger au lieu de commencer une partie
        edit : fonction texte -> texte appliquée à la sauvegarde avant de la charger
"""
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
import gamedata as g  # noqa: E402
from tools import game_guard, step0  # noqa: E402

DOC = os.path.expanduser(r"~\Documents\Paradox Interactive\Hearts of Iron IV")
OUT = os.path.join(ROOT, "output", "autoengine")
LOADED = "TEST_FAIL_athena_load.hoi4"      # préfixe des fichiers à nous : save_guard le retire après la partie


def wait_gap():
    stamp = os.path.join(ROOT, "output", ".last_game_launch")
    if os.path.exists(stamp):
        left = game_guard.MIN_GAP_S + 5 - (time.time() - os.path.getmtime(stamp))
        if left > 0:
            time.sleep(left)


def _saves():
    return glob.glob(os.path.join(DOC, "save games", "TEST_FAIL_athena_*_*.hoi4"))


def run(name, days, load=None, edit=None, timeout=480, flags=None, extra=None):
    out = os.path.join(OUT, name)
    os.makedirs(out, exist_ok=True)
    wait_gap()
    game_guard.check_can_launch(DOC)
    mod_dir = os.path.join(DOC, "mod", "athena_probe")
    mod_file = mod_dir + ".mod"
    shutil.rmtree(mod_dir, ignore_errors=True)
    step0.build(mod_dir, days)
    if extra:
        extra(mod_dir)
    with open(mod_file, "w", encoding="utf-8") as f:
        f.write('name="Athena Probe"\nsupported_version="1.20.*"\npath="mod/athena_probe"\nreplace_path="tests"\n')
    dlc, log = os.path.join(DOC, "dlc_load.json"), os.path.join(DOC, "logs", "game.log")
    game_guard.backup_dlc(DOC)
    proc, started, silent = None, time.time(), {}
    result = {"name": name, "days": days, "load": load, "saves": []}
    try:
        data = json.loads(open(dlc, encoding="utf-8-sig").read())
        data["enabled_mods"] = ["mod/athena_probe.mod"]
        with open(dlc, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
        args = [os.path.join(g.path(), "hoi4.exe"), "-start_speed=4", "-nolauncher", "-nosound"]
        args += flags if flags is not None else ["-hands_off"] + (["-start_save=" + LOADED] if load else [])
        if load:
            target = os.path.join(DOC, "save games", LOADED)
            if edit:
                with open(load, encoding="utf-8", errors="surrogateescape", newline="") as f:
                    text = edit(f.read())
                with open(target, "w", encoding="utf-8", errors="surrogateescape", newline="") as f:
                    f.write(text)
            else:
                shutil.copy2(load, target)
            with open(os.path.join(DOC, "continue_game.json"), "w", encoding="utf-8") as f:
                json.dump({"title": "athena", "desc": "", "date": time.ctime() + "\n", "filename": LOADED,
                           "is_remote": False}, f)
        if os.path.exists(log):
            os.remove(log)
        game_guard.mark_launched()
        proc = game_guard.HiddenProcess(args, cwd=g.path())
        game_guard.hide_game_windows(proc.pid, stats=silent)
        t0, expected = time.monotonic(), 2 * len(days)
        while time.monotonic() - t0 < timeout:
            time.sleep(3)
            found = [p for p in _saves() if os.path.getmtime(p) >= started]
            if len(found) >= expected and all(time.time() - os.path.getmtime(p) > 8 for p in found):
                break
            if proc.poll() is not None:
                result["exit"] = proc.returncode
                break
        result["seconds"] = round(time.monotonic() - t0)
    finally:
        if proc is not None and proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                proc.kill()
        for source in (log, os.path.join(DOC, "logs", "error.log")):
            if os.path.exists(source) and os.path.getmtime(source) >= started:
                shutil.copy2(source, out)
                if source == log:
                    with open(log, encoding="utf-8", errors="replace") as f:
                        result["dates"] = sorted(set(re.findall(r"\]\[(\d{4}\.\d\d\.\d\d)", f.read())))
        shutil.rmtree(mod_dir, ignore_errors=True)
        if os.path.exists(mod_file):
            os.remove(mod_file)
        moved, left, folder = game_guard.release_dlc(DOC)
        result["left"] = left
    result["folder"] = folder
    result["saves"] = sorted(os.path.join(folder, m).replace("\\", "/") for m in moved
                             if "TEST_FAIL_athena_" in m and not m.endswith(LOADED))
    with open(os.path.join(out, "run.json"), "w", encoding="utf-8") as f:
        json.dump(result, f, indent=1)
    print(name, "%s s," % result.get("seconds"), len(result["saves"]), "sauvegardes ; fichiers laissés tels quels :", left,
          flush=True)
    return result
