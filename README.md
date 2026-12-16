# athena-control

**Choosing a strategy through an audited simulator.** How much value is lost by optimizing in a fast, imperfect copy of a slow closed-source game, and can that loss be certified?

![Two loops: search in Athena, audit in the game, calibrate](docs/figures/hero_two_loops.png)

This repository holds **Athena**, a deterministic, seed-reproducible simulator rebuilt from the script files of a grand-strategy game (*Hearts of Iron IV*), and the method and paper built around it. The game takes about an hour per campaign and exposes only scores, so policies are searched in Athena, a few of them are *audited* (played in the game), and the gap between the two is used to correct the simulator.

<p align="center">
<img src="docs/figures/hero_calibration.gif" width="85%" alt="Calibration on the generic black box">
<br><sub>Generic black box ($D=3$, $
u=0$, one repetition; script <code>tools/hero_gif.py</code>). Each point is a policy never played in the game. Six rounds of audits correct Athena: the discrepancies fall and the policy Athena prefers becomes the best one.</sub>
</p>

**À lire :** [`A_LIRE/`](A_LIRE/) (le papier et le résumé en une page).

**Paper:** [`docs/paper_outline.pdf`](docs/paper_outline.pdf) (source: [`docs/paper_outline.tex`](docs/paper_outline.tex)); one-page summary: [`docs/resume_1page.pdf`](docs/resume_1page.pdf).

## What the paper shows

1. **Rank-invariant transfer.** The policy that is best in the simulator loses at most $2\,\delta_{\mathrm{rank}}$ in the game, where $\delta_{\mathrm{rank}}$ is the discrepancy between simulator and game *up to any increasing change of scale*. It has a closed form (half the largest ranking inversion), is never larger than the value discrepancy $\delta$ of the usual simulation lemma, and is zero for a simulator that is wrong by a constant.
2. **A certificate from noisy audits.** With $n$ games per audited policy, the loss is bounded with probability $1-\delta$ by a quantity computed from the audits.
3. **Convergence and its limits.** Under realizability up to $\nu$, regularity and audit coverage, the loss falls to $2\nu$ plus explicit terms. Coverage cannot be obtained in the mostly categorical decision schema, so the guarantee is in practice local to the audited policies (for instance policies that deviate from a reference on at most $\kappa$ decisions).
4. **Method.** A calibration criterion (worst case, penalized, by rank), two search methods that propose candidates without biasing the reported value (a multi-fidelity funnel, a rollout-scored checkpoint tree with random cut dates), a rule by which engine constants and strategy slots grow, and a treatment of opposing players by a covering error.

## Results

Tested against problems whose truth is known by construction:

| Test | What it is | Result |
| :--- | :--- | :--- |
| Synthetic control game | a copy of Athena with secret constants, used as a stand-in for the game | the calibrated simulator predicts unaudited policies 3 to 6 times better than the uncalibrated one |
| Generic black box | closed-form game and simulator, $D\in\{3,6,12\}$ | regret $10^{-3}$ for $\nu=0$ against $0.12$–$0.14$ without calibration; the gap to direct search grows with $D$ |
| Certificate | audits of $400$ games | correct in all runs, but above $1$ (vacuous) at the budgets used |

<p align="center">
<img src="docs/figures/generic_convergence.png" width="48%" alt="Convergence on the generic black box">
<img src="docs/figures/certificate.png" width="48%" alt="Certificate against observed regret">
</p>

What is **not** established: that Athena reproduces the real game (no audit has been run in the game with the final method), and that the assumptions of the convergence theorem hold for it. The experiments concern the method and its implementation.

## Repository layout

```text
hoi/                 Athena engine and method
  engine.py, war.py, supply.py, combat.py, industry.py, ...   simulation of the mechanics
  psi.py, psi_update.py     engine constants (registry) and calibration, rank discrepancy
  schema.py, slot_space.py  decision schema generated from the game's choice menus
  funnel.py, rollout_tree.py search methods (funnel; rollout-scored tree, random cut dates)
  loop_driver.py            the two-loop procedure
  synthetic_game.py, planted.py   hidden-engine test case (synthetic control game)
tools/               experiments and figure scripts (generic_bench.py, r5_run.py, paper_figures.py, ...)
tests/               unit and integration tests
docs/                paper, plans, figures
```

## Installation and reproduction

Requires Python 3.11+ and a local installation of the game, read only (the game executable is never launched); no game asset is distributed here.

```powershell
pip install -e ".[dev]"
$env:HOI4_DIR = "E:\SteamLibrary\steamapps\common\Hearts of Iron IV"
$env:PYTHONHASHSEED = "0"
```

| Command | Purpose |
| :--- | :--- |
| `pytest` | unit and integration tests |
| `python tools/generic_bench.py` | generic black box benchmark (about 3 minutes) |
| `python tools/paper_figures.py` | regenerates the figures of the paper |
| `python tools/hero_figure.py`, `python tools/hero_gif.py` | regenerate the figure and the animation above |

Every run records its seeds and a fingerprint of the engine source and of the game inputs. A run is reproducible only with `PYTHONHASHSEED=0`.

## Legal notice

This repository contains only original simulation, analysis and method code. Third-party game assets remain on the user's machine and are excluded from version control.

## Citation

See [`CITATION.cff`](CITATION.cff). Earlier documentation, including the first README, is in [`docs/archive/`](docs/archive/).
