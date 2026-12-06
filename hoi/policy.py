"""Load a searched German candidate without silently substituting a heuristic.

A search artifact records a finite comparison in this simulator, not a proof of optimality
or native HOI4 fidelity. Its code fingerprint prevents replay with silently changed mechanics.
"""
import datetime as dt
import hashlib
import json
from pathlib import Path

_INPUT_HASHES = {}


def mechanics_fingerprint():
    digest = hashlib.sha256()
    folder = Path(__file__).parent
    paths = list(folder.glob("*.py")) + [folder.parent / name for name in ("clausewitz.py", "gamedata.py")]
    for path in sorted(paths):
        digest.update(path.relative_to(folder.parent).as_posix().encode("utf-8"))
        digest.update(b"\0")
        digest.update(path.read_bytes())
    return digest.hexdigest()


def game_inputs_fingerprint(root=None):
    """Hash rules/history/map inputs, reusing per-file digests only while size and mtime agree.

    This covers the base installation read by this simulator, not the native executable or
    other enabled mods. It is an accidental-drift guard, not an authenticated game manifest.
    """
    if root is None:
        import gamedata
        root = gamedata.HOI4
    root = Path(root)
    if not root.is_dir():
        raise FileNotFoundError(f"Installation HOI4 absente : {root}")
    suffixes = {".txt", ".lua", ".csv", ".bmp", ".dlc"}
    paths = [path for name in ("common", "history", "events", "map", "script", "dlc", "integrated_dlc")
             for path in (root / name).rglob("*") if path.is_file() and path.suffix.lower() in suffixes]
    if not paths:
        raise ValueError("Aucune donnee de regles HOI4 dans cette installation")
    digest = hashlib.sha256()
    for path in sorted(paths):
        stat = path.stat()
        stamp = (str(path.resolve()), stat.st_size, stat.st_mtime_ns)
        hashed = _INPUT_HASHES.get(stamp)
        if hashed is None:
            file_hash = hashlib.sha256()
            with path.open("rb") as source:
                for block in iter(lambda: source.read(1024 * 1024), b""):
                    file_hash.update(block)
            hashed = _INPUT_HASHES[stamp] = file_hash.digest()
        digest.update(path.relative_to(root).as_posix().encode("utf-8"))
        digest.update(b"\0")
        digest.update(hashed)
    return digest.hexdigest()


def search_path(historical=True):
    mode = "historical" if historical else "non_historical"
    return Path(__file__).resolve().parents[1] / "output" / f"optimisation_{mode}.json"


def load_search(path=None, historical=True):
    path = Path(path) if path is not None else search_path(historical)
    if not path.is_file():
        raise FileNotFoundError(
            f"Aucune politique allemande calculee : {path}. "
            "Produire un artefact avec hoi.optimise apres le codage des mecaniques, "
            "ou demander explicitement --baseline pour un diagnostic heuristique.")
    with path.open(encoding="utf-8") as source:
        data = json.load(source)
    mode = "historical" if historical else "non_historical"
    if data.get("schema") != "hoi4_campaign_search" or data.get("version") != 1:
        raise ValueError("Ancien resultat ou schema de politique incompatible")
    if data.get("mode") != mode or data.get("historical") is not historical:
        raise ValueError("La politique ne correspond pas au mode historique demande")
    if data.get("mechanics_fingerprint") != mechanics_fingerprint():
        raise ValueError("Le code a change depuis cette recherche : recalculer la politique")
    if data.get("game_inputs_fingerprint") != game_inputs_fingerprint():
        raise ValueError("Les fichiers du jeu ont change depuis cette recherche : recalculer la politique")
    deadline = dt.date(1948, 1, 1)
    if data.get("deadline") != str(deadline) or dt.date.fromisoformat(data["end"]) < deadline:
        raise ValueError("La recherche ne couvre pas l'objectif avant 1948")
    seeds = data.get("seeds", [])
    if not seeds or any(type(seed) is not int for seed in seeds) or len(set(seeds)) != len(seeds):
        raise ValueError("Graines de comparaison absentes ou dupliquees")
    strategy = data.get("best")
    if not isinstance(strategy, dict):
        raise ValueError("Strategie retenue absente")
    from .optimise import key, score
    rows = data.get("results", {}).get(key(strategy), [])
    if (not isinstance(rows, list) or len(rows) != len(seeds)
            or any(not isinstance(row, dict) or type(row.get("seed")) is not int for row in rows)
            or sorted(row["seed"] for row in rows) != sorted(seeds)):
        raise ValueError("Resultats de la strategie retenue incomplets")
    if any(row.get("historical") is not historical for row in rows):
        raise ValueError("Resultats de modes differents")
    score(rows)                         # refuses incomplete horizons and malformed objective results
    from .player import Player
    Player(None, strategy)              # validate the supported decision space before starting a world
    return dict(strategy=strategy, info=dict(
        kind="searched_candidate", path=str(path.resolve()), mode=mode, seeds=seeds,
        objective=data.get("objective"), limitations=data.get("limitations", []),
        mechanics_fingerprint=data["mechanics_fingerprint"], game_inputs_fingerprint=data["game_inputs_fingerprint"]))
