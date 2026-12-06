"""Run the current simulator through 1943 and render its existing dashboard."""
import datetime as dt
import gc
import json
import os
import pickle
import sys
import time
from pathlib import Path

from hoi import dashboard
from hoi.engine import Engine


def render(recorded, movie):
    compact = recorded.with_name(recorded.stem + "_video.pickle")
    if not compact.exists():
        with recorded.open("rb") as f:
            data = pickle.load(f)
        board = dashboard.Board(data)
        visible = set(board.painter.ids) | set(board.inset.ids) | set(board.sky.ids)
        for i, (date, ctrl, troops, who, state) in enumerate(data["frames"]):
            data["frames"][i] = (date, {p: t for p, t in ctrl.items() if p in visible},
                                 {p: v for p, v in troops.items() if p in visible}, who, state)
        with compact.open("wb") as f:
            pickle.dump(data, f, protocol=pickle.HIGHEST_PROTOCOL)
        print(f"Copie pour le rendu : {compact.stat().st_size / 1e6:.1f} Mo", flush=True)
        del board, data
        gc.collect()
    dashboard.video(str(compact), str(movie), seconds=120, workers=3)


def main():
    out = Path(dashboard.OUTPUT)
    out.mkdir(exist_ok=True)
    stem = out / "partie_1936_1943"
    recorded = out / "partie_1936_1943.pickle"
    if "--draw" in sys.argv:
        render(recorded, stem.with_suffix(".mp4"))
        print(f"Video terminee : {stem.with_suffix('.mp4')}", flush=True)
        return
    started = time.monotonic()
    original_day = Engine.day

    def day(engine):
        original_day(engine)
        if engine.w.date.day == 1 and engine.w.date.month in (1, 4, 7, 10):
            print(f"Progression : {engine.w.date} ({time.monotonic() - started:.0f} s)", flush=True)

    Engine.day = day
    print("Nouvelle simulation, graine 1, fin 1943-12-31", flush=True)
    data = dashboard.record(dt.date(1943, 12, 31), 1, str(recorded), baseline="--baseline" in sys.argv)
    assert data["frames"][-1][0] == dt.date(1943, 12, 31), "Derniere image avant la date demandee"
    summary = {
        "seed": 1,
        "pythonhashseed": os.environ.get("PYTHONHASHSEED"),
        "end": str(data["end"]),
        "first_frame": str(data["frames"][0][0]),
        "last_frame": str(data["frames"][-1][0]),
        "frames": len(data["frames"]),
        "simulation_seconds": round(time.monotonic() - started, 1),
        "final_germany": data["frames"][-1][4],
        "events": [(str(date), event) for date, event in data["events"]],
    }
    stem.with_suffix(".json").write_text(json.dumps(summary, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    print(f"Simulation terminee : {len(data['frames'])} images. Rendu video...", flush=True)
    del data
    gc.collect()
    render(recorded, stem.with_suffix(".mp4"))
    print(f"Video terminee : {stem.with_suffix('.mp4')}", flush=True)


if __name__ == "__main__":
    from hoi.repro import pin
    pin()
    main()
