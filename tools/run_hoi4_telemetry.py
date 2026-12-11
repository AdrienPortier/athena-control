"""Automated runner for read-only HOI4 telemetry runs using `tools/athena_telemetry_mod/`.

Installs `athena_telemetry`, temporarily activates ONLY `mod/athena_telemetry.mod` in
`dlc_load.json` (always restoring the original file in a `finally:` block), launches
`hoi4.exe -hands_off -start_speed=4` (no `-debug`: in debug mode the game opens error.log in the default text editor at every launch), watches `logs/game.log` until the target
date `--until` is logged (or `--timeout` expires), copies the captured log to `sim/output/`,
and cleanly terminates `hoi4.exe`.

Silent by construction (user's condition for any launch, 2026-12-12): the game runs on a separate, invisible Windows desktop
(`game_guard.HiddenProcess`), so no window or taskbar icon can appear; `-nosound`; as a fallback every game window is hidden as soon as it appears
(`game_guard.hide_game_windows`, which also hands the foreground back), the telemetry mod removed from Documents afterwards, and
`dlc_load.json` backed up on disk before it is changed. The run ends with a one-line report of what the user could have noticed.
"""
import argparse
import datetime as dt
import json
import os
import shutil
import subprocess
import sys
import time

SIM_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, SIM_DIR)

import gamedata as g
from tools.validate_hoi4 import LINE_RE, _parse_hoi4_date


def install_mod(doc_dir):
    src = os.path.join(SIM_DIR, "tools", "athena_telemetry_mod")
    mod_dir = os.path.join(doc_dir, "mod")
    os.makedirs(mod_dir, exist_ok=True)
    dst = os.path.join(mod_dir, "athena_telemetry")
    if os.path.exists(dst):
        shutil.rmtree(dst)
    shutil.copytree(src, dst)
    mod_file = os.path.join(mod_dir, "athena_telemetry.mod")
    with open(mod_file, "w", encoding="utf-8") as f:
        f.write(
            'version="1.0"\n'
            'tags={\n\t"Utilities"\n}\n'
            'name="Athena Telemetry (Read-Only)"\n'
            'supported_version="1.*"\n'
            'path="mod/athena_telemetry"\n'
        )
    return mod_file


def latest_logged_date(log_path):
    if not os.path.exists(log_path):
        return None, 0
    latest = None
    count = 0
    try:
        with open(log_path, "r", encoding="utf-8", errors="replace") as f:
            for line in f:
                m = LINE_RE.search(line)
                if not m:
                    continue
                d = _parse_hoi4_date(m[1])
                if d is not None:
                    count += 1
                    if latest is None or d > latest:
                        latest = d
    except OSError:
        pass
    return latest, count


def main():
    ap = argparse.ArgumentParser(description="Run HOI4 hands-off with Athena Telemetry mod.")
    ap.add_argument("--until", default="1936-02-01", help="Stop once this ISO date is logged")
    ap.add_argument("--timeout", type=int, default=180, help="Max wall-clock seconds")
    ap.add_argument("--out", default=os.path.join(SIM_DIR, "output", "hoi4_telemetry_test.log"))
    args = ap.parse_args()

    target_date = dt.date.fromisoformat(args.until)
    hoi_root = g.path()
    exe = os.path.join(hoi_root, "hoi4.exe")
    doc_dir = os.path.expanduser(r"~\Documents\Paradox Interactive\Hearts of Iron IV")
    from tools import game_guard
    game_guard.check_can_launch(doc_dir)      # verrou, pas de seconde instance, pas de relance après plantage
    dlc_path = os.path.join(doc_dir, "dlc_load.json")
    log_path = os.path.join(doc_dir, "logs", "game.log")

    assert os.path.exists(exe), f"hoi4.exe not found at {exe}"
    install_mod(doc_dir)

    orig_dlc = open(dlc_path, "r", encoding="utf-8").read() if os.path.exists(dlc_path) else None
    game_guard.backup_dlc(doc_dir)            # restaurée au prochain lancement si ce processus est tué avant le finally
    proc = None
    silent = {}
    try:
        dlc_data = json.loads(orig_dlc.lstrip("﻿")) if orig_dlc else {"enabled_mods": [], "disabled_dlcs": []}
        dlc_data["enabled_mods"] = ["mod/athena_telemetry.mod"]
        with open(dlc_path, "w", encoding="utf-8") as f:
            json.dump(dlc_data, f, indent=2)

        # Clear stale game.log before launch so we only read fresh lines
        if os.path.exists(log_path):
            try:
                os.remove(log_path)
            except OSError:
                pass

        cmd = [exe, "-hands_off", "-start_speed=4", "-nolauncher", "-nosound"]  # -start_speed compte de 0 à 4 : 4 est la vitesse maximale (la « vitesse 5 » du joueur)
        print("Launching:", " ".join(cmd), flush=True)
        game_guard.mark_launched()
        proc = game_guard.HiddenProcess(cmd, cwd=hoi_root)     # bureau Windows séparé : rien n'apparaît chez l'utilisateur
        game_guard.hide_game_windows(proc.pid, stats=silent)
        t0 = time.monotonic()
        reached = False
        last_seen = None
        last_cnt = 0
        while time.monotonic() - t0 < args.timeout:
            time.sleep(3.0)
            d, cnt = latest_logged_date(log_path)
            if cnt != last_cnt or d != last_seen:
                print(f"[{time.monotonic() - t0:5.1f}s] game.log ATHENA lines={cnt}, latest_date={d}", flush=True)
                last_cnt, last_seen = cnt, d
            if d is not None and d >= target_date:
                reached = True
                time.sleep(2.0)  # let remaining majors flush on that day
                break
            if proc.poll() is not None:
                print(f"hoi4.exe exited early with code {proc.returncode}", flush=True)
                break

        if os.path.exists(log_path):
            shutil.copy2(log_path, args.out)
            print(f"Copied game.log -> {args.out} (reached={reached}, lines={last_cnt}, latest={last_seen})", flush=True)
        else:
            print("WARNING: game.log was not created.", flush=True)
    finally:
        if proc is not None and proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                proc.kill()
            print("Terminated hoi4.exe cleanly.", flush=True)
        if orig_dlc is not None:
            with open(dlc_path, "w", encoding="utf-8") as f:
                f.write(orig_dlc)
            print("Restored original dlc_load.json.", flush=True)
        game_guard.release_dlc(doc_dir)
        for p in (os.path.join(doc_dir, "mod", "athena_telemetry"), os.path.join(doc_dir, "mod", "athena_telemetry.mod")):
            if os.path.isdir(p):
                shutil.rmtree(p, ignore_errors=True)
            elif os.path.exists(p):
                os.remove(p)
        if silent:
            print(f"SILENT: polls={silent['polls']} windows_hidden={silent['hidden']} "
                  f"game_had_foreground={silent['foreground']} (restored {silent['focus_restored']}) "
                  f"hidden_by_hook={silent.get('hooked', 0)} hook_failed={silent.get('hook_failed', False)} sound=off", flush=True)


if __name__ == "__main__":
    main()
