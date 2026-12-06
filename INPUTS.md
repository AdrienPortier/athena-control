# Inventaire des inputs : GER, au 1er janvier 1936

Produit par `python -m hoi.inventory`, à partir des fichiers installés. Il dit **ce qu'un joueur peut
commander** et **où le jeu écrit ce qui l'autorise**. Les règles codées dans le moteur ne figurent pas ici.

## 1. Focus

Arbre `german_focus` : 438 focus.

| Clé qui encadre le focus | Focus concernés |
|---|---:|
| `prerequisite` | 471 |
| `mutually_exclusive` | 94 |
| `available` | 438 |
| `bypass` | 114 |
| `allow_branch` | 13 |
| `cancel_if_invalid` | 48 |
| `continue_if_invalid` | 28 |
| `available_if_capitulated` | 8 |
| `will_lead_to_war_with` | 102 |

## 2. Décisions et missions

572 décisions et missions ne sont pas exclues d'emblée pour GER (sur 4297 dans le jeu), dont 0 dont la condition `allowed` n'est pas évaluable ici.
Encadrement : `available` 548, `visible` 539, `cost` 477, `fire_only_once` 430, `days_remove` 323, `target_trigger` 108, `custom_cost_trigger` 53, `days_re_enable` 42, `activation` 14, `days_mission_timeout` 13.

| Catégorie (20 plus grosses) | Décisions |
|---|---:|
| `prospect_for_resources` | 116 |
| `GER_reichskommissariats` | 44 |
| `political_actions` | 43 |
| `GER_weltpolitik_cat` | 24 |
| `economy_decisions` | 19 |
| `lar_local_recruitment` | 16 |
| `ROM_dividing_yugo` | 15 |
| `form_european_union_category` | 14 |
| `fascism_on_the_rise` | 13 |
| `DEN_overlord_category` | 12 |
| `GER_realpolitik_cat` | 12 |
| `SS_recruitment` | 11 |
| `foreign_politics` | 10 |
| `MTG_naval_treaties` | 10 |
| `foreign_support` | 9 |
| `GER_influence_countries_cat` | 9 |
| `GER_the_fading_eagle_category` | 9 |
| `governments_in_exile` | 9 |
| `foreign_influence` | 9 |
| `GER_price_controls_cat` | 8 |
| autres (56 catégories) | 160 |

## 3. Lois, conseillers, concepteurs

Conditions : `allowed`, `available`, `visible`, `cost` de chaque idée ou rôle de conseiller.

| Emplacement (idées) | Choix |
|---|---:|
| `industrial_concern` | 17 |
| `aircraft_manufacturer` | 15 |
| `academy_spirit` | 15 |
| `army_spirit` | 15 |
| `naval_command_spirit` | 15 |
| `division_command_spirit` | 13 |
| `tank_manufacturer` | 12 |
| `naval_manufacturer` | 12 |
| `materiel_manufacturer` | 10 |
| `air_force_command_spirit` | 10 |
| `naval_academy_spirit` | 10 |
| `navy_spirit` | 10 |
| `air_force_spirit` | 8 |
| `economy` | 7 |
| `trade_laws` | 7 |
| `mobilization_laws` | 7 |

| Emplacement (personnages allemands) | Choix |
|---|---:|
| `political_advisor` | 35 |
| `high_command` | 16 |
| `theorist` | 8 |
| `army_chief` | 5 |
| `air_chief` | 4 |
| `navy_chief` | 3 |

## 4. Diplomatie et guerre : les interdictions

### Règles par idéologie au pouvoir (`common/ideologies`)

| Règle | democratic | communism | fascism | neutrality |
|---|---|---|---|---|
| `can_create_collaboration_government` | no | défaut | défaut | défaut |
| `can_declare_war_on_same_ideology` | no | défaut | défaut | défaut |
| `can_force_government` | yes | yes | yes | yes |
| `can_guarantee_other_ideologies` | yes | défaut | défaut | défaut |
| `can_lower_tension` | yes | défaut | défaut | défaut |
| `can_only_justify_war_on_threat_country` | yes | défaut | défaut | défaut |
| `can_puppet` | no | yes | yes | yes |
| `can_send_volunteers` | no | yes | yes | no |

### Buts de guerre (`common/wargoals`)

| Type | Justifiable | Coût de base | Expire (jours) | Tension |
|---|---|---:|---:|---:|
| `take_state` | oui | 200 | 60 | 2 |
| `take_state_focus` | non (focus ou événement) | 200 | 730 | 2 |
| `puppet_wargoal_focus` | non (focus ou événement) | 200 | 730 | 2 |
| `take_claimed_state` | oui | 125 |  | 0.15 |
| `take_core_state` | oui | 125 |  | 0.1 |
| `annex_everything` | non (focus ou événement) |  |  | 0.5 |
| `civil_war` | non (focus ou événement) |  |  | 1 |
| `topple_government` | non (focus ou événement) |  |  | 0.5 |
| `liberate_wargoal` | non (focus ou événement) | 200 | 730 | 2 |
| `independence_wargoal` | non (focus ou événement) |  |  | 0 |

### Constantes (`NDiplomacy`)

`BASE_GENERATE_WARGOAL_DAILY_PP` = 0.2, `WARGOAL_WORLD_TENSION_REDUCTION` = -0.5, `WARGOAL_VERSUS_MAJOR_AT_WAR_REDUCTION` = -0.75, `WARGOAL_JUSTIFY_TENSION_FROM_PRODUCTION` = 30, `MIN_WARGOAL_JUSTIFY_COST` = 2, `WARGOAL_PER_JUSTIFY_AND_WAR_COST_FACTOR` = 1.5, `GUARANTEE_COST` = 15, `NAP_EXPIRY_MONTHS` = 48, `NAP_UNBREAKABLE_MONTHS` = 12, `VOLUNTEERS_DIVISIONS_REQUIRED` = 30, `TENSION_CB_WAR` = 10, `TENSION_NO_CB_WAR` = 14, `TENSION_FACTION_JOIN` = 4, `TENSION_GUARANTEE` = -5

### Factions (`common/factions`)

| Modèle | Règles de départ |
|---|---|
| `faction_template_axis` | `call_to_war_rule_independent_only`, `joining_rule_non_communist`, `faction_peace_rule_conquest_focus`, `change_leader_rule_manpower`, `change_leader_rule_manifest_below_35`, `dismissal_rule_offensive_war` |
| `faction_template_allies` | `joining_rule_non_fascist`, `joining_rule_has_no_offensive_war`, `faction_peace_rule_liberation_focus`, `government_in_exile_allowed`, `change_leader_rule_manifest_below_35`, `dismissal_rule_ideology_not_democratic`, `change_leader_rule_industry` |
| `faction_template_comintern` | `joining_rule_communist_only`, `faction_peace_rule_puppeting_focus`, `change_leader_rule_manpower`, `change_leader_rule_industry`, `war_declaration_rule_major_only` |

Règles disponibles : joining_rules 24, war_declaration_rules 11, dismissal_rules 7, peace_conference_rules 7, call_to_war_rules 5, change_leader_rules 5, contribution_rule 3, member_rules 2.

Les actions ajoutées par script sont dans `common/scripted_diplomatic_actions` (non relevées ici).

## 5. Constructions

| Bâtiment | Coût de base | Niveau maximal | Emplacement partagé |
|---|---:|---|---|
| `infrastructure` | 6000 | 5 |  |
| `arms_factory` | 7200 | 20 | oui |
| `industrial_complex` | 10800 | 20 | oui |
| `air_base` | 1250 | 10 |  |
| `supply_node` | 20000 | 1 |  |
| `rail_way` | 170 | 1 |  |
| `naval_facility` | 10000 | 1 |  |
| `naval_base` | 5000 | 10 |  |
| `bunker` | 500 | 10 |  |
| `coastal_bunker` | 500 | 10 |  |
| `stronghold_network` | 20000 | 1 | oui |
| `dockyard` | 6400 | 20 | oui |
| `anti_air_building` | 2500 | 5 |  |
| `synthetic_refinery` | 14500 | 3 | oui |
| `fuel_silo` | 5000 |  | oui |
| `radar_station` | 3375 | 6 |  |
| `mega_gun_emplacement` | 20000 | 1 | oui |
| `rocket_site` | 6400 | 3 | oui |
| `naval_supply_hub` | 12500 | 1 |  |
| `naval_headquarters` | 10000 | 1 |  |
| `nuclear_reactor` | 30000 | 1 | oui |
| `nuclear_reactor_heavy_water` | 25000 | 1 | oui |
| `commercial_nuclear_reactor` | 35000 | 1 | oui |
| `nuclear_facility` | 15000 | 1 |  |
| `air_facility` | 10000 | 1 |  |
| `land_facility` | 10000 | 1 |  |
| `dam` | 20000 | 1 |  |
| `dam_mountain` | 20000 | 1 |  |
| `cataract_dam_mountain` | 20000 | 1 |  |
| `canal_kiel` | 20000 | 1 |  |
| `canal_panama` | 20000 | 1 |  |
| `energy_infrastructure` | 12000 | 1 | oui |
| `industrial_infrastructure` | 12000 | 1 | oui |

## 6. Recherche et doctrines

544 technologies visibles pour GER, 4 emplacements au départ. Conditions : prérequis (`path`), `allow`, `allow_branch`, année (pénalité d'avance).

| Dossier | Technologies |
|---|---:|
| `(sans dossier)` | 142 |
| `industry_folder` | 43 |
| `support_folder` | 42 |
| `infantry_folder` | 41 |
| `mtgnavalsupportfolder` | 39 |
| `mtgnavalfolder` | 38 |
| `bba_air_techs_folder` | 37 |
| `air_techs_folder` | 34 |
| `naval_folder` | 32 |
| `artillery_folder` | 28 |
| `electronics_folder` | 26 |
| `nsb_armour_folder` | 24 |
| `armour_folder` | 18 |

## 7. Autres familles de choix

| Famille | Définitions (tous pays) | Ce qui les encadre | Lot |
|---|---:|---|---:|
| Équipements (archétypes et modèles) | 308 | technologie, `can_be_produced`, modules autorisés | 3 |
| Modules de conception | 313 | technologie, catégorie d'emplacement, XP | 3 |
| Bataillons et compagnies d'appui | 158 | technologie, XP d'armée, effectifs | 4 |
| Organisations militaro-industrielles | 557 | `allowed`, taille, traits | 3 |
| Fichiers de projets spéciaux | 13 | scientifique, installation, découverte | 7 |
| Lois d'occupation | 22 | `visible`, `available` | 4 |
| Opérations de renseignement | 39 | agence, agents, `visible`, `available` | 8 |
| Raids | 37 | unités, distance, `available` | 7 |

## 8. Sans liste finie : où, quand, combien

Armées, fronts, offensives, généraux, ravitaillement (rails, dépôts, camions, trains), répartition
aérienne et navale, commerce, parts de production, placement des constructions, entraînement. Ces choix
sont continus ou dépendent de la carte : le plan les traite par des politiques paramétrées (section 4).
