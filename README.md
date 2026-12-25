# athena-control

> **Status: Abandoned / Discontinued (December 2026).**
> This repository is published for transparency as a record of what was designed, implemented, and tested. Development stopped because replicating and optimizing full campaigns of *Hearts of Iron IV* runs into two practical barriers: **computational cost** (hour-long stochastic campaigns, 38 to 47 minutes per campaign even in the Python replica, and combinatorial caps in rule synthesis) and **black-box reconstruction limits** (reconstructing the logic of a compiled binary solely from script files, logs, and text saves, without reading or disassembling it, leaves rules underdetermined and internal state hidden).
>
> **Transparency note:** apart from the core idea and overall approach, the codebase and documents were almost entirely vibe coded with AI coding assistants. [`Papier.pdf`](Papier.pdf) was only loosely skimmed: it is not of high quality, is not ready for submission, and simply gathers facts, experimental observations, and a few decent basic properties.

**Choosing a strategy through an audited simulator.** How much value is lost by optimizing in a fast, imperfect copy of a slow closed-source game, can that loss be certified, and can the copy be built automatically from saved games without inspecting the binary?

**[Paper (`Papier.pdf`)](Papier.pdf)** · **[Poster (`Poster.pdf`)](Poster.pdf)** · **[Synthesis draft (`generation.pdf`)](docs/drafts/generation.pdf)** · **[Mechanisms registry](notes/REGISTRE_MECANISMES.md)** · **[Early v1 README](docs/archive/README_v1.md)**

<p align="center"><img src="docs/figures/athena_beta_dashboard.gif" width="96%" alt="Early pre-version offline dashboard replay of Athena from 1936 to December 1943 (40 seconds)"></p>
<p align="center"><sub><b>Early pre-version replay dashboard (1936 to December 1943, 40 s at 3× speed).</b> This animation is a beta visualization (<code>hoi/dashboard.py</code>, recorded December 7, 2026) rendered offline from archived snapshots of an early pre-version of Athena, before the engine was even close to complete. Many mechanics were still missing or buggy at that time (for example initial naval fleets, naval mechanics, occupation, several doctrine and production rules, supply and air resupply fixes, and the later shortage rule). It is completely separate from the headless simulation engine itself, from the real game's engine and rendering, and from the later calibration and synthesis work, included here simply so readers can immediately see what the game involves (map, factories, equipment lines, fuel, air superiority, combat, and national focuses). Germany is shown purely for gameplay and modeling reasons, with no political meaning: it is one of the main countries featured by the game and favors offensive campaigns, making conquest objectives easier to define and implement. Note that the rendered frames include small local equipment and focus icons read from the game installation during generation; no game asset files are included in the repository.</sub></p>

<p align="center"><a href="Poster.pdf"><img src="docs/figures/poster.png" width="70%" alt="One-page summary poster"></a></p>

![Double loop: search in the replica, audit in the game, calibrate and grow](docs/figures/hero_two_loops.png)

## Why the project was abandoned

Two structural barriers prevented the project from reaching its original goal on *Hearts of Iron IV* (HOI4):

1. **Inherent computational complexity.**
   - A full campaign (1936–1945) takes more than one hour in the real game at full speed (estimated ~1 h 20 in project notes), so a single audit of 40 games takes ~40 hours of game time.
   - Even the hand-rebuilt Python replica (**Athena**) takes **38–47 minutes** per full campaign (12 parallel runs on a 6-core desktop CPU yield ~16 campaigns/hour), making large-scale search and full multi-iteration audits take weeks on consumer hardware.
   - In the final automated-synthesis pilot (`autoengine/`), enumerating candidate rules hits combinatorial limits (e.g., a 200,000-term ceiling in `autoengine/synth.py`) before recovering formulas on wartime saves once rules involve multiple fields or interactions.
2. **Black-box reconstruction limits.**
   - The binary (`hoi4.exe`) was never read or disassembled. Reconstructing its behavior solely from external observations works as behavioral reverse engineering: easier in goal than static decompilation (functional equivalence or preserving the ranking of strategies is enough), harder in information (the engine structure is absent from the input).
   - Script files expose data and constants, while the compiled engine hides modifier stacking, combat resolution, supply propagation, AI decisions, rounding, and update order. Different candidate formulas can fit the same observations (for example, in `C-res2`, priority order and file order coincide on every tested queue).
   - Even daily text saves omit some internal state and caches, CLI save loading (`-start_save`, `--continuelastsave`) failed under every tested flag combination (blocking save-edit interventions), and two launches of the same mod do not share the same random seed (2.9% of saved variables already differ by January 12).

Between the cost of running campaigns and the difficulty of identifying hidden rules from partial observations without reading the binary, reaching and maintaining parity with the real game was not tractable with the available compute.

---

## Project trajectory (what was conceived)

Across 409 commits during active development (December 6–17, 2026), the repository went through four successive directions, all preserved in the tree:

| Phase | Dates | Idea | Key artifacts |
| :--- | :--- | :--- | :--- |
| **1. Learned-value control (v1)** | Dec 6, 2026 | Reconstruct HOI4 in Python (Athena) and learn a terminal-outcome value function $V_\phi(\mathbf{x}_t, t) \approx E[Z \mid \mathbf{x}_t, t]$ from trajectories. | `hoi/value_learner.py`, [`docs/archive/README_v1.md`](docs/archive/README_v1.md) |
| **2. Calibrated double loop & paper** | Dec 8–16, 2026 | Treat the game as a black box and Athena as a white box: search in the replica, audit a few policies in the game, calibrate up to a constant shift, grow model rules and strategy choices only on held-out confirmation, and bound loss by the rank discrepancy $2\delta_{\mathrm{rank}}$. | [`Papier.pdf`](Papier.pdf), [`Poster.pdf`](Poster.pdf), `docs/sections/`, `hoi/psi_update.py`, `hoi/control_game.py` (**Forge**) |
| **3. Controlled mechanism reconstruction** | Dec 16, 2026 | Replace full-campaign score feedback with sandboxed mod experiments and daily save diffs to certify hidden mechanics individually without inspecting the binary. | [`notes/REGISTRE_MECANISMES.md`](notes/REGISTRE_MECANISMES.md), `tools/lab_lines.py`, `tools/queue_penalty.py`, `tools/lab_mod.py` |
| **4. Automated engine generation & direct search** | Dec 16–17, 2026 | Following four independent agent reviews ([`autoengine/AVIS_AGENTS.md`](autoengine/AVIS_AGENTS.md)), synthesize one small programmatic rule per state family directly from saves (`autoengine/`), alongside a direct in-game search baseline (Step 1 bis). Method v4 remained *proposed, not approved*. | [`autoengine/PLAN.md`](autoengine/PLAN.md), [`docs/drafts/generation.pdf`](docs/drafts/generation.pdf), `autoengine/pilot.py`, `autoengine/search.py` |

---

## Balance sheet: what was done vs. not established

| Track | Status | What was done and observed | What was **not** done / established |
| :--- | :--- | :--- | :--- |
| **Theory & paper** ([`Papier.pdf`](Papier.pdf), 6 sections) | Rough draft (loosely skimmed) | Collects the project's facts alongside a few basic, serviceable properties (rank transfer $2\delta_{\mathrm{rank}}$, finite-sample certificates, convergence up to $2\nu$ under stated assumptions, growth tests, covering bound). | Not high quality and not carefully verified end to end. No proof that regularity, realizability, or coverage assumptions hold for HOI4 itself. |
| **Forge synthetic benchmark** (`Papier.pdf` §5) | Complete (7 experiments) | Separate synthetic game with known optimum (`0.861`) and four rules hidden from its white box. Calibration with the missing rule cuts the gap $G^\star$ from `0.25` to `0.063` (vs. `0.31` when calibrating without it); $2\delta_{\mathrm{rank}}$ is tighter than $2\delta$ (median ratio to loss `7.6` vs. `18`); rule discovery finds 3/4 hidden rules across runs (rarely all 3 in one run); rollout trees win at small budgets and Bayesian optimization at large ones; random explorers find a hidden exploit in `78%` of runs vs. `0%` greedy. | Results on Forge validate the method on a game whose truth is known; they say nothing about Athena's agreement with HOI4. Five JSON files cited in `docs/sections/numbers.tex` are not tracked in git (see [Reproducibility](#installation-and-reproducibility)). |
| **Athena replica vs. real HOI4** (`Papier.pdf` §6) | Incomplete | On a *hidden copy of Athena* (2 secret constants), 4 iterations of 4 audits recovered both within `2%`. With a 3rd hidden constant (efficiency gain), collinearity absorbed `65%` of its effect and the alarm stayed silent (`R = 0.97 < 1.50`), though the score ranked it 1st (`11.0` vs. `1.3` control max). On real HOI4, Q1 1936 mean relative error dropped from `0.44` to `0.31` (vs. `0.26` game noise floor). | **Level 0 not passed** (6 of 42 day-1 counters across the 7 major powers off by >1%). 1936–1942 mean relative error remains `0.70–0.74` vs. `0.42` noise floor (played country). The full double loop was **never run against the real game**; full-campaign noise $\sigma_{\mathrm{H}}$ was not measured at scale. |
| **Mechanism reconstruction** ([`notes/REGISTRE_MECANISMES.md`](notes/REGISTRE_MECANISMES.md)) | Partial | Certified **1 refinement of a published rule** within a lab distribution (HOI4 `1.20.2.1`): resource-shortage carry-over across the production queue (`C-res2`), `1,102/1,102` observations and `325/325` lines across 69 countries ($p_f \le 4.3\%$ at 95% confidence with country as the independent unit). Also observed (uncertified): priority-order allocation (`0/907` inversions) and `speed(D)` using previous-day efficiency (`64/64` in step 0, though 5 Italian lines deviate up to `+2.5%` in lab 5). | **0** newly rediscovered hidden rules; **0** corrected published rules. Outside the lab, `6/95` lines in a 1936–1942 run and `2/356` in lab 4 (ITA) remain unexplained. Combat switch experiments (`tools/lab_mod.py`) were **suspended before running**. |
| **Automated synthesis (`autoengine/`)** | Stopped at Step 1 | Step 0 tested game control: focus, research (3/3), and queued construction followed 2/2; production partial (5 factories requested, 2 active). Step 1 blind synthesis on held-out countries vs. "nothing changes": line progress `99.3%` vs. `6.4%` (peace) and `90.4%` vs. `12.4%` (war); equipment stock `95.8%` vs. `60.6%` (peace) and `84.3%` vs. `69.8%` (war). Formalized pruning lemma and post-selection certificate in [`generation.pdf`](docs/drafts/generation.pdf). | CLI save loading failed across all 4 flag sets; save-edit tests could not run. Re-running stock search on war saves hit the 200,000-term ceiling. Daily line output (`44.8%`) was **non-blind** (language widened after viewing held-out countries). The hard pilot rule (shortage sharing) was **not attempted**, so Step 1 gate was **not passed**. Direct search (`autoengine/search.py`, Step 1 bis) was written but **not run**. |

<p align="center">
<img src="docs/figures/ref_rate.png" width="48%" alt="Forge: calibration with and without the missing rule">
<img src="docs/figures/calibration_progress.png" width="48%" alt="HOI4: Athena mean relative error versus game noise floor">
</p>
<p align="center"><sub><b>Left (Forge, synthetic benchmark):</b> adding the missing rule reduces the gap to the optimum; calibrating constants alone makes it worse. <b>Right (real HOI4, before the double loop):</b> Q1 1936 error approaches the game-to-game noise floor, while 1936–1942 war campaigns remain far above it.</sub></p>

### Key negative findings

- **Optimizing harder in an uncalibrated replica hurts in the game:** on Forge, increasing the rollout-tree search budget worsened the true gap from `0.22` to `0.34` when the replica lacked calibration.
- **Distribution-free certificates stay vacuous at realistic budgets:** with `2,560` games on Forge (scores in `[0, 1]`), the valid 95% bounds ended at `0.85` (unpaired) and `0.61` (paired).
- **A local LLM did not beat simpler search baselines:** on Forge planted exploits (`128` evaluations, `20` runs), adding a local language model (with or without diagnostic reports) produced no clear gain over a plain archive (largest difference: 3/20 runs).
- **Combinatorial caps stop blind synthesis early:** even small multi-field economic rules hit the term ceiling on war saves without hand-supplied inputs or wider grammars.

---

## Repository layout

Tracked codebase summary: **420 Python files** (~72.8k lines total: `hoi/` ~41.0k across 128 files, `tools/` ~15.7k across 151 files, `tests/` ~11.5k across 113 files including 112 `test_*.py` modules, `autoengine/` ~0.9k across 12 files, root ~3.7k across 16 files).

```text
Papier.pdf, Poster.pdf        Current 6-section paper and one-page poster (English)
README.md, CITATION.cff       Project status, overview, and citation metadata (English)
pyproject.toml                Package metadata and pytest configuration

hoi/                          Athena simulator and double-loop / v1 optimization code
  engine.py, war.py, combat.py, supply.py, industry.py, ...   reconstructed HOI4 mechanics
  psi.py, psi_update.py       constant registry, rank discrepancy, calibration
  schema.py, slot_space.py    decision schema generated from game menus
  funnel.py, rollout_tree.py, loop_driver.py                  search and double-loop control
  control_game.py             Forge synthetic benchmark (separate from Athena)
  synthetic_game.py, planted.py   earlier synthetic black-box testbeds
  value_learner.py            archived v1 learned-value control pipeline

autoengine/                   Phase 4 automated rule-synthesis pilot (docs in French)
  PLAN.md, AVIS_AGENTS.md     v4 proposal (not approved) and 4 agent reviews
  harness.py, actuator.py, step0_grip.py, step0_load.py       game-probe interface
  synth.py, pilot.py, pilot_factors.py, entities.py, state.py rule synthesis from saves
  search.py                   direct in-game search baseline (Step 1 bis, not run)

tools/                        Experiments, lab probes, paper/figure builders, game guards
  run_probe.py, lab_lines.py, queue_penalty.py, allocation.py HOI4 production probes
  lab_mod.py, game_guard.py, save_guard.py                    sandboxed mods and safety guards
  paper_figures.py, paper_numbers.py, paper_check.py, poster.py
  generic_bench.py, hero_figure.py, hero_gif.py

tests/                        Unit and integration test suite (112 test_*.py files)
docs/                         Paper LaTeX sources, figures, historical plans (mostly French)
  sections/, paper_outline.tex   current paper sources
  drafts/generation.tex/.pdf     formal draft for rule synthesis (Dec 16, 2026)
  archive/                       v1 README and earlier paper outline
  figures/                       generated PNGs embedded in paper, poster, and README
notes/                        Working notes and mechanism registry (French)
output/                       Subset of tracked JSON results and silent-run logs
```

*Language note:* public deliverables (`README.md`, `Papier.pdf`, `Poster.pdf`, `docs/drafts/generation.pdf`, `CITATION.cff`) are in English; internal plans, working notes (`docs/`, `notes/`, `autoengine/*.md`), and commit messages are preserved in French as originally written.

---

## Installation and reproducibility

Requires Python 3.11+ and a local installation of *Hearts of Iron IV*; **no game asset is distributed here**.

- **Game interaction disclosure:** the Athena simulator (`hoi/`) reads local game script files read-only without launching the game executable. The later probe and `autoengine/` scripts (`tools/run_probe.py`, `autoengine/harness.py`, guarded by `tools/game_guard.py` and `tools/save_guard.py`) **do** launch the local game executable with sandboxed mods to record saves and logs. The binary is never read or disassembled.

```powershell
pip install -e ".[dev]"
$env:HOI4_DIR = "<path-to-Hearts-of-Iron-IV>"
$env:PYTHONHASHSEED = "0"
```

| Command | Purpose |
| :--- | :--- |
| `pytest` | Run unit and integration tests |
| `python tools/generic_bench.py` | Run the earlier synthetic black-box benchmark (`output/generic/`) |
| `python tools/paper_figures.py` | Regenerate paper figures |
| `python tools/paper_check.py` | Check paper compilation, references, and generated numbers |
| `python tools/hero_figure.py` | Regenerate `docs/figures/hero_two_loops.png` |
| `python tools/poster.py` | Regenerate `Poster.pdf` and `docs/figures/poster.png` |

**Reproducibility caveats:**
- Runs record seeds plus engine/input fingerprints and require `PYTHONHASHSEED=0` for deterministic hashing.
- `output/` and `*.gif` are ignored by `.gitignore`; consequently, some archived figures (e.g., an earlier `hero_calibration.gif` referenced by a previous README) are absent (only the beta replay `docs/figures/athena_beta_dashboard.gif` is force-added for preview), and 5 JSON files cited in `docs/sections/numbers.tex` are **not** tracked in git (`output/control/check.json`, `output/control/loop.json`, `output/control/refinements.json`, `output/exp_hidden_exploit.json`, `output/exp_vi6_forge.json`), while `output/control/{allocation,discover,figures_summary,penurie,search,search_summary,strategy}.json` and `output/h4/*.json` **are** tracked.
- Earlier documentation is preserved in [`docs/archive/`](docs/archive/), and historical working plans (`docs/PLAN*.md`, `docs/ETAT_PLAN.md`, `docs/BILAN.md`) are left unedited as archival records.

---

## Legal notice

This repository contains only original simulation, analysis, probe, and method code. Third-party game assets remain strictly on the user's machine and are excluded from version control.

## Citation

See [`CITATION.cff`](CITATION.cff) (version `0.2.0`, final research commit `935c072` on `2026-12-17`).
