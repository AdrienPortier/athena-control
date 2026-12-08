"""Audit en jeu d'une politique : compile -> paquet `athena_pilot` -> HOI4 `-hands_off` -> fidélité (PLAN_V3 §15).

SÛRETÉ : ce script ne lance le jeu QUE avec `--confirm-launch`. Sans ce drapeau (ou avec `--dry-run`) il compile,
écrit et vérifie le paquet puis s'arrête. Il restaure toujours `dlc_load.json` dans un `finally`.
Usage :
    python tools/run_pilot_audit.py --strategy strat.json --until 1938-01-01 --dry-run
    python tools/run_pilot_audit.py --strategy strat.json --until 1938-01-01 --confirm-launch
"""
import argparse, datetime as dt, json, os, shutil, subprocess, sys, time

SIM_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, SIM_DIR)

from hoi import experiment_db as D
from hoi import pilot
from hoi.progress import Progress
from hoi.replay_identity import engine_version


def build_package(strategy, out_dir):
    actions, skipped = pilot.compile_strategy(strategy)
    manifest = pilot.write_package(actions, skipped, out_dir)
    return actions, skipped, manifest


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--strategy", required=True, help="JSON de stratégie (clés de player.DEFAULT)")
    ap.add_argument("--until", default="1938-01-01")
    ap.add_argument("--timeout", type=int, default=3600)
    ap.add_argument("--tolerance", type=int, default=7)
    ap.add_argument("--out", default=os.path.join(SIM_DIR, "output", "pilot_audit"))
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--confirm-launch", action="store_true", help="autorise explicitement le lancement de hoi4.exe")
    a = ap.parse_args()

    strategy = json.load(open(a.strategy, encoding="utf-8"))
    pkg = os.path.join(a.out, "athena_pilot")
    shutil.rmtree(pkg, ignore_errors=True)
    actions, skipped, manifest = build_package(strategy, pkg)

    import gamedata as g
    doc = os.path.join(g.path(), "documentation") if os.path.isdir(g.path()) else ""
    errs = pilot.check_against_docs(actions, doc) if doc else ["installation HOI4 absente"]
    print(f"{len(actions)} actions compilées, {len(skipped)} choix non compilés, paquet : {pkg}")
    for s in skipped:
        print("  non compilé :", s["key"], "-", s["reason"])
    for e in errs:
        print("  VÉRIFICATION :", e)
    if errs and any("non documenté" in e for e in errs):
        sys.exit("effets non documentés : arrêt")
    if a.dry_run or not a.confirm_launch:
        print("Pas de lancement (utiliser --confirm-launch pour jouer en jeu).")
        return

    from tools.run_hoi4_telemetry import install_mod, latest_logged_date
    from tools import game_guard
    doc_dir = os.path.expanduser(r"~\Documents\Paradox Interactive\Hearts of Iron IV")
    game_guard.check_can_launch(doc_dir)
    game_guard.backup_dlc(doc_dir)
    mod_dir = os.path.join(doc_dir, "mod")
    install_mod(doc_dir)
    dst = os.path.join(mod_dir, "athena_pilot")
    shutil.rmtree(dst, ignore_errors=True)
    shutil.copytree(pkg, dst)
    with open(os.path.join(mod_dir, "athena_pilot.mod"), "w", encoding="utf-8") as f:
        f.write('version="1.0"\ntags={\n\t"Utilities"\n}\nname="Athena Pilot"\nsupported_version="1.20.*"\npath="mod/athena_pilot"\n')

    exe = os.path.join(g.path(), "hoi4.exe")
    dlc_path = os.path.join(doc_dir, "dlc_load.json")
    log_path = os.path.join(doc_dir, "logs", "game.log")
    orig = open(dlc_path, encoding="utf-8").read() if os.path.exists(dlc_path) else None
    target = dt.date.fromisoformat(a.until)
    proc = None
    with Progress("pilot_audit", "Audit en jeu", kind="hoi4", detail=f"1936→{a.until}, moteur {engine_version()}") as p:
        p.stage("partie", 1, unit="partie")
        try:
            data = json.loads(orig.lstrip("﻿")) if orig else {"enabled_mods": [], "disabled_dlcs": []}
            data["enabled_mods"] = ["mod/athena_telemetry.mod", "mod/athena_pilot.mod"]
            json.dump(data, open(dlc_path, "w", encoding="utf-8"), indent=2)
            if os.path.exists(log_path):
                os.remove(log_path)
            si = subprocess.STARTUPINFO()          # fenêtre réduite sans voler le focus : le jeu tourne en arrière-plan, sans bruit
            si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
            si.wShowWindow = 7                      # SW_SHOWMINNOACTIVE
            proc = subprocess.Popen([exe, "-hands_off", "-start_speed=4", "-debug", "-nolauncher", "-nosound"],
                                    cwd=g.path(), startupinfo=si)
            t0 = time.monotonic()
            while time.monotonic() - t0 < a.timeout:
                time.sleep(5)
                d, _ = latest_logged_date(log_path)
                if d is not None:
                    p.set_game_date(d.isoformat(), "1936-01-01", a.until, instance_alive=proc.poll() is None)
                    if d >= target:
                        break
                if proc.poll() is not None:
                    p.alert("error", f"hoi4.exe arrêté (code {proc.returncode}) : PLANTAGE, aucune nouvelle tentative")
                    open(game_guard.LOCK, "w").write(f"plantage le {time.ctime()} : vérifier crashes/ avant de relancer")
                    break
            os.makedirs(a.out, exist_ok=True)
            if os.path.exists(log_path):
                shutil.copy2(log_path, os.path.join(a.out, "game.log"))
        finally:
            if proc is not None and proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    proc.kill()
            if orig is not None:
                open(dlc_path, "w", encoding="utf-8").write(orig)
            game_guard.release_dlc(doc_dir)
        p.step()
        lines = open(os.path.join(a.out, "game.log"), encoding="utf-8", errors="replace").read().splitlines()
        fid = pilot.fidelity(actions, pilot.parse_log(lines), a.tolerance, up_to=a.until)
        p.result(fidelity=round(fid["fidelity"], 3))
        json.dump({"fidelity": fid, "not_compiled": skipped}, open(os.path.join(a.out, "fidelity.json"), "w"), indent=1)
        db = D.connect()
        pid = D.add_policy(db, strategy, "pilot_audit", "run_pilot_audit")
        db.execute("INSERT INTO audits(policy_id,level,engine_version,athena,game,residual,created) VALUES(?,?,?,?,?,?,?)",
                   (pid, "A0", engine_version(), None, json.dumps({"fidelity": fid}), None, time.time()))
        db.commit()
        print(f"fidélité d'exécution : {fid['fidelity']:.2f}")


if __name__ == "__main__":
    main()
