"""Standalone interactive HTML campaign viewer (replaces/complements static video rendering).

Reads exported campaign optimization, fast-surrogate, and player dossier JSON artifacts from
`sim/output/` and writes a self-contained offline HTML dashboard (`interface_campagne_allemagne.html`)
with timeline scrubbing, speed controls, event jump buttons, SVG charts, and ablation/focus views.
"""
import argparse
import html
import json
import os
from pathlib import Path

from .plots import OUTPUT


def _load_json(path):
    p = Path(path)
    if not p.is_file():
        return None
    with p.open(encoding="utf-8") as fh:
        return json.load(fh)


def _summarize_run(run_obj, label):
    if not run_obj:
        return None
    obj = run_obj.get("objective") or {}
    return {
        "label": label,
        "seed": run_obj.get("seed"),
        "mode": run_obj.get("mode", "historical"),
        "end": run_obj.get("end"),
        "observed_until": run_obj.get("observed_until"),
        "won": bool(obj.get("won")),
        "survived": bool(obj.get("survived")),
        "victory_date": obj.get("victory_date"),
        "target_capitulations": obj.get("target_capitulations", {}),
        "defensibility": obj.get("defensibility"),
        "costs": run_obj.get("costs", {}),
        "capitulations": run_obj.get("capitulations", []),
        "focuses": run_obj.get("focuses", []),
        "series": run_obj.get("series", []),
    }


def _extract_campaign(artifact, dossier, fast_artifact, mode):
    if not artifact and not fast_artifact and not dossier:
        return None
    src = artifact or fast_artifact or {}
    best = src.get("best") or (dossier or {}).get("strategy") or {}
    from .optimise import key
    bkey = key(best) if best else None
    runs = []
    if artifact and bkey and bkey in artifact.get("results", {}):
        for r in artifact["results"][bkey]:
            runs.append(_summarize_run(r, f"Optimisée (graine {r.get('seed')})"))
        # Also include baseline DEFAULT if evaluated
        from .player import DEFAULT
        dkey = key(DEFAULT)
        if dkey != bkey and dkey in artifact.get("results", {}):
            for r in artifact["results"][dkey]:
                runs.append(_summarize_run(r, f"Baseline DEFAULT (graine {r.get('seed')})"))
    if not runs and dossier:
        for t in dossier.get("trajectories", []):
            runs.append(_summarize_run(t, f"Dossier (graine {t.get('seed')})"))
    if not runs and fast_artifact and bkey and bkey in fast_artifact.get("results", {}):
        for r in fast_artifact["results"][bkey]:
            runs.append(_summarize_run(r, f"Fast Surrogate (graine {r.get('seed')})"))
    return {
        "mode": mode,
        "title": "Mode Historique" if mode == "historical" else "Mode Non-Historique",
        "strategy": best,
        "summary": src.get("best_summary"),
        "held_out": src.get("held_out_summary") or ((dossier or {}).get("held_out") or {}).get("summary"),
        "ablation": (dossier or {}).get("ablation") or [],
        "branch_tree": (dossier or {}).get("branch_tree"),
        "convergence": (fast_artifact or artifact or {}).get("convergence_history", []),
        "fast_summary": (fast_artifact or {}).get("best_summary"),
        "runs": [r for r in runs if r],
    }


def build_viewer_data(output_dir=OUTPUT):
    """Collect available detailed, fast-surrogate, and dossier artifacts into a viewer payload."""
    out = Path(output_dir)
    campaigns = {}
    for mode in ("historical", "non_historical"):
        art = _load_json(out / f"optimisation_{mode}.json")
        fast = _load_json(out / f"optimisation_{mode}_fast.json")
        dos = _load_json(out / f"dossier_allemagne_{mode}.json")
        camp = _extract_campaign(art, dos, fast, mode)
        if camp:
            campaigns[mode] = camp
    summary_meta = _load_json(out / "optimization_pipeline_summary.json")
    return {
        "schema": "hoi4_interactive_viewer",
        "version": 1,
        "campaigns": campaigns,
        "pipeline_summary": summary_meta,
    }


_HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="fr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>HOI4 Simulateur — Tableau de Bord Stratégie Allemande (1936–1948)</title>
<style>
  :root {
    --bg: #0f1319;
    --panel: #171d26;
    --panel2: #1f2733;
    --border: #2c3747;
    --text: #e6ecf5;
    --muted: #93a2b8;
    --accent: #d4a84f;
    --blue: #4f9fd4;
    --green: #4cc280;
    --red: #e06161;
  }
  * { box-sizing: border-box; }
  body {
    margin: 0; font-family: system-ui, -apple-system, Segoe UI, Roboto, sans-serif;
    background: var(--bg); color: var(--text); line-height: 1.45;
  }
  header {
    padding: 16px 24px; background: var(--panel); border-bottom: 1px solid var(--border);
    display: flex; flex-wrap: wrap; gap: 16px; align-items: center; justify-content: space-between;
  }
  header h1 { margin: 0; font-size: 1.15rem; color: var(--accent); letter-spacing: 0.4px; }
  .controls-bar {
    display: flex; flex-wrap: wrap; gap: 10px; align-items: center;
  }
  select, button, input[type="search"] {
    background: var(--panel2); color: var(--text); border: 1px solid var(--border);
    border-radius: 6px; padding: 6px 12px; font-size: 0.9rem; cursor: pointer;
  }
  button:hover { border-color: var(--accent); }
  button.active { background: var(--accent); color: #111; font-weight: 600; }
  main { max-width: 1400px; margin: 0 auto; padding: 18px 24px 48px; }
  .timeline-box {
    background: var(--panel); border: 1px solid var(--border); border-radius: 10px;
    padding: 14px 18px; margin-bottom: 18px;
  }
  .timeline-top { display: flex; flex-wrap: wrap; gap: 12px; align-items: center; justify-content: space-between; margin-bottom: 10px; }
  .date-badge { font-size: 1.25rem; font-weight: 700; color: var(--accent); font-variant-numeric: tabular-nums; }
  input[type="range"] { width: 100%; accent-color: var(--accent); cursor: pointer; }
  .jumps { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 10px; }
  .jump-btn { font-size: 0.8rem; padding: 4px 10px; }
  .kpi-grid {
    display: grid; grid-template-columns: repeat(auto-fit, minmax(175px, 1fr));
    gap: 12px; margin-bottom: 18px;
  }
  .kpi {
    background: var(--panel); border: 1px solid var(--border); border-radius: 8px; padding: 12px 14px;
  }
  .kpi .lbl { font-size: 0.78rem; color: var(--muted); text-transform: uppercase; letter-spacing: 0.5px; }
  .kpi .val { font-size: 1.35rem; font-weight: 700; margin-top: 4px; font-variant-numeric: tabular-nums; }
  .charts-grid {
    display: grid; grid-template-columns: repeat(auto-fit, minmax(420px, 1fr));
    gap: 16px; margin-bottom: 18px;
  }
  .card {
    background: var(--panel); border: 1px solid var(--border); border-radius: 10px; padding: 14px 16px;
  }
  .card h2 { margin: 0 0 10px; font-size: 0.98rem; color: var(--accent); }
  svg.chart { width: 100%; height: 220px; display: block; background: #12171f; border-radius: 6px; }
  .legend { display: flex; gap: 14px; font-size: 0.8rem; color: var(--muted); margin-top: 6px; }
  .dot { display: inline-block; width: 10px; height: 10px; border-radius: 50%; margin-right: 5px; }
  .two-col { display: grid; grid-template-columns: repeat(auto-fit, minmax(420px, 1fr)); gap: 16px; margin-bottom: 18px; }
  table { width: 100%; border-collapse: collapse; font-size: 0.86rem; }
  th, td { padding: 6px 8px; border-bottom: 1px solid var(--border); text-align: left; }
  th { color: var(--muted); font-weight: 600; }
  .pill { padding: 2px 8px; border-radius: 999px; font-size: 0.76rem; font-weight: 600; }
  .pill.win { background: rgba(76, 194, 128, 0.2); color: var(--green); }
  .pill.loss { background: rgba(224, 97, 97, 0.2); color: var(--red); }
  .pill.neutral { background: rgba(212, 168, 79, 0.2); color: var(--accent); }
  .scroll-table { max-height: 280px; overflow-y: auto; }
  tr.past { opacity: 1; }
  tr.future { opacity: 0.42; }
  .empty { color: var(--muted); font-style: italic; padding: 16px; }
</style>
</head>
<body>
<header>
  <h1>HOI4 Simulateur — Stratégie Totale de l'Allemagne</h1>
  <div class="controls-bar">
    <select id="modeSelect"></select>
    <select id="runSelect"></select>
  </div>
</header>
<main id="app"></main>

<script>
const DATA = __PAYLOAD__;

const state = {
  mode: Object.keys(DATA.campaigns)[0] || null,
  runIdx: 0,
  stepIdx: 0,
  playing: false,
  speedMs: 250,
  timer: null,
  filter: "",
};

function fmtNum(x, digits = 0) {
  if (x === null || x === undefined || Number.isNaN(x)) return "—";
  return Number(x).toLocaleString("fr-FR", { maximumFractionDigits: digits });
}

function stopPlay() {
  state.playing = false;
  if (state.timer) { clearInterval(state.timer); state.timer = null; }
}

function togglePlay() {
  const camp = DATA.campaigns[state.mode];
  const run = camp && camp.runs[state.runIdx];
  if (!run || !run.series.length) return;
  if (state.playing) {
    stopPlay();
    render();
    return;
  }
  state.playing = true;
  if (state.stepIdx >= run.series.length - 1) state.stepIdx = 0;
  state.timer = setInterval(() => {
    const r = DATA.campaigns[state.mode].runs[state.runIdx];
    if (state.stepIdx < r.series.length - 1) {
      state.stepIdx++;
      updateDynamic();
    } else {
      stopPlay();
      render();
    }
  }, state.speedMs);
  render();
}

function setSpeed(ms) {
  state.speedMs = ms;
  if (state.playing) {
    stopPlay();
    togglePlay();
  } else {
    render();
  }
}

function jumpToDate(iso) {
  const run = DATA.campaigns[state.mode].runs[state.runIdx];
  if (!run || !run.series.length) return;
  let best = 0;
  for (let i = 0; i < run.series.length; i++) {
    if (run.series[i].date <= iso) best = i;
  }
  state.stepIdx = best;
  updateDynamic();
}

function buildSvgChart(series, lines, currentIdx, yLabel) {
  const W = 520, H = 220, padL = 46, padR = 14, padT = 16, padB = 26;
  if (!series.length) return `<svg class="chart" viewBox="0 0 ${W} ${H}"></svg>`;
  let maxY = 1e-6;
  for (const pt of series) {
    for (const ln of lines) {
      const v = Number(pt[ln.key] || 0);
      if (v > maxY) maxY = v;
    }
  }
  const n = Math.max(1, series.length - 1);
  const xAt = i => padL + (i / n) * (W - padL - padR);
  const yAt = v => H - padB - (Number(v || 0) / maxY) * (H - padT - padB);

  let paths = "";
  for (const ln of lines) {
    const d = series.map((pt, i) => `${i === 0 ? "M" : "L"}${xAt(i).toFixed(1)},${yAt(pt[ln.key]).toFixed(1)}`).join(" ");
    paths += `<path d="${d}" fill="none" stroke="${ln.color}" stroke-width="2.2"/>`;
  }
  const cx = xAt(Math.min(currentIdx, series.length - 1)).toFixed(1);
  const ticks = [0, 0.5, 1].map(f => {
    const val = maxY * f;
    const y = yAt(val).toFixed(1);
    return `<line x1="${padL}" y1="${y}" x2="${W - padR}" y2="${y}" stroke="#243040" stroke-dasharray="3,3"/>` +
           `<text x="${padL - 6}" y="${Number(y) + 4}" fill="#93a2b8" font-size="10" text-anchor="end">${fmtNum(val)}</text>`;
  }).join("");
  const startYr = series[0].date.slice(0, 7);
  const endYr = series[series.length - 1].date.slice(0, 7);
  return `<svg class="chart" viewBox="0 0 ${W} ${H}">
    ${ticks}
    ${paths}
    <line x1="${cx}" y1="${padT}" x2="${cx}" y2="${H - padB}" stroke="#d4a84f" stroke-width="1.5" stroke-dasharray="4,2"/>
    <text x="${padL}" y="${H - 6}" fill="#93a2b8" font-size="10">${startYr}</text>
    <text x="${W - padR}" y="${H - 6}" fill="#93a2b8" font-size="10" text-anchor="end">${endYr}</text>
  </svg>`;
}

function updateDynamic() {
  const camp = DATA.campaigns[state.mode];
  const run = camp && camp.runs[state.runIdx];
  if (!run || !run.series.length) return;
  const pt = run.series[Math.min(state.stepIdx, run.series.length - 1)];
  const slider = document.getElementById("timeSlider");
  if (slider) slider.value = state.stepIdx;
  const dateEl = document.getElementById("curDate");
  if (dateEl) dateEl.textContent = pt.date;
  const kpi = {
    kpiCiv: fmtNum(pt.civ),
    kpiMil: fmtNum(pt.mil),
    kpiCon: fmtNum(pt.consumer),
    kpiDiv: fmtNum(pt.divisions),
    kpiFuel: fmtNum(pt.fuel),
    kpiLoss: fmtNum(pt.german_casualties),
    kpiCost: fmtNum(pt.industrial_factory_days),
  };
  for (const [id, text] of Object.entries(kpi)) {
    const el = document.getElementById(id);
    if (el) el.textContent = text;
  }
  const c1 = document.getElementById("chartFactories");
  if (c1) c1.innerHTML = buildSvgChart(run.series, [
    { key: "civ", color: "#4f9fd4" }, { key: "mil", color: "#4cc280" }, { key: "consumer", color: "#e06161" }
  ], state.stepIdx);
  const c2 = document.getElementById("chartMilitary");
  if (c2) c2.innerHTML = buildSvgChart(run.series, [
    { key: "divisions", color: "#d4a84f" }
  ], state.stepIdx);
  const c3 = document.getElementById("chartLosses");
  if (c3) c3.innerHTML = buildSvgChart(run.series, [
    { key: "german_casualties", color: "#e06161" }, { key: "industrial_factory_days", color: "#4f9fd4" }
  ], state.stepIdx);
  document.querySelectorAll("tr[data-date]").forEach(tr => {
    tr.className = tr.dataset.date <= pt.date ? "past" : "future";
  });
}

function render() {
  const modeSel = document.getElementById("modeSelect");
  const runSel = document.getElementById("runSelect");
  const modes = Object.keys(DATA.campaigns);
  if (!modes.length) {
    document.getElementById("app").innerHTML = `<div class="card empty">Aucun artefact d'optimisation trouvé dans output/.</div>`;
    return;
  }
  if (!DATA.campaigns[state.mode]) state.mode = modes[0];
  modeSel.innerHTML = modes.map(m => `<option value="${m}" ${m === state.mode ? "selected" : ""}>${DATA.campaigns[m].title}</option>`).join("");
  const camp = DATA.campaigns[state.mode];
  if (state.runIdx >= camp.runs.length) state.runIdx = 0;
  runSel.innerHTML = camp.runs.map((r, i) => `<option value="${i}" ${i === state.runIdx ? "selected" : ""}>${r.label}</option>`).join("");

  const run = camp.runs[state.runIdx];
  if (!run) {
    document.getElementById("app").innerHTML = `<div class="card empty">Aucune trajectoire enregistrée pour ce mode.</div>`;
    return;
  }
  const hasSeries = run.series && run.series.length > 0;
  if (hasSeries && state.stepIdx >= run.series.length) state.stepIdx = run.series.length - 1;
  const pt = hasSeries ? run.series[state.stepIdx] : { date: run.end || "1936-01-01" };

  const jumps = [
    `<button class="jump-btn" onclick="jumpToDate('1936-01-01')">Début 1936</button>`,
    ...(run.capitulations || []).slice(0, 8).map(c =>
      `<button class="jump-btn" onclick="jumpToDate('${c.date}')">${c.date} : ${c.loser} (${c.victor})</button>`
    ),
    hasSeries ? `<button class="jump-btn" onclick="jumpToDate('${run.series[run.series.length - 1].date}')">Fin (${run.series[run.series.length - 1].date})</button>` : ""
  ].join("");

  const engDate = (run.target_capitulations || {}).ENG || "Non capitulé";
  const sovDate = (run.target_capitulations || {}).SOV || "Non capitulé";
  const def = run.defensibility;
  const defText = def ? `${(def.min_hold_prob * 100).toFixed(1)}% (${def.defensible ? "OK >= 90%" : "Vulnérable"})` : "N/A";
  const wilson = camp.summary && camp.summary.wilson_95
    ? `${(camp.summary.victory_frequency * 100).toFixed(0)}% [${(camp.summary.wilson_95[0]*100).toFixed(0)}%–${(camp.summary.wilson_95[1]*100).toFixed(0)}%]`
    : "N/A";

  const stratRows = Object.entries(camp.strategy || {})
    .filter(([, v]) => v !== null)
    .map(([k, v]) => `<tr><td><code>${k}</code></td><td><code>${typeof v === "object" ? JSON.stringify(v) : v}</code></td></tr>`)
    .join("");

  const ablationRows = (camp.ablation || []).map(a => {
    const cls = a.verdict === "rentable" ? "win" : (a.verdict === "coûteux" ? "loss" : "neutral");
    return `<tr><td><code>${a.param}</code></td><td>${JSON.stringify(a.with_value)}</td><td>${JSON.stringify(a.without_value)}</td><td><span class="pill ${cls}">${a.verdict}</span></td></tr>`;
  }).join("") || `<tr><td colspan="4" class="muted">Aucune donnée d'ablation</td></tr>`;

  const q = state.filter.trim().toLowerCase();
  const events = [
    ...(run.focuses || []).map(f => ({ date: f[0], kind: "Focus", detail: f[1] })),
    ...(run.capitulations || []).map(c => ({ date: c.date, kind: "Capitulation", detail: `${c.loser} → ${c.victor}` })),
  ].sort((a, b) => a.date.localeCompare(b.date))
   .filter(e => !q || e.date.includes(q) || e.kind.toLowerCase().includes(q) || e.detail.toLowerCase().includes(q));

  const eventRows = events.map(e =>
    `<tr data-date="${e.date}" class="${e.date <= pt.date ? "past" : "future"}"><td>${e.date}</td><td>${e.kind}</td><td>${e.detail}</td></tr>`
  ).join("") || `<tr><td colspan="3">Aucun événement</td></tr>`;

  document.getElementById("app").innerHTML = `
    <div class="timeline-box">
      <div class="timeline-top">
        <div>
          <span class="date-badge" id="curDate">${pt.date}</span>
          <span style="margin-left:12px" class="pill ${run.won ? "win" : "loss"}">${run.won ? "VICTOIRE ENG+SOV (" + run.victory_date + ")" : "NON GAGNÉ"}</span>
          <span style="margin-left:8px;color:var(--muted);font-size:0.85rem">ENG: ${engDate} | SOV: ${sovDate} | Défendable: ${defText} | Wilson 95%: ${wilson}</span>
        </div>
        <div class="controls-bar">
          <button onclick="togglePlay()" class="${state.playing ? "active" : ""}">${state.playing ? "Pause" : "Lecture"}</button>
          <button onclick="setSpeed(500)" class="${state.speedMs===500?"active":""}">1x</button>
          <button onclick="setSpeed(250)" class="${state.speedMs===250?"active":""}">2x</button>
          <button onclick="setSpeed(100)" class="${state.speedMs===100?"active":""}">5x</button>
          <button onclick="setSpeed(40)" class="${state.speedMs===40?"active":""}">10x</button>
        </div>
      </div>
      ${hasSeries ? `<input id="timeSlider" type="range" min="0" max="${run.series.length - 1}" value="${state.stepIdx}">` : `<div class="empty">Série mensuelle absente pour cette exécution.</div>`}
      <div class="jumps">${jumps}</div>
    </div>

    <div class="kpi-grid">
      <div class="kpi"><div class="lbl">Usines Civiles</div><div class="val" id="kpiCiv" style="color:var(--blue)">${fmtNum(pt.civ)}</div></div>
      <div class="kpi"><div class="lbl">Usines Militaires</div><div class="val" id="kpiMil" style="color:var(--green)">${fmtNum(pt.mil)}</div></div>
      <div class="kpi"><div class="lbl">Biens Consommation</div><div class="val" id="kpiCon" style="color:var(--red)">${fmtNum(pt.consumer)}</div></div>
      <div class="kpi"><div class="lbl">Divisions</div><div class="val" id="kpiDiv" style="color:var(--accent)">${fmtNum(pt.divisions)}</div></div>
      <div class="kpi"><div class="lbl">Carburant</div><div class="val" id="kpiFuel">${fmtNum(pt.fuel)}</div></div>
      <div class="kpi"><div class="lbl">Pertes Allemandes</div><div class="val" id="kpiLoss" style="color:var(--red)">${fmtNum(pt.german_casualties)}</div></div>
      <div class="kpi"><div class="lbl">Coût Usines-Jours</div><div class="val" id="kpiCost">${fmtNum(pt.industrial_factory_days)}</div></div>
    </div>

    <div class="charts-grid">
      <div class="card">
        <h2>Industrie (Civiles / Militaires / Biens de consommation)</h2>
        <div id="chartFactories"></div>
        <div class="legend"><span><i class="dot" style="background:#4f9fd4"></i>Civiles</span><span><i class="dot" style="background:#4cc280"></i>Militaires</span><span><i class="dot" style="background:#e06161"></i>Consommation</span></div>
      </div>
      <div class="card">
        <h2>Armée (Divisions actives)</h2>
        <div id="chartMilitary"></div>
        <div class="legend"><span><i class="dot" style="background:#d4a84f"></i>Divisions allemandes</span></div>
      </div>
      <div class="card">
        <h2>Coûts cumulés (Pertes & Usines-jours)</h2>
        <div id="chartLosses"></div>
        <div class="legend"><span><i class="dot" style="background:#e06161"></i>Pertes humaines</span><span><i class="dot" style="background:#4f9fd4"></i>Usines-jours</span></div>
      </div>
    </div>

    <div class="two-col">
      <div class="card">
        <h2>Paramètres de la stratégie retenue</h2>
        <div class="scroll-table"><table><thead><tr><th>Paramètre</th><th>Valeur</th></tr></thead><tbody>${stratRows}</tbody></table></div>
      </div>
      <div class="card">
        <h2>Rentabilité marginale (Étude d'ablation)</h2>
        <div class="scroll-table"><table><thead><tr><th>Choix</th><th>Avec</th><th>Sans</th><th>Verdict</th></tr></thead><tbody>${ablationRows}</tbody></table></div>
      </div>
    </div>

    <div class="card">
      <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px">
        <h2 style="margin:0">Chronologie des Focus & Capitulations</h2>
        <input type="search" id="eventFilter" placeholder="Filtrer (focus, ENG, 1941...)" value="${state.filter.replace(/"/g, "&quot;")}">
      </div>
      <div class="scroll-table"><table><thead><tr><th>Date</th><th>Type</th><th>Détail</th></tr></thead><tbody>${eventRows}</tbody></table></div>
    </div>
  `;

  if (hasSeries) {
    document.getElementById("timeSlider").addEventListener("input", e => {
      state.stepIdx = Number(e.target.value);
      updateDynamic();
    });
    updateDynamic();
  }
  document.getElementById("eventFilter").addEventListener("input", e => {
    state.filter = e.target.value;
    render();
  });
}

document.getElementById("modeSelect").addEventListener("change", e => {
  stopPlay(); state.mode = e.target.value; state.runIdx = 0; state.stepIdx = 0; render();
});
document.getElementById("runSelect").addEventListener("change", e => {
  stopPlay(); state.runIdx = Number(e.target.value); state.stepIdx = 0; render();
});

render();
</script>
</body>
</html>
"""


def render_html(data):
    """Render a self-contained HTML interface string from a `build_viewer_data` dictionary."""
    payload = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    return _HTML_TEMPLATE.replace("__PAYLOAD__", payload)


def generate_viewer(html_path=None, output_dir=OUTPUT):
    """Build viewer payload from `output_dir` and write standalone HTML atomically."""
    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    target = Path(html_path) if html_path else out_dir / "interface_campagne_allemagne.html"
    data = build_viewer_data(out_dir)
    content = render_html(data)
    tmp = target.with_suffix(".html.tmp")
    tmp.write_text(content, encoding="utf-8")
    os.replace(tmp, target)
    return str(target)


def cli(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", default=OUTPUT)
    parser.add_argument("--out", default=None)
    args = parser.parse_args(argv)
    path = generate_viewer(args.out, args.output_dir)
    print(f"Generated interactive viewer: {path}", flush=True)


if __name__ == "__main__":
    cli()
