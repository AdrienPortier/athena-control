# Bilan des expériences

_Généré le 2026-12-08T17:33 depuis `state/athena.db`._

- politiques : **65**, runs : **81**, audits en jeu : **0**, changements journalisés : **3**
- versions du moteur vues : 92a4a12ff88f, afbcf62f6b3b, 64416d22d90a

## Runs par type

| type | runs | z moyen |
|---|---|---|
| tree_v1_node | 54 | 0.147 |
| athena_v2_val | 20 | 0.352 |
| tree_v1_replay | 5 | 0.256 |
| loop_incumbent_sel | 2 | 0.315 |

## Meilleures politiques par type de run

**athena_v2_val**
- lhd_021 : z moyen 0.444 (min 0.414, 4 runs)
- 01_baseline_ai : z moyen 0.430 (min 0.375, 4 runs)
- lhd_046 : z moyen 0.395 (min 0.374, 4 runs)

**loop_incumbent_sel**
- loop_c0 : z moyen 0.315 (min 0.315, 2 runs)

**tree_v1_node**
- p1_01_HOL_p2_03_p3_01 : z moyen 0.327 (min 0.327, 1 runs)
- p1_01_HOL_p2_03_p3_00 : z moyen 0.322 (min 0.322, 1 runs)
- p1_01_HOL_p2_03_p3_02 : z moyen 0.316 (min 0.316, 1 runs)

**tree_v1_replay**
- baseline_nominal_104729 : z moyen 0.440 (min 0.440, 1 runs)
- nominal_psi_seed479909 : z moyen 0.426 (min 0.426, 1 runs)
- nominal_psi_seed104729 : z moyen 0.414 (min 0.414, 1 runs)

## Journal des changements

| date | type | description | moteur |
|---|---|---|---|
| 2026-12-08 17:33 | infra | engine_version() exclut les modules d'outillage (NON_ENGINE) : sa valeur ne change plus quand on modifie le suivi, la boucle, la base, etc. | 64416d22d90a |
| 2026-12-08 17:32 | infra | Rapport automatique en Markdown (report_markdown) | b7ff7faf43b4 |
| 2026-12-08 16:56 | infra | Import initial des sorties athena_v2 et arbre v1 (V3-1) | 92a4a12ff88f |
