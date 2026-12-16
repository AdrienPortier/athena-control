# Lot 1, étape 1.1 : focus pris contre les plans de l'IA (graine 1, jusqu'au 01/07/1940)

Le mois « fichier » est le commentaire du plan : une référence, pas une règle du jeu. Écart en mois,
positif = en retard. L'Allemagne est ici jouée par l'IA. Les plans sont ceux actifs au 1er janvier 1936.

| Pays | Focus du plan | Faits | Datés | À ±2 mois | En retard | En avance | Datés avant la fin, jamais faits |
|---|---:|---:|---:|---:|---:|---:|---:|
| Allemagne | 75 | 43 | 17 | 6 | 1 | 10 | 2 |
| Italie | 63 | 29 | 1 | 1 | 0 | 0 | 7 |
| France | 36 | 23 | 0 | 0 | 0 | 0 | 0 |
| Royaume-Uni | 54 | 24 | 23 | 13 | 10 | 0 | 1 |
| URSS | 79 | 37 | 7 | 1 | 1 | 5 | 0 |
| Japon | 87 | 42 | 1 | 0 | 0 | 1 | 0 |
| États-Unis | 41 | 23 | 0 | 0 | 0 | 0 | 0 |
| Pologne | 36 | 30 | 0 | 0 | 0 | 0 | 0 |

## Allemagne

| Focus | Fichier | Simulé | Écart | Cause lisible |
|---|---|---|---:|---|
| `GER_the_four_year_plan` | 08/1936 | 02/1936 | -6 | |
| `GER_legion_condor` | 07/1936 | jamais | | condition `available` ou place dans la liste (à examiner) |
| `GER_reorganize_the_wehrmacht` | 02/1938 | 11/1937 | -3 | |
| `GER_demand_sudetenland` | 10/1938 | 07/1938 | -3 | |
| `GER_first_vienna_award` | 11/1938 | 08/1938 | -3 | |
| `GER_fate_of_czechoslovakia` | 03/1939 | 10/1938 | -5 | |
| `GER_reassert_eastern_claims` | 03/1939 | 11/1938 | -4 | |
| `GER_molotov_ribbentrop_pact` | 08/1939 | 12/1938 | -8 | |
| `GER_operation_weserubung` | 04/1940 | 07/1939 | -9 | |
| `GER_around_maginot` | 05/1940 | 08/1939 | -9 | |
| `GER_war_with_france` | 09/1939 | jamais | | condition `available` ou place dans la liste (à examiner) |
| `GER_form_rome_berlin_axis` | 05/1939 | 04/1940 | +11 | |
| `GER_befriend_japan` | 09/1940 | 05/1940 | -4 | |

## Italie

| Focus | Fichier | Simulé | Écart | Cause lisible |
|---|---|---|---:|---|
| `ITA_the_new_emperor_of_ethiopia` | 05/1936 | jamais | | prérequis non fait : `ITA_triumph_in_africa_bba` |
| `ITA_devaluate_the_lire` | 10/1936 | jamais | | prérequis non fait : `ITA_triumph_in_africa_bba` |
| `ITA_potential_allies_in_the_balkans` | 08/1939 | jamais | | prérequis non fait : `ITA_foreign_affairs` |
| `ITA_albanian_occupation` | 04/1939 | jamais | | prérequis non fait : `ITA_potential_allies_in_the_balkans` ou `ITA_balkan_ambition` |
| `ITA_pact_of_steel` | 05/1939 | jamais | | prérequis non fait : `ITA_potential_allies_in_the_balkans` ou `ITA_balkan_ambition` |
| `ITA_superaereo` | 06/1940 | jamais | | condition `available` ou place dans la liste (à examiner) |
| `ITA_supermarina` | 06/1940 | jamais | | condition `available` ou place dans la liste (à examiner) |

Pris hors de la liste du plan (2) : `ITA_intensify_torpedo_manufacturing` (04/39), `ITA_improve_overseas_naval_bases` (06/39)

## France

Aucun écart daté.

## Royaume-Uni

| Focus | Fichier | Simulé | Écart | Cause lisible |
|---|---|---|---:|---|
| `royal_ordinance_focus` | 02/1937 | 05/1937 | +3 | |
| `uk_small_arms_focus` | 05/1937 | 08/1937 | +3 | |
| `uk_extra_tech_slot` | 07/1937 | 10/1937 | +3 | |
| `uk_colonial_focus` | 09/1937 | 01/1938 | +4 | |
| `uk_asia_focus` | 12/1937 | 03/1938 | +3 | |
| `uk_burma_focus` | 02/1938 | 05/1938 | +3 | |
| `air_defense_focus` | 04/1938 | 08/1938 | +4 | |
| `radar_focus` | 07/1938 | 10/1938 | +3 | |
| `air_rearmament_focus` | 09/1938 | 12/1938 | +3 | |
| `ENG_prepare_for_the_inevitable` | 02/1939 | 06/1939 | +4 | |
| `aircraft_production_focus` | 06/1940 | jamais | | pas encore atteint dans la liste (à examiner) |

## URSS

| Focus | Fichier | Simulé | Écart | Cause lisible |
|---|---|---|---:|---|
| `SOV_the_stalin_constitution` | 12/1936 | 06/1936 | -6 | |
| `SOV_policy_of_individual_security` | 05/1939 | 01/1938 | -16 | |
| `SOV_approach_germany` | 02/1940 | 05/1939 | -9 | |
| `SOV_pc_of_mechanical_engineering` | 08/1937 | 03/1938 | +7 | |
| `SOV_claim_on_bessarabia` | 07/1940 | 08/1939 | -11 | |
| `SOV_behead_the_snake` | 05/1940 | 09/1939 | -8 | |

## Japon

| Focus | Fichier | Simulé | Écart | Cause lisible |
|---|---|---|---:|---|
| `JAP_sea_greater_east_asian_co_properity_sphere` | 06/1940 | 12/1939 | -6 | |

## États-Unis

Aucun écart daté.

## Pologne

Aucun écart daté.

Pris hors de la liste du plan (1) : `POL_prepare_for_the_next_war` (02/40)
