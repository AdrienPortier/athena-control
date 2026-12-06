"""Dedicated optimization & path visualizations (PNG + MP4) separate from the campaign map video:

1. `render_tech_focus_path`: directed national-focus DAG path with real prerequisites + real-time
   technology choices along the campaign timeline.
2. `render_iterative_optimization`: generation-by-generation convergence, successive corrections of
   the optimal trajectory, parameter evolution, and marginal ablation impact.
"""
import datetime as dt
import os
import shutil
import subprocess

import matplotlib
matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
from clausewitz import get
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

from . import focus as focuses
from .content import Content

_FOCUS_TREE_META = None

_FOCUS_LANES = [
    ("Économie", 4, ("economic_growth", "four_year", "autobahn", "autarky", "price_controls",
                     "lower_taxes", "currency", "kdf", "reichswerke", "buna", "coal_liq",
                     "steelworks", "heraeus", "zentrale", "industrial")),
    ("Politique / Diplo", 3, ("rhineland", "fuhrer", "bormann", "todt", "goebbels", "hess",
                              "anschluss", "sudetenland", "czechoslovakia", "vienna", "anti_comintern",
                              "molotov", "rome_berlin", "befriend", "subjugate", "rosenberg", "bribe")),
    ("Armée & Blindés", 2, ("wehrmacht", "panzer", "maneuver", "auftragstaktik", "combined_arms",
                            "kummersdorf", "army", "mechanized", "motorized")),
    ("Aviation & Marine", 1, ("luftwaffe", "jagdwaffe", "dive_bombers", "aeronautical", "knickebein",
                              "air", "kriegsmarine", "u_boat", "trade_interdiction", "wolfpack", "navy")),
    ("Guerre / Expansion", 0, ("danzig", "maginot", "weserubung", "war_with", "eastern_claims", "fate_of")),
]

_TECH_LANES = [
    ("Industrie", 4, ("machine_tools", "construction", "concentrated", "dispersed", "excavation",
                      "fuel", "synthetic", "oil", "rubber", "computing", "radar", "decryption", "encryption")),
    ("Blindés & Mot.", 3, ("tank", "armor", "chassis", "mechanized", "motorized")),
    ("Aviation", 2, ("airframe", "plane", "fighter", "bomber", "cas", "engine", "aa_lmg", "bombs", "wing")),
    ("Infanterie & Art.", 1, ("infantry", "weapons", "artillery", "anti_tank", "anti_air", "support")),
    ("Marine / Doctrines", 0, ()),
]

_PALETTE = {
    "bg": "#11161d",
    "panel": "#181f29",
    "grid": "#2a3545",
    "text": "#e8edf5",
    "muted": "#93a3b8",
    "gold": "#d9ab4e",
    "blue": "#4fa3e3",
    "green": "#4ec985",
    "red": "#e36464",
    "orange": "#eb9649",
    "purple": "#9d85e8",
}


def _focus_tree_meta():
    """Load real HOI4 tree coordinates (x, y, relative_position_id) and prerequisite groups once."""
    global _FOCUS_TREE_META
    if _FOCUS_TREE_META is None:
        raw = {}
        try:
            content = Content()
            tree = content.trees.get("german_focus")
            if not tree:
                for tid, tdata in content.trees.items():
                    if "GER" in tid or "germany" in tid:
                        tree = tdata
                        break
            if tree:
                for name, body in tree.get("focuses", {}).items():
                    try:
                        rx = float(get(body, "x", 0) or 0)
                    except (TypeError, ValueError):
                        rx = 0.0
                    try:
                        ry = float(get(body, "y", 0) or 0)
                    except (TypeError, ValueError):
                        ry = 0.0
                    rel = get(body, "relative_position_id")
                    rel = rel if isinstance(rel, str) else None
                    groups = [g for g in focuses.groups(body, "prerequisite") if g]
                    excl = [x for g in focuses.groups(body, "mutually_exclusive") for x in g]
                    raw[name] = dict(rx=rx, ry=ry, rel=rel, prereqs=groups, excl=excl)
        except Exception:
            raw = {}
        coords = {}

        def _abs_xy(fname, seen):
            if fname in coords:
                return coords[fname]
            info = raw.get(fname)
            if info is None:
                return None
            if fname in seen:
                return (info["rx"], info["ry"])
            seen.add(fname)
            px, py = (0.0, 0.0)
            if info["rel"] and info["rel"] in raw:
                parent_xy = _abs_xy(info["rel"], seen)
                if parent_xy is not None:
                    px, py = parent_xy
            coords[fname] = (px + info["rx"], py + info["ry"])
            return coords[fname]

        for name in raw:
            _abs_xy(name, set())
        children = {}
        for name, info in raw.items():
            for grp in info["prereqs"]:
                for p in grp:
                    children.setdefault(p, []).append(name)
        _FOCUS_TREE_META = dict(raw=raw, coords=coords, prereqs={k: v["prereqs"] for k, v in raw.items()},
                                children=children)
    return _FOCUS_TREE_META


def _nice_name(raw, max_len=24):
    text = raw
    try:
        from .dashboard import localised
        loc = localised(raw)
        if loc and loc != raw:
            text = loc
    except Exception:
        pass
    if text == raw:
        if text.startswith("GER_"):
            text = text[4:]
        text = text.replace("_", " ").strip().capitalize()
    return text if len(text) <= max_len else text[: max_len - 1] + "…"


def _classify_lane(name, lanes):
    low = name.lower()
    for label, y, keywords in lanes:
        if keywords and any(kw in low for kw in keywords):
            return y, label
    return lanes[-1][1], lanes[-1][0]


def _pick_trajectory(run_or_artifact):
    if "series" in run_or_artifact and "focuses" in run_or_artifact:
        return run_or_artifact
    from .optimise import key
    best = run_or_artifact.get("best")
    results = run_or_artifact.get("results") or {}
    if best and key(best) in results and results[key(best)]:
        return results[key(best)][0]
    for rows in results.values():
        if rows:
            return rows[0]
    raise ValueError("Aucune trajectoire disponible pour le rendu")


def _encode_frames_mp4(fig, out_mp4, frame_items, input_fps=12, output_fps=24):
    """Stream `(draw_fn, repeat_count)` items through ffmpeg, converting to `output_fps`."""
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise RuntimeError("ffmpeg introuvable pour le rendu vidéo")
    import numpy as np
    canvas = FigureCanvasAgg(fig)
    fig.canvas.draw()
    w_px, h_px = canvas.get_width_height()
    # libx264 yuv420p requires even dimensions
    w_even = w_px - (w_px % 2)
    h_even = h_px - (h_px % 2)
    cmd = [
        ffmpeg, "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
        "-s", f"{w_even}x{h_even}", "-r", str(input_fps), "-i", "-",
        "-vf", f"fps={output_fps}", "-c:v", "libx264", "-pix_fmt", "yuv420p",
        "-crf", "20", "-movflags", "+faststart", out_mp4,
    ]
    os.makedirs(os.path.dirname(os.path.abspath(out_mp4)), exist_ok=True)
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    try:
        for draw_fn, repeat in frame_items:
            draw_fn()
            canvas.draw()
            buf = canvas.buffer_rgba()
            arr = np.asarray(buf)[:h_even, :w_even, :3].tobytes()
            for _ in range(max(1, int(repeat))):
                proc.stdin.write(arr)
    finally:
        proc.stdin.close()
        rc = proc.wait()
        if rc != 0:
            raise RuntimeError(f"ffmpeg a échoué (code {rc}) pour {out_mp4}")


def _extract_focus_edges(focus_dates, prereqs):
    """Build directed edges between completed focuses using actual HOI4 tree prerequisites."""
    edges = []
    seen_set = set(focus_dates)
    last_by_lane = {}
    for d_str, fname in focus_dates:
        y, _ = _classify_lane(fname, _FOCUS_LANES)
        groups = prereqs.get(fname, [])
        linked = False
        for grp in groups:
            parents = [p for p in grp if p in seen_set and focus_dates[p] <= d_str]
            if parents:
                # Choose most recent satisfied prerequisite in this group
                parent = max(parents, key=lambda p: focus_dates[p])
                edges.append((parent, fname, True))
                linked = True
        if not linked and y in last_by_lane:
            edges.append((last_by_lane[y], fname, False))
        last_by_lane[y] = fname
    return edges


def render_tech_focus_path(run_or_artifact, out_png, out_mp4=None, title=None, *, secs_per_focus=1.1, fps=12, **kwargs):
    """Render the horizontal HOI4 national-focus tree step by step + technologies unlocked in real time."""
    if "anim_secs" in kwargs and secs_per_focus == 1.1:
        secs_per_focus = max(0.08, float(kwargs["anim_secs"]) / 20.0)
    traj = _pick_trajectory(run_or_artifact)
    focus_seq = sorted(
        [(dt.date.fromisoformat(d), name) for d, name in (traj.get("focuses") or [])],
        key=lambda x: x[0],
    )
    tech_items = sorted(
        [(dt.date.fromisoformat(d), name) for d, name in (traj.get("techs") or [])],
        key=lambda x: x[0],
    )
    series = traj.get("series") or []
    caps = [
        (dt.date.fromisoformat(c["date"]), c["loser"])
        for c in (traj.get("capitulations") or [])
        if isinstance(c, dict) and c.get("credited")
    ]

    meta = _focus_tree_meta()
    raw_meta = meta["raw"]
    abs_coords = meta["coords"]
    prereqs = meta["prereqs"]
    children = meta["children"]

    taken_order = {name: idx for idx, (_, name) in enumerate(focus_seq)}
    taken_dates = {name: d for d, name in focus_seq}

    # Build legible HOI4 horizontal subgraph: taken path + direct prerequisites + immediate branching options
    nodes = set(taken_order)
    for name in list(taken_order):
        for grp in prereqs.get(name, []):
            nodes.update(p for p in grp if p in abs_coords)
        for ch in children.get(name, []):
            if ch in abs_coords:
                nodes.add(ch)
        for ex in raw_meta.get(name, {}).get("excl", []):
            if ex in abs_coords:
                nodes.add(ex)

    # Assign raw HOI4 (x, y) coordinates or fallback branch coordinates for synthetic/test focuses
    node_xy_raw = {}
    fallback_col = {}
    for idx, (_, name) in enumerate(focus_seq):
        if name in abs_coords:
            node_xy_raw[name] = abs_coords[name]
        else:
            lane_y, _ = _classify_lane(name, _FOCUS_LANES)
            x_idx = fallback_col.get(lane_y, 0)
            fallback_col[lane_y] = x_idx + 1
            node_xy_raw[name] = (x_idx * 2.4, float(4 - lane_y) * 1.4)
    for name in nodes:
        if name not in node_xy_raw and name in abs_coords:
            node_xy_raw[name] = abs_coords[name]

    # Compress huge empty horizontal gaps (> 3.0 units) while strictly preserving left-to-right HOI4 layout
    xs_sorted = sorted({round(xy[0], 3) for xy in node_xy_raw.values()})
    x_remap = {}
    if xs_sorted:
        cur_x = 0.0
        prev_x = xs_sorted[0]
        for xv in xs_sorted:
            dx = xv - prev_x
            cur_x += min(dx, 2.6)
            x_remap[xv] = cur_x
            prev_x = xv
    node_xy = {n: (x_remap.get(round(xy[0], 3), xy[0]), xy[1]) for n, xy in node_xy_raw.items()}

    # Build visible prerequisite edges in the subgraph
    tree_edges = []
    for dst in nodes:
        for grp in prereqs.get(dst, []):
            for src in grp:
                if src in node_xy:
                    tree_edges.append((src, dst))

    # Fallback sequential links within same branch when real tree edges are absent (e.g. small unit test focus lists)
    if not tree_edges and len(focus_seq) > 1:
        for i in range(1, len(focus_seq)):
            tree_edges.append((focus_seq[i - 1][1], focus_seq[i][1]))

    all_x = [xy[0] for xy in node_xy.values()] or [0.0]
    all_y = [xy[1] for xy in node_xy.values()] or [0.0]
    x_min, x_max = min(all_x) - 1.6, max(all_x) + 1.6
    y_min, y_max = min(all_y) - 0.9, max(all_y) + 0.9
    box_w = max(1.35, min(2.05, (x_max - x_min) / max(12.0, len(xs_sorted) * 0.85)))
    box_h = max(0.52, min(0.76, (y_max - y_min) / 11.0))

    start_d = dt.date(1936, 1, 1)
    end_d = dt.date.fromisoformat(str(traj.get("observed_until") or traj.get("end") or "1948-01-01"))
    if focus_seq:
        end_d = max(end_d, focus_seq[-1][0] + dt.timedelta(days=30))

    fig = plt.figure(figsize=(16, 9.5), dpi=120)
    fig.patch.set_facecolor(_PALETTE["bg"])
    gs = fig.add_gridspec(2, 1, height_ratios=[3.1, 1.0], hspace=0.22,
                          left=0.04, right=0.98, top=0.88, bottom=0.07)
    ax_f = fig.add_subplot(gs[0])
    ax_t = fig.add_subplot(gs[1])

    def _draw_step(step_k):
        ax_f.clear()
        ax_t.clear()
        ax_f.set_facecolor(_PALETTE["panel"])
        ax_t.set_facecolor(_PALETTE["panel"])
        for ax in (ax_f, ax_t):
            for sp in ax.spines.values():
                sp.set_color(_PALETTE["grid"])

        if focus_seq:
            k_clamped = max(0, min(step_k, len(focus_seq) - 1))
            cur_date, cur_focus = focus_seq[k_clamped]
            done_now = {focus_seq[i][1] for i in range(k_clamped + 1)}
        else:
            k_clamped = -1
            cur_date, cur_focus = end_d, None
            done_now = set()

        # Draw tree edges (orthogonal HOI4 style: down-across-down)
        for src, dst in tree_edges:
            x1, y1 = node_xy[src]
            x2, y2 = node_xy[dst]
            both_done = src in done_now and dst in done_now
            is_active_edge = both_done and (dst == cur_focus)
            ymid = 0.5 * (y1 + box_h * 0.45 + y2 - box_h * 0.45)
            col = "#fff3b0" if is_active_edge else (_PALETTE["gold"] if both_done else "#3b495e")
            lw = 2.4 if is_active_edge else (1.7 if both_done else 0.7)
            al = 0.98 if is_active_edge else (0.85 if both_done else 0.45)
            z = 4 if is_active_edge else (3 if both_done else 1)
            ax_f.plot([x1, x1, x2, x2], [y1 + box_h * 0.45, ymid, ymid, y2 - box_h * 0.45],
                      color=col, linewidth=lw, alpha=al, zorder=z)

        # Draw nodes as HOI4 horizontal boxes
        for n, (nx, ny) in node_xy.items():
            is_cur = (n == cur_focus)
            is_done = n in done_now
            if is_cur:
                fc, ec, lw, tc, zo = "#755514", "#fff3b0", 2.4, "#ffffff", 6
            elif is_done:
                fc, ec, lw, tc, zo = "#362b14", _PALETTE["gold"], 1.4, _PALETTE["text"], 5
            else:
                fc, ec, lw, tc, zo = "#1b2330", "#3a475c", 0.8, "#7e8da3", 2
            patch = FancyBboxPatch(
                (nx - box_w * 0.48, ny - box_h * 0.44), box_w * 0.96, box_h * 0.88,
                boxstyle="round,pad=0.04,rounding_size=0.08",
                facecolor=fc, edgecolor=ec, linewidth=lw, zorder=zo,
            )
            ax_f.add_patch(patch)
            if is_done:
                ord_num = taken_order[n] + 1
                lbl = f"#{ord_num} {_nice_name(n, 16)}\n{taken_dates[n].strftime('%y-%m-%d')}"
                fsize = 6.4 if is_cur else 5.7
            else:
                lbl = _nice_name(n, 15)
                fsize = 5.1
            ax_f.text(nx, ny, lbl, ha="center", va="center", color=tc,
                      fontsize=fsize, fontweight="bold" if is_cur else "normal", zorder=zo + 1)

        ax_f.set_xlim(x_min, x_max)
        ax_f.set_ylim(y_max, y_min)  # top-to-bottom progression like HOI4!
        ax_f.set_xticks([])
        ax_f.set_yticks([])
        cur_lbl = _nice_name(cur_focus, 36) if cur_focus else "Aucune"
        ax_f.set_title(
            f"Arbre des priorités nationales (vue horizontale HOI4)  —  Décision #{k_clamped + 1}/{len(focus_seq)} : "
            f"{cur_lbl} ({cur_date})",
            color=_PALETTE["gold"], fontsize=10.5, loc="left", pad=6, fontweight="bold",
        )

        # Bottom panel: real-time technologies unlocked up to cur_date
        ax_t.set_xlim(start_d, end_d)
        ax_t.set_ylim(-0.6, 4.6)
        ax_t.set_yticks([row[1] for row in _TECH_LANES])
        ax_t.set_yticklabels([row[0] for row in _TECH_LANES], color=_PALETTE["text"], fontsize=8.8, fontweight="bold")
        ax_t.tick_params(colors=_PALETTE["muted"], labelsize=8.5)
        ax_t.grid(axis="x", color=_PALETTE["grid"], linestyle="--", linewidth=0.55, alpha=0.65)
        for _, ly, _ in _TECH_LANES:
            ax_t.axhline(ly, color=_PALETTE["grid"], linewidth=0.6, alpha=0.45)

        prev_date = focus_seq[k_clamped - 1][0] if k_clamped > 0 else start_d
        vis_techs = [(d, tname) for d, tname in tech_items if d <= cur_date]
        old_t = [(d, _classify_lane(tn, _TECH_LANES)[0], tn) for d, tn in vis_techs if d <= prev_date]
        new_t = [(d, _classify_lane(tn, _TECH_LANES)[0], tn) for d, tn in vis_techs if d > prev_date]
        if old_t:
            ax_t.scatter([x[0] for x in old_t], [x[1] for x in old_t], s=28, marker="D",
                         color=_PALETTE["green"], alpha=0.82, edgecolors="#111", linewidths=0.6, zorder=4)
        if new_t:
            ax_t.scatter([x[0] for x in new_t], [x[1] for x in new_t], s=58, marker="D",
                         color="#b8ffd4", edgecolors=_PALETTE["gold"], linewidths=1.1, zorder=6)
        recent_lbls = new_t[-4:] if new_t else old_t[-3:]
        for idx_r, (td, ty, tn) in enumerate(recent_lbls):
            ax_t.annotate(
                _nice_name(tn, 18), (td, ty), xytext=(5, 6 if idx_r % 2 == 0 else -11),
                textcoords="offset points", fontsize=7.0, color="#d8ffea", zorder=7,
                bbox=dict(boxstyle="round,pad=0.14", facecolor=_PALETTE["bg"], edgecolor=_PALETTE["green"], alpha=0.82),
            )
        for c_date, loser in caps:
            if c_date <= cur_date:
                ax_t.axvline(c_date, color=_PALETTE["red"], linestyle=":", linewidth=1.0, alpha=0.85)
                ax_t.text(c_date, 4.45, f"{loser}", color=_PALETTE["red"], fontsize=7.2, ha="center", va="top")
        ax_t.axvline(cur_date, color=_PALETTE["gold"], linewidth=1.4, alpha=0.85)
        ax_t.xaxis.set_major_locator(mdates.YearLocator())
        ax_t.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
        ax_t.set_title(
            f"Technologies choisies en temps réel (débloquées : {len(vis_techs)}/{len(tech_items)})",
            color=_PALETTE["green"], fontsize=10.2, loc="left", pad=5,
        )

        cur_row = None
        for row in series:
            if dt.date.fromisoformat(row["date"]) <= cur_date:
                cur_row = row
            else:
                break
        stats_str = f"Date : {cur_date}  |  Focus pris : {len(done_now)}/{len(focus_seq)}  |  Technos : {len(vis_techs)}/{len(tech_items)}"
        if cur_row:
            stats_str += f"  |  Civ : {cur_row.get('civ', 0)}  Mil : {cur_row.get('mil', 0)}  Div : {cur_row.get('divisions', 0)}"
        main_title = title or f"Arbre de priorités & choix technologiques optimaux — {traj.get('mode', 'historical')} (graine {traj.get('seed', 1)})"
        fig.suptitle(f"{main_title}\n{stats_str}", color=_PALETTE["text"], fontsize=12.5, fontweight="bold", y=0.97)

    last_k = max(0, len(focus_seq) - 1)
    _draw_step(last_k)
    os.makedirs(os.path.dirname(os.path.abspath(out_png)), exist_ok=True)
    fig.savefig(out_png, facecolor=fig.get_facecolor())

    if out_mp4:
        n_steps = max(1, len(focus_seq))
        rep = max(1, int(round(secs_per_focus * fps)))
        hold_frames = max(6, int(round(3.0 * fps)))
        items_stream = [
            (
                lambda k=idx: _draw_step(k),
                rep + (hold_frames if idx == n_steps - 1 else 0),
            )
            for idx in range(n_steps)
        ]
        _encode_frames_mp4(fig, out_mp4, items_stream, input_fps=fps, output_fps=24)

    plt.close(fig)
    return {"png": out_png, "mp4": out_mp4, "focuses": len(focus_seq), "techs": len(tech_items)}


def _extract_sim_trace(artifact):
    """Build per-strategy cumulative trace `[(cum_sims, strat, score)]` in evaluation order."""
    import json as _json
    from .optimise import score as camp_score
    from .player import DEFAULT
    results = artifact.get("results") or {}
    trace = []
    cum = 0
    for s_key, rows in results.items():
        if not rows:
            continue
        try:
            strat = dict(DEFAULT, **_json.loads(s_key))
        except Exception:
            strat = dict(DEFAULT)
        try:
            sc = camp_score(rows)
        except Exception:
            continue
        cum += len(rows)
        trace.append((cum, strat, sc))
    if not trace:
        best = dict(DEFAULT, **(artifact.get("best") or {}))
        best_sum = artifact.get("best_summary") or {}
        sc = tuple(best_sum.get("score") or (0.0, 0.0, -dt.date(1948, 1, 1).toordinal(), 0.0, 0.0))
        trace.append((1, best, sc))
    return trace


def render_iterative_optimization(artifact, out_png, out_mp4=None, ablation_rows=None, title=None, *, secs_per_gen=1.5):
    """Render successive correction (best for k <= n vs latest strategy at n) across total simulations."""
    trace = _extract_sim_trace(artifact)
    n_pts = len(trace)
    xs_all = [row[0] for row in trace]
    last_strats = [row[1] for row in trace]
    last_scores = [row[2] for row in trace]

    best_strats = []
    best_scores = []
    best_idx_changes = []
    cur_best_sc = None
    cur_best_st = None
    for i, (cum, st, sc) in enumerate(trace):
        if cur_best_sc is None or sc > cur_best_sc:
            cur_best_sc = sc
            cur_best_st = st
            best_idx_changes.append(i)
        best_strats.append(cur_best_st)
        best_scores.append(cur_best_sc)

    total_sims = xs_all[-1]
    min_ord = dt.date(1936, 1, 1).toordinal()
    max_ord = dt.date(1948, 1, 1).toordinal()

    def _vdate(sc):
        o = int(round(-sc[2]))
        return dt.date.fromordinal(max(min_ord, min(max_ord, o)))

    last_vdates = [_vdate(s) for s in last_scores]
    best_vdates = [_vdate(s) for s in best_scores]
    last_cas_k = [-float(s[3]) / 1000.0 for s in last_scores]
    best_cas_k = [-float(s[3]) / 1000.0 for s in best_scores]

    historical = bool(artifact.get("historical", True))
    has_justify = (not historical) or any(st.get("early_justify_target") is not None for st in last_strats)
    justify_cats = ["None", "HOL", "POL", "BEL", "FRA", "CZE", "YUG", "DEN", "SWE", "ENG"]
    for st in last_strats:
        tgt = st.get("early_justify_target")
        if tgt and tgt not in justify_cats:
            justify_cats.append(tgt)
    justify_idx = {k: i for i, k in enumerate(justify_cats)}

    fig = plt.figure(figsize=(16, 9.5), dpi=120)
    fig.patch.set_facecolor(_PALETTE["bg"])
    gs = fig.add_gridspec(4, 3, height_ratios=[1.25, 1.0, 1.0, 1.0], hspace=0.46, wspace=0.24,
                          left=0.06, right=0.94, top=0.90, bottom=0.06)
    ax_perf = fig.add_subplot(gs[0, :])
    var_axes = [fig.add_subplot(gs[r, c]) for r in (1, 2, 3) for c in (0, 1, 2)]
    ax_cas = ax_perf.twinx()

    def _draw_until(upto_idx):
        k_end = upto_idx + 1
        xs = xs_all[:k_end]
        l_st = last_strats[:k_end]
        b_st = best_strats[:k_end]

        ax_perf.clear()
        ax_cas.clear()
        ax_perf.set_facecolor(_PALETTE["panel"])
        ax_perf.tick_params(colors=_PALETTE["muted"], labelsize=8.5)
        ax_cas.tick_params(colors=_PALETTE["green"], labelsize=8.5)
        ax_perf.grid(True, color=_PALETTE["grid"], linestyle="--", linewidth=0.5, alpha=0.6)
        for sp in ax_perf.spines.values():
            sp.set_color(_PALETTE["grid"])
        for sp in ax_cas.spines.values():
            sp.set_color(_PALETTE["grid"])

        ax_perf.scatter(xs, last_vdates[:k_end], s=14, color=_PALETTE["blue"], alpha=0.45,
                        label="Dernière stratégie évaluée (n)", zorder=2)
        ax_perf.step(xs, best_vdates[:k_end], where="post", color=_PALETTE["gold"], linewidth=2.4,
                     label="Meilleure retenue (k ≤ n)", zorder=4)
        chg_x = [xs_all[i] for i in best_idx_changes if i < k_end]
        chg_y = [best_vdates[i] for i in best_idx_changes if i < k_end]
        if chg_x:
            ax_perf.scatter(chg_x, chg_y, s=55, marker="*", color="#fff3b0", edgecolors=_PALETTE["gold"],
                            linewidths=0.8, zorder=5, label="Correction d'optimum")

        ax_cas.step(xs, best_cas_k[:k_end], where="post", color=_PALETTE["green"], linewidth=1.6,
                    linestyle="--", alpha=0.9, label="Pertes k ≤ n (k)")

        ax_perf.set_xlim(0, max(10, total_sims * 1.02))
        ax_perf.yaxis.set_major_formatter(mdates.DateFormatter("%Y-%m"))
        ax_perf.set_ylabel("Date de victoire", color=_PALETTE["gold"], fontsize=9, fontweight="bold")
        ax_cas.set_ylabel("Pertes ALL (milliers)", color=_PALETTE["green"], fontsize=8.8)
        ax_cas.yaxis.set_label_position("right")
        ax_cas.yaxis.tick_right()

        b_sc = best_scores[upto_idx]
        cur_b = b_st[-1]
        win_pct = b_sc[0] * 100.0
        n_chg = len(chg_x)
        ax_perf.set_title(
            f"Correction successive globale (n = {xs[-1]} / {total_sims} simulations)  —  "
            f"Victoire k≤n : {win_pct:.0f}%  |  Date : {best_vdates[upto_idx]}  |  "
            f"Pertes : {best_cas_k[upto_idx]:.0f}k  |  Améliorations : {n_chg}",
            color=_PALETTE["gold"], fontsize=10.2, loc="left", pad=6,
        )
        h1, l1 = ax_perf.get_legend_handles_labels()
        h2, l2 = ax_cas.get_legend_handles_labels()
        ax_perf.legend(h1 + h2, l1 + l2, loc="upper right", ncol=4, facecolor=_PALETTE["bg"],
                       edgecolor=_PALETTE["grid"], labelcolor=_PALETTE["text"], fontsize=7.8)

        # 9 decision variable panels: latest (n) vs best (k <= n)
        def _pw_pct(st, key_name, fallback):
            pw = st.get("production_weights")
            if isinstance(pw, dict) and pw:
                tot = max(1e-6, sum(float(v) for v in pw.values()))
                return float(pw.get(key_name, 0.0)) / tot * 100.0
            return fallback(st)

        panels = [
            ("civ_until (date bascule mil)", "date", lambda st: dt.date.fromisoformat(st.get("civ_until") or "1937-07-01")),
            ("refineries (nb synthétiques)", "num", lambda st: float(st.get("refineries") or 0)),
            ("Chasseurs (% usines mil)", "num", lambda st: _pw_pct(st, "small_plane_airframe", lambda s: float(s.get("air_share") or 0.18) * 60.0)),
            ("CAS Appui au sol (% usines)", "num", lambda st: _pw_pct(st, "small_plane_cas_airframe", lambda s: float(s.get("air_share") or 0.18) * 25.0)),
            ("Bombardiers moyens (% usines)", "num", lambda st: _pw_pct(st, "medium_plane_airframe", lambda s: float(s.get("air_share") or 0.18) * 15.0)),
            ("Chars moyens (% usines)", "num", lambda st: _pw_pct(st, "medium_tank_chassis", lambda s: float(s.get("armor_share") or 0.12) * 50.0)),
            ("Chars légers Panzer II (%)", "num", lambda st: _pw_pct(st, "light_tank_chassis", lambda s: float(s.get("armor_share") or 0.12) * 50.0)),
            ("Infanterie + Artillerie (%)", "num", lambda st: _pw_pct(st, "infantry_equipment", lambda s: 35.0) + _pw_pct(st, "artillery_equipment", lambda s: 10.0)),
        ]
        if has_justify:
            panels.append((
                "early_justify_target (non-hist.)", "just",
                lambda st: justify_idx.get(st.get("early_justify_target") or "None", 0),
            ))
        else:
            panels.append((
                "upgrade_panzer_med & economy", "eco",
                lambda st: (1.0 if st.get("upgrade_panzer_to_medium") else 0.0,
                            1.0 if st.get("economy") == "growth" else 0.0),
            ))

        for ax, (ptitle, kind, getter) in zip(var_axes, panels):
            ax.clear()
            ax.set_facecolor(_PALETTE["panel"])
            ax.tick_params(colors=_PALETTE["muted"], labelsize=7.8)
            ax.grid(True, color=_PALETTE["grid"], linestyle="--", linewidth=0.45, alpha=0.55)
            ax.set_xlim(0, max(10, total_sims * 1.02))
            for sp in ax.spines.values():
                sp.set_color(_PALETTE["grid"])

            if kind == "res":
                l_air = [float(getter(st).get("air", 1.0)) for st in l_st]
                b_air = [float(getter(st).get("air", 1.0)) for st in b_st]
                b_ind = [float(getter(st).get("industry", 1.0)) for st in b_st]
                ax.plot(xs, l_air, color=_PALETTE["blue"], alpha=0.30, linewidth=0.8)
                ax.step(xs, b_air, where="post", color=_PALETTE["gold"], linewidth=2.0, label=f"air k≤n ({b_air[-1]:.2f})")
                ax.step(xs, b_ind, where="post", color=_PALETTE["green"], linewidth=1.6, linestyle="--", label=f"ind k≤n ({b_ind[-1]:.2f})")
                ax.legend(loc="best", facecolor=_PALETTE["bg"], edgecolor=_PALETTE["grid"], labelcolor=_PALETTE["text"], fontsize=7.0)
            elif kind == "eco":
                l_ec = [getter(st)[0] for st in l_st]
                b_ec = [getter(st)[0] for st in b_st]
                b_pr = [getter(st)[1] for st in b_st]
                ax.scatter(xs, l_ec, s=8, color=_PALETTE["blue"], alpha=0.25)
                ax.step(xs, b_ec, where="post", color=_PALETTE["gold"], linewidth=2.0, label=f"growth={int(b_ec[-1])}")
                ax.step(xs, b_pr, where="post", color=_PALETTE["orange"], linewidth=1.6, linestyle="--", label=f"retain={int(b_pr[-1])}")
                ax.set_yticks([0, 1])
                ax.set_yticklabels(["ai", "growth/ret"], fontsize=7.5)
                ax.set_ylim(-0.15, 1.2)
                ax.legend(loc="best", facecolor=_PALETTE["bg"], edgecolor=_PALETTE["grid"], labelcolor=_PALETTE["text"], fontsize=7.0)
            elif kind == "just":
                lv = [getter(st) for st in l_st]
                bv = [getter(st) for st in b_st]
                ax.scatter(xs, lv, s=11, color=_PALETTE["blue"], alpha=0.35, label="dernière (n)")
                ax.step(xs, bv, where="post", color=_PALETTE["gold"], linewidth=2.2, label=f"k≤n ({cur_b.get('early_justify_target') or 'None'})")
                ax.set_yticks(list(range(len(justify_cats))))
                ax.set_yticklabels(justify_cats, fontsize=6.6)
                ax.set_ylim(-0.5, len(justify_cats) - 0.5)
                ax.legend(loc="upper right", facecolor=_PALETTE["bg"], edgecolor=_PALETTE["grid"], labelcolor=_PALETTE["text"], fontsize=7.0)
            elif kind == "date":
                lv = [getter(st) for st in l_st]
                bv = [getter(st) for st in b_st]
                ax.plot(xs, lv, color=_PALETTE["blue"], alpha=0.30, linewidth=0.8)
                ax.scatter(xs, lv, s=9, color=_PALETTE["blue"], alpha=0.40)
                ax.step(xs, bv, where="post", color=_PALETTE["gold"], linewidth=2.2, label=f"k≤n: {cur_b.get('civ_until')}")
                ax.yaxis.set_major_formatter(mdates.DateFormatter("%y-%m"))
                ax.legend(loc="best", facecolor=_PALETTE["bg"], edgecolor=_PALETTE["grid"], labelcolor=_PALETTE["text"], fontsize=7.2)
            else:
                lv = [getter(st) for st in l_st]
                bv = [getter(st) for st in b_st]
                ax.plot(xs, lv, color=_PALETTE["blue"], alpha=0.30, linewidth=0.8)
                ax.scatter(xs, lv, s=9, color=_PALETTE["blue"], alpha=0.40)
                ax.step(xs, bv, where="post", color=_PALETTE["gold"], linewidth=2.2, label=f"k≤n: {bv[-1]:.2g}")
                ax.legend(loc="best", facecolor=_PALETTE["bg"], edgecolor=_PALETTE["grid"], labelcolor=_PALETTE["text"], fontsize=7.2)

            ax.set_title(ptitle, color=_PALETTE["text"], fontsize=8.8, loc="left", pad=4)

        for ax in var_axes[6:]:
            ax.set_xlabel("Simulations cumulées (n)", color=_PALETTE["muted"], fontsize=8.0)

        mode_lbl = artifact.get("mode", "historical")
        main_title = title or f"Correction successive des décisions sur l'ensemble des simulations — {mode_lbl}"
        fig.suptitle(main_title, color=_PALETTE["text"], fontsize=12.8, fontweight="bold", y=0.965)

    _draw_until(n_pts - 1)
    os.makedirs(os.path.dirname(os.path.abspath(out_png)), exist_ok=True)
    fig.savefig(out_png, facecolor=fig.get_facecolor())

    if out_mp4:
        fps = 12
        steps_idx = sorted(set(
            [int(round(i * (n_pts - 1) / min(18, max(1, n_pts - 1)))) for i in range(min(19, n_pts))]
            + best_idx_changes
            + [n_pts - 1]
        ))
        frames_per_step = max(2, int(round(0.45 * fps if len(steps_idx) > 10 else secs_per_gen * fps)))
        hold_frames = max(6, int(round(2.5 * fps)))
        items_stream = [
            (
                lambda idx=idx: _draw_until(idx),
                frames_per_step + (hold_frames if j == len(steps_idx) - 1 else 0),
            )
            for j, idx in enumerate(steps_idx)
        ]
        _encode_frames_mp4(fig, out_mp4, items_stream, input_fps=fps, output_fps=24)

    plt.close(fig)
    return {"png": out_png, "mp4": out_mp4, "iterations": n_pts, "total_simulations": total_sims}
