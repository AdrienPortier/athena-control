"""Base d'expériences SQLite + journal des changements (PLAN_V3 §7, lot V3-1).

Tables : engine_versions, policies, runs, audits (audits en jeu, §15), changes (journal).
Toute exécution porte la version du moteur (empreinte de `hoi/*.py`) pour que « avant / après » soit
calculable. Les importeurs lisent les sorties déjà produites sans les modifier.
"""
from __future__ import annotations

import hashlib
import json
import os
import sqlite3
import time

from .replay_identity import engine_version

DEFAULT_DB = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "state", "athena.db")

SCHEMA = """
CREATE TABLE IF NOT EXISTS engine_versions(sha TEXT PRIMARY KEY, first_seen REAL, note TEXT);
CREATE TABLE IF NOT EXISTS policies(
  id INTEGER PRIMARY KEY, hash TEXT UNIQUE, name TEXT, strategy TEXT, source TEXT, created REAL);
CREATE TABLE IF NOT EXISTS runs(
  id INTEGER PRIMARY KEY, policy_id INTEGER REFERENCES policies(id), engine_version TEXT,
  seed INTEGER, psi TEXT, kind TEXT, horizon TEXT, z REAL, survived INTEGER, outcome TEXT,
  source TEXT, created REAL);
CREATE INDEX IF NOT EXISTS runs_policy ON runs(policy_id);
CREATE INDEX IF NOT EXISTS runs_kind ON runs(kind);
CREATE TABLE IF NOT EXISTS audits(
  id INTEGER PRIMARY KEY, policy_id INTEGER REFERENCES policies(id), level TEXT, engine_version TEXT,
  athena TEXT, game TEXT, residual TEXT, created REAL);
CREATE TABLE IF NOT EXISTS changes(
  id INTEGER PRIMARY KEY, ts REAL, kind TEXT, description TEXT, engine_version TEXT,
  files TEXT, before TEXT, after TEXT);
"""


def connect(path: str | None = None) -> sqlite3.Connection:
    path = path or DEFAULT_DB
    if path != ":memory:":
        os.makedirs(os.path.dirname(path), exist_ok=True)
    db = sqlite3.connect(path)
    db.row_factory = sqlite3.Row
    db.executescript(SCHEMA)
    return db


def _canon(x) -> str:
    return json.dumps(x, sort_keys=True, ensure_ascii=False, default=str)


def stamp_version(db, note: str = "") -> str:
    v = engine_version()
    db.execute("INSERT OR IGNORE INTO engine_versions VALUES(?,?,?)", (v, time.time(), note))
    db.commit()
    return v


def add_policy(db, strategy: dict, name: str = "", source: str = "") -> int:
    h = hashlib.sha256(_canon(strategy).encode()).hexdigest()[:20]
    row = db.execute("SELECT id FROM policies WHERE hash=?", (h,)).fetchone()
    if row:
        return row["id"]
    cur = db.execute("INSERT INTO policies(hash,name,strategy,source,created) VALUES(?,?,?,?,?)",
                     (h, name, _canon(strategy), source, time.time()))
    db.commit()
    return cur.lastrowid


def add_run(db, policy_id: int, seed: int | None, z: float | None, survived: bool | None = None,
            kind: str = "sim", horizon: str = "", psi=None, outcome: dict | None = None,
            source: str = "", engine_ver: str | None = None) -> int:
    cur = db.execute(
        "INSERT INTO runs(policy_id,engine_version,seed,psi,kind,horizon,z,survived,outcome,source,created) "
        "VALUES(?,?,?,?,?,?,?,?,?,?,?)",
        (policy_id, engine_ver or "unknown", seed, _canon(psi) if psi is not None else None, kind, horizon,
         z, None if survived is None else int(survived), _canon(outcome or {}), source, time.time()))
    db.commit()
    return cur.lastrowid


def log_change(db, kind: str, description: str, files: list[str] | None = None,
               before: dict | None = None, after: dict | None = None) -> int:
    """Journal des changements : ce qui a été modifié, avec les mesures avant / après si disponibles."""
    cur = db.execute("INSERT INTO changes(ts,kind,description,engine_version,files,before,after) VALUES(?,?,?,?,?,?,?)",
                     (time.time(), kind, description, engine_version(), _canon(files or []),
                      _canon(before) if before is not None else None, _canon(after) if after is not None else None))
    db.commit()
    return cur.lastrowid


# -- importeurs --------------------------------------------------------------------------


def import_athena_v2_results(db, path: str) -> int:
    """Importe les évaluations multi-graines du portefeuille CVaR et des références (une ligne par graine)."""
    d = json.load(open(path, encoding="utf-8"))
    n = 0
    items = list(d.get("cvar_portfolio", []))
    bl = d.get("baseline_cvar")
    if isinstance(bl, dict):
        items += list(bl.values()) if all(isinstance(v, dict) for v in bl.values()) else [bl]
    for it in items:
        if not isinstance(it, dict) or "z_values" not in it:
            continue
        pid = add_policy(db, it.get("strategy", {"name": it.get("name")}), it.get("name", ""), os.path.basename(path))
        for k, (s, z) in enumerate(zip(it["seeds"], it["z_values"])):
            caps = it.get("capitulations", [])
            add_run(db, pid, s, z, kind="athena_v2_val", horizon="1936-01-01..", outcome={
                "capitulations": caps[k] if k < len(caps) else None, "niche": it.get("niche")},
                source=os.path.basename(path))
            n += 1
    return n


def import_tree_nodes(db, nodes_path: str, replay_path: str | None = None) -> int:
    n = 0
    for nd in json.load(open(nodes_path, encoding="utf-8")):
        pid = add_policy(db, {"tree_node": nd["id"]}, nd["id"], os.path.basename(nodes_path))
        add_run(db, pid, 104729, nd.get("z"), nd.get("survived"), kind="tree_v1_node", horizon=nd.get("date", ""),
                outcome={"metrics": nd.get("metrics"), "caps": nd.get("caps")}, source=os.path.basename(nodes_path))
        n += 1
    if replay_path and os.path.exists(replay_path):
        for r in json.load(open(replay_path, encoding="utf-8")):
            pid = add_policy(db, {"tree_replay": r["name"]}, r["name"], os.path.basename(replay_path))
            add_run(db, pid, r["seed"], r["z"], r["survived"], kind="tree_v1_replay", horizon="1944-06-01",
                    outcome={"caps": r.get("caps"), "dead_k": r.get("dead_k"), "total_fac": r.get("total_fac")},
                    source=os.path.basename(replay_path))
            n += 1
    return n


# -- requêtes et rapport -----------------------------------------------------------------


def best_runs(db, kind: str | None = None, n: int = 5) -> list[sqlite3.Row]:
    """Meilleurs politiques par z moyen sur leurs graines (kind optionnel)."""
    q = ("SELECT p.name AS name, COUNT(*) AS n_runs, AVG(r.z) AS mean_z, MIN(r.z) AS min_z "
         "FROM runs r JOIN policies p ON p.id=r.policy_id {w} GROUP BY p.id HAVING n_runs>=1 "
         "ORDER BY mean_z DESC LIMIT ?")
    if kind:
        return db.execute(q.format(w="WHERE r.kind=?"), (kind, n)).fetchall()
    return db.execute(q.format(w=""), (n,)).fetchall()


def report(db) -> str:
    c = lambda t: db.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
    lines = [f"politiques: {c('policies')}, runs: {c('runs')}, audits: {c('audits')}, changements: {c('changes')}",
             "runs par type: " + ", ".join(f"{r['kind']}={r['n']}" for r in
                                           db.execute("SELECT kind, COUNT(*) n FROM runs GROUP BY kind")),
             "meilleures politiques (z moyen) :"]
    for r in best_runs(db, n=5):
        lines.append(f"  {r['name']}: z moy={r['mean_z']:.3f} (min {r['min_z']:.3f}, {r['n_runs']} runs)")
    return "\n".join(lines)


def report_markdown(db, title: str = "Bilan des expériences") -> str:
    """Rapport lisible : contenu de la base, meilleures politiques par type de run, journal des changements."""
    import datetime as _dt
    c = lambda t: db.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
    out = [f"# {title}", "", f"_Généré le {_dt.datetime.now().isoformat(timespec='minutes')} depuis `state/athena.db`._", "",
           f"- politiques : **{c('policies')}**, runs : **{c('runs')}**, audits en jeu : **{c('audits')}**, "
           f"changements journalisés : **{c('changes')}**",
           f"- versions du moteur vues : {', '.join(r['sha'] for r in db.execute('SELECT sha FROM engine_versions ORDER BY first_seen'))}",
           "", "## Runs par type", "", "| type | runs | z moyen |", "|---|---|---|"]
    for r in db.execute("SELECT kind, COUNT(*) n, AVG(z) m FROM runs GROUP BY kind ORDER BY n DESC"):
        out.append(f"| {r['kind']} | {r['n']} | {r['m']:.3f} |" if r["m"] is not None else f"| {r['kind']} | {r['n']} | - |")
    out += ["", "## Meilleures politiques par type de run", ""]
    for r in db.execute("SELECT DISTINCT kind FROM runs ORDER BY kind"):
        rows = best_runs(db, kind=r["kind"], n=3)
        if rows:
            out.append(f"**{r['kind']}**")
            out += [f"- {x['name']} : z moyen {x['mean_z']:.3f} (min {x['min_z']:.3f}, {x['n_runs']} runs)" for x in rows]
            out.append("")
    out += ["## Journal des changements", "", "| date | type | description | moteur |", "|---|---|---|---|"]
    for r in db.execute("SELECT * FROM changes ORDER BY ts DESC LIMIT 50"):
        out.append(f"| {_dt.datetime.fromtimestamp(r['ts']).strftime('%Y-%m-%d %H:%M')} | {r['kind']} | {r['description']} | {r['engine_version']} |")
    return "\n".join(out) + "\n"
