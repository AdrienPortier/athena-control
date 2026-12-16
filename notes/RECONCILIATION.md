# Réconciliation du plan et du code — 6 décembre 2026

Le relevé couvre les lots 0 à 10. Trois agents ont inspecté en parallèle les lots 0–3, 4–5 et 7–8 ; le coordinateur
a vérifié les lots 6/9/10, les liens du moteur, les sorties et les consignes. Aucune campagne longue, aucun lancement
du jeu et aucun téléchargement dans cette passe. « Branché » signifie appelé, pas équivalent au moteur HOI4.

## Livrables synchronisés

- `PLAN.md` : état séparé pour chaque lot, tableau des mécaniques et priorité des consignes récentes corrigés.
- `CADRE.md` : état actuel, limites et ordre de travail ; l'ancien cadre reste archivé dans `output/`.
- `AVANCEMENT.md` : suivi nominatif des lots travaillés et corrections réellement livrées.
- `README.md` : chemins de référence, consigne sur les campagnes et coût mesuré plutôt qu'anciens temps indicatifs.
- Commentaires obsolètes corrigés dans `forces.py`, `war.py`, `combat.py`, `research.py`, `industry.py` et `optimise.py`.
- `INTERPRETEUR.md` régénéré : 158 237 usages de conditions (99,3 % de noms reconnus par usage), 150 218 usages
  d'effets (75,1 % reconnus et 23,6 % d'affichage). Ces taux ne mesurent pas la fidélité des mécaniques.

## Ce qui existait déjà

Les doctrines aériennes, l'entraînement/redéploiement/météo de l'air, les frappes logistiques, les généraux,
l'occupation, les combats navals, les convois, les torpilleurs, la paix, les satellites et les réseaux ne sont pas
absents. Leurs implémentations sont partielles, avec des hypothèses et des critères d'acceptation encore ouverts.
Le joueur allemand est une heuristique à cinq paramètres ; les autres décisions restent celles de l'IA.

À l'inverse, `air_supply`, `paradrop` et les fonctions de raids n'exécutent pas une opération complète dans les
campagnes. Les projets spéciaux disposent d'effets de complétion, sans cycle de recherche. Les journaux/pickles de
vidéo permettent de redessiner des relevés, mais pas de reprendre le moteur ni de rejouer toutes les actions.

## Corrections implémentées dans cette passe

| Lots | Défaut concret | Changement et portée |
|---|---|---|
| 3–5 | Les effets et conditions de doctrine ne reconnaissaient que la terre, malgré la présence de l'air. | `effects.py` route grande/sous-doctrine et maîtrise selon les identifiants lus ; `effects_economy.py` reconnaît les doctrines, pistes et paliers d'air. Les bonus temporaires/réductions de coût restent à traiter. |
| 5 | Le consommateur des bonus aériens pouvait garder un cache périmé après un effet de doctrine. | `air.py` suit l'identité et la révision de l'état doctrinal et recalcule les bonus immédiatement, en conservant les modificateurs nationaux et le cache hebdomadaire. |
| 5–7 | Une condition de raid inconnue pouvait autoriser le lancement. | `raid_can_launch` exige maintenant une condition explicitement vraie pour chaque verrou. Cela ne branche pas un cycle de raids dans les campagnes. |
| 1–8 | Les réseaux évoluaient, mais `view.snapshot` ne voyait que la base de chiffrement. | `view.snapshot` utilise les niveaux complets de `intel.level` ; `view.intel` reste la base chiffrement afin d'éviter une récursion. Les seuils de visibilité restent appliqués. |

## Vérifications

- Référence avant intégration : 218 tests réussis en 244,894 s (`output/reconciliation_tests.log`).
- Nouveaux contrôles ciblés : 5 tests scripts de doctrine, 4 tests cache de doctrine, 3 tests de légalité des raids
  (12 sous-cas), 5 tests vue/réseaux : tous réussis lors des exécutions ciblées des agents.
- Relecture croisée : aucune régression concrète trouvée sur le routage terre/air ou la vue ; le cache consommateur
  repéré en relecture a été corrigé et reçoit ses propres tests.
- Suite complète après intégration : **235 tests réussis en 231,787 s**, code de sortie 0
  (`output/reconciliation_tests_apres.log`).
- Audit statique régénéré avec succès (`output/reconciliation_couverture.log`).

Ces contrôles sont internes au simulateur. Les trois corrections initiales et la correction de cache ne ferment
aucun des grands lots ; la campagne antérieure jusqu'en 1943 ne valide pas le code modifié après son exécution.

## Tâches traitées lors des reprises du 6 décembre 2026 (passes 2 et teamwork)

| Priorité | Lots | Travail réalisé | Preuve / vérification |
|---|---|---|---|
| 1 | 3–5 | `hire_advisor` (`characters.py`) bloque `check(...) is not True` ; `add_doctrine_cost_reduction` et `add_mastery_bonus` (`effects_more.py`, `air_doctrine.py`) routent et consomment les réductions/bonus temporaires aériens sans affecter la terre. | `test_advisor_legality.py` (3 OK), `test_air_doctrine_bonuses.py` (3 OK) |
| 2 | 3–7 | `navy.sea_war` applique la guerre sous-marine aux pays sans navires de guerre mais avec convois ; `industry.balance` déduit du satellite les ressources transférées au suzerain ; `industry.refresh` contraint les achats outre-mer par les convois libres et `navy.safety` sans détruire deux fois les convois. | `test_trade_blockade_and_navy.py` (3 OK) |
| 3 | 5 | `AirWar.deliver_supply` est raccordé dans `Theatre.supply_all` (`war.py`) avec vérification de portée/carburant, sans réutiliser les avions de transport, et avec conservation de `supply_fuel_used` jusqu'à `fuel.daily`. | `test_air_supply_integration.py` (2 OK) |
| 4 | 7 | `hoi/naval_doctrine.py` (3 grandes doctrines, 4 pistes, 26 sous-doctrines, coût XP, réductions et bonus temporaires) branché dans `navy.py`, `effects.py`, `effects_economy.py`, `effects_more.py` ; groupes aériens embarqués sur porte-avions ; `navy.hull_resources` ajouté dans `industry.balance` ; maîtrise maritime vérifiée pour débarquements sur côtes vides (`war.py`). | `test_naval_doctrine_and_carriers.py` (5 OK), `test_navy` + `test_navy_more` (18 OK total), `test_teamwork_integration.py` |
| 5 | 7–8 | `hoi/operations.py` implémente les cycles d'exécution des projets spéciaux, opérations d'agence (dont collaboration lue dans `occupation.py`), parachutages et raids, appelés chaque semaine par `Engine.day`. | `test_operations_cycle.py` (6 OK), `test_teamwork_integration.py` |
| 6 | 4–8 | `subjects.troops` raccordé dans `war.Theatre.commanded_divisions` pour les satellites déployant leurs troupes au suzerain. | `test_teamwork_integration.py` |
| 8 | 6–9 | Extension paramétrique et réactive de `Player` (`player.py`, `engine.py`) sous observation `view.snapshot` ; création de `hoi/optimizer.py` (`SearchSpace`, `CEMOptimizer`, `EvolutionaryOptimizer`, `SuccessiveHalvingEvaluator`, checkpoints `pickle`, validation `held-out`, `ablation_study`) et `hoi/defensibility.py` (`evaluate_defensibility` pour `S(s_t)`, `HumanPolicy`, `FastSurrogate`, `compare_rankings`) raccordés à `hoi/optimise.py`. | `test_player_extended.py` (5 OK), `test_optimizer_cem.py` (6 OK), `test_defensibility_and_human.py` (9 OK), `test_teamwork_integration.py` (5 OK) |
| 4.9–6.4 | 4–6 | Accélération `supply.py` (tables précalculées, filtre de portée, `trains`, `truck_attrition` dans `war.supply_all`) et modèle rapide par secteurs (`hoi/fast_sim.py` : `run_fast`, `verify_concordance`) raccordé via `--fast` dans `hoi/optimise.py` (artefact séparé refusé par `policy.load_search`). | `test_fast_sim_and_supply.py` (7 OK), `test_war.py` (24 OK), `test_final_implementation_integration.py` |
| 1.5–8.3 | 1–8 | `hoi/civil_war.py` (`start_civil_war` retiré de `DEFERRED` dans `effects.py`, `elections_monthly`) et `hoi/majors.py` (volontaires >= 30 divisions, prêt-bail conservatif, attachés militaires, `weekly_majors` dans `engine.py`). | `test_civil_war_and_majors.py` (7 OK), `test_final_implementation_integration.py` |
| 4.5–4.8–8.1 | 4–8 | `hoi/armies.py` (armées <= 24 divisions, `daily_command_power`, capacités, `garrison_equipment_ratio`/`loss` dans `occupation.py`) et `peace.global_peace_conference` / `faction_defeated` raccordés dans `war._peace`. | `test_armies_and_global_peace.py` (5 OK), `test_peace.py` (13 OK), `test_final_implementation_integration.py` |
| 10 | 10 | `hoi/dossier.py` (`extract_player_actions`, `build_branch_tree`, `export_dossier` MD/JSON, `replay_from_dossier`, `verify_replay`). | `test_dossier_and_replay.py` (4 OK), suite complète **353 tests OK en 430,707 s** (`output/final_impl_tests_complets.log`). |

## Tâches restantes (hors codage des briques du simulateur)

| Priorité | Lots | Travail concret | Critère de sortie |
|---|---|---|---|
| 1 | 6–9 | Calibrer la concordance rapide/détaillé (`fast_sim.verify_concordance`) et exécuter la recherche complète 1936–1948 (modes historique et non historique) avec validation `held-out`, ablation et génération des dossiers finaux (`hoi/dossier.py`). | Royaume-Uni + URSS avant 1948 avec position défendable, deux modes, intervalles de Wilson, dossier et rejeu vérifié |
| 2 | Externe | Confrontation / validation sur le jeu réel HOI4 (hors périmètre du simulateur autonome actuel). | Écarts mesurés face aux journaux/parties HOI4 |

Au moment du relevé initial, `hoi.optimise` classait survie, nombre de capitulations et production. La consigne
allemande suivante a remplacé ce score par des capitulations ENG/SOV, des coûts secondaires et des comparaisons
de calendriers ; les limites de l'objectif opérationnel et du décideur restent explicites. Les anciens résultats
restent exploratoires et sont refusés par le nouveau chargeur. Voir `POLITIQUE_ALLEMANDE.md` pour l'état après
cette nouvelle passe. Le calcul de stratégie et la validation de campagne restent différés après le codage.

## Preuves par sous-lot

- [Lots 0–3](../output/reconciliation_lots_0_3.md)
- [Lots 4–5](../output/reconciliation_lots_4_5.md)
- [Lots 7–8](../output/reconciliation_lots_7_8.md)
- [Lots 6, 9 et 10](../output/reconciliation_lots_6_9_10.md)

Les numéros de ligne des rapports sont ceux du relevé et peuvent se décaler après les modifications ; les noms
des fonctions indiquent le point d'entrée durable. Les dates anciennes dans `PLAN.md`/`NUIT.md` restent celles
des documents d'origine et ne servent pas à dater les contrôles présents.

## Relevé d'exécution du 6 décembre 2026 (soir)

- **Accélération moteur** : benchmark 213 jours réduit de `89,44 s` à `32,98 s` (~2,7×).
- **Livrables générés et vérifiés** :
  - `hoi/viewer.py` + `tests/test_viewer.py` (`1` test OK en `0,033 s`) → `output/interface_campagne_allemagne.html` (`404 883` octets).
  - `tools/run_full_optimization.py` (orchestrateur multi-fidélité) ; recherches rapides `output/optimisation_historical_fast.json` et `output/optimisation_non_historical_fast.json` (`5/5` victoires sur `fast_sim`, IC Wilson 95 % `[0,566 ; 1,0]`).
  - Vidéo d'exemple historique : `output/exemple_historique_1936_1941.mp4` (`599` images, `9,33 Mo`, graine `1`, `--baseline`) et `output/exemple_historique_1936_1941_fin.png`.
- **Suite complète de tests (`output/goal_final_tests.log`)** : `404` tests en `459,862 s`, `400` OK, `3` échecs + `1` erreur (`test_peace`, `test_armies_and_global_peace`, `test_civil_war`, `test_final_implementation_integration`), tous causés par la porte de tension ajoutée dans `world.join_faction` (`NUIT.md`, `18:37`) qui bloque `join_faction` à tension nulle.
- **Blocage de la validation détaillée 1948 (`task-544`)** : `Stage B` `historical` (~48 min) a relevé `0/2` victoires (`0,5` survie) puis s'est interrompu sur `RuntimeError: Code or game inputs changed during the search` suite aux modifications concurrentes dans `sim/hoi/*.py` (`18:12`–`18:43`). L'export certifié 1948 et les dossiers Lot 10 détaillés restent bloqués tant que `sim/hoi/` n'est pas figé et recalibré.
