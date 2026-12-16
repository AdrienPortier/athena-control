"""Garde-fous avant tout lancement de HOI4 par un outil Athena.

- Verrou : si `output/NO_GAME_LAUNCH` existe, AUCUN lancement (seul l'utilisateur le supprime).
- Pas de seconde instance, et pas de lancement juste après un plantage (dossier `crashes/` récent).
- `dlc_load.json` : copie de secours avant modification ; restaurée au démarrage suivant si un arrêt brutal
  a empêché le `finally` de s'exécuter.
- Sauvegardes et réglages : copiés avant la partie, remis ensuite (tools/save_guard.py).
- Le jeu est attaché à un « job » Windows : il s'arrête si l'outil qui l'a lancé est tué.
- Arrêt unique : un échec ne relance jamais automatiquement (pas de boucle de nouvelles tentatives).
"""
import atexit, os, shutil, subprocess, sys, time

SIM_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LOCK = os.path.join(SIM_DIR, "output", "NO_GAME_LAUNCH")
BACKUP = "dlc_load.json.athena_orig"
sys.path.insert(0, SIM_DIR)
from tools import save_guard  # noqa: E402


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
    save_guard.snapshot(doc_dir)
    atexit.register(_release_if_stopped, doc_dir)


def release_dlc(doc_dir: str):
    """Rend dlc_load.json et les fichiers du joueur ; rend ce que save_guard.restore rend."""
    recover_dlc(doc_dir)
    return save_guard.restore(doc_dir)


def _release_if_stopped(doc_dir: str) -> None:
    if os.path.exists(os.path.join(doc_dir, save_guard.PENDING)) and not hoi4_running():
        release_dlc(doc_dir)


MIN_GAP_S = 30            # le temps que Steam libère l'instance précédente (10 min jusqu'au 16/12/2026, trop long : demande de l'utilisateur)


def check_can_launch(doc_dir: str, quiet_after_crash_s: int = 3600) -> None:
    """Lève SystemExit avec la raison si le lancement n'est pas permis."""
    recover_dlc(doc_dir)
    if os.path.exists(LOCK):
        raise SystemExit(f"Lancement bloqué : {LOCK} existe (l'utilisateur doit le supprimer).")
    if hoi4_running():
        raise SystemExit("Lancement refusé : hoi4.exe tourne déjà.")
    save_guard.restore(doc_dir, crashed=True)
    stamp = os.path.join(SIM_DIR, "output", ".last_game_launch")
    if os.path.exists(stamp) and time.time() - os.path.getmtime(stamp) < MIN_GAP_S:
        raise SystemExit(f"Lancement refusé : moins de {MIN_GAP_S} s depuis le précédent.")
    crashes = os.path.join(doc_dir, "crashes")
    if os.path.isdir(crashes):
        newest = max((os.path.getmtime(os.path.join(crashes, d)) for d in os.listdir(crashes)), default=0)
        if time.time() - newest < quiet_after_crash_s:
            raise SystemExit("Lancement refusé : un plantage du jeu date de moins d'une heure ; à examiner d'abord.")


def mark_launched() -> None:
    with open(os.path.join(SIM_DIR, "output", ".last_game_launch"), "w") as f:
        f.write(time.ctime())


def hide_game_windows(pid: int, poll_s: float = 0.1, stats: dict | None = None):
    """Fantôme : cache (SW_HIDE) toute fenêtre de haut niveau du processus `pid`, donc aussi son bouton de barre des tâches.

    Lance un thread démon qui tourne tant que le processus vit. Si une fenêtre du jeu prend le premier plan, le premier plan est
    rendu à la fenêtre qui l'avait avant le lancement. `stats` (facultatif) compte, pour vérifier que le lancement est silencieux :
    `polls`, `hidden` (fenêtres cachées : chaque fenêtre a pu être visible au plus `poll_s`), `foreground` (tours où le jeu avait le
    premier plan) et `focus_restored`. Aucun effet hors Windows.
    """
    import threading
    if os.name != "nt":
        return None
    import ctypes
    from ctypes import wintypes
    user32 = ctypes.windll.user32
    EnumProc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    st = stats if stats is not None else {}
    for k in ("polls", "hidden", "foreground", "focus_restored"):
        st.setdefault(k, 0)
    previous = user32.GetForegroundWindow()

    def owner(hwnd):
        p = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(p))
        return p.value

    def loop():
        def cb(hwnd, _):
            if owner(hwnd) == pid and user32.IsWindowVisible(hwnd):
                user32.ShowWindow(hwnd, 0)       # SW_HIDE
                st["hidden"] += 1
            return True
        cb_ref = EnumProc(cb)
        while True:
            h = ctypes.windll.kernel32.OpenProcess(0x1000, False, pid)   # PROCESS_QUERY_LIMITED_INFORMATION
            if not h:
                return
            code = wintypes.DWORD()
            ctypes.windll.kernel32.GetExitCodeProcess(h, ctypes.byref(code))
            ctypes.windll.kernel32.CloseHandle(h)
            if code.value != 259:                # STILL_ACTIVE
                return
            st["polls"] += 1
            user32.EnumWindows(cb_ref, 0)
            if owner(user32.GetForegroundWindow()) == pid:
                st["foreground"] += 1
                if previous and user32.SetForegroundWindow(previous):
                    st["focus_restored"] += 1
            time.sleep(poll_s)
    t = threading.Thread(target=loop, daemon=True)
    t.start()
    threading.Thread(target=_show_hook, args=(pid, st), daemon=True).start()
    return t


def _show_hook(pid: int, st: dict) -> None:
    """Crochet WinEvent (EVENT_OBJECT_SHOW, hors contexte, limité au processus `pid`) : chaque fenêtre de haut niveau du jeu est cachée
    dès qu'elle devient visible, avant que la barre des tâches n'ajoute son bouton. Exigence de l'utilisateur (12/12/2026) : l'icône
    du jeu ne doit jamais apparaître. Le sondage de hide_game_windows reste en secours. Aucune injection dans le processus du jeu."""
    import ctypes
    from ctypes import wintypes
    user32 = ctypes.windll.user32
    EVENT_OBJECT_SHOW, OBJID_WINDOW, WINEVENT_OUTOFCONTEXT = 0x8002, 0, 0
    Proc = ctypes.WINFUNCTYPE(None, wintypes.HANDLE, wintypes.DWORD, wintypes.HWND, wintypes.LONG, wintypes.LONG,
                              wintypes.DWORD, wintypes.DWORD)
    GA_ROOT = 2

    def cb(_hook, _event, hwnd, id_object, _child, _thread, _time):
        if id_object == OBJID_WINDOW and hwnd and user32.GetAncestor(hwnd, GA_ROOT) == hwnd:
            user32.ShowWindow(hwnd, 0)           # SW_HIDE
            st["hooked"] = st.get("hooked", 0) + 1
    ref = Proc(cb)
    hook = user32.SetWinEventHook(EVENT_OBJECT_SHOW, EVENT_OBJECT_SHOW, None, ref, pid, 0, WINEVENT_OUTOFCONTEXT)
    if not hook:
        st["hook_failed"] = True
        return
    msg = wintypes.MSG()
    while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:      # le crochet hors contexte a besoin d'une boucle de messages
        user32.TranslateMessage(ctypes.byref(msg)); user32.DispatchMessageW(ctypes.byref(msg))


def _kill_on_close_job(process):
    """Job Windows qui tue le processus quand son dernier descripteur se ferme, donc aussi si Python est tué."""
    import ctypes
    from ctypes import wintypes
    k32 = ctypes.windll.kernel32

    class BASIC(ctypes.Structure):
        _fields_ = [("PerProcessUserTimeLimit", ctypes.c_int64), ("PerJobUserTimeLimit", ctypes.c_int64),
                    ("LimitFlags", wintypes.DWORD), ("MinimumWorkingSetSize", ctypes.c_size_t),
                    ("MaximumWorkingSetSize", ctypes.c_size_t), ("ActiveProcessLimit", wintypes.DWORD),
                    ("Affinity", ctypes.c_size_t), ("PriorityClass", wintypes.DWORD), ("SchedulingClass", wintypes.DWORD)]

    class EXTENDED(ctypes.Structure):
        _fields_ = [("Basic", BASIC), ("IoInfo", ctypes.c_uint64 * 6), ("ProcessMemoryLimit", ctypes.c_size_t),
                    ("JobMemoryLimit", ctypes.c_size_t), ("PeakProcessMemoryUsed", ctypes.c_size_t),
                    ("PeakJobMemoryUsed", ctypes.c_size_t)]
    k32.CreateJobObjectW.restype = wintypes.HANDLE
    k32.SetInformationJobObject.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD]
    k32.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
    job = k32.CreateJobObjectW(None, None)
    info = EXTENDED()
    info.Basic.LimitFlags = 0x2000          # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
    if job and k32.SetInformationJobObject(job, 9, ctypes.byref(info), ctypes.sizeof(info)) \
            and k32.AssignProcessToJobObject(job, process):
        return job
    return None


class HiddenProcess:
    """Processus lancé sur un bureau Windows séparé (CreateDesktop) : ses fenêtres n'apparaissent jamais dans la barre des tâches de
    l'utilisateur et ne peuvent pas prendre le premier plan (exigence de l'utilisateur, 12/12/2026 : « je ne veux pas voir l'icône
    même apparaître »). Interface minimale de subprocess.Popen : pid, poll(), wait(), terminate(), kill(), returncode."""

    DESKTOP = "athena_hidden"

    def __init__(self, cmd, cwd):
        import ctypes
        from ctypes import wintypes
        k32, u32 = ctypes.windll.kernel32, ctypes.windll.user32
        self._k32 = k32
        GENERIC_ALL = 0x10000000
        u32.CreateDesktopW.restype = wintypes.HANDLE
        self._desk = u32.CreateDesktopW(self.DESKTOP, None, None, 0, GENERIC_ALL, None)
        if not self._desk:
            raise SystemExit("Lancement refusé : bureau caché impossible à créer (le jeu ne se lance jamais visible).")

        class STARTUPINFO(ctypes.Structure):
            _fields_ = [("cb", wintypes.DWORD), ("lpReserved", wintypes.LPWSTR), ("lpDesktop", wintypes.LPWSTR),
                        ("lpTitle", wintypes.LPWSTR), ("dwX", wintypes.DWORD), ("dwY", wintypes.DWORD), ("dwXSize", wintypes.DWORD),
                        ("dwYSize", wintypes.DWORD), ("dwXCountChars", wintypes.DWORD), ("dwYCountChars", wintypes.DWORD),
                        ("dwFillAttribute", wintypes.DWORD), ("dwFlags", wintypes.DWORD), ("wShowWindow", wintypes.WORD),
                        ("cbReserved2", wintypes.WORD), ("lpReserved2", ctypes.c_void_p), ("hStdInput", wintypes.HANDLE),
                        ("hStdOutput", wintypes.HANDLE), ("hStdError", wintypes.HANDLE)]

        class PROCESS_INFORMATION(ctypes.Structure):
            _fields_ = [("hProcess", wintypes.HANDLE), ("hThread", wintypes.HANDLE), ("dwProcessId", wintypes.DWORD),
                        ("dwThreadId", wintypes.DWORD)]
        si = STARTUPINFO(); si.cb = ctypes.sizeof(si); si.lpDesktop = self.DESKTOP
        pi = PROCESS_INFORMATION()
        line = subprocess.list2cmdline(cmd)
        k32.CreateProcessW.argtypes = [wintypes.LPCWSTR, wintypes.LPWSTR, ctypes.c_void_p, ctypes.c_void_p, wintypes.BOOL,
                                       wintypes.DWORD, ctypes.c_void_p, wintypes.LPCWSTR, ctypes.c_void_p, ctypes.c_void_p]
        CREATE_SUSPENDED = 0x4
        ok = k32.CreateProcessW(None, ctypes.create_unicode_buffer(line), None, None, False, CREATE_SUSPENDED, None, cwd,
                                ctypes.byref(si), ctypes.byref(pi))
        if not ok:
            u32.CloseDesktop(self._desk)
            raise OSError(f"CreateProcessW a échoué ({ctypes.GetLastError()})")
        self._job = _kill_on_close_job(pi.hProcess)
        if not self._job:
            k32.TerminateProcess(pi.hProcess, 1)
            u32.CloseDesktop(self._desk)
            raise OSError("Lancement refusé : le jeu ne peut pas être attaché à un job.")
        k32.ResumeThread(pi.hThread)
        k32.CloseHandle(pi.hThread)
        self._h, self.pid, self.returncode = pi.hProcess, pi.dwProcessId, None

    def poll(self):
        if self.returncode is None:
            import ctypes
            from ctypes import wintypes
            code = wintypes.DWORD()
            self._k32.GetExitCodeProcess(self._h, ctypes.byref(code))
            if code.value != 259:
                self.returncode = code.value
                self._close()
        return self.returncode

    def wait(self, timeout=None):
        WAIT_TIMEOUT = 0x102
        r = self._k32.WaitForSingleObject(self._h, 0xFFFFFFFF if timeout is None else int(timeout * 1000)) if self._h else 0
        if r == WAIT_TIMEOUT:
            raise subprocess.TimeoutExpired("hoi4.exe", timeout)
        return self.poll()

    def terminate(self):
        if self.poll() is None:
            self._k32.TerminateProcess(self._h, 1)

    kill = terminate

    def _close(self):
        import ctypes
        if self._h:
            self._k32.CloseHandle(self._h); self._h = None
        if self._desk:
            ctypes.windll.user32.CloseDesktop(self._desk); self._desk = None
