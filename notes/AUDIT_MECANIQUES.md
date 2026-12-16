# Mécaniques du jeu que le moteur ne lit pas

Généré par `tools/audit_mecaniques.py` (partie d'Athena jusqu'au 1941-01-01).

Modificateurs actifs chez les sept puissances : 324, dont 280 lus (89 % en mois-pays). Un nom lu peut encore être mal appliqué.

## marine : 14 absents

| Modificateur | Mois-pays | Taille max | Origine |
|---|---:|---:|---|
| `xp_research_bonus` | 420 | 1.5 | technologie basic_depth_charges, technologie basic_cruiser_armor_scheme |
| `naval_invasion_plan_cap` | 420 | 3 | technologie mtg_transport, technologie mtg_landing_craft |
| `experience_gain_navy` | 267 | 0.3 | chef ou conseiller |
| `naval_retreat_speed` | 235 | 0.2 | technologie smoke_generator |
| `production_cost_max_ship_hull_cruiser` | 134 | 6200 | idée MTG_naval_treaty_adherent_reduced, idée MTG_naval_treaty_adherent |
| `production_cost_max_ship_hull_carrier` | 134 | 11000 | idée MTG_naval_treaty_adherent_reduced, idée MTG_naval_treaty_adherent |
| `production_cost_max_ship_hull_heavy` | 134 | 12500 | idée MTG_naval_treaty_adherent_reduced, idée MTG_naval_treaty_adherent |
| `naval_has_potf_in_combat_attack` | 60 | 0 | dynamique ITA_regia_marina_dynamic_modifier |
| `sub_retreat_speed` | 60 | 0 | dynamique ITA_regia_marina_dynamic_modifier |
| `convoy_retreat_speed` | 60 | 0 | dynamique JAP_early_industrialization_efforts_dm |
| `naval_ship_recovery_chance` | 60 | 0 | dynamique JAP_imperial_navy_dm |
| `naval_accidents_chance` | 60 | 0 | dynamique JAP_imperial_navy_dm |
| `naval_mine_hit_chance` | 60 | 0 | dynamique JAP_imperial_navy_dm |
| `naval_equipment_upgrade_xp_cost` | 27 | 0.2 | idée bureau_of_ships_focus, idée SOV_shipyard_staff_purged |

## terre : 6 absents

| Modificateur | Mois-pays | Taille max | Origine |
|---|---:|---:|---|
| `command_cap_increase` | 317 | 110 | chef ou conseiller |
| `refit_speed` | 72 | 0.1 | dynamique JAP_imperial_navy_dm, idée SOV_shipyard_staff_purged |
| `minimum_training_level` | 60 | 0 | dynamique GER_army_modifier |
| `bunker_max_level_terrain_limit` | 60 | 1 | technologie basic_fortification_tech |
| `coastal_bunker_max_level_terrain_limit` | 60 | 1 | technologie basic_fortification_tech |
| `strike_force_movement_org_loss` | 60 | 0 | dynamique ITA_regia_marina_dynamic_modifier |

## autre : 4 absents

| Modificateur | Mois-pays | Taille max | Origine |
|---|---:|---:|---|
| `sprite` | 378 | 87 | chef ou conseiller |
| `port_strike` | 60 | 0 | dynamique JAP_army_and_naval_air_services_dm |
| `pocket_penalty` | 60 | 0 | dynamique JAP_state_shinotism_dm |
| `targeted_modifier` | 5 | 0 | idée JAP_kantai_kessen_1, idée JAP_first_strike_principle_1 |

## industrie et construction : 3 absents

| Modificateur | Mois-pays | Taille max | Origine |
|---|---:|---:|---|
| `equipment_conversion_speed` | 384 | 0.2 | technologie basic_machine_tools, technologie improved_machine_tools |
| `military_industrial_organization_funds_gain` | 60 | 0 | dynamique GER_mefo_bills_modifier, dynamique GER_economy_of_conquest_modifier |
| `resource_trade_cost_bonus_per_factory` | 12 | 1 | idée GER_import_tariffs_ns |

## politique : 5 absents

| Modificateur | Mois-pays | Taille max | Origine |
|---|---:|---:|---|
| `fascism_acceptance` | 70 | 20 | idée vittoria_mutilata, chef ou conseiller |
| `democratic_acceptance` | 64 | 20 | idée vittoria_mutilata, chef ou conseiller |
| `equipment_upgrade_xp_cost` | 60 | 0 | dynamique ITA_military_industry_dynamic_modifier |
| `communism_acceptance` | 60 | 10 | idée vittoria_mutilata |
| `master_ideology_drift` | 34 | 0 | dynamique GER_military_intelligence_service_modifier |

## aviation : 3 absents

| Modificateur | Mois-pays | Taille max | Origine |
|---|---:|---:|---|
| `strategic_bomb_visibility` | 128 | 0.1 | dynamique SOV_soviet_airforce_dynamic_modifier, dynamique ITA_regia_aeronautica_dynamic_modifier |
| `air_equipment_upgrade_xp_cost` | 60 | 0 | dynamique ITA_military_industry_dynamic_modifier |
| `air_intercept_efficiency` | 60 | 0 | dynamique ITA_regia_aeronautica_dynamic_modifier |

## affichage ou IA : 1 absents

| Modificateur | Mois-pays | Taille max | Origine |
|---|---:|---:|---|
| `custom_modifier_tooltip` | 180 | 0 | dynamique JAP_army_and_naval_air_services_dm, idée GER_mefo_bills_1936_fake_ns |

## renseignement : 4 absents

| Modificateur | Mois-pays | Taille max | Origine |
|---|---:|---:|---|
| `enemy_operative_detection_chance` | 60 | 0.1 | chef ou conseiller |
| `subversive_activites_upkeep` | 37 | 0.25 | chef ou conseiller, dynamique GER_military_intelligence_service_modifier |
| `enemy_operative_intel_extraction_rate` | 18 | 0.05 | idée JAP_tokko_idea_lar |
| `intel_network_gain` | 17 | 0.15 | idée SWI_intel_support_idea |

## commerce et diplomatie : 3 absents

| Modificateur | Mois-pays | Taille max | Origine |
|---|---:|---:|---|
| `request_lease_tension` | 50 | 0.5 | chef ou conseiller, idée SPR_equipment_shipments |
| `opinion_gain_monthly_same_ideology` | 37 | 5 | chef ou conseiller |
| `autonomy_manpower_share_from_subjects` | 13 | 0 | dynamique JAP_east_asia_co_prosperity_sphere_dm |

## occupation : 1 absents

| Modificateur | Mois-pays | Taille max | Origine |
|---|---:|---:|---|
| `foreign_subversive_activites` | 36 | 0.3 | chef ou conseiller |
