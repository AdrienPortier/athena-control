"""La protection des données du joueur, sur un faux dossier."""
import json
import os

from tools import save_guard


def write(path, text):
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def fake(tmp_path):
    doc, mirror, collect = tmp_path / "doc", tmp_path / "mirror", tmp_path / "collect"
    (doc / "save games").mkdir(parents=True)
    write(doc / "settings.txt", 'save_career_to_cloud=yes\nautosave="MONTHLY"\n')
    write(doc / "save games" / "autosave.hoi4", "joueur")
    write(doc / "save games" / "GER.hoi4", "nommee")
    return doc, str(mirror), str(collect)


def age(doc, seconds):
    state = json.loads((doc / save_guard.PENDING).read_text())
    state["start"] -= seconds
    (doc / save_guard.PENDING).write_text(json.dumps(state))


def test_originals_come_back_and_game_files_are_kept(tmp_path):
    doc, mirror, collect = fake(tmp_path)
    saves = doc / "save games"
    save_guard.snapshot(str(doc), mirror)
    assert "save_career_to_cloud=no" in (doc / "settings.txt").read_text()
    write(saves / "autosave.hoi4", "partie ia")
    write(saves / "TEST_FAIL_x.hoi4", "nouveau")
    write(doc / "continue_game.json", "partie ia")
    moved, left, out = save_guard.restore(str(doc), mirror, collect)
    assert moved == ["continue_game.json", "save games/TEST_FAIL_x.hoi4", "save games/autosave.hoi4", "settings.txt"]
    assert left == [] and sorted(os.listdir(saves)) == ["GER.hoi4", "autosave.hoi4"]
    assert (saves / "autosave.hoi4").read_text() == "joueur"
    assert "save_career_to_cloud=yes" in (doc / "settings.txt").read_text()
    assert not (doc / "continue_game.json").exists() and not (doc / save_guard.PENDING).exists()


def test_player_saves_changed_during_the_run_are_only_reported(tmp_path):
    doc, mirror, collect = fake(tmp_path)
    saves = doc / "save games"
    save_guard.snapshot(str(doc), mirror)
    write(saves / "GER.hoi4", "le joueur a sauvegarde")
    write(saves / "FRA.hoi4", "nouvelle partie du joueur")
    moved, left, _ = save_guard.restore(str(doc), mirror, collect)
    assert left == ["save games/FRA.hoi4", "save games/GER.hoi4"]
    assert (saves / "GER.hoi4").read_text() == "le joueur a sauvegarde" and (saves / "FRA.hoi4").exists()


def test_late_writes_after_a_crash_never_destroy_the_copy(tmp_path):
    doc, mirror, collect = fake(tmp_path)
    saves = doc / "save games"
    save_guard.snapshot(str(doc), mirror)
    age(doc, 3 * save_guard.MAX_RUN_S)
    write(saves / "autosave.hoi4", "ecrit bien plus tard")
    _, left, _ = save_guard.restore(str(doc), mirror, collect, crashed=True)
    assert "save games/autosave.hoi4" in left and (saves / "autosave.hoi4").read_text() == "ecrit bien plus tard"
    save_guard.snapshot(str(doc), mirror)
    kept = sorted(open(os.path.join(mirror, n)).read() for n in os.listdir(mirror) if n.endswith("__autosave.hoi4"))
    assert kept == ["ecrit bien plus tard", "joueur"]
