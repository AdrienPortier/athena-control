# `athena-control` — The Athena Simulator & Learned-Value Control Framework

**Athena** is a deterministic, seed-reproducible headless grand-strategy simulator and stochastic control testbed, designed as the companion codebase for formalizing **sequential decision-making under imperfect information and sparse terminal outcomes**.

Rather than relying on hand-crafted intermediate reward functions (which suffer from *reward shaping bias* and *specification gaming*), `athena-control` learns a state-value estimator directly from real full-horizon trajectories:

$$
V_\phi(\mathbf{x}_t, t) \approx E[Z \mid \mathbf{x}_t, t]
$$

where $Z$ is the pure terminal campaign outcome and $\mathbf{x}_t \in \mathbb{R}^d$ is the full state vector extracted from **Athena** at month $t$.

---

## 1. Scientific Motivation & Problem Formulation

Grand-strategy campaigns present a high-dimensional sequential stochastic control problem coupling:
- **Macro-industrial allocation** (civilian/military factory transitions, dockyards, synthetic refineries, per-equipment production lines, efficiency dynamics),
- **Research, laws, and policy trees** (focus prerequisites, mobilization laws, advisor selection),
- **Intelligence and occupation** (agency networks, collaboration governments, compliance/resistance dynamics, occupation laws),
- **Operational military execution** (province-level front deployment, supply networks, encirclements, coastal garrisoning against amphibious landings, air superiority, naval convoy warfare).

### Core Design Principles
1. **Zero hand-copied game data**: Athena parses local campaign definitions, maps, unit statistics, focus trees, technologies, and scripted events directly from a local installation (`HOI4_DIR`). No proprietary third-party game assets are distributed in this repository.
2. **Explicit modeling assumptions**: Any reconstructed operational mechanic not directly specified in data files is explicitly documented in module-level `ASSUMPTIONS` lists (see [ARCHITECTURE.md](ARCHITECTURE.md), [CADRE.md](CADRE.md), and [MECANIQUES.md](MECANIQUES.md)).
3. **Trajectory-averaged Bolza target & relative balance**:
   - On full-horizon episodes, victory/defeat provides the terminal label ($Z \in \{0, 1\}$).
   - On finite-horizon truncated episodes ($T$), the target combines territorial/capitulation progress $P_{\text{VP}}$, relative military superiority $p_{\text{mil}} = r_{\text{mil}}^3/(1+r_{\text{mil}}^3)$, and relative industrial superiority $p_{\text{ind}} = r_{\text{ind}}^3/(1+r_{\text{ind}}^3)$ against remaining threats, averaged over wartime months (Bolza functional, $\lambda = 0.30$):
     $$
     \bar{Z}_T = (1 - \lambda)\, s(\mathbf{x}_T) + \lambda\, \frac{1}{|\mathcal{T}_{\text{war}}|} \sum_{t \in \mathcal{T}_{\text{war}}} s(\mathbf{x}_t), \qquad s(\mathbf{x}_t) = 0.50\, P_{\text{VP}} + 0.25\, p_{\text{mil}} + 0.25\, p_{\text{ind}}.
     $$
   - Across multiple random seeds, policies can be ranked with a risk-sensitive mean-CVaR criterion (`cvar_score`, lower-tail Expected Shortfall, cf. Chow et al., 2015) to favor stable strategies over fragile high-variance ones.
4. **Episode-grouped hyperparameter calibration & anti-Goodhart refinement**:
   - Monthly states within a trajectory are strongly autocorrelated; both **hyperparameter calibration** (`max_depth`, `learning_rate`, `n_estimators`, `min_samples_leaf`, `ridge_alpha`) and out-of-fold evaluation are therefore strictly grouped by episode (`GroupKFold`).
   - Epistemic uncertainty $\hat{\sigma}(\mathbf{x}_t, t)$ is estimated via an episode-level bootstrap ensemble and used for Upper Confidence Bound (UCB) selection on short-horizon rollouts.
   - Top UCB candidates are **always** re-evaluated to the full terminal horizon and re-injected into the training set, preventing the optimizer from exploiting out-of-distribution approximation errors in $V_\phi$.

### Key Methodological References
- Mahadevan, S. (1996). *Average Reward Reinforcement Learning: Foundations, Algorithms, and Empirical Results*. Machine Learning.
- Ng, A. Y., Harada, D., & Russell, S. J. (1999). *Policy Invariance Under Reward Transformations: Theory and Application to Reward Shaping*. ICML 1999.
- Chow, Y., Tamar, A., Mannor, S., & Pavone, M. (2015). *Risk-Sensitive and Robust Decision-Making: a CVaR Optimization Approach*. NIPS 2015, pp. 1522–1530.

---

## 2. Architecture of Athena

See [ARCHITECTURE.md](ARCHITECTURE.md) for the full system diagram, daily/weekly/monthly execution cadence, parametric policy space $\boldsymbol{\theta}$, and state representation $\mathbf{x}_t \in \mathbb{R}^{51}$.

```text
.
├── README.md            # Scientific overview, methodology, and reproduction guide
├── ARCHITECTURE.md      # Formal specification of the Athena engine and V_phi pipeline
├── CITATION.cff         # Standard academic citation metadata
├── pyproject.toml       # Package metadata and dependencies
├── CADRE.md             # Scope, explicit assumptions, and known discrepancies
├── MECANIQUES.md        # Reconstructed mechanics reference
├── METHODE.md           # Experimental protocol and evaluation methodology
├── clausewitz.py        # Script parser
├── gamedata.py          # Local data loader (reads HOI4_DIR)
├── hoi/                 # Athena simulation engine & optimization modules
│   ├── engine.py        # Daily / weekly / monthly simulation loop
│   ├── world.py         # World, state, and country data structures
│   ├── war.py           # Fronts, orders, coastal defense, landings, capitulation
│   ├── combat.py        # Land battle resolution
│   ├── supply.py        # Rail/port/truck supply distribution
│   ├── air.py / navy.py # Air superiority, naval dominance, convoy warfare
│   ├── intel.py / occupation.py / operations.py # Intelligence, compliance, collaboration
│   ├── industry.py / forces.py / research.py / focus.py
│   ├── player.py        # Parametric policy interface (decision vector theta)
│   ├── checkpoints.py   # Period-based state checkpoint tree (deviations & multi-agent ready)
│   ├── tree_search.py   # Free checkpoint-tree search (1936 -> 1937-01 -> 1945-06) with trunk pruning
│   ├── value_learner.py # State extractor x_t, GroupKFold V_phi ensemble, Bolza/CVaR, UCB loop
│   ├── optimise.py      # Full-horizon lexicographic campaign evaluator
│   └── dashboard.py / opti_visuals.py # Fast consultative (720p) & HD replay visualization
└── tests/               # Unit and integration test suite
```

---

## 3. Installation & Reproducibility

### Prerequisites
- Python 3.11+
- A local Hearts of Iron IV installation (read-only; the game executable is never launched).

```powershell
# Install package and dev dependencies
pip install -e ".[dev]"

# Point Athena to your local data directory
$env:HOI4_DIR = "E:\SteamLibrary\steamapps\common\Hearts of Iron IV"
$env:PYTHONHASHSEED = "0"
```

### Verification & Experiments

| Command | Purpose |
| :--- | :--- |
| `pytest` | Run the unit and integration test suite |
| `python -m hoi.value_learner --brief --workers 8 --full-end 1943-01-01 --short-end 1941-07-01` | Run the brief closed-loop value-learning benchmark (`output/value_learning_brief.json`) |
| `python -m hoi.optimise --mode historical --seeds 1 2 3` | Evaluate policies on the full 1948 campaign objective (`output/optimisation_historical.json`) |
| `python -m hoi.dashboard 1941-01-01 1` | Generate an instrumented campaign replay video (`output/tableau_1.mp4`) |

Every experiment records deterministic seeds, `mechanics_fingerprint` (SHA-256 of engine source files), and `game_inputs_fingerprint` (hash of local game inputs) to guarantee exact reproducibility.

---

## 4. Initial Benchmark Snapshot (`value_learner --brief`)

On a first 10-episode closed-loop test (`1936-01 -> 1943-01`, `seed=1`, historical mode):
- **Learned value function generalization (`GroupKFold` by episode)**: after a single anti-Goodhart re-injection cycle (`8 -> 10` episodes, `771` monthly states), out-of-fold RMSE dropped from `0.2098` to `0.1524` and episode-level Spearman rank correlation rose from `-0.19` to `+0.53`.
- **Policy discovery**: the UCB-selected refinement (`r4_earlier_mil_switch`: economic growth branch, early military switch `1937-01`, zero medium bombers, fighter/CAS/naval-bomber priority, Panzer III medium tank upgrade) reached terminal score **`Z = 0.545`** vs **`0.401`** for the reconstructed AI baseline (`+36%`), with `0` German core provinces lost and active VP advances on both `ENG` (`22.5%`) and `SOV` (`26.0%`).

---

## 5. Limitations, Roadmap & Legal Notice

- **External validity**: Athena is a reconstructed research simulator; results have not been validated inside the proprietary game executable.
- **Compute scaling roadmap (without simplifying mechanics)**:
  1. State-checkpointed MCTS (`1937-07`, `1938-09`, `1939-08`, `1940-06`, `1941-01`) to avoid re-simulating identical pre-war years,
  2. Exact CPU acceleration (incremental caches + Cython/Rust compilation of hot loops in `war.py`, `supply.py`, `combat.py`),
  3. Multi-core parallel data generation to train $V_\phi$ on hundreds of full trajectories.
- **Intellectual property**: This repository contains only original Python simulation, analysis, and learning code. All third-party game assets remain on the user’s local machine and are excluded from version control.

## Citation

If you build upon **Athena** or `athena-control`, please use the metadata in [CITATION.cff](CITATION.cff).
