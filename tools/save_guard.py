"""Protège les données du joueur pendant un lancement du jeu par un outil Athena (plan du 16/12/2026).

Avant la partie : les sauvegardes, settings.txt, continue_game.json, le profil de carrière local et history_dump sont
copiés dans output/saves_mirror. Une copie n'est jamais écrasée : son nom porte l'empreinte du contenu. La sauvegarde du
profil de carrière dans le nuage est coupée le temps de la partie. Après : ce que la partie a écrit est déplacé dans
output/game_saves/<date>/ et les originaux sont remis. Les autres fichiers changés ne sont pas touchés, seulement
signalés. Rien n'est supprimé. Appelé par tools/game_guard.py."""
import fnmatch
import glob
import hashlib
import json
import os
import re
import shutil
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MIRROR = os.path.join(ROOT, "output", "saves_mirror")
COLLECT = os.path.join(ROOT, "output", "game_saves")
PENDING = "athena_saves_pending.json"
CLOUD = os.path.join(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)"), "Steam", "userdata")
MAX_RUN_S = 2 * 3600      # reprise après arrêt brutal : un fichier modifié plus tard est au joueur
FOLDERS = ("save games", "history_dump")
ROOT_FILES = ("settings.txt", "continue_game.json", "career_profile*.pr")
# ce que le jeu écrit de lui-même : autosaves, sauvegardes de tests, et les fichiers hors sauvegardes
OURS = ("save games/autosave*", "save games/TEST_FAIL_*", "history_dump/*") + ROOT_FILES


def _sha1(path):
    h = hashlib.sha1()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def _files(doc_dir):
    """Chemin relatif -> (taille, date) des fichiers protégés."""
    found = {}
    for folder in FOLDERS:
        path = os.path.join(doc_dir, folder)
        if os.path.isdir(path):
            found.update({folder + "/" + e.name: e.stat() for e in os.scandir(path) if e.is_file()})
    for e in os.scandir(doc_dir):
        if e.is_file() and any(fnmatch.fnmatch(e.name, p) for p in ROOT_FILES):
            found[e.name] = e.stat()
    return found


def _blob(mirror, rel, digest):
    return os.path.join(mirror, digest[:16] + "__" + os.path.basename(rel))


def _ours(rel):
    return any(fnmatch.fnmatch(rel, p) for p in OURS)


def _mute_cloud(doc_dir):
    path = os.path.join(doc_dir, "settings.txt")
    if not os.path.exists(path):
        return
    with open(path, encoding="utf-8", errors="surrogateescape", newline="") as f:
        text = f.read()
    with open(path, "w", encoding="utf-8", errors="surrogateescape", newline="") as f:
        f.write(re.sub(r"(save_career_to_cloud\s*=\s*)yes", r"\1no", text))


def _copy_cloud(mirror):
    """Copie du profil de carrière synchronisé par Steam. Copié seulement : le remettre entrerait en conflit avec Steam."""
    for path in glob.glob(os.path.join(CLOUD, "*", "394360", "remote", "career_profile", "**", "*.pr"), recursive=True):
        copy = _blob(mirror, path, _sha1(path))
        if not os.path.exists(copy):
            shutil.copy2(path, copy)


def snapshot(doc_dir, mirror=MIRROR):
    pending = os.path.join(doc_dir, PENDING)
    if os.path.exists(pending):
        raise SystemExit("Lancement refusé : des fichiers d'un lancement précédent ne sont pas remis (%s)." % pending)
    os.makedirs(mirror, exist_ok=True)
    index_path = os.path.join(mirror, "index.json")
    index = json.load(open(index_path, encoding="utf-8")) if os.path.exists(index_path) else {}
    listed = {}
    for rel, st in _files(doc_dir).items():
        known = index.get(rel)
        if not known or known[:2] != [st.st_size, st.st_mtime_ns] or not os.path.exists(_blob(mirror, rel, known[2])):
            temp = os.path.join(mirror, "copie.tmp")
            shutil.copy2(os.path.join(doc_dir, rel), temp)
            known = [st.st_size, st.st_mtime_ns, _sha1(temp)]
            os.replace(temp, _blob(mirror, rel, known[2]))
            index[rel] = known
        listed[rel] = known
    with open(index_path, "w", encoding="utf-8") as f:
        json.dump(index, f)
    with open(pending, "w", encoding="utf-8") as f:
        json.dump({"start": time.time(), "files": listed}, f)
    _mute_cloud(doc_dir)
    _copy_cloud(mirror)


def restore(doc_dir, mirror=MIRROR, collect=COLLECT, crashed=False):
    """Remet les fichiers d'avant la partie. Rend (fichiers de la partie mis de côté, fichiers changés laissés tels quels,
    dossier où ils sont)."""
    pending = os.path.join(doc_dir, PENDING)
    if not os.path.exists(pending):
        return [], [], None
    with open(pending, encoding="utf-8") as f:
        state = json.load(f)
    start, listed = state["start"], state["files"]
    out = os.path.join(collect, time.strftime("%Y%m%d-%H%M%S", time.localtime(start)))
    now, moved, left = _files(doc_dir), [], []
    for rel in sorted(set(now) | set(listed)):
        st, before = now.get(rel), listed.get(rel)
        if st and before and before[:2] == [st.st_size, st.st_mtime_ns]:
            continue
        if not _ours(rel) or (crashed and st and st.st_mtime > start + MAX_RUN_S):
            left.append(rel)
            continue
        path = os.path.join(doc_dir, rel)
        if st:
            os.makedirs(os.path.dirname(os.path.join(out, rel)), exist_ok=True)
            shutil.move(path, os.path.join(out, rel))
            moved.append(rel)
        if before:
            shutil.copy2(_blob(mirror, rel, before[2]), path)
            if _sha1(path) != before[2]:
                raise SystemExit("Fichier mal remis : %s (copie saine dans %s)." % (rel, mirror))
    os.remove(pending)
    return moved, left, out
