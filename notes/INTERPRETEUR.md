# Ce que l'interpréteur comprend des scripts du jeu

Produit par `python -m hoi.coverage_script`. Balayage statique des focus, événements, décisions,
on_actions, conditions et effets scriptés de l'installation. « Interprété » signifie qu'un nom est
reconnu par un gestionnaire, **pas que tous ses paramètres ou son raccord au moteur sont validés**.
Un gestionnaire peut ne stocker qu'un état sans effet mécanique complet. Une condition non interprétée
vaut « inconnue » ; son traitement dépend de l'appelant. Voir RECONCILIATION.md pour les raccords et
les limites identifiés. Ce balayage ne constitue pas une validation en jeu.

## Conditions : 158237 usages, 922 noms

| Classe | Noms | Usages | Part des usages |
|---|---:|---:|---:|
| interprété | 810 | 157094 | 99.3 % |
| non interprété | 90 | 436 | 0.3 % |
| lot 1 | 6 | 405 | 0.3 % |
| lot 8 | 4 | 146 | 0.1 % |
| lot 7 | 4 | 83 | 0.1 % |
| lot 4 | 6 | 70 | 0.0 % |
| lot 5 | 2 | 3 | 0.0 % |

## Effets : 150218 usages, 2042 noms

| Classe | Noms | Usages | Part des usages |
|---|---:|---:|---:|
| interprété | 1899 | 112820 | 75.1 % |
| affichage | 31 | 35473 | 23.6 % |
| lot 4 | 26 | 886 | 0.6 % |
| lot 8 | 11 | 464 | 0.3 % |
| lot 1 | 7 | 205 | 0.1 % |
| non interprété | 64 | 186 | 0.1 % |
| lot 7 | 2 | 146 | 0.1 % |
| lot 3 | 2 | 38 | 0.0 % |

## Conditions, lot 1 (6 noms, avec le nombre d'usages)

`is_power_balance_in_range` 168, `has_power_balance_modifier` 85, `has_shine_effect_on_focus` 67, `any_other_country_with_original_tag_of` 36, `has_added_tension_amount` 35, `political_power_daily` 14

## Conditions, lot 4 (6 noms, avec le nombre d'usages)

`has_border_war_with` 30, `has_border_war` 17, `has_deployed_air_force_size` 16, `num_divisions_in_states` 3, `has_nationality` 3, `has_casualties_war_support` 1

## Conditions, lot 5 (2 noms, avec le nombre d'usages)

`num_planes_stationed_in_regions` 2, `has_bombing_war_support` 1

## Conditions, lot 7 (4 noms, avec le nombre d'usages)

`distance_to` 50, `ships_in_area` 19, `ships_in_state_ports` 13, `has_convoys_war_support` 1

## Conditions, lot 8 (4 noms, avec le nombre d'usages)

`any_collection_element` 64, `compare_autonomy_state` 31, `compare_autonomy_progress_ratio` 26, `any_war_score` 25

## Conditions, non interprété (90 noms, avec le nombre d'usages)

`average_stats` 48, `is_character_slot` 25, `any_state_of` 18, `is_power_balance_side_active` 18, `is_island_state` 15, `faction_influence_ratio` 13, `any_country_with_original_tag_of` 12, `is_leading_army` 12, `is_border_conflict` 12, `divisions_in_border_state` 10, `any_state_in` 8, `is_embargoed_by` 8, `is_ironman` 8, `has_ideology_group` 7, `core_compliance` 7, `has_active_resistance` 7, `casualties_inflicted_by` 7, `has_army_ledger` 7, `any_country_division` 7, `naval_strength_ratio` 6, `has_facility_specialization` 6, `any_country_of` 6, `has_any_power_balance` 6, `is_embargoing` 6, `any_of` 6, `has_unit_leader` 5, `ic_ratio` 5, `collection_size` 5, `has_core_occupation_modifier` 5, `original_research_slots` 4, `has_completed_faction_goal` 4, `has_truce_with` 4, `is_dynamic_country` 4, `NOR_aat` 4, `longest_war_length` 4, `has_border_war_between` 4, `is_fighting_in_strategic_region` 4, `opponent` 4, `casualties_k` 3, `steel` 3, `aluminium` 3, `oil` 3, `tungsten` 3, `chromium` 3, `is_assigned` 3, `has_navy_ledger` 3, `has_air_ledger` 3, `any_country_with_core` 3, `any_home_area_neighbor_country` 3, `non_damaged_building_level` 3, `FACTION_LEADER` 3, `amount_manpower_in_deployment_queue` 3, `war_length_with` 2, `can_declare_war_on` 2, `has_scientist_level` 2, `any_other_country_of` 2, `core_resistance` 2, `civilwar_target` 2, `has_railway_connection` 2, `any_war_participation` 2, `is_general_captured` 2, `pc_does_state_stack_demilitarized` 2, `operative_leader_mission` 2, `meta_trigger` 2, `is_leading_volunteer_group_with_original_country` 2, `is_leading_volunteer_group` 2, `has_operation_token` 2, `faction_manifest_fulfillment` 1, `is_special_project_being_researched` 1, `occupied_country_tag` 1, `days_since_last_strategic_bombing` 1, `faction_influence_rank` 1, `has_license` 1, `has_fuel` 1, `any_state_division` 1, `all_subject_countries` 1, `num_occupied_states` 1, `any_owned_State` 1, `has_template_majority_unit` 1, `num_nukes_being_dropped` 1, `is_leading_army_in_province` 1, `can_be_captured` 1, `is_in_state` 1, `is_exiled_leader` 1, `convoy_threat` 1, `all_claimant` 1, `power_balance_weekly_change` 1, `owns_any_state_of` 1, `has_volunteers` 1, `is_preparing_operation` 1

## Effets, lot 1 (7 noms, avec le nombre d'usages)

`add_faction_influence_ratio` 53, `add_relation_rule_override` 44, `add_faction_initiative` 42, `set_truce` 26, `add_faction_goal_slot` 16, `add_faction_goal` 13, `set_faction_manifest` 11

## Effets, lot 3 (2 noms, avec le nombre d'usages)

`add_daily_mastery` 25, `random_scientist` 13

## Effets, lot 4 (26 noms, avec le nombre d'usages)

`start_civil_war` 287, `add_ace` 65, `delete_unit` 65, `add_units_to_division_template` 55, `transfer_units_fraction` 55, `construct_building_in_random_province` 41, `teleport_armies` 36, `set_division_template_cap` 33, `delete_units` 27, `set_division_template_lock` 26, `add_civil_war_target` 24, `start_border_war` 23, `add_province_modifier` 21, `set_political_party` 20, `change_tag_from` 19, `cancel_border_war` 16, `set_border_war` 15, `start_resistance` 13, `country_lock_all_division_template` 12, `set_victory_points` 10, `character` 9, `damage_units` 7, `set_border_war_data` 4, `cancel_resistance` 1, `set_province_controller` 1, `force_disable_resistance` 1

## Effets, lot 7 (2 noms, avec le nombre d'usages)

`transfer_ship` 136, `transfer_navy` 10

## Effets, lot 8 (11 noms, avec le nombre d'usages)

`add_autonomy_score` 125, `send_equipment` 81, `add_autonomy_ratio` 65, `add_contested_owner` 52, `inherit_technology` 40, `send_embargo` 38, `release_autonomy` 35, `release_puppet_on_controlled` 13, `start_peace_conference` 10, `set_occupation_law` 3, `every_collection_element` 2

## Effets, non interprété (64 noms, avec le nombre d'usages)

`remove_decision_on_cooldown` 11, `add_random_trait` 9, `every_country_division` 9, `create_railway_gun` 9, `get_highest_scored_country` 9, `force_enable_resistance` 8, `every_faction_member` 7, `set_occupation_law_where_available` 7, `random_country_division` 6, `recall_volunteers_from` 6, `finalize_border_war` 6, `visible_when_empty` 5, `add_maneuver` 5, `remove_province_modifier` 5, `add_scientist_xp` 4, `unlock_tactic` 4, `set_division_force_allow_recruiting` 4, `teleport_railway_guns_to_deploy_province` 4, `originaL_tag_to_check` 3, `generate_scientist_character` 3, `remove_ideas_with_trait` 3, `capture_by` 3, `add_nationality` 3, `mio:BRA_bernadini_organization` 2, `reserve_dynamic_country` 2, `clear_division_template_cap` 2, `hold_election` 2, `add_scientist_level` 2, `add_state_modifier` 2, `mio:PER_tehran_armor_organization` 2, `break_embargo` 2, `add_mines` 2, `custom_Effect_tooltip` 2, `From.From` 2, `force_operative_leader_into_hiding` 2, `set_faction_military_unlocked` 1, `mio:AST_curtiss-wright_organization` 1, `mio:AST_vickers-ruwolt_organization` 1, `mio:CHL_willys_famae_corvo_organization` 1, `remove_relation_rule_override` 1, `mio:GER_MAN_organization` 1, `mio:HUN_henschel_organization` 1, `mio:HUN_fiat_tankettes_organization` 1, `mio:HUN_mavag_assault_guns_organization` 1, `mio:HUN_hti_turan_organization` 1, `sp:sp_land_flamethrower_tank` 1, `PAR_jose_felix_estigarribia` 1, `SOV_Vasily_Kuznetsov` 1, `recall_attache` 1, `set_state_province_controller` 1, `end_exile` 1, `scoped_play_song` 1, `sp:sp_nuclear_bomb` 1, `add_faction_influence_score` 1, `change_division_template` 1, `mio:AFG_tanks_organization` 1, `add_days_remove` 1, `From` 1, `Root` 1, `LOG` 1, `print_variables` 1, `every_state_division` 1, `career_profile_step_missiolini` 1, `find_highest_in_array` 1
