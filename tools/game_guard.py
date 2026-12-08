"""Garde-fous avant tout lancement de HOI4 par un outil Athena.

- Verrou : si `output/NO_GAME_LAUNCH` existe, AUCUN lancement (seul l'utilisateur le supprime).
- Pas de seconde instance, et pas de lancement juste après un plantage (dossier `crashes/` récent).
- `dlc_load.json` : copie de secours avant modification ; restaurée au démarrage suivant si un arrêt brutal
  a empêché le `finally` de s'exécuter.
- Arrêt unique : un échec ne relance jamais automatiquement (pas de boucle de nouvelles tentatives).
"""
import os, shutil, subprocess, time

SIM_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LOCK = os.path.join(SIM_DIR, "output", "NO_GAME_LAUNCH")
BACKUP = "dlc_load.json.athena_orig"


def hoi4_running() -> bool:
    out = subprocess.run(["tasklist", "/FI", "IMAGENAME eq hoi4.exe"], capture_output=True, text=True).stdout
    return "hoi4.exe" in out.lower()


def recover_dlc(doc_dir: str) -> bool:
    bak, dlc = os.path.join(doc_dir, BACKUP), os.path.join(doc_dir, "dlc_load.json")
    if os.path.exists(bak):
        shutil.copy2(bak, dlc)
        os.remove(bak)
        return True
    return False


def backup_dlc(doc_dir: str) -> None:
    dlc, bak = os.path.join(doc_dir, "dlc_load.json"), os.path.join(doc_dir, BACKUP)
    if os.path.exists(dlc) and not os.path.exists(bak):
        shutil.copy2(dlc, bak)


def release_dlc(doc_dir: str) -> None:
    recover_dlc(doc_dir)


MIN_GAP_S = 600           # 10 min entre deux lancements : Steam doit avoir libéré l'instance précédente


def check_can_launch(doc_dir: str, quiet_after_crash_s: int = 3600) -> None:
    """Lève SystemExit avec la raison si le lancement n'est pas permis."""
    recover_dlc(doc_dir)
    if os.path.exists(LOCK):
        raise SystemExit(f"Lancement bloqué : {LOCK} existe (l'utilisateur doit le supprimer).")
    if hoi4_running():
        raise SystemExit("Lancement refusé : hoi4.exe tourne déjà.")
    stamp = os.path.join(SIM_DIR, "output", ".last_game_launch")
    if os.path.exists(stamp) and time.time() - os.path.getmtime(stamp) < MIN_GAP_S:
        raise SystemExit(f"Lancement refusé : moins de {MIN_GAP_S // 60} min depuis le précédent.")
    crashes = os.path.join(doc_dir, "crashes")
    if os.path.isdir(crashes):
        newest = max((os.path.getmtime(os.path.join(crashes, d)) for d in os.listdir(crashes)), default=0)
        if time.time() - newest < quiet_after_crash_s:
            raise SystemExit("Lancement refusé : un plantage du jeu date de moins d'une heure ; à examiner d'abord.")


def mark_launched() -> None:
    with open(os.path.join(SIM_DIR, "output", ".last_game_launch"), "w") as f:
        f.write(time.ctime())


def hide_game_windows(pid: int, poll_s: float = 0.4):
    """Fantôme : cache (SW_HIDE) toute fenêtre de haut niveau du processus `pid`, donc aussi son bouton de barre des tâches.

    Lance un thread démon qui tourne tant que le processus vit. Aucun effet hors Windows.
    """
    import threading
    if os.name != "nt":
        return None
    import ctypes
    from ctypes import wintypes
    user32 = ctypes.windll.user32
    EnumProc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    def loop():
        def cb(hwnd, _):
            p = wintypes.DWORD()
            user32.GetWindowThreadProcessId(hwnd, ctypes.byref(p))
            if p.value == pid and user32.IsWindowVisible(hwnd):
                user32.ShowWindow(hwnd, 0)       # SW_HIDE
            return True
        while True:
            h = ctypes.windll.kernel32.OpenProcess(0x1000, False, pid)   # PROCESS_QUERY_LIMITED_INFORMATION
            if not h:
                return
            code = wintypes.DWORD()
            ctypes.windll.kernel32.GetExitCodeProcess(h, ctypes.byref(code))
            ctypes.windll.kernel32.CloseHandle(h)
            if code.value != 259:                # STILL_ACTIVE
                return
            user32.EnumWindows(EnumProc(cb), 0)
            time.sleep(poll_s)
    t = threading.Thread(target=loop, daemon=True)
    t.start()
    return t
