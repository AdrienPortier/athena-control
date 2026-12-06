# Stratégies de l'Allemagne : ce qui est possible, impossible, non évalué

Écrit par `python -m hoi.strategies` (module `hoi/strategies.py`) à partir des fichiers du jeu 1.20.1.0 et du monde de
départ de `hoi.setup.new_world()`. **Aucune partie simulée** : des `check` de `hoi/script.py` sur l'état du 1er janvier 1936,
avec la date fixée tour à tour à 1936-01-01, 1937-01-01, 1938-01-01, 1938-09-01, 1939-01-01, 1939-09-01, 1940-06-01, 1941-06-01, 1943-01-01, et les prérequis du focus supposés faits.

## 1. Règle de verdict

- **impossible** : seulement une condition lue ET évaluée que rien ne change (`has_dlc`, `has_game_rule`), un prérequis
  introuvable, une exclusivité `mutually_exclusive`, un focus absent des fichiers.
- **possible** : prérequis atteignables et `available` évaluée vraie à une des dates, état de départ et prérequis supposés faits.
- **non évalué** : une condition est fausse au départ mais peut changer (effectifs, contrôle d'un État, guerre, gouvernement,
  choix d'une IA, événement). Les conditions en cause sont citées. **Aucun rejet** n'est fondé sur elles.

Catalogue : 110 nœuds (dont 21 guerres, 10 alliés), 13 squelettes. Verdicts des nœuds : 49 possibles, 1 impossibles, 60 non évalués.

## 2. Nœuds : focus, décisions, événements

| Nœud | Genre | Focus (préfixe GER_ omis) | Décisions | Événements | Verdict | Cause |
|---|---|---|---|---|---|---|
| `eco_croissance` Croissance économique (fin des bons MEFO) | economie | prioritize_economic_growth, currency_reforms, lower_taxes, abolish_price_controls | GER_cancel_mefos, GER_mefo_bills_mission |  | **possible** | available vrai le 1936-01-01 |
| `eco_plan_quatre_ans` Plan de quatre ans, autarcie | economie | the_four_year_plan, autarky_efforts | GER_mefo_bills_mission, GER_guns_before_butter |  | **possible** | available vrai le 1936-01-01 |
| `eco_reichswerke` Reichswerke, industries étrangères | economie | the_four_year_plan, autarky_efforts, establish_the_reichswerke, seize_foreign_industries |  |  | **non évalué** | GER_seize_foreign_industries : available faux : any_controlled_state = { NOT = { is_core_of = ROOT } is_fully_controlled_by = ROOT OR = { steel > 24 aluminium > 19 oil > 14 tungsten > 9 chromium > 9 } } |
| `eco_synthetique` Carburant synthétique (houille, Buna, Hoesch) | economie | the_four_year_plan, autarky_efforts, coal_liquefaction, subsidize_hoesch_benzin, establish_buna_werke | GER_ersatz_material |  | **non évalué** | GER_establish_buna_werke : available faux : has_tech = rubber_processing; GER_subsidize_hoesch_benzin : available faux : has_tech = oil_processing |
| `eco_autarcie` Autarcie atteinte | economie | the_four_year_plan, autarky_efforts, seize_foreign_industries, coal_liquefaction, subsidize_hoesch_benzin, establish_buna_werke, autarky_achieved |  |  | **non évalué** | GER_establish_buna_werke : available faux : has_tech = rubber_processing; GER_seize_foreign_industries : available faux : any_controlled_state = { NOT = { is_core_of = ROOT } is_fully_controlled_by = ROOT OR = { steel > 24 aluminium > 19 oil > 14 tungsten > 9  |
| `eco_rearmement` Réarmement accéléré jusqu'à la planification centrale | economie | the_four_year_plan, accelerate_the_rearmament_program, concentrated_armament_program, establish_production_targets, zentrale_planung |  |  | **non évalué** | GER_zentrale_planung : available faux : has_war_with_major = yes |
| `eco_guerre_totale` Guerre totale | economie | the_four_year_plan, accelerate_the_rearmament_program, concentrated_armament_program, establish_production_targets, zentrale_planung, create_rustungsstab, armament_rationalization, totaler_krieg |  |  | **non évalué** | GER_totaler_krieg : available faux : has_war_with_major = yes ; available faux : OR = { has_war_support > 0.89 surrender_progress > 0 } ; available faux : any_enemy_country = { ic_ratio = { tag = ROOT ratio > 0.5 } }; GER_zentrale_planung : available faux : ha |
| `eco_industrie_croissance` Miracle économique puis production de guerre (branche croissance) | economie | prioritize_economic_growth, currency_reforms, lower_taxes, abolish_price_controls, housing_developments, industrial_expansion, invest_in_vereinigte_stahlwerke, workers_rights, agricultural_reforms, wirtschaftswunder, mas |  |  | **non évalué** | GER_agricultural_reforms : available faux : has_tech = advanced_machine_tools; GER_build_defense_industry : available faux : OR = { has_war = yes threat > 0.3 }; GER_invest_in_vereinigte_stahlwerke : available faux : 42 = { is_fully_controlled_by = ROOT is_dem |
| `eco_autobahn` Autobahn, KdF, Rur | economie | prioritize_economic_growth, currency_reforms, lower_taxes, abolish_price_controls, construct_the_reichsautobahn, kdf_wagen_factories |  |  | **possible** | available vrai le 1936-01-01 |
| `eco_todt` Organisation Todt autonome | economie | remilitarize_the_rhineland, fuhrerprinzip, ascension_of_todt, form_organization_todt, autonomous_organization_todt |  |  | **non évalué** | GER_autonomous_organization_todt : available faux : if = { limit = { has_country_flag = GER_autonomous_organization_todt_in_progress_flag } set_temp_variable = { temp_focus_days = 20 } multiply_temp_variable = { ; GER_form_organization_todt : available faux :  |
| `eco_speer` Plénipotentiaire à l'armement (Speer) | economie | remilitarize_the_rhineland, fuhrerprinzip, ascension_of_speer, employ_philipp_holzmann, plenipotentiary_of_armaments |  |  | **non évalué** | GER_employ_philipp_holzmann : available faux : if = { limit = { has_country_flag = GER_employ_philipp_holzmann_in_progress_flag } set_temp_variable = { temp_focus_days = 20 } multiply_temp_variable = { temp_; GER_plenipotentiary_of_armaments : available faux : |
| `eco_goering` Plénipotentiaire du plan de quatre ans (Göring) | economie | remilitarize_the_rhineland, fuhrerprinzip, ascension_of_goring, prioritize_the_four_year_plan, plenipotentiary_of_the_four_year_plan |  |  | **non évalué** | GER_ascension_of_goring : available faux : has_completed_focus = GER_the_four_year_plan; GER_plenipotentiary_of_the_four_year_plan : available faux : if = { limit = { has_country_flag = GER_plenipotentiary_of_the_four_year_plan_in_progress_flag } set_temp_vari |
| `eco_successeur` Succession du Führer : un successeur fort | politique | remilitarize_the_rhineland, fuhrerprinzip, ascension_of_todt, form_organization_todt, autonomous_organization_todt, wunderwaffe, ascension_of_goebbels, ministry_of_public_enlightenment, fund_the_film_department, propagan |  |  | **non évalué** | GER_a_strong_successor : available faux : custom_trigger_tooltip = { count_triggers = { amount = 3 AND = { has_completed_focus = GER_wunderwaffe OR = { check_variable = { GER_ascended_advisor_1 = 1 } ch; GER_autonomous_organization_todt : available faux : if = |
| `arm_tradition_prussienne` Doctrine : héritage prussien | armee | develop_modern_maneuver_warfare, the_prussian_legacy |  |  | **possible** | available vrai le 1936-01-01 |
| `arm_panzer` Doctrine : nouvelle doctrine blindée | armee | develop_modern_maneuver_warfare, adopt_new_panzer_doctrine, panzer_troops_school, advanced_panzer_research |  |  | **non évalué** | GER_advanced_panzer_research : available faux : has_tech = radio |
| `arm_logistique` Armée : système logistique | armee | develop_modern_maneuver_warfare, the_prussian_legacy, instill_auftragstaktik, panzergrenadier, improve_the_logistics_system |  |  | **non évalué** | GER_improve_the_logistics_system : available faux : has_war = yes |
| `arm_vaterland` Armée : défense de la patrie (Westwall) | armee | develop_modern_maneuver_warfare, the_prussian_legacy, instill_auftragstaktik, panzergrenadier, defend_the_vaterland | GER_construct_the_westwall |  | **non évalué** | GER_defend_the_vaterland : available faux : has_war = yes |
| `arm_reorganisation` Wehrmacht réorganisée (chef d'état-major) | armee | remilitarize_the_rhineland, reorganize_the_wehrmacht |  |  | **possible** | available vrai le 1936-01-01 |
| `arm_neurath` Prudence de von Neurath puis préparatifs de guerre | armee | remilitarize_the_rhineland, heed_von_neuraths_concerns, war_preparations |  |  | **possible** | available vrai le 1936-01-01 |
| `arm_officiers_indoctrines` Corps d'officiers : indoctrinement | armee | remilitarize_the_rhineland, bribe_senior_officers, army_indoctrination |  |  | **possible** | available vrai le 1936-01-01 |
| `arm_officiers_autonomes` Corps d'officiers : autonomie des écoles de guerre | armee | remilitarize_the_rhineland, bribe_senior_officers, autonomy_in_the_kriegsschulen |  |  | **possible** | available vrai le 1936-01-01 |
| `air_stukas` Luftwaffe : bombardiers en piqué | armee | expanding_the_luftwaffe, aeronautical_research_institute, dive_bombers |  |  | **possible** | available vrai le 1936-01-01 |
| `air_tactique` Luftwaffe : bombardiers tactiques | armee | expanding_the_luftwaffe, aeronautical_research_institute, tactical_bombers |  |  | **possible** | available vrai le 1936-01-01 |
| `air_ural` Luftwaffe : programme Uralbomber | armee | expanding_the_luftwaffe, aeronautical_research_institute, uralbomber_program |  |  | **possible** | available vrai le 1936-01-01 |
| `air_chasse` Luftwaffe : chasse et défense du Reich | armee | expanding_the_luftwaffe, form_the_jagdwaffe, reorganize_the_luftwaffe, develop_the_knickebein, defense_of_the_reich |  |  | **non évalué** | GER_develop_the_knickebein : available faux : has_tech = improved_radio; GER_defense_of_the_reich : available faux : has_war_with_major = yes; GER_reorganize_the_luftwaffe : available faux : GER_hermann_goring = { is_air_chief = no } |
| `air_parachutistes` Parachutistes | armee | expanding_the_luftwaffe, fallschirmjager |  |  | **possible** | available vrai le 1936-01-01 |
| `mer_plan_z` Marine : plan Z, flotte de haute mer | armee | strengthen_the_kriegsmarine, plan_z, expand_kriegsmarinewerft, high_seas_fleet | GER_plan_z |  | **possible** | available vrai le 1936-01-01 |
| `mer_corsaires` Marine : cuirassés corsaires | armee | strengthen_the_kriegsmarine, trade_interdiction, cruiser_warfare, panzerschiff_raiders |  |  | **possible** | available vrai le 1936-01-01 |
| `mer_sous_marins` Marine : guerre sous-marine | armee | strengthen_the_kriegsmarine, trade_interdiction, wolfpack_tactics, u_boat_efforts |  |  | **non évalué** | GER_wolfpack_tactics : available faux : has_war = yes |
| `mer_domination_atlantique` Marine : bases et domination de l'Atlantique | armee | strengthen_the_kriegsmarine, re_establish_the_seekriegsleitung, atlantic_naval_bases, marinestosstrupp, atlantic_naval_dominance |  |  | **non évalué** | GER_atlantic_naval_bases : available faux : 14 = { state_is_fully_controlled_by_ROOT_or_subject = yes } ; available faux : 23 = { state_is_fully_controlled_by_ROOT_or_subject = yes } ; available faux : 19 = { state_is_fully_controlled_by_ROOT_or_subject = yes  |
| `mer_seeherrschaft` Marine : maîtrise des mers (flotte et guerre au commerce) | armee | strengthen_the_kriegsmarine, expand_kriegsmarinewerft, plan_z, high_seas_fleet, trade_interdiction, wolfpack_tactics, u_boat_efforts, unrestricted_convoy_raiding, seeherrschaft |  |  | **non évalué** | GER_wolfpack_tactics : available faux : has_war = yes |
| `esp_legion_condor` Légion Condor (guerre d'Espagne) | armee | remilitarize_the_rhineland, legion_condor |  |  | **non évalué** | GER_legion_condor : available faux : if = { limit = { has_dlc = La Resistance } SPA = { has_volunteers_amount_from = { tag = ROOT count > 1 } } } |
| `pol_historique` Voie historique : remilitariser la Rhénanie | politique | remilitarize_the_rhineland |  | germany.60 | **possible** | available vrai le 1936-01-01 |
| `pol_ancienne_opposition` Ancienne branche d'opposition à Hitler (oppose_hitler) | politique | oppose_hitler, secure_the_new_state |  |  | **impossible** | GER_oppose_hitler caché : NOT = { has_dlc = Gotterdammerung } |
| `pol_monarchie_kaiserreich` Kaiserreich restauré (branche monarchiste) | politique | oppose_hitler_ww, tend_to_the_future_of_germany, monarchist_sentiment, revive_the_kaiserreich_ww, return_of_the_kaiser_ww |  | wuw_GER_civil_war.7 | **non évalué** | GER_return_of_the_kaiser_ww : available faux : has_government = neutrality; GER_revive_the_kaiserreich_ww : available faux : has_government = neutrality ; available faux : neutrality > 0.4 |
| `pol_dictature_militaire` Dictature militaire (branche monarchiste) | politique | oppose_hitler_ww, tend_to_the_future_of_germany, monarchist_sentiment, revive_the_kaiserreich_ww, military_dictatorship |  |  | **non évalué** | GER_military_dictatorship : available faux : has_government = neutrality; GER_revive_the_kaiserreich_ww : available faux : has_government = neutrality ; available faux : neutrality > 0.4 |
| `pol_democratie` Compromis monarchique et élections libres (branche démocratique) | politique | oppose_hitler_ww, tend_to_the_future_of_germany, monarchist_sentiment, the_monarchy_compromise_ww, re_establish_free_elections_ww |  |  | **non évalué** | GER_re_establish_free_elections_ww : available faux : NOT = { OR = { has_government = communism has_government = fascism } }; GER_the_monarchy_compromise_ww : available faux : OR = { has_government = democratic democratic > 0.4 } |
| `pol_communiste` Révolution prolétarienne (branche communiste) | politique | oppose_hitler_ww, tend_to_the_future_of_germany, start_the_proletarian_revolution, the_peoples_victory |  |  | **non évalué** | GER_the_peoples_victory : available faux : communism > 0.5 |
| `pol_communiste_dictature` Dictature du prolétariat (exclusive de la Ligue spartakiste) | politique | oppose_hitler_ww, tend_to_the_future_of_germany, start_the_proletarian_revolution, the_peoples_victory, proletarian_dictatorship |  |  | **non évalué** | GER_the_peoples_victory : available faux : communism > 0.5 |
| `dip_anschluss` Anschluss de l'Autriche | diplomatie | remilitarize_the_rhineland, reorganize_the_wehrmacht, anschluss | GER_sway_the_austrians_decision | germany.28, AUS_political_events.77 | **possible** | available vrai le 1936-01-01 |
| `dip_anschluss_neurath` Anschluss par la voie Neurath | diplomatie | remilitarize_the_rhineland, heed_von_neuraths_concerns, anschluss |  |  | **possible** | available vrai le 1936-01-01 |
| `dip_liechtenstein` Coup d'État au Liechtenstein | diplomatie | remilitarize_the_rhineland, reorganize_the_wehrmacht, anschluss, support_a_coup_in_liechtenstein |  |  | **non évalué** | GER_support_a_coup_in_liechtenstein : available faux : AUS = { all_core_state = { is_owned_and_controlled_by = ROOT } } ; available faux : has_full_control_of_state = 848 |
| `dip_sudetes` Exiger les Sudètes | diplomatie | remilitarize_the_rhineland, reorganize_the_wehrmacht, anschluss, demand_sudetenland |  | germany.40, germany.122 | **non évalué** | GER_demand_sudetenland : available faux : has_army_manpower = { size > 724999 } |
| `dip_tcheco_amitie` Voie de l'amitié avec la Tchécoslovaquie | diplomatie | remilitarize_the_rhineland, heed_von_neuraths_concerns, war_preparations, befriend_czechoslovakia, integrate_czechoslovakia |  | wuw_GER_diplomacy.10, wuw_GER_diplomacy.117 | **non évalué** | GER_befriend_czechoslovakia : available faux : has_army_manpower = { size > 749999 }; GER_integrate_czechoslovakia : available faux : CZE = { OR = { has_government = fascism fascism > 0.5 } OR = { is_in_faction = no is_in_faction_with = ROOT } OR = { is_subjec |
| `dip_vienne` Premier arbitrage de Vienne (Hongrie) | diplomatie | remilitarize_the_rhineland, reorganize_the_wehrmacht, anschluss, demand_sudetenland, first_vienna_award |  | germany.51 | **non évalué** | GER_first_vienna_award : available faux : OR = { owns_state = 69 owns_state = 972 }; GER_demand_sudetenland : available faux : has_army_manpower = { size > 724999 } |
| `dip_fin_tchecoslovaquie` Sort de la Tchécoslovaquie | diplomatie | remilitarize_the_rhineland, reorganize_the_wehrmacht, anschluss, demand_sudetenland, first_vienna_award, fate_of_czechoslovakia | GER_dismantle_czechoslovakian_forts | germany.53, germany.55 | **non évalué** | GER_first_vienna_award : available faux : OR = { owns_state = 69 owns_state = 972 }; GER_demand_sudetenland : available faux : has_army_manpower = { size > 724999 }; GER_fate_of_czechoslovakia : available faux : has_army_manpower = { size > 749999 } |
| `dip_memel` Revendications à l'est : Memel, Dantzig | diplomatie | remilitarize_the_rhineland, reorganize_the_wehrmacht, anschluss, reassert_eastern_claims |  | baltic.4 | **possible** | available vrai le 1936-01-01 |
| `dip_baltes_revendications` Revendications sur les États baltes | diplomatie | remilitarize_the_rhineland, reorganize_the_wehrmacht, anschluss, reassert_eastern_claims, expand_claims_in_baltic |  |  | **possible** | available vrai le 1936-01-01 |
| `dip_baltes_influence` Influence sur les États baltes | diplomatie | remilitarize_the_rhineland, reorganize_the_wehrmacht, anschluss, reassert_eastern_claims, influence_the_baltics | GER_influence_baltics_decision, GER_invite_to_faction_decision |  | **possible** | available vrai le 1936-01-01 |
| `dip_dantzig_diplomatie` Dantzig contre la Slovaquie (sans guerre) | diplomatie | remilitarize_the_rhineland, reorganize_the_wehrmacht, anschluss, demand_sudetenland, first_vienna_award, fate_of_czechoslovakia, danzig_for_slovakia |  | germany.80, germany.81, germany.82 | **non évalué** | GER_first_vienna_award : available faux : OR = { owns_state = 69 owns_state = 972 }; GER_danzig_for_slovakia : available faux : OR = { SLO = { exists = yes is_in_faction_with = GER } owns_state = 70 } ; available faux : IF = { limit = { NOT = { has_completed_f |
| `dip_pacte_molotov` Pacte Molotov-Ribbentrop | diplomatie | remilitarize_the_rhineland, reorganize_the_wehrmacht, molotov_ribbentrop_pact |  | germany.11, germany.13 | **non évalué** | GER_molotov_ribbentrop_pact : available faux : if = { limit = { ROOT = { is_ai = yes } NOT = { has_completed_focus = GER_demand_sudetenland } CZE = { has_capitulated = no OR = { is_in_faction_with = POL PREV |
| `dip_traite_urss` Traité avec l'URSS (échanges et technologie) | diplomatie | remilitarize_the_rhineland, reorganize_the_wehrmacht, molotov_ribbentrop_pact, treaty_with_the_ussr |  | germany.75, germany.76 | **non évalué** | GER_molotov_ribbentrop_pact : available faux : if = { limit = { ROOT = { is_ai = yes } NOT = { has_completed_focus = GER_demand_sudetenland } CZE = { has_capitulated = no OR = { is_in_faction_with = POL PREV |
| `dip_alliance_urss` Alliance avec l'URSS | diplomatie | remilitarize_the_rhineland, reorganize_the_wehrmacht, molotov_ribbentrop_pact, treaty_with_the_ussr, alliance_with_the_ussr |  | germany.89 | **non évalué** | GER_molotov_ribbentrop_pact : available faux : if = { limit = { ROOT = { is_ai = yes } NOT = { has_completed_focus = GER_demand_sudetenland } CZE = { has_capitulated = no OR = { is_in_faction_with = POL PREV |
| `dip_anti_komintern` Pacte anti-Komintern | diplomatie | remilitarize_the_rhineland, anti_comintern_pact |  | germany.5 | **possible** | available vrai le 1936-01-01 |
| `dip_pacte_anti_sovietique` Pacte anti-soviétique, soutien à la Finlande | diplomatie | remilitarize_the_rhineland, anti_comintern_pact, anti_soviet_pact, support_finland |  |  | **non évalué** | GER_support_finland : available faux : FIN = { exists = yes has_war_with = SOV }; GER_anti_soviet_pact : available faux : has_army_manpower = { size > 849999 } ; available faux : SOU = { has_government = communism } |
| `dip_axe_rome_berlin` Axe Rome-Berlin | diplomatie | remilitarize_the_rhineland, reorganize_the_wehrmacht, anschluss, demand_sudetenland, first_vienna_award, fate_of_czechoslovakia, form_rome_berlin_axis |  | generic.5 | **non évalué** | GER_first_vienna_award : available faux : OR = { owns_state = 69 owns_state = 972 }; GER_demand_sudetenland : available faux : has_army_manpower = { size > 724999 }; GER_fate_of_czechoslovakia : available faux : has_army_manpower = { size > 749999 } |
| `dip_roumanie` Soumettre l'économie roumaine | diplomatie | remilitarize_the_rhineland, reorganize_the_wehrmacht, anschluss, demand_sudetenland, first_vienna_award, fate_of_czechoslovakia, subjugate_romanian_economy |  | wuw_GER_diplomacy.111, BA_romania_german_four_year_plan.41, BA_romania_german_four_year_plan.102 | **non évalué** | GER_first_vienna_award : available faux : OR = { owns_state = 69 owns_state = 972 }; GER_subjugate_romanian_economy : available faux : ROM = { fascism > 0.35 has_full_control_of_state = 46 NOT = { has_war_with = ROOT } OR = { is_in_faction = no is_in_faction_w |
| `dip_japon` Amitié avec le Japon (pacte de non-agression) | diplomatie | remilitarize_the_rhineland, anti_comintern_pact, befriend_japan |  | wuw_GER_diplomacy.90 | **possible** | available vrai le 1936-01-01 |
| `dip_chine` Amitié avec la Chine | diplomatie | remilitarize_the_rhineland, anti_comintern_pact, befriend_china |  |  | **possible** | available vrai le 1936-01-01 |
| `dip_afrique` Colonies africaines, Mittelafrika | diplomatie | remilitarize_the_rhineland, anti_comintern_pact, befriend_japan, reclaim_former_african_colonies, mittelafrika |  |  | **non évalué** | GER_mittelafrika : available faux : has_completed_focus = GER_uplift_the_rosenberg_office ; available faux : any_controlled_state = { is_on_continent = africa } |
| `dip_benelux_influence` Influence sur le Benelux (sans guerre) | diplomatie | remilitarize_the_rhineland, reorganize_the_wehrmacht, anschluss, demand_sudetenland, first_vienna_award, fate_of_czechoslovakia, influence_the_benelux | GER_influence_benelux_decision, GER_invite_to_faction_decision |  | **non évalué** | GER_first_vienna_award : available faux : OR = { owns_state = 69 owns_state = 972 }; GER_danzig_for_slovakia : available faux : OR = { SLO = { exists = yes is_in_faction_with = GER } owns_state = 70 } ; available faux : IF = { limit = { NOT = { has_completed_f |
| `dip_nordiques_influence` Société nordique (influence, sans guerre) | diplomatie | remilitarize_the_rhineland, reorganize_the_wehrmacht, anschluss, reassert_eastern_claims, influence_the_baltics, utilize_the_nordliche_gesellschaft | GER_influence_nordics_decision, GER_invite_to_faction_decision |  | **possible** | available vrai le 1936-01-01 |
| `dip_suisse_or` Or suisse (sans guerre) | diplomatie | remilitarize_the_rhineland, reorganize_the_wehrmacht, anschluss, demand_sudetenland, first_vienna_award, fate_of_czechoslovakia, around_maginot, war_with_france, the_swiss_gold |  |  | **non évalué** | GER_first_vienna_award : available faux : OR = { owns_state = 69 owns_state = 972 }; GER_danzig_for_slovakia : available faux : OR = { SLO = { exists = yes is_in_faction_with = GER } owns_state = 70 } ; available faux : IF = { limit = { NOT = { has_completed_f |
| `dip_espagne_alliance` Alliance avec l'Espagne | diplomatie | remilitarize_the_rhineland, reorganize_the_wehrmacht, anschluss, demand_sudetenland, first_vienna_award, fate_of_czechoslovakia, form_rome_berlin_axis, alliance_with_spain |  |  | **non évalué** | GER_alliance_with_spain : available faux : if = { limit = { has_dlc = La Resistance } SPA = { exists = yes NOT = { has_war_with = ROOT } has_civil_war = no is_subject = no is_in_faction = no } } ; available faux : FRA = { OR = { exists = no has_capitulated = y |
| `dip_portugal_alliance` Alliance avec le Portugal | diplomatie | remilitarize_the_rhineland, reorganize_the_wehrmacht, anschluss, demand_sudetenland, first_vienna_award, fate_of_czechoslovakia, form_rome_berlin_axis, alliance_with_spain, alliance_with_portugal |  |  | **non évalué** | GER_alliance_with_spain : available faux : if = { limit = { has_dlc = La Resistance } SPA = { exists = yes NOT = { has_war_with = ROOT } has_civil_war = no is_subject = no is_in_faction = no } } ; available faux : FRA = { OR = { exists = no has_capitulated = y |
| `dip_turquie_amitie` Amitié avec la Turquie (après guerre à l'est) | diplomatie | remilitarize_the_rhineland, anti_comintern_pact, war_with_the_ussr, befriend_turkey, influence_the_middle_east |  |  | **possible** | available vrai le 1936-01-01 |
| `mit_mitteleuropa` Mitteleuropa : Realpolitik | politique | oppose_hitler_ww, tend_to_the_future_of_germany, monarchist_sentiment, revive_the_kaiserreich_ww, return_of_the_kaiser_ww, realpolitik, mitteleuropa |  |  | **non évalué** | GER_return_of_the_kaiser_ww : available faux : has_government = neutrality; GER_revive_the_kaiserreich_ww : available faux : has_government = neutrality ; available faux : neutrality > 0.4 |
| `mit_autriche_guerre` Mitteleuropa : la question autrichienne | politique | oppose_hitler_ww, tend_to_the_future_of_germany, monarchist_sentiment, revive_the_kaiserreich_ww, return_of_the_kaiser_ww, realpolitik, mitteleuropa, the_austrian_question | GER_sway_the_austrians_decision |  | **non évalué** | GER_return_of_the_kaiser_ww : available faux : has_government = neutrality; GER_revive_the_kaiserreich_ww : available faux : has_government = neutrality ; available faux : neutrality > 0.4; GER_the_austrian_question : available faux : AUS = { OR = { is_in_fact |
| `mit_tchecoslovaquie_partage` Mitteleuropa : partager la Tchécoslovaquie | politique | oppose_hitler_ww, tend_to_the_future_of_germany, monarchist_sentiment, revive_the_kaiserreich_ww, return_of_the_kaiser_ww, realpolitik, mitteleuropa, the_austrian_question, carve_up_czechoslovakia |  |  | **non évalué** | GER_return_of_the_kaiser_ww : available faux : has_government = neutrality; GER_revive_the_kaiserreich_ww : available faux : has_government = neutrality ; available faux : neutrality > 0.4; GER_carve_up_czechoslovakia : available faux : OR = { AND = { is_in_fa |
| `mit_tchecoslovaquie_alignee` Mitteleuropa : aligner la Tchécoslovaquie | politique | oppose_hitler_ww, tend_to_the_future_of_germany, monarchist_sentiment, revive_the_kaiserreich_ww, return_of_the_kaiser_ww, realpolitik, mitteleuropa, the_austrian_question, align_czechoslovakia | GER_mitteleuropa_customs_union_decision |  | **non évalué** | GER_return_of_the_kaiser_ww : available faux : has_government = neutrality; GER_revive_the_kaiserreich_ww : available faux : has_government = neutrality ; available faux : neutrality > 0.4; GER_the_austrian_question : available faux : AUS = { OR = { is_in_fact |
| `mit_est` Mitteleuropa : front de l'est, Brest-Litovsk | politique | oppose_hitler_ww, tend_to_the_future_of_germany, monarchist_sentiment, revive_the_kaiserreich_ww, return_of_the_kaiser_ww, realpolitik, restore_the_brest_litovsk_borders, restore_eastern_imperial_possessions |  |  | **non évalué** | GER_return_of_the_kaiser_ww : available faux : has_government = neutrality; GER_revive_the_kaiserreich_ww : available faux : has_government = neutrality ; available faux : neutrality > 0.4; GER_restore_eastern_imperial_possessions : available faux : has_army_m |
| `mit_ouest` Mitteleuropa : rejeter Locarno, reprendre l'Alsace | politique | oppose_hitler_ww, tend_to_the_future_of_germany, monarchist_sentiment, revive_the_kaiserreich_ww, return_of_the_kaiser_ww, realpolitik, demand_the_return_of_southern_jutland, reject_the_locarno_treaty |  |  | **non évalué** | GER_return_of_the_kaiser_ww : available faux : has_government = neutrality; GER_revive_the_kaiserreich_ww : available faux : has_government = neutrality ; available faux : neutrality > 0.4; GER_reject_the_locarno_treaty : available faux : has_army_manpower = { |
| `mit_italie_conquete` Mitteleuropa : conquérir l'Italie | politique | oppose_hitler_ww, tend_to_the_future_of_germany, monarchist_sentiment, revive_the_kaiserreich_ww, return_of_the_kaiser_ww, realpolitik, mitteleuropa, the_austrian_question, carve_up_czechoslovakia, the_first_berlin_award |  |  | **non évalué** | GER_return_of_the_kaiser_ww : available faux : has_government = neutrality; GER_revive_the_kaiserreich_ww : available faux : has_government = neutrality ; available faux : neutrality > 0.4; GER_the_first_berlin_award : available faux : OR = { AND = { is_in_fac |
| `mit_weltpolitik` Mitteleuropa : Weltpolitik, course navale avec la Grande-Bretagne | politique | oppose_hitler_ww, tend_to_the_future_of_germany, monarchist_sentiment, weltpolitik, the_second_naval_race |  |  | **possible** | available vrai le 1936-01-01 |
| `mit_weltpolitik_entente` Weltpolitik : pacte de défense anglo-germanique | politique | oppose_hitler_ww, tend_to_the_future_of_germany, monarchist_sentiment, weltpolitik, accept_british_naval_dominance_ww, carve_up_congo, anglo_germanic_defense_pact |  |  | **non évalué** | GER_accept_british_naval_dominance_ww : available non évalué : has_added_tension_amount < 25; GER_anglo_germanic_defense_pact : available non évalué : has_added_tension_amount < 25; GER_carve_up_congo : available non évalué : has_added_tension_amount > 4 ; ava |
| `com_autriche` Libérer l'Autriche (branche communiste) | politique | oppose_hitler_ww, tend_to_the_future_of_germany, start_the_proletarian_revolution, the_peoples_victory, legacy_of_the_spartacus_league, social_ownership, liberate_austria |  |  | **non évalué** | GER_the_peoples_victory : available faux : communism > 0.5 |
| `com_italie` Libérer l'Italie (branche communiste) | politique | oppose_hitler_ww, tend_to_the_future_of_germany, start_the_proletarian_revolution, the_peoples_victory, legacy_of_the_spartacus_league, social_ownership, liberate_austria, liberate_italy |  |  | **non évalué** | GER_the_peoples_victory : available faux : communism > 0.5 |
| `com_traite_urss` Traité de Berlin avec l'URSS, défense commune | politique | oppose_hitler_ww, tend_to_the_future_of_germany, start_the_proletarian_revolution, the_peoples_victory, sign_the_second_treaty_of_berlin, defense_treaty_with_the_soviet |  |  | **non évalué** | GER_the_peoples_victory : available faux : communism > 0.5 |
| `com_europe_rouge` Europe rouge, fin de l'impérialisme | politique | oppose_hitler_ww, tend_to_the_future_of_germany, start_the_proletarian_revolution, the_peoples_victory, legacy_of_the_spartacus_league, social_ownership, liberate_austria, spark_the_flame_of_revolution, support_the_prole |  |  | **non évalué** | GER_the_peoples_victory : available faux : communism > 0.5 |
| `a_italie` Italie | allie | remilitarize_the_rhineland, reorganize_the_wehrmacht, anschluss, demand_sudetenland, first_vienna_award, fate_of_czechoslovakia, form_rome_berlin_axis |  |  | **non évalué** | GER_first_vienna_award : available faux : OR = { owns_state = 69 owns_state = 972 }; GER_demand_sudetenland : available faux : has_army_manpower = { size > 724999 }; GER_fate_of_czechoslovakia : available faux : has_army_manpower = { size > 749999 } |
| `a_japon` Japon | allie | remilitarize_the_rhineland, anti_comintern_pact, befriend_japan |  | wuw_GER_diplomacy.90 | **possible** | available vrai le 1936-01-01 |
| `a_hongrie` Hongrie | allie | remilitarize_the_rhineland, reorganize_the_wehrmacht, anschluss, demand_sudetenland, first_vienna_award | GER_exploit_the_gombos_treaty | germany.51 | **non évalué** | GER_first_vienna_award : available faux : OR = { owns_state = 69 owns_state = 972 }; GER_demand_sudetenland : available faux : has_army_manpower = { size > 724999 } |
| `a_roumanie` Roumanie | allie | remilitarize_the_rhineland, reorganize_the_wehrmacht, anschluss, demand_sudetenland, first_vienna_award, fate_of_czechoslovakia, subjugate_romanian_economy |  | wuw_GER_diplomacy.111 | **non évalué** | GER_first_vienna_award : available faux : OR = { owns_state = 69 owns_state = 972 }; GER_subjugate_romanian_economy : available faux : ROM = { fascism > 0.35 has_full_control_of_state = 46 NOT = { has_war_with = ROOT } OR = { is_in_faction = no is_in_faction_w |
| `a_bulgarie` Bulgarie | allie | remilitarize_the_rhineland | GER_invite_to_faction_decision |  | **possible** | available vrai le 1936-01-01 |
| `a_espagne` Espagne | allie | remilitarize_the_rhineland, reorganize_the_wehrmacht, anschluss, demand_sudetenland, first_vienna_award, fate_of_czechoslovakia, form_rome_berlin_axis, alliance_with_spain |  |  | **non évalué** | GER_alliance_with_spain : available faux : if = { limit = { has_dlc = La Resistance } SPA = { exists = yes NOT = { has_war_with = ROOT } has_civil_war = no is_subject = no is_in_faction = no } } ; available faux : FRA = { OR = { exists = no has_capitulated = y |
| `a_finlande` Finlande | allie | remilitarize_the_rhineland, reorganize_the_wehrmacht, anschluss, reassert_eastern_claims, danzig_or_war, operation_weserubung, secure_finland |  | wuw_GER_realpolitik.1 | **non évalué** | GER_operation_weserubung : available faux : 10 = { controller = { OR = { is_in_faction_with = ROOT original_tag = GER } } } ; available faux : 85 = { controller = { OR = { is_in_faction_with = ROOT original_tag = GER } } } ; available faux : OR = { has_war_wit |
| `a_yougoslavie` Yougoslavie | allie | remilitarize_the_rhineland, reorganize_the_wehrmacht, anschluss, demand_slovenia |  | britain.14 | **non évalué** | GER_demand_slovenia : available faux : controls_state = 4 ; available faux : controls_state = 152 ; available faux : has_army_manpower = { size > 749999 } |
| `a_turquie` Turquie | allie | remilitarize_the_rhineland, anti_comintern_pact, war_with_the_ussr, befriend_turkey |  |  | **possible** | available vrai le 1936-01-01 |
| `a_pologne_participation` Pologne alliée contre l'URSS | allie | remilitarize_the_rhineland, reorganize_the_wehrmacht, anschluss, demand_sudetenland, first_vienna_award, fate_of_czechoslovakia, danzig_for_slovakia, befriend_poland | GER_request_polish_war_participation | wtt_germany.65 | **non évalué** | GER_first_vienna_award : available faux : OR = { owns_state = 69 owns_state = 972 }; GER_danzig_for_slovakia : available faux : OR = { SLO = { exists = yes is_in_faction_with = GER } owns_state = 70 } ; available faux : IF = { limit = { NOT = { has_completed_f |

## 3. Guerres et moyens d'entrer en guerre

Moyens : *focus* (but de guerre créé par la récompense), *justification* (but `take_state`, `hoi.justify`), *événement*
(réponse d'une IA), *appel* (faction), *garantie* (stratégie d'IA lue). Le verdict d'une guerre est celui de son meilleur moyen.

| Guerre | Cible | Moyen | Via | Buts créés (lus dans la récompense) | Événements menant à un but | Verdict | Cause |
|---|---|---|---|---|---|---|---|
| `g_autriche` Annexion de l'Autriche | AUS | focus | focus GER_anschluss : annexion si l'Autriche cède, sinon but take_state_focus (lu) | take_state_focus->AUS | AUS_political_events.105, AUS_political_events.106, AUS_political_events.107, BBA_italy_interaction_ | possible | 1936-01-01 |
| `g_autriche`  | AUS | justification | décision de justification d'un but take_state contre l'Autriche |  |  | possible | 250 jours à tension nulle, 188 à tension 50 (hoi.justify) |
| `g_autriche`  | AUS | focus | branche monarchiste : GER_the_austrian_question (will_lead_to_war_with = AUS) |  | wuw_GER_realpolitik.36, wuw_GER_realpolitik.37, wuw_GER_realpolitik.38, wuw_GER_realpolitik.39, wuw_ | non évalué | GER_return_of_the_kaiser_ww : available faux : has_government = neutrality; GER_revive_the_kaiserreich_ww : available faux : has_government = neutrality ; available faux : neutrality > 0.4; GER_the_austrian_question : available fa |
| `g_tchecoslovaquie` Guerre contre la Tchécoslovaquie | CZE | focus | focus GER_integrate_czechoslovakia : but annex_everything si la Tchécoslovaquie refuse | annex_everything->CZE | wuw_GER_diplomacy.117, wuw_GER_diplomacy.118, wuw_GER_diplomacy.119 | non évalué | GER_befriend_czechoslovakia : available faux : has_army_manpower = { size > 749999 }; GER_integrate_czechoslovakia : available faux : CZE = { OR = { has_government = fascism fascism > 0.5 } OR = { is_in_faction = no is_in_faction_ |
| `g_tchecoslovaquie`  | CZE | focus | focus GER_demand_sudetenland puis GER_fate_of_czechoslovakia : refus de germany.53 / germany.122 | annex_everything->CZE | DOD_hungary.101, DOD_hungary.106, germany.54, germany.55, germany.56, germany.57, wuw_GER_diplomacy. | non évalué | GER_first_vienna_award : available faux : OR = { owns_state = 69 owns_state = 972 }; GER_demand_sudetenland : available faux : has_army_manpower = { size > 724999 }; GER_fate_of_czechoslovakia : available faux : has_army_manpower  |
| `g_tchecoslovaquie`  | CZE | justification | justification d'un but take_state contre la Tchécoslovaquie |  |  | possible | 250 jours à tension nulle, 188 à tension 50 (hoi.justify) |
| `g_pologne` Guerre contre la Pologne | POL | focus | danzig_or_war : événement germany.86, la Pologne cède (.a) ou refuse (.b) puis germany.88 |  | germany.86, germany.87, germany.88 | non évalué | GER_danzig_or_war : available faux : has_army_manpower = { size > 949999 } |
| `g_pologne`  | POL | evenement | danzig_for_slovakia : germany.80.b, la Pologne refuse, but take_state_focus sur Dantzig |  | germany.80, germany.81, germany.82 | non évalué | GER_first_vienna_award : available faux : OR = { owns_state = 69 owns_state = 972 }; GER_danzig_for_slovakia : available faux : OR = { SLO = { exists = yes is_in_faction_with = GER } owns_state = 70 } ; available faux : IF = { lim |
| `g_pologne`  | POL | justification | justification précoce d'un but take_state (250 jours à tension nulle) |  |  | possible | 250 jours à tension nulle, 188 à tension 50 (hoi.justify) |
| `g_pologne`  | POL | appel | la Pologne entre dans une guerre d'un allié (appel de faction) |  |  | non évalué | appel de faction : au départ la faction de GER compte ['GER'] |
| `g_pologne`  | POL | focus | branche monarchiste : GER_restore_eastern_imperial_possessions (will_lead_to_war_with = POL) |  | wuw_GER_realpolitik.17, wuw_GER_realpolitik.18, wuw_GER_realpolitik.19 | non évalué | GER_return_of_the_kaiser_ww : available faux : has_government = neutrality; GER_revive_the_kaiserreich_ww : available faux : has_government = neutrality ; available faux : neutrality > 0.4; GER_restore_eastern_imperial_possessions |
| `g_france` Guerre contre la France | FRA | focus | focus GER_war_with_france : but take_state_focus (état 28), prérequis around_maginot | take_state_focus->FRA |  | non évalué | GER_danzig_or_war : available faux : has_army_manpower = { size > 949999 } |
| `g_france`  | FRA | focus | focus GER_around_maginot : buts sur la Belgique, les Pays-Bas, le Luxembourg | take_state_focus->BEL, take_state_focus->HOL, take_state_focus->INS, take_state_focus->LUX | mtg_germany.1, mtg_germany.2, mtg_germany.3 | non évalué | GER_danzig_or_war : available faux : has_army_manpower = { size > 949999 } |
| `g_france`  | FRA | justification | justification d'un but take_state contre la France |  |  | possible | 250 jours à tension nulle, 188 à tension 50 (hoi.justify) |
| `g_france`  | FRA | appel | la France entre dans une guerre de la Pologne ou de la Tchécoslovaquie (garanties) |  |  | non évalué | appel de faction : au départ la faction de GER compte ['GER'] |
| `g_france`  | FRA | focus | branche monarchiste : GER_reject_the_locarno_treaty (will_lead_to_war_with = FRA) | take_claimed_state->PREV |  | non évalué | GER_return_of_the_kaiser_ww : available faux : has_government = neutrality; GER_revive_the_kaiserreich_ww : available faux : has_government = neutrality ; available faux : neutrality > 0.4; GER_reject_the_locarno_treaty : availabl |
| `g_benelux` Guerre contre Belgique, Pays-Bas, Luxembourg | BEL | focus | focus GER_around_maginot : create_wargoal take_state_focus sur BEL, HOL, LUX (lu) | take_state_focus->BEL, take_state_focus->HOL, take_state_focus->INS, take_state_focus->LUX | mtg_germany.1, mtg_germany.2, mtg_germany.3 | non évalué | GER_danzig_or_war : available faux : has_army_manpower = { size > 949999 } |
| `g_benelux`  | BEL | justification | justification d'un but take_state contre la Belgique |  |  | possible | 250 jours à tension nulle, 188 à tension 50 (hoi.justify) |
| `g_danemark_norvege` Guerre contre le Danemark et la Norvège | NOR | focus | focus GER_operation_weserubung : buts take_state_focus (états 37 et 110) | take_state_focus->DEN, take_state_focus->NOR |  | non évalué | GER_operation_weserubung : available faux : 10 = { controller = { OR = { is_in_faction_with = ROOT original_tag = GER } } } ; available faux : 85 = { controller = { OR = { is_in_faction_with = ROOT original_tag = GER } } } ; avail |
| `g_danemark_norvege`  | NOR | justification | justification d'un but take_state contre la Norvège |  |  | possible | 250 jours à tension nulle, 188 à tension 50 (hoi.justify) |
| `g_royaume_uni` Guerre contre le Royaume-Uni | ENG | garantie | garantie britannique de la Pologne : stratégie ENG_protect_poland_against_germany |  | britain.14 | non évalué | ENG_protect_poland_against_germany : enable = False au départ, True après GER_fate_of_czechoslovakia ; l'IA déclare ou non, non jouée |
| `g_royaume_uni`  | ENG | focus | GER_demand_slovenia : événement britain.14, le Royaume-Uni accepte ou rompt | annex_everything->YUG, take_claimed_state->PREV | britain.14, france.25, france.26, germany.93, germany.96, germany.97, italy.12, yugoslavia.3, yugosl | non évalué | GER_demand_slovenia : available faux : controls_state = 4 ; available faux : controls_state = 152 ; available faux : has_army_manpower = { size > 749999 } |
| `g_royaume_uni`  | ENG | justification | justification d'un but take_state contre le Royaume-Uni |  |  | possible | 250 jours à tension nulle, 188 à tension 50 (hoi.justify) |
| `g_royaume_uni`  | ENG | appel | le Royaume-Uni entre dans une guerre d'un pays qu'il garantit (Belgique, Pologne, ...) |  |  | non évalué | appel de faction : au départ la faction de GER compte ['GER'] |
| `g_invasion_royaume_uni` Débarquement en Grande-Bretagne | ENG | focus | focus GER_operation_sea_lion (available : en guerre avec ENG, 1 M d'hommes) |  |  | non évalué | GER_operation_sea_lion : available faux : has_war_with = ENG ; available faux : has_army_manpower = { size > 999999 } ; available faux : custom_trigger_tooltip = { check_variable = { num_equipment_in_armies_k@infantry_equipment >  |
| `g_urss` Guerre contre l'URSS | SOV | focus | focus GER_war_with_the_ussr : create_wargoal annex_everything, sans justification | annex_everything->PREV, annex_everything->SOV |  | possible | 1936-01-01 |
| `g_urss`  | SOV | justification | justification d'un but take_state contre l'URSS |  |  | possible | 250 jours à tension nulle, 188 à tension 50 (hoi.justify) |
| `g_urss`  | SOV | appel | l'URSS entre dans une guerre d'un allié ou d'un pays qu'elle garantit |  |  | non évalué | appel de faction : au départ la faction de GER compte ['GER'] |
| `g_urss`  | SOV | focus | branche monarchiste : GER_strike_eastward (will_lead_to_war_with = SOV) | annex_everything->SOV |  | non évalué | GER_return_of_the_kaiser_ww : available faux : has_government = neutrality; GER_memel_ultimatum : available faux : has_army_manpower = { size > 599999 }; GER_revive_the_kaiserreich_ww : available faux : has_government = neutrality |
| `g_italie` Guerre contre l'Italie | ITA | focus | focus GER_invade_italy : create_wargoal annex_everything | annex_everything->ITA |  | non évalué | GER_danzig_or_war : available faux : has_army_manpower = { size > 949999 }; GER_invade_italy : available faux : is_neighbor_of = ITA |
| `g_italie`  | ITA | justification | justification d'un but take_state contre l'Italie |  |  | possible | 62 jours à tension nulle, 47 à tension 50 (hoi.justify) |
| `g_italie`  | ITA | focus | branche communiste : GER_liberate_italy (will_lead_to_war_with = ITA) | puppet_wargoal_focus->ITA |  | non évalué | GER_the_peoples_victory : available faux : communism > 0.5 |
| `g_espagne` Guerre contre l'Espagne | SPR | focus | focus GER_operation_felix : but sur l'Espagne | puppet_wargoal_focus->PREV | wuw_GER_diplomacy.114, wuw_GER_diplomacy.115, wuw_GER_diplomacy.116 | non évalué | GER_first_vienna_award : available faux : OR = { owns_state = 69 owns_state = 972 }; GER_demand_sudetenland : available faux : has_army_manpower = { size > 724999 }; GER_fate_of_czechoslovakia : available faux : has_army_manpower  |
| `g_espagne`  | SPR | justification | justification d'un but take_state |  |  | possible | 250 jours à tension nulle, 188 à tension 50 (hoi.justify) |
| `g_portugal` Guerre contre le Portugal | POR | focus | focus GER_operation_isabella | annex_everything->POR, puppet_wargoal_focus->POR | wuw_GER_diplomacy.114, wuw_GER_diplomacy.115, wuw_GER_diplomacy.116 | non évalué | GER_first_vienna_award : available faux : OR = { owns_state = 69 owns_state = 972 }; GER_demand_sudetenland : available faux : has_army_manpower = { size > 724999 }; GER_fate_of_czechoslovakia : available faux : has_army_manpower  |
| `g_portugal`  | POR | justification | justification d'un but take_state |  |  | possible | 250 jours à tension nulle, 188 à tension 50 (hoi.justify) |
| `g_yougoslavie` Guerre contre la Yougoslavie | YUG | focus | focus GER_fate_of_yugoslavia (chaîne demand_slovenia) |  | germany.111, germany.98, yugoslavia.7, yugoslavia.8, yugoslavia.9 | non évalué | GER_first_ljubljana_award : available faux : OR = { AND = { country_exists = YUG NOT = { has_war_with = YUG } OR = { owns_state = 102 102 = { owner = { is_subject_of = YUG } } owns_state = 853 853 = { owne; GER_demand_slovenia : a |
| `g_yougoslavie`  | YUG | justification | justification d'un but take_state |  |  | possible | 250 jours à tension nulle, 188 à tension 50 (hoi.justify) |
| `g_grece` Guerre contre la Grèce | GRE | focus | focus GER_war_with_greece (available : seulement si la Grèce est déjà en guerre) | annex_everything->GRE |  | non évalué | GER_first_ljubljana_award : available faux : OR = { AND = { country_exists = YUG NOT = { has_war_with = YUG } OR = { owns_state = 102 102 = { owner = { is_subject_of = YUG } } owns_state = 853 853 = { owne; GER_demand_slovenia : a |
| `g_grece`  | GRE | justification | justification d'un but take_state |  |  | possible | 250 jours à tension nulle, 188 à tension 50 (hoi.justify) |
| `g_finlande` Guerre ou alliance avec la Finlande | FIN | focus | focus GER_secure_finland : but annex_everything si la Finlande refuse | annex_everything->FIN | wuw_GER_realpolitik.1, wuw_GER_realpolitik.2, wuw_GER_realpolitik.3 | non évalué | GER_operation_weserubung : available faux : 10 = { controller = { OR = { is_in_faction_with = ROOT original_tag = GER } } } ; available faux : 85 = { controller = { OR = { is_in_faction_with = ROOT original_tag = GER } } } ; avail |
| `g_finlande`  | FIN | justification | justification d'un but take_state |  |  | possible | 250 jours à tension nulle, 188 à tension 50 (hoi.justify) |
| `g_suede` Pression sur la Suède | SWE | focus | focus GER_demands_to_sweden | take_state_focus->SWE | AAT_germany.1, AAT_germany.2 | non évalué | GER_operation_weserubung : available faux : 10 = { controller = { OR = { is_in_faction_with = ROOT original_tag = GER } } } ; available faux : 85 = { controller = { OR = { is_in_faction_with = ROOT original_tag = GER } } } ; avail |
| `g_suede`  | SWE | justification | justification d'un but take_state |  |  | possible | 250 jours à tension nulle, 188 à tension 50 (hoi.justify) |
| `g_suisse` Guerre contre la Suisse | SWI | focus | focus GER_operation_tannenbaum : but take_state_focus | annex_everything->SWI |  | non évalué | GER_danzig_or_war : available faux : has_army_manpower = { size > 949999 } |
| `g_suisse`  | SWI | justification | justification d'un but take_state (875 jours lus, multiplicateurs de la Suisse) |  |  | possible | 875 jours à tension nulle, 656 à tension 50 (hoi.justify) |
| `g_baltes` Guerre contre les États baltes | LAT | focus | focus GER_expand_claims_in_baltic : buts take_state_focus sur les États baltes | take_state_focus->PREV | wuw_GER_realpolitik.8, wuw_GER_realpolitik.9 | possible | 1936-01-01 |
| `g_baltes`  | LAT | focus | focus GER_reassert_eastern_claims : revendication de Memel (événement baltic.4) |  | baltic.4, germany.22, germany.23 | possible | 1936-01-01 |
| `g_baltes`  | LAT | justification | justification d'un but take_state |  |  | possible | 250 jours à tension nulle, 188 à tension 50 (hoi.justify) |
| `g_irlande` Opération Vert (Irlande) | IRE | focus | focus GER_operation_green | puppet_wargoal_focus->IRE, puppet_wargoal_focus->NIR |  | non évalué | GER_operation_green : available faux : OR = { has_war_with = ENG NOT = { country_exists = ENG } is_ally_with = ENG has_subject = RGB }; GER_operation_sea_lion : available faux : has_war_with = ENG ; available faux : has_army_manpo |
| `g_irlande`  | IRE | justification | justification d'un but take_state |  |  | possible | 250 jours à tension nulle, 188 à tension 50 (hoi.justify) |
| `g_etats_unis` Guerre contre les États-Unis | USA | focus | focus GER_crossing_the_atlantic (suite de operation_sea_lion) | annex_everything->USA |  | non évalué | GER_operation_sea_lion : available faux : has_war_with = ENG ; available faux : has_army_manpower = { size > 999999 } ; available faux : custom_trigger_tooltip = { check_variable = { num_equipment_in_armies_k@infantry_equipment >  |
| `g_etats_unis`  | USA | justification | justification d'un but take_state contre les États-Unis |  |  | possible | 250 jours à tension nulle, 188 à tension 50 (hoi.justify) |
| `g_etats_unis`  | USA | appel | les États-Unis entrent dans une guerre d'un allié (Royaume-Uni) |  |  | non évalué | appel de faction : au départ la faction de GER compte ['GER'] |
| `g_etats_unis`  | USA | focus | branche communiste : GER_wage_war_on_capitalism (will_lead_to_war_with = USA) | annex_everything->USA |  | non évalué | GER_the_peoples_victory : available faux : communism > 0.5 |
| `g_turquie` Turquie : protectorat (après guerre à l'est) | TUR | focus | focus GER_puppet_turkey (branche alliance avec l'URSS) |  | generic.5, germany.79 | non évalué | GER_molotov_ribbentrop_pact : available faux : if = { limit = { ROOT = { is_ai = yes } NOT = { has_completed_focus = GER_demand_sudetenland } CZE = { has_capitulated = no OR = { is_in_faction_with = POL PREV; GER_puppet_turkey : a |
| `g_turquie`  | TUR | justification | justification d'un but take_state |  |  | possible | 250 jours à tension nulle, 188 à tension 50 (hoi.justify) |

## 4. Conditions de guerre lues dans les focus allemands

| Focus | Exige une guerre avec | Mène à la guerre avec (`will_lead_to_war_with`) | But de guerre à expiration nulle |
|---|---|---|---|
| `around_maginot` | - | FRA | oui |
| `backdoor_negotiations` | FRA | HOL | - |
| `blitzkrieg_across_the_pacific` | - | USA | - |
| `break_anglo_french_colonial_hegemony_ww` | - | BRD | - |
| `break_the_anglo_french_colonial_hegemony` | - | FRA | oui |
| `bypass_maginot_in_the_south` | FRA | SWI | oui |
| `bypass_maginot_in_the_south_ww` | FRA | SWI | oui |
| `carte_blanche_for_alsace_and_french_colonies` | - | FRA | oui |
| `carte_blanche_for_alsace_and_french_colonies_ww` | ENG | FRA | - |
| `carve_up_congo` | - | BEL | - |
| `carve_up_czechoslovakia` | - | CZE | - |
| `conquer_italy` | - | ITA | oui |
| `crossing_the_atlantic` | - | USA | - |
| `czechoslovakia` | - | CZE | - |
| `danzig_or_war` | - | POL | - |
| `demand_further_polish_concessions` | - | POL | - |
| `demand_lithuanian_integration` | - | LIT | - |
| `demand_slovenia` | - | ENG | oui |
| `demand_sudetenland` | - | FRA | - |
| `demand_the_return_of_southern_jutland` | - | DEN | - |
| `demands_to_sweden` | - | - | oui |
| `expand_claims_in_baltic` | - | BLR | - |
| `fate_of_czechoslovakia` | - | CZE | - |
| `fate_of_greece` | - | GRE | - |
| `fate_of_yugoslavia` | - | YUG | - |
| `hegemony_over_europe` | - | ITA | - |
| `hungary` | - | HUN | - |
| `incorporate_the_polish_rump_state` | - | POL | - |
| `integrate_czechoslovakia` | - | CZE | - |
| `invade_italy` | - | ITA | oui |
| `liberate_austria` | - | AUS | oui |
| `liberate_italy` | - | ITA | oui |
| `memel_ultimatum` | - | LIT | - |
| `no_balkan_communism` | - | - | oui |
| `no_reds_in_western_europe` | - | - | oui |
| `operation_felix` | - | SPR | - |
| `operation_green` | ENG | IRE | oui |
| `operation_isabella` | - | POR | - |
| `operation_sea_lion` | ENG | - | - |
| `operation_tannenbaum` | - | SWI | oui |
| `operation_weserubung` | ENG | NOR | oui |
| `our_place_in_the_sun_ww` | - | - | oui |
| `poland` | - | POL | - |
| `puppet_turkey` | - | TUR | - |
| `realize_mittelafrika` | - | ETH | - |
| `reassert_eastern_claims` | - | LIT | - |
| `reject_the_locarno_treaty` | - | FRA | oui |
| `restore_eastern_imperial_possessions` | - | POL | - |
| `return_of_the_kaiser_ww` | - | FRA | - |
| `schlieffen_once_more` | ENG, FRA | LUX | oui |
| `schlieffen_once_more_ww` | FRA | LUX | oui |
| `second_ljubljana_award` | - | GRE | - |
| `secure_finland` | - | FIN | - |
| `shatter_usas_hegemony` | USA | - | - |
| `strike_at_the_rising_sun` | - | JAP | - |
| `strike_at_the_source` | - | - | oui |
| `strike_eastward` | - | SOV | oui |
| `subduing_the_baltic_states` | - | LAT | - |
| `support_finland` | SOV | - | - |
| `tackle_the_communist_threat` | - | - | oui |
| `the_austrian_question` | - | AUS | - |
| `the_final_blow_to_communism` | - | SIK | - |
| `the_iberian_problem` | - | - | oui |
| `the_northern_shield` | - | SWE | oui |
| `unify_west_africa` | - | ANG | - |
| `wage_war_on_capitalism` | - | USA | - |
| `war_with_france` | - | - | oui |
| `war_with_greece` | - | GRE | oui |
| `war_with_the_ussr` | - | SOV | oui |

Ordre des guerres : parmi les 6 principales (Pologne, France, Danemark-Norvège, Royaume-Uni, URSS, Italie), 150 ordres sur 720 respectent les prérequis lus (`needs`) quand les guerres passent par les focus ; exemple : g_pologne > g_france > g_royaume_uni > g_danemark_norvege > g_urss > g_italie. Par justification (moyen sans prérequis de focus) les 720 ordres sont permis, au prix de 250 jours de justification (62 pour l'Italie, 875 pour la Suisse) et du pouvoir politique.

## 5. Exclusivités mutuelles entre nœuds (calculées sur `mutually_exclusive` et les prérequis)

| Focus qui s'excluent | Nœuds du premier focus | Nœuds du second focus |
|---|---|---|
| `accept_british_naval_dominance_ww` / `the_second_naval_race` | mit_weltpolitik_entente | mit_weltpolitik |
| `adopt_new_panzer_doctrine` / `the_prussian_legacy` | arm_panzer | arm_logistique, arm_tradition_prussienne, arm_vaterland |
| `align_czechoslovakia` / `carve_up_czechoslovakia` | mit_tchecoslovaquie_alignee | mit_italie_conquete, mit_tchecoslovaquie_partage |
| `alliance_with_the_ussr` / `war_with_the_ussr` | dip_alliance_urss | a_turquie, dip_turquie_amitie |
| `anti_soviet_pact` / `molotov_ribbentrop_pact` | dip_pacte_anti_sovietique | dip_alliance_urss, dip_pacte_molotov, dip_traite_urss |
| `army_indoctrination` / `autonomy_in_the_kriegsschulen` | arm_officiers_indoctrines | arm_officiers_autonomes |
| `around_maginot` / `influence_the_benelux` | dip_suisse_or | dip_benelux_influence |
| `autonomous_organization_todt` / `plenipotentiary_of_armaments` | eco_successeur, eco_todt | eco_speer |
| `autonomous_organization_todt` / `plenipotentiary_of_the_four_year_plan` | eco_successeur, eco_todt | eco_goering |
| `befriend_china` / `befriend_japan` | dip_chine | a_japon, dip_afrique, dip_japon |
| `befriend_czechoslovakia` / `demand_sudetenland` | dip_tcheco_amitie | a_espagne, a_hongrie, a_italie, a_pologne_participation, a_roumanie, dip_axe_rome_berlin, dip_benelux_influence, dip_dantzig_diplomatie, dip_espagne_alliance, dip_fin_tchecoslovaquie, dip_portugal_all |
| `danzig_for_slovakia` / `danzig_or_war` | a_pologne_participation, dip_dantzig_diplomatie | a_finlande |
| `defend_the_vaterland` / `improve_the_logistics_system` | arm_vaterland | arm_logistique |
| `dive_bombers` / `tactical_bombers` | air_stukas | air_tactique |
| `dive_bombers` / `uralbomber_program` | air_stukas | air_ural |
| `expand_claims_in_baltic` / `influence_the_baltics` | dip_baltes_revendications | dip_baltes_influence, dip_nordiques_influence |
| `heed_von_neuraths_concerns` / `reorganize_the_wehrmacht` | arm_neurath, dip_anschluss_neurath, dip_tcheco_amitie | a_espagne, a_finlande, a_hongrie, a_italie, a_pologne_participation, a_roumanie, a_yougoslavie, arm_reorganisation, dip_alliance_urss, dip_anschluss, dip_axe_rome_berlin, dip_baltes_influence, dip_bal |
| `legacy_of_the_spartacus_league` / `proletarian_dictatorship` | com_autriche, com_europe_rouge, com_italie | pol_communiste_dictature |
| `military_dictatorship` / `return_of_the_kaiser_ww` | pol_dictature_militaire | mit_autriche_guerre, mit_est, mit_italie_conquete, mit_mitteleuropa, mit_ouest, mit_tchecoslovaquie_alignee, mit_tchecoslovaquie_partage, pol_monarchie_kaiserreich |
| `monarchist_sentiment` / `start_the_proletarian_revolution` | mit_autriche_guerre, mit_est, mit_italie_conquete, mit_mitteleuropa, mit_ouest, mit_tchecoslovaquie_alignee, mit_tchecoslovaquie_partage, mit_weltpolitik, mit_weltpolitik_entente, pol_democratie, pol_ | com_autriche, com_europe_rouge, com_italie, com_traite_urss, pol_communiste, pol_communiste_dictature |
| `operation_weserubung` / `utilize_the_nordliche_gesellschaft` | a_finlande | dip_nordiques_influence |
| `oppose_hitler_ww` / `remilitarize_the_rhineland` | com_autriche, com_europe_rouge, com_italie, com_traite_urss, mit_autriche_guerre, mit_est, mit_italie_conquete, mit_mitteleuropa, mit_ouest, mit_tchecoslovaquie_alignee, mit_tchecoslovaquie_partage, m | a_bulgarie, a_espagne, a_finlande, a_hongrie, a_italie, a_japon, a_pologne_participation, a_roumanie, a_turquie, a_yougoslavie, arm_neurath, arm_officiers_autonomes, arm_officiers_indoctrines, arm_reo |
| `panzerschiff_raiders` / `u_boat_efforts` | mer_corsaires | mer_seeherrschaft, mer_sous_marins |
| `plenipotentiary_of_armaments` / `plenipotentiary_of_the_four_year_plan` | eco_speer | eco_goering |
| `prioritize_economic_growth` / `the_four_year_plan` | eco_autobahn, eco_croissance, eco_industrie_croissance | eco_autarcie, eco_guerre_totale, eco_plan_quatre_ans, eco_rearmement, eco_reichswerke, eco_synthetique |
| `revive_the_kaiserreich_ww` / `the_monarchy_compromise_ww` | mit_autriche_guerre, mit_est, mit_italie_conquete, mit_mitteleuropa, mit_ouest, mit_tchecoslovaquie_alignee, mit_tchecoslovaquie_partage, pol_dictature_militaire, pol_monarchie_kaiserreich | pol_democratie |
| `tactical_bombers` / `uralbomber_program` | air_tactique | air_ural |

## 6. Exploits : comportement du jeu rattaché à une règle des fichiers

| N° | Exploit | Règle citée et vérifiée | Vérifié |
|---|---|---|---|
| X1 | But de guerre qui n'expire jamais : prendre le focus tôt, déclarer à la date voulue | `create_wargoal ... expire = 0` dans la récompense de invade_italy, around_maginot, operation_weserubung, war_with_france, demands_to_sweden, operation_tannenbaum, operation_green, demand_slovenia (28 focus allemands) | oui |
| X2 | Justifier contre une grande puissance déjà en guerre : durée × 0.25 | NDiplomacy WARGOAL_VERSUS_MAJOR_AT_WAR_REDUCTION = -0.75 (hoi.justify.days : 250 j contre la France en paix, environ 62 j si elle est en guerre) | oui |
| X3 | Justifier en série et non en parallèle : chaque autre but ou guerre multiplie la durée | NDiplomacy WARGOAL_PER_JUSTIFY_AND_WAR_COST_FACTOR = 1.5 par autre pays visé ou en guerre | oui |
| X4 | Justifier quand la tension mondiale est haute : durée × (1 + facteur × tension / 100) | NDiplomacy WARGOAL_WORLD_TENSION_REDUCTION = -0.5 ; tension ajoutée par `add_named_threat` des focus (lu dans leurs récompenses) | oui |
| X5 | Ne pas laisser l'arbre vide plus de 10 jours : la progression non utilisée est conservée jusque là | NFocus MAX_SAVED_FOCUS_PROGRESS = 10.0 | oui |
| X6 | Fenêtre sans garantie britannique de la Pologne : avant GER_fate_of_czechoslovakia et avant 1939.1.1 | stratégie ENG_protect_poland_against_germany : enable = False au départ, True après GER_fate_of_czechoslovakia (`GER = { has_completed_focus = GER_fate_of_czechoslovakia } GER = { NOT = { has_war_with = POL } } country_exis`) ; `give_guarantee = POL` dans le bloc daté 1939.1.1 de history/countries/ENG | oui |
| X7 | Guerre à l'URSS sans justification ni condition de force | GER_war_with_the_ussr : available = `is_subject = no`, prérequis anti_comintern_pact, but annex_everything expire = 0 ; chaîne de 3 focus | oui |

Écartés (aucune règle retrouvée) :

- **D1** Un focus `bypass` compte comme fait pour les prérequis suivants : les fichiers donnent la condition `bypass` mais aucun texte du jeu sur son effet ; hoi/focus.py ne l'applique qu'au focus en cours et sans récompense
- **D2** Relancer un focus pour répéter son `select_effect` (par exemple l'événement autrichien du focus Anschluss) : aucune règle lue sur la répétition du select_effect après annulation
- **D3** Les effets de script (focus, événements) ignorent les règles d'entrée de faction : citée par hoi/factions.ASSUMPTIONS comme « documentation du dossier », mais common/factions/_documentation.md ne la contient pas
- **D4** Provoquer volontairement un refus d'événement de l'IA par ses `ai_chance` : dépend d'un tirage de l'IA ; aucune règle déterministe

## 7. Squelettes : classement par intérêt et coût estimés (À VALIDER avec l'utilisateur)

Intérêt : de 1 à 5, **mon estimation** (atteint-on les deux cibles, vite, avec une position tenable). Coût : années à simuler ×
(1 + nombre de moyens qui dépendent d'une IA : événement, appel, garantie) ; unités arbitraires. Aucun squelette n'est rejeté ici
sur une condition non évaluée.

| Rang | Squelette | Description | Intérêt | Pourquoi | Coût | Focus compatibles | Verdict | Cause |
|---|---|---|---|---|---|---|---|---|
| 1 | S1 | Historique : Pologne par Dantzig, France, Royaume-Uni, pacte puis URSS | 5 | reproduit le mod ; atteint les deux cibles de la victoire ; ordre lu dans les plans de l'IA | 24 | oui | **non évalué** | 17 nœuds non évalués sur 25 : eco_industrie_croissance, dip_sudetes, dip_vienne, dip_fin_tchecoslovaquie, dip_pacte_molotov, dip_traite_urss ... |
| 2 | S2 | Sans pacte : pacte anti-soviétique, URSS avant le Royaume-Uni | 4 | supprime le front est après l'Ouest ; exclusif du pacte (lu) | 24 | oui | **non évalué** | 12 nœuds non évalués sur 21 : eco_industrie_croissance, dip_sudetes, dip_vienne, dip_fin_tchecoslovaquie, dip_pacte_anti_sovietique, dip_axe_rome_berlin ... |
| 3 | S3 | Pologne précoce par justification, avant fate_of_czechoslovakia | 4 | la stratégie d'IA qui protège la Pologne ne s'active qu'après fate_of_czechoslovakia (lu) ; coût en PP et en tension | 24 | oui | **non évalué** | 4 nœuds non évalués sur 12 : eco_industrie_croissance, dip_pacte_molotov, arm_panzer, g_royaume_uni |
| 4 | S10 | Nord : Scandinavie, Finlande, domination navale | 3 | bases atlantiques ; Weserübung exige la guerre avec le Royaume-Uni (lu) | 24 | oui | **non évalué** | 12 nœuds non évalués sur 19 : eco_industrie_croissance, dip_sudetes, dip_vienne, dip_fin_tchecoslovaquie, dip_pacte_molotov, mer_sous_marins ... |
| 5 | S4 | Dantzig sans guerre (danzig_for_slovakia) : la Pologne cède | 3 | Pologne alliée contre l'URSS ; dépend du choix de l'IA polonaise (germany.80) | 24 | oui | **non évalué** | 14 nœuds non évalués sur 19 : eco_industrie_croissance, dip_sudetes, dip_vienne, dip_fin_tchecoslovaquie, dip_dantzig_diplomatie, dip_roumanie ... |
| 6 | S5 | France d'abord par justification, Pologne ensuite | 3 | frontière de l'Ouest d'abord ; la France garantit la Tchécoslovaquie, la Roumanie, la Yougoslavie au départ (lu) | 24 | oui | **non évalué** | 4 nœuds non évalués sur 12 : eco_industrie_croissance, dip_pacte_molotov, arm_panzer, g_royaume_uni |
| 7 | S9 | Japon et pacte anti-Komintern : URSS avant la France | 3 | URSS avant la France : risque de deux fronts, à évaluer | 24 | oui | **non évalué** | 3 nœuds non évalués sur 13 : eco_industrie_croissance, dip_pacte_anti_sovietique, g_royaume_uni |
| 8 | S11 | Branche monarchiste : Mitteleuropa, Locarno rejeté | 2 | exige un changement de gouvernement (guerre civile ou popularité) non simulé | 12 | oui | **non évalué** | 9 nœuds non évalués sur 9 : pol_monarchie_kaiserreich, mit_mitteleuropa, mit_autriche_guerre, mit_est, mit_ouest, g_autriche ... |
| 9 | S6 | Alliance avec l'URSS, puis rupture | 2 | l'alliance exclut war_with_the_ussr (lu) : la capitulation de l'URSS exigerait une rupture, non évaluée | 24 | oui | **non évalué** | 12 nœuds non évalués sur 17 : eco_industrie_croissance, dip_sudetes, dip_vienne, dip_fin_tchecoslovaquie, dip_pacte_molotov, dip_traite_urss ... |
| 10 | S7 | Italie envahie au lieu de l'Axe | 2 | exclusif de l'Axe (lu) ; perd un allié, gagne la Méditerranée | 24 | oui | **non évalué** | 9 nœuds non évalués sur 15 : eco_industrie_croissance, dip_sudetes, dip_vienne, dip_fin_tchecoslovaquie, dip_pacte_molotov, g_pologne ... |
| 11 | S8 | Balkans et Méditerranée : Slovénie, Yougoslavie, Grèce | 2 | demand_slovenia force le Royaume-Uni à choisir (britain.14) ; ouvre le Royaume-Uni plus tôt | 24 | oui | **non évalué** | 5 nœuds non évalués sur 12 : eco_industrie_croissance, dip_pacte_molotov, g_yougoslavie, g_grece, g_royaume_uni |
| 12 | S12 | Branche communiste : Europe rouge, traité avec l'URSS | 1 | le traité de défense avec l'URSS est contraire à la capitulation de l'URSS : estimation | 12 | oui | **non évalué** | 7 nœuds non évalués sur 7 : pol_communiste, com_autriche, com_italie, com_traite_urss, com_europe_rouge, g_italie ... |
| 13 | S13 | Branche démocratique : Weltpolitik et pacte anglo-germanique | 1 | estimation : le pacte anglo-germanique est contraire à la capitulation du Royaume-Uni | 12 | oui | **non évalué** | 2 nœuds non évalués sur 2 : pol_democratie, mit_weltpolitik_entente |

Nœuds de chaque squelette :

- **S1** : eco_croissance, eco_industrie_croissance, pol_historique, arm_reorganisation, dip_anschluss, dip_sudetes, dip_vienne, dip_fin_tchecoslovaquie, dip_memel, dip_pacte_molotov, dip_traite_urss, dip_axe_rome_berlin, dip_japon, dip_roumanie, a_italie, a_hongrie, a_roumanie, a_japon, mer_sous_marins, arm_panzer ; guerres : g_pologne > g_france > g_benelux > g_royaume_uni > g_urss
- **S2** : eco_croissance, eco_industrie_croissance, pol_historique, arm_reorganisation, dip_anschluss, dip_sudetes, dip_vienne, dip_fin_tchecoslovaquie, dip_memel, dip_anti_komintern, dip_pacte_anti_sovietique, dip_axe_rome_berlin, a_italie, a_hongrie, dip_japon, a_japon, arm_panzer ; guerres : g_pologne > g_france > g_urss > g_royaume_uni
- **S3** : eco_croissance, eco_industrie_croissance, pol_historique, arm_reorganisation, dip_anschluss, dip_memel, dip_pacte_molotov, arm_panzer ; guerres : g_pologne > g_france > g_royaume_uni > g_urss
- **S4** : eco_croissance, eco_industrie_croissance, pol_historique, arm_reorganisation, dip_anschluss, dip_sudetes, dip_vienne, dip_fin_tchecoslovaquie, dip_dantzig_diplomatie, dip_roumanie, dip_axe_rome_berlin, a_italie, a_hongrie, a_roumanie, a_pologne_participation ; guerres : g_france > g_benelux > g_royaume_uni > g_urss
- **S5** : eco_croissance, eco_industrie_croissance, pol_historique, arm_reorganisation, dip_anschluss, dip_memel, dip_pacte_molotov, arm_panzer ; guerres : g_france > g_pologne > g_royaume_uni > g_urss
- **S6** : eco_croissance, eco_industrie_croissance, pol_historique, arm_reorganisation, dip_anschluss, dip_sudetes, dip_vienne, dip_fin_tchecoslovaquie, dip_memel, dip_pacte_molotov, dip_traite_urss, dip_alliance_urss, dip_axe_rome_berlin, a_italie ; guerres : g_pologne > g_france > g_royaume_uni
- **S7** : eco_croissance, eco_industrie_croissance, pol_historique, arm_reorganisation, dip_anschluss, dip_sudetes, dip_vienne, dip_fin_tchecoslovaquie, dip_memel, dip_pacte_molotov ; guerres : g_pologne > g_france > g_italie > g_royaume_uni > g_urss
- **S8** : eco_croissance, eco_industrie_croissance, pol_historique, arm_reorganisation, dip_anschluss, dip_memel, dip_pacte_molotov ; guerres : g_yougoslavie > g_grece > g_pologne > g_france > g_royaume_uni
- **S9** : eco_croissance, eco_industrie_croissance, pol_historique, arm_reorganisation, dip_anschluss, dip_anti_komintern, dip_japon, a_japon, dip_pacte_anti_sovietique ; guerres : g_pologne > g_urss > g_france > g_royaume_uni
- **S10** : eco_croissance, eco_industrie_croissance, pol_historique, arm_reorganisation, dip_anschluss, dip_sudetes, dip_vienne, dip_fin_tchecoslovaquie, dip_memel, dip_pacte_molotov, mer_plan_z, mer_sous_marins, dip_axe_rome_berlin ; guerres : g_pologne > g_france > g_danemark_norvege > g_finlande > g_royaume_uni > g_urss
- **S11** : pol_monarchie_kaiserreich, mit_mitteleuropa, mit_autriche_guerre, mit_est, mit_ouest ; guerres : g_autriche > g_france > g_pologne > g_urss
- **S12** : pol_communiste, com_autriche, com_italie, com_traite_urss, com_europe_rouge ; guerres : g_italie > g_etats_unis
- **S13** : pol_democratie, mit_weltpolitik_entente ; guerres : -

## 8. Alliés : focus allemands et focus du partenaire

Le partenaire est évalué avec lui comme racine, sur son seul `available` : ses prérequis et le choix de l'IA ne sont pas évalués.

| Allié | Derniers focus allemands | Focus du partenaire | `available` du partenaire au départ |
|---|---|---|---|
| `a_italie` ITA | first_vienna_award, fate_of_czechoslovakia, form_rome_berlin_axis | ITA_pact_of_steel, ITA_german_military_cooperation, ITA_treaty_with_germany | ITA_pact_of_steel: available vrai; ITA_german_military_cooperation: available vrai; ITA_treaty_with_germany: available vrai |
| `a_japon` JAP | remilitarize_the_rhineland, anti_comintern_pact, befriend_japan | JAP_sea_tripartite_pact | JAP_sea_tripartite_pact: available vrai |
| `a_hongrie` HUN | anschluss, demand_sudetenland, first_vienna_award | HUN_join_axis, HUN_trade_deal_with_germany | HUN_join_axis: available vrai; HUN_trade_deal_with_germany: available vrai |
| `a_roumanie` ROM | first_vienna_award, fate_of_czechoslovakia, subjugate_romanian_economy | ROM_join_axis, ROM_romanian_axis_membership, ROM_align_with_germany | ROM_join_axis: available vrai; ROM_romanian_axis_membership: available vrai; ROM_align_with_germany: available faux ou non évalué |
| `a_bulgarie` BUL | remilitarize_the_rhineland | BUL_join_the_tripartite_pact, BUL_approach_germany | BUL_join_the_tripartite_pact: available faux ou non évalué; BUL_approach_germany: available faux ou non évalué |
| `a_espagne` SPA | fate_of_czechoslovakia, form_rome_berlin_axis, alliance_with_spain | SPA_join_the_axis, SPA_fascist_economic_aid | SPA_join_the_axis: available faux ou non évalué; SPA_fascist_economic_aid: available faux ou non évalué |
| `a_finlande` FIN | danzig_or_war, operation_weserubung, secure_finland | FIN_join_axis, FIN_cooperation_with_germany | FIN_join_axis: available faux ou non évalué; FIN_cooperation_with_germany: available vrai |
| `a_yougoslavie` YUG | reorganize_the_wehrmacht, anschluss, demand_slovenia | YUG_join_axis | YUG_join_axis: available vrai |
| `a_turquie` TUR | anti_comintern_pact, war_with_the_ussr, befriend_turkey | TUR_join_the_axis | TUR_join_the_axis: available vrai |
| `a_pologne_participation` POL | fate_of_czechoslovakia, danzig_for_slovakia, befriend_poland |  |  |

## 9. Limites

- Le verdict `possible` vaut pour l'état de départ : il ne dit pas que le focus est utile ni que l'IA adverse suit.
- Les justifications utilisent `hoi.justify` (durée = hypothèse du simulateur, voir `justify.ASSUMPTIONS`).
- Les événements sont cités avec ce que leurs options font ; l'option choisie par une IA n'est pas jouée.
- Les focus à progression dynamique (clé `dynamic`, par exemple form_organization_todt) ont un `available` qui évalue `custom_override_tooltip = { always = no }` : la documentation des déclencheurs dit que le contenu est évalué, mais le mécanisme réel de ces focus n'est pas lu ici ; ils restent *non évalués* et ne sont jamais rejetés.
- 72 blocs de conditions n'ont pas pu être lus par `hoi/script.py` (erreur du lecteur, traités comme non évalués), par exemple : all_core_state = { is_fully_controlled_by = ROOT } has_resources_in_collection =; has_resources_in_collection = { collection = collection:country_and_all_subjects.
