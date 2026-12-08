# Athena Engine Evolution Archive

Chronological technical archive documenting the progressive construction, calibration, optimization, and verification of the **Athena** headless *Hearts of Iron IV* simulator (`https://github.com/AdrienPortier/athena-control`).

---

## Milestone 0 — Core Engine & Vanilla Rule Fidelity (Lot 0 → Lot 1)
- **Scope**: Pure-Python Clausewitz parser (`clausewitz.py`), province/state geography (`geography.py`), focus trees, research, industry/production lines, fuel, land combat (`war.py`), air warfare (`air.py`), naval warfare (`navy.py`, `carriers.py`), supply (`supply.py`), occupation (`occupation.py`), intelligence & collaboration (`intel.py`), civil wars, subjects, peace conferences (`peace.py`), and doctrines (`doctrine.py`, `air_doctrine.py`, `naval_doctrine.py`).
- **Verification**: 60+ unit and integration tests under `sim/tests/` (`test_economy.py`, `test_war.py`, `test_air.py`, `test_navy.py`, `test_politics.py`, `test_intel.py`, etc.).

## Milestone 1 — V1 Day-1 Tree Search & Overnight Multi-Seed CVaR (`bc02742`)
- **Methodology**: Unbiased Day-1 branching across 4 strategic families (`4YP/Growth × Mil-J1/Civ-36`), soft high-quantile UCB allocation, episode-grouped `GroupKFold` value approximation $V_\phi(\mathbf{x}_t, t)$ (`RMSE = 0.1087`, `Spearman rho = +0.6854`), and 4-seed prime CVaR validation.
- **Result**: 58 full-horizon runs (`1936-01 → 1945-06`, 3h37m); `#1 trunk_4yp_civ36_w1_6` reached `E[Z] = 0.3358`, `CVaR = 0.3347` (`+57.7%` vs baseline `0.2122`, 4/4 UK capitulations).

## Milestone 2 — V2-A Country-Agnostic Multi-Fidelity Funnel (`697312f`, `ff983a3`)
- **Engine & Search**: Added micro-operational casualty-control levers (`attack_exchange_ratio`, `armor_spearhead`, `min_attack_ready`), 24 diagnostic archetypes + 96 Latin Hypercube samples (`120 → 36` checkpointed funnel at `1941-01` → `1943-06`), hybrid `MLP + GBDT` parameter surrogate + war-end date predictor, `CEM + MAP-Elites` archive.
- **Result**: Archived in `sim/output/archive_v2a_scalar/`; `#1 arch_14_growth_mil_j1_clean` (`883` factories, `SOV` capitulated `1942-07`, `Z = 0.330`).

## Milestone 3 — V2-B Speedups, Meta Archetypes & Anti-Gaming Fix (`ef73bd9` → `e9b2079`)
- **Performance & Determinism**: Fixed `_control_map()` daily rebuild bug in `war.py`, cached `subjects()` and `by_land()`, enforced `PYTHONHASHSEED=0` for exact sim-to-video reproducibility. Benchmarked Cython (`×1.13` end-to-end on real runs) and retained pure Python until mechanics freeze.
- **Mechanics**: Added `refineries_from`, division template customization (`inf_support`, `inf_line_extra`, `special_forces_focus`), proactive airborne operations (`use_paradrops`), and 6 community Götterdämmerung meta archetypes (incl. Space Marines).
- **Specification-Gaming Fix (`0ae6b4c`, `e9b2079`)**: Closed the partial-peace loophole exploited by `gen3_03` (`FRA`-only peace scoring `0.917`) and introduced the additive 100-point (`[0, 1]`) Focus-Tree Conquest + Total Peace objective (`0.10 C_tree + 0.45 C_maj + 1_{total_peace}(0.20 + 0.10 speed) + 0.15 Q`). Re-scoring promoted `#1 gen3_04` (`POL + FRA + ENG`, `837` factories, `489k` casualties) and `#2 meta_25_space_marines` (`POL + FRA + SOV`, `946` factories).

## Milestone 4 — V2-C Full 42D Closed-Loop Control & Tactical Encirclement (`5e61123` → `06e2ddf`)
- **Bidirectional Closed-Loop Politics**: Removed `_weaker()` restriction for policy-controlled players across all 3 law slots (`economy`, `trade_laws`, `mobilization_laws`) with 180-day per-slot hysteresis (`free_trade ↔ export_focus ↔ limited_exports ↔ closed_economy` driven by `eco["import_civs"] / civ`, reversible `tot_economic_mobilisation → war_economy`, reversible conscription demobilization) + country-agnostic dynamic advisors (`advisor_focus`).
- **Tactical & Military Expansion (42D $\boldsymbol{\theta}$, 49D Surrogate)**: Added grand doctrine switching (`land_doctrine`, `air_doctrine`, `naval_doctrine`), naval ship mix (`naval_mix`), `mechanized_equipment` + `upgrade_mot_to_mech`, `silos`, `training_cap_factor`, `armor_training_weight`, deficit-driven `adaptive_production_gain`, and 4 tactical maneuver/encirclement doctrines in `war.py` (`broad_front`, `armored_pincers`, `elastic_trap` with frontline bait gaps and flanking shoulders, `deep_infiltration`).
- **Observability**: Added world minimap inset, Politique & Lois panel, net equipment balance (`+/-`), real HOI4 equipment sprites, Belgium vanilla map color fix, and the standard vertical 12-panel time-aligned decision sheet (`tools/decision_sheet.py`).

## Milestone 5 — Black-Box Validation & Sim-to-Real Calibration (`f6362fe`+)
- **Formalization**: Added Section 5 to `docs/paper_outline.tex` formalizing differential testing, metamorphic policy-gradient testing, Kennedy–O'Hagan system identification / structural discrepancy, and domain-randomized CVaR against native *Hearts of Iron IV*.
