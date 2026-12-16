# Mécaniques du jeu que le moteur ne lit pas

Généré par `tools/audit_mecaniques.py` (partie d'Athena jusqu'au 1941-01-01).

Modificateurs actifs chez les sept puissances : 310, dont 228 lus (76 % en mois-pays). Un nom lu peut encore être mal appliqué.

## marine : 26 absents

| Modificateur | Mois-pays | Taille max | Origine |
|---|---:|---:|---|
| `naval_invasion_division_cap` | 420 | 4 | technologie mtg_transport, dynamique ITA_regia_marina_dynamic_modifier |
| `naval_invasion_plan_cap` | 420 | 3 | technologie mtg_transport, technologie mtg_landing_craft |
| `xp_research_bonus` | 420 | 1.5 | technologie basic_depth_charges, technologie basic_cruiser_armor_scheme |
| `naval_invasion_prep_days` | 420 | 10 | technologie mtg_transport, technologie mtg_landing_craft |
| `industrial_capacity_dockyard` | 420 | 0.2 | technologie concentrated_industry, technologie concentrated_industry2 |
| `naval_coordination` | 139 | 0.1 | dynamique ITA_regia_marina_dynamic_modifier, dynamique JAP_imperial_navy_dm |
| `production_cost_max_ship_hull_heavy` | 128 | 12500 | idée MTG_naval_treaty_adherent_reduced, idée MTG_naval_treaty_adherent |
| `production_cost_max_ship_hull_carrier` | 128 | 11000 | idée MTG_naval_treaty_adherent_reduced, idée MTG_naval_treaty_adherent |
| `production_cost_max_ship_hull_cruiser` | 128 | 6200 | idée MTG_naval_treaty_adherent_reduced, idée MTG_naval_treaty_adherent |
| `screening_efficiency` | 120 | 0 | dynamique GER_navy_fascist_modifier, dynamique ITA_regia_marina_dynamic_modifier |
| `naval_invasion_prep_speed` | 120 | 0 | dynamique ITA_regia_marina_dynamic_modifier, dynamique JAP_imperial_navy_dm |
| `naval_detection` | 120 | 0 | dynamique ITA_regia_marina_dynamic_modifier, dynamique JAP_imperial_navy_dm |
| `naval_retreat_speed` | 92 | 0.2 | technologie smoke_generator |
| `screening_without_screens` | 60 | 0 | dynamique GER_navy_fascist_modifier |
| `naval_hit_chance` | 60 | 0 | dynamique GER_navy_fascist_modifier |
| `invasion_preparation` | 60 | 0 | dynamique ITA_regia_marina_dynamic_modifier |
| `naval_has_potf_in_combat_attack` | 60 | 0 | dynamique ITA_regia_marina_dynamic_modifier |
| `sub_retreat_speed` | 60 | 0 | dynamique ITA_regia_marina_dynamic_modifier |
| `naval_mine_hit_chance` | 60 | 0 | dynamique JAP_imperial_navy_dm |
| `convoy_retreat_speed` | 60 | 0 | dynamique JAP_early_industrialization_efforts_dm |
| `naval_accidents_chance` | 60 | 0 | dynamique JAP_imperial_navy_dm |
| `naval_ship_recovery_chance` | 60 | 0 | dynamique JAP_imperial_navy_dm |
| `ships_at_battle_start` | 60 | 0 | dynamique JAP_imperial_navy_dm |
| `weekly_convoys_war_support` | 40 | 0 | dynamique JAP_showa_statism_modifier |
| `naval_equipment_upgrade_xp_cost` | 14 | 0.2 | idée SOV_shipyard_staff_purged, idée bureau_of_ships_focus |
| `naval_mines_effect_reduction` | 13 | 0.5 | technologie degaussing |

## renseignement : 12 absents

| Modificateur | Mois-pays | Taille max | Origine |
|---|---:|---:|---|
| `navy_intel_to_others` | 402 | 20 | idée limited_exports, idée export_focus |
| `civilian_intel_to_others` | 402 | 40 | idée limited_exports, idée export_focus |
| `operative_slot` | 129 | 1 | dynamique SOV_the_red_army_dynamic_modifier, dynamique SOV_the_politburo_good_dynamic_modifier |
| `decryption_factor` | 89 | 0 | dynamique ITA_regia_marina_dynamic_modifier, dynamique GER_military_intelligence_service_modifier |
| `enemy_operative_detection_chance` | 60 | 0.1 | chef ou conseiller |
| `agency_upgrade_time` | 45 | 1 | dynamique GER_military_intelligence_service_modifier, idée undisturbed_isolation |
| `airforce_intel_to_others` | 42 | 0 | dynamique GER_mefo_bills_modifier |
| `army_intel_to_others` | 42 | 0 | dynamique GER_mefo_bills_modifier |
| `subversive_activites_upkeep` | 29 | 0 | dynamique GER_military_intelligence_service_modifier |
| `encryption_factor` | 29 | 0 | dynamique GER_military_intelligence_service_modifier |
| `enemy_operative_intel_extraction_rate` | 18 | 0.05 | idée JAP_tokko_idea_lar |
| `decryption_power` | 2 | 10 | technologie lar_decryption_bonus_tech |

## autre : 7 absents

| Modificateur | Mois-pays | Taille max | Origine |
|---|---:|---:|---|
| `transport_capacity` | 420 | 0.33 | technologie mtg_transport |
| `sprite` | 180 | 13 | chef ou conseiller |
| `spotting_chance` | 72 | 0.02 | dynamique ITA_regia_marina_dynamic_modifier, idée USA_greenland_patrol_idea |
| `pocket_penalty` | 60 | 0 | dynamique JAP_state_shinotism_dm |
| `port_strike` | 60 | 0 | dynamique JAP_army_and_naval_air_services_dm |
| `monthly_population` | 40 | 0 | dynamique JAP_showa_statism_modifier |
| `targeted_modifier` | 36 | 0 | idée ITA_army_of_africa_disheartened_idea, idée JAP_kantai_kessen_1 |

## politique : 11 absents

| Modificateur | Mois-pays | Taille max | Origine |
|---|---:|---:|---|
| `command_power_gain_mult` | 159 | 0.1 | dynamique GER_army_modifier, dynamique ITA_regio_esercito_dynamic_modifier |
| `max_command_power_mult` | 120 | 0.1 | dynamique SOV_the_red_army_dynamic_modifier, dynamique ITA_regio_esercito_dynamic_modifier |
| `max_command_power` | 109 | 20 | dynamique SOV_the_politburo_good_dynamic_modifier, idée USA_war_department |
| `weekly_casualties_war_support` | 100 | 0.001 | chef ou conseiller, dynamique JAP_showa_statism_modifier |
| `fascism_acceptance` | 70 | 20 | idée vittoria_mutilata, chef ou conseiller |
| `democratic_acceptance` | 64 | 20 | idée vittoria_mutilata, chef ou conseiller |
| `communism_acceptance` | 60 | 10 | idée vittoria_mutilata |
| `equipment_upgrade_xp_cost` | 60 | 0 | dynamique ITA_military_industry_dynamic_modifier |
| `max_surrender_limit_offset` | 56 | 0 | dynamique SOV_the_politburo_good_dynamic_modifier |
| `master_ideology_drift` | 29 | 0 | dynamique GER_military_intelligence_service_modifier |
| `command_power_gain` | 1 | 0.2 | décision SOV_loosen_prohibitions_in_military_academies_dec |

## industrie et construction : 9 absents

| Modificateur | Mois-pays | Taille max | Origine |
|---|---:|---:|---|
| `equipment_conversion_speed` | 324 | 0.2 | technologie basic_machine_tools, technologie improved_machine_tools |
| `cic_construction_boost` | 173 | 0.05 | idée limited_exports |
| `military_industrial_organization_funds_gain` | 60 | 0 | dynamique GER_mefo_bills_modifier, dynamique GER_economy_of_conquest_modifier |
| `country_resource_steel` | 12 | 20 | idée SOV_soviet_german_trade_agreement, idée GER_collect_scrap_metal_ns |
| `resource_trade_cost_bonus_per_factory` | 12 | 1 | idée GER_import_tariffs_ns |
| `country_resource_tungsten` | 9 | 4 | idée SOV_soviet_german_trade_agreement |
| `country_resource_chromium` | 9 | 6 | idée SOV_soviet_german_trade_agreement |
| `country_resource_oil` | 9 | 30 | idée SOV_soviet_german_trade_agreement |
| `country_resource_rubber` | 9 | 6 | idée SOV_soviet_german_trade_agreement |

## terre : 7 absents

| Modificateur | Mois-pays | Taille max | Origine |
|---|---:|---:|---|
| `mobilization_speed` | 128 | 0.05 | dynamique GER_army_modifier, dynamique SOV_the_red_army_dynamic_modifier |
| `supply_node_range` | 97 | 0.1 | dynamique ITA_regio_esercito_dynamic_modifier, chef ou conseiller |
| `refit_speed` | 72 | 0.1 | dynamique JAP_imperial_navy_dm, idée SOV_shipyard_staff_purged |
| `minimum_training_level` | 60 | 0 | dynamique GER_army_modifier |
| `coastal_bunker_max_level_terrain_limit` | 60 | 1 | technologie basic_fortification_tech |
| `bunker_max_level_terrain_limit` | 60 | 1 | technologie basic_fortification_tech |
| `strike_force_movement_org_loss` | 60 | 0 | dynamique ITA_regia_marina_dynamic_modifier |

## aviation : 4 absents

| Modificateur | Mois-pays | Taille max | Origine |
|---|---:|---:|---|
| `strategic_bomb_visibility` | 121 | 0.1 | dynamique SOV_soviet_airforce_dynamic_modifier, dynamique ITA_regia_aeronautica_dynamic_modifier |
| `air_equipment_upgrade_xp_cost` | 60 | 0 | dynamique ITA_military_industry_dynamic_modifier |
| `air_intercept_efficiency` | 60 | 0 | dynamique ITA_regia_aeronautica_dynamic_modifier |
| `weekly_bombing_war_support` | 57 | 0.002 | dynamique JAP_showa_statism_modifier, idée ENG_blackouts_idea |

## affichage ou IA : 1 absents

| Modificateur | Mois-pays | Taille max | Origine |
|---|---:|---:|---|
| `custom_modifier_tooltip` | 180 | 0 | dynamique JAP_army_and_naval_air_services_dm, idée GER_mefo_bills_1936_fake_ns |

## occupation : 3 absents

| Modificateur | Mois-pays | Taille max | Origine |
|---|---:|---:|---|
| `non_core_manpower` | 73 | 0 | dynamique ITA_regio_esercito_dynamic_modifier, dynamique JAP_east_asia_co_prosperity_sphere_dm |
| `compliance_growth` | 60 | 0.02 | chef ou conseiller |
| `resistance_growth_on_our_occupied_states` | 10 | 0.25 | idée FRA_defeatism |

## commerce et diplomatie : 2 absents

| Modificateur | Mois-pays | Taille max | Origine |
|---|---:|---:|---|
| `request_lease_tension` | 47 | 0.2 | chef ou conseiller |
| `autonomy_manpower_share_from_subjects` | 13 | 0 | dynamique JAP_east_asia_co_prosperity_sphere_dm |
