"""Suivi d'exécution : écrit un fichier d'état lisible par tools/status.py et tools/progress_dashboard.py.

Aucune dépendance au moteur. Usage :

    with Progress("boucle_01", "Boucle d'amélioration") as p:
        p.stage("Génération 1", total=16, unit="candidats")
        for c in candidats:
            ...
            p.step(note="candidat 3")
        p.result(incumbent_J=0.62)

Estimation du temps restant : moyenne des 10 dernières durées d'éléments de l'étape ; la fourchette
combine la dispersion des durées et l'incertitude sur la moyenne (z = 1,28, soit ≈ 80 %).
Les étapes futures déclarées avec `plan_stages` utilisent le débit de l'étape en cours à défaut d'historique.
"""
from __future__ import annotations

import datetime as dt
import json
import math
import os
import statistics
import time

STATE_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "state", "progress")
Z80 = 1.2816
GAME_MIN_PER_YEAR_PRIOR = 9.0  # HOI4 : ≈ 9 min d'horloge par année de jeu (valeur de départ)
WINDOW = 10


def _now() -> float:
    return time.time()


def _iso(t: float | None) -> str | None:
    return None if t is None else dt.datetime.fromtimestamp(t).isoformat(timespec="seconds")


def eta_from_durations(durations: list[float], remaining: int) -> dict:
    """Temps restant (s) pour `remaining` éléments, d'après les dernières durées observées."""
    d = durations[-WINDOW:]
    if remaining <= 0:
        return {"mean_s": 0.0, "low_s": 0.0, "high_s": 0.0, "basis": f"{len(d)} éléments"}
    if not d:
        return {"mean_s": None, "low_s": None, "high_s": None, "basis": "aucune mesure"}
    m = statistics.fmean(d)
    s = statistics.pstdev(d) if len(d) > 1 else 0.0
    n = len(d)
    var = remaining * s * s + (remaining * s) ** 2 / n
    half = Z80 * math.sqrt(var)
    tot = remaining * m
    return {"mean_s": tot, "low_s": max(0.0, tot - half), "high_s": tot + half, "basis": f"{n} éléments, ±{s:.1f}s chacun"}


def eta_from_game_date(frac: float, wall_elapsed_s: float, samples_s: float | None = None,
                       years_total: float = 12.0, kind: str = "hoi4") -> dict:
    """Progression frac ∈ [0,1] de la période simulée. HOI4 réel : débit mesuré après 2 min, sinon a priori
    (≈ 9 min par année de jeu). Moteur Athena : pas d'a priori (son débit dépend de la guerre), mesure après 20 s."""
    frac = min(max(frac, 0.0), 1.0)
    if frac >= 1.0:
        return {"mean_s": 0.0, "basis": "terminé"}
    if kind != "hoi4" and (wall_elapsed_s < 20 or frac <= 0.005):
        return {"mean_s": None, "low_s": None, "high_s": None, "basis": "pas encore de mesure (moteur Athena : débit variable)"}
    if (wall_elapsed_s >= 120 or kind != "hoi4") and frac > 0.005:
        rate = frac / wall_elapsed_s
        basis = f"débit mesuré sur {wall_elapsed_s/60:.1f} min"
    else:
        rate = 1.0 / (GAME_MIN_PER_YEAR_PRIOR * 60.0 * years_total)
        basis = f"a priori {GAME_MIN_PER_YEAR_PRIOR:g} min par année de jeu"
    return {"mean_s": (1.0 - frac) / rate, "basis": basis}


KINDS = {
    "athena": "Moteur Athena (simulation Python)",
    "hoi4": "En jeu (HOI4 réel)",
    "bench": "Banc mathématique (sans moteur)",
    "analyse": "Analyse / figures / papier",
    "mixte": "Moteur Athena + jeu HOI4",
    "tests": "Tests automatiques (pytest : vérifie que le code fait ce qu'on croit)",
}


class Progress:
    def __init__(self, run_id: str, title: str, state_dir: str | None = None, kind: str = "athena",
                 detail: str = ""):
        if kind not in KINDS:
            raise ValueError(f"kind inconnu : {kind} (attendu : {sorted(KINDS)})")
        self.kind = kind
        self.detail = detail            # précision libre : graine, politique, ψ, machine…
        self.run_id = run_id
        self.title = title
        self.dir = state_dir or STATE_DIR
        os.makedirs(self.dir, exist_ok=True)
        self.path = os.path.join(self.dir, f"{run_id}.json")
        self.events_path = os.path.join(self.dir, "events.log")
        self.t0 = _now()
        self.status = "running"
        self.stage_name = ""
        self.stage_total = 0
        self.stage_done = 0
        self.unit = "éléments"
        self.future: list[tuple[str, int]] = []
        self.done_stages: list[dict] = []
        self._stage_t0 = self.t0
        self._last_t = self.t0
        self._durations: list[float] = []
        self._hist: list[float] = []  # débit de repli : durées des étapes précédentes
        self.results: dict = {}
        self.note = ""
        self.game: dict | None = None
        self.alerts: list[dict] = []
        self.resources: dict = {}
        self._last_progress_t = self.t0
        self._write()

    # -- API ---------------------------------------------------------------------------
    def plan_stages(self, stages: list[tuple[str, int]]) -> None:
        """Étapes futures (nom, nombre d'éléments), pour que le total restant les inclue."""
        self.future = list(stages)
        self._write()

    def stage(self, name: str, total: int, unit: str = "éléments") -> None:
        if self.stage_name:
            self._close_stage()
        self.future = [s for s in self.future if s[0] != name]
        self.stage_name, self.stage_total, self.stage_done, self.unit = name, int(total), 0, unit
        self._stage_t0 = self._last_t = _now()
        self._hist = (self._hist + self._durations)[-WINDOW:] if self._durations else self._hist
        self._durations = []
        self._write()

    def step(self, n: int = 1, note: str = "") -> None:
        t = _now()
        per = (t - self._last_t) / max(n, 1)
        self._durations.extend([per] * max(n, 1))
        self._last_t = self._last_progress_t = t
        self.stage_done = min(self.stage_total, self.stage_done + n)
        if note:
            self.note = note
        self._write()

    def set_game_date(self, current: str, start: str, end: str, instance_alive: bool = True) -> None:
        c, s, e = (dt.date.fromisoformat(x) for x in (current, start, end))
        frac = (c - s).days / max((e - s).days, 1)
        self.game = {"current": current, "start": start, "end": end, "fraction": min(max(frac, 0), 1),
                     "instance_alive": instance_alive, "years_total": (e - s).days / 365.25}
        self._last_progress_t = _now()
        self._write()

    def result(self, **kw) -> None:
        self.results.update(kw)
        self._write()

    def resource(self, **kw) -> None:
        self.resources.update(kw)
        self._write()

    def alert(self, level: str, message: str) -> None:
        a = {"t": _iso(_now()), "level": level, "message": message}
        self.alerts.append(a)
        with open(self.events_path, "a", encoding="utf-8") as f:
            f.write(f"{a['t']} [{self.run_id}] {level}: {message}\n")
        self._write()

    def finish(self, status: str = "done") -> None:
        if self.stage_name:
            self._close_stage()
        self.status = status
        self._write()

    def __enter__(self):
        return self

    def __exit__(self, et, ev, tb):
        if et is not None:
            self.alert("error", f"{et.__name__}: {ev}")
            self.finish("failed")
        else:
            self.finish("done")
        return False

    # -- interne -----------------------------------------------------------------------
    def _close_stage(self) -> None:
        self.done_stages.append({"name": self.stage_name, "items": self.stage_done,
                                 "seconds": round(_now() - self._stage_t0, 2)})

    def _eta(self) -> dict:
        now = _now()
        if self.status != "running":
            return {"mean_s": 0.0, "low_s": 0.0, "high_s": 0.0, "basis": self.status}
        if self.game is not None:
            e = eta_from_game_date(self.game["fraction"], now - self.t0, years_total=self.game["years_total"],
                                   kind="hoi4" if self.kind in ("hoi4", "mixte") else "athena")
            e.setdefault("low_s", e["mean_s"] * 0.8 if e["mean_s"] is not None else None)
            e.setdefault("high_s", e["mean_s"] * 1.3 if e["mean_s"] is not None else None)
            return e
        dur = self._durations or self._hist
        extra = sum(n for _, n in self.future)
        if not dur and (extra or self.stage_total > self.stage_done):
            return {"mean_s": None, "low_s": None, "high_s": None, "basis": "aucune mesure"}
        cur = eta_from_durations(dur, self.stage_total - self.stage_done)
        if cur["mean_s"] is None:
            return cur
        if extra:
            fut = eta_from_durations(dur, extra)
            for k in ("mean_s", "low_s", "high_s"):
                cur[k] += fut[k]
            cur["basis"] += f" ; {extra} éléments d'étapes futures au même débit"
        return cur

    def snapshot(self) -> dict:
        now = _now()
        eta = self._eta()
        done_items = sum(s["items"] for s in self.done_stages) + self.stage_done
        total_items = (sum(s["items"] for s in self.done_stages) + self.stage_total
                       + sum(n for _, n in self.future))
        gfrac = self.game["fraction"] if self.game else None
        item_frac = gfrac if gfrac is not None else (done_items / total_items if total_items else 0.0)
        elapsed = now - self.t0
        # Barre fondée sur le temps : écoulé / (écoulé + restant estimé). Sans estimation, repli sur les éléments faits.
        if self.status != "running":
            glob_frac = 1.0 if self.status == "done" else item_frac
        elif eta.get("mean_s") is not None and elapsed + eta["mean_s"] > 0:
            glob_frac = elapsed / (elapsed + eta["mean_s"])
        else:
            glob_frac = item_frac
        eta_t = None if eta.get("mean_s") is None else _iso(now + eta["mean_s"])
        return {
            "run_id": self.run_id, "title": self.title, "status": self.status,
            "kind": self.kind, "kind_label": KINDS[self.kind], "detail": self.detail,
            "stage": self.stage_name, "stage_done": self.stage_done, "stage_total": self.stage_total,
            "unit": self.unit, "global_fraction": glob_frac, "item_fraction": item_frac,
            "bar_basis": "temps écoulé / (écoulé + restant estimé)" if (self.status == "running" and eta.get("mean_s") is not None) else "éléments faits (pas encore d'estimation de durée)", "note": self.note,
            "started": _iso(self.t0), "elapsed_s": now - self.t0, "eta": eta, "eta_clock": eta_t,
            "game": self.game, "results": self.results, "resources": self.resources,
            "done_stages": self.done_stages, "future_stages": self.future,
            "alerts": self.alerts[-20:], "updated_at": _iso(now), "updated_ts": now,
            "idle_s": now - self._last_progress_t, "pid": os.getpid(),
        }

    def _write(self) -> None:
        tmp = self.path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(self.snapshot(), f, ensure_ascii=False, indent=1)
        for _ in range(5):
            try:
                os.replace(tmp, self.path)
                return
            except PermissionError:  # lecteur Windows en cours de lecture
                time.sleep(0.05)


def load_all(state_dir: str | None = None) -> list[dict]:
    d = state_dir or STATE_DIR
    out = []
    if not os.path.isdir(d):
        return out
    for fn in sorted(os.listdir(d)):
        if fn.endswith(".json"):
            try:
                with open(os.path.join(d, fn), encoding="utf-8") as f:
                    out.append(json.load(f))
            except (OSError, ValueError):
                continue
    return sorted(out, key=lambda r: r.get("started", ""), reverse=True)


def stale(rec: dict, limit_s: float = 300.0) -> bool:
    """Un run « running » dont le fichier n'a pas bougé depuis limit_s est probablement mort."""
    return rec.get("status") == "running" and (_now() - rec.get("updated_ts", 0)) > limit_s


def fmt_dur(s: float | None) -> str:
    if s is None:
        return "?"
    s = int(round(s))
    h, r = divmod(s, 3600)
    m, sec = divmod(r, 60)
    return f"{h} h {m:02d} min" if h else (f"{m} min {sec:02d} s" if m else f"{sec} s")
