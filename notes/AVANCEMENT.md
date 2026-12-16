# Avancement de la reprise

État de travail du 6 décembre 2026 (implémentation finale complète). Le plan de référence reste `PLAN.md` ; les preuves de la réconciliation sont réunies dans `RECONCILIATION.md`.

| Lot | Travail en cours | Responsable | État |
|---|---|---|---|
| 0–3 | Audit du socle, de la politique, des stratégies et de l'économie | agent lots 0–3 | rapport livré |
| 3–5 | Raccorder les effets et conditions des scripts aux doctrines aériennes déjà codées | agent lots 0–3 | implémenté, 5 tests ciblés OK |
| 3–5 | Raccorder `add_doctrine_cost_reduction` / `add_mastery_bonus` à l'air et bloquer `None` dans `characters.hire_advisor` | reprise passe 2 | implémenté, 6 tests ciblés OK (`test_advisor_legality`, `test_air_doctrine_bonuses`) |
| 3–7 | Chasse sous-marine sans flotte, conservation ressources satellites et contrainte des imports outre-mer par convois/blocus | reprise passe 2 | implémenté, 3 tests ciblés OK (`test_trade_blockade_and_navy`) |
| 4–5 | Audit terre, ravitaillement, occupation et air | agent lots 4–5 | rapport livré |
| 5 | Actualiser immédiatement les bonus aériens après une mutation de doctrine | agent lots 4–5, relecture lots 7–8 | implémenté, 4 tests ciblés OK |
| 5 | Raccorder `AirWar.deliver_supply` dans `Theatre.supply_all` (portée, carburant, sans double comptage) | reprise passe 2 | implémenté, 2 tests ciblés OK (`test_air_supply_integration`) |
| 5–7 | Bloquer un raid si sa condition ne peut pas être évaluée | agent lots 4–5 | implémenté, 3 tests / 12 sous-cas OK |
| 7–8 | Audit marine, débarquements, renseignement, paix et satellites | agent lots 7–8 | rapport livré |
| 1–8 | Raccorder les réseaux de renseignement à la vue du joueur | agent lots 7–8 | implémenté, 5 tests ciblés OK |
| 6 | Étendre l'espace de décision allemand (`Player`) + règles réactives strictement sous `view.snapshot` + conseillers/lois dans `Engine` | reprise passe 2 | implémenté, 5 tests ciblés OK (`test_player_extended`) ; rétrocompatibilité conservée |
| 6–9 | Méthode d'optimisation stochastique (`hoi/optimizer.py` : `SearchSpace`, `CEMOptimizer`, `EvolutionaryOptimizer`, `SuccessiveHalvingEvaluator`, checkpoints `pickle`, validation `held-out`, `ablation_study`) raccordée à `hoi/optimise.py` | reprise passe 2 | implémenté, 6 tests ciblés OK (`test_optimizer_cem`) + benchmark court sur checkpoint (`111,82 s`, `7` sims) |
| 7 | Doctrines navales (`hoi/naval_doctrine.py`), groupes aériens embarqués sur porte-avions, consommation ressources coques (`navy.hull_resources` → `industry.balance`), scripts navals (`effects*`) et contrôle de maître maritime pour débarquements | Naval Engineer + coordinateur | implémenté, 5 tests ciblés OK (`test_naval_doctrine_and_carriers`), non-régression `test_navy` / `test_navy_more` OK (18 OK) |
| 7.5–7.6–8.4 | Cycles complets projets spéciaux, opérations d'agence (dont collaboration → `occupation.py`), parachutages et raids (`hoi/operations.py` raccordé dans `engine.py`) | Operations Engineer + coordinateur | implémenté, 6 tests ciblés OK (`test_operations_cycle`) |
| 6–8–9 | Position défendable `S(s_t)` (`evaluate_defensibility`), limites humaines (`HumanPolicy`), surrogate rapide + corrélation de Spearman (`hoi/defensibility.py`) et commandement des troupes satellites (`subjects.troops` → `war.py`) | Strategy & Objective Engineer + coordinateur | implémenté, 9 tests ciblés OK (`test_defensibility_and_human`) + 5 tests d'intégration (`test_teamwork_integration`) |
| 4.9–6.4 | Accélération `hoi/supply.py` (tables précalculées, `trains`, `truck_attrition` → `war.py`) et modèle rapide par secteurs (`hoi/fast_sim.py` : `run_fast`, `verify_concordance`) + flag `--fast` dans `hoi/optimise.py` | Performance & Fast Model Engineer + coordinateur | implémenté, 7 tests ciblés OK (`test_fast_sim_and_supply`) + non-régression `test_war` (24 OK) |
| 1.5–8.3 | Guerres civiles (`start_civil_war` retiré de `DEFERRED`) + élections (`hoi/civil_war.py`) et volontaires / prêt-bail / attachés (`hoi/majors.py` → `engine.py`) | Civil War & Politics Engineer + coordinateur | implémenté, 7 tests ciblés OK (`test_civil_war_and_majors`) |
| 4.5–4.8–8.1 | Commandement par armées (`hoi/armies.py`, cap 24, `daily_command_power`, capacités), garnisons équipées (`occupation.py`) et conférence de paix globale (`peace.global_peace_conference`, `war._peace`) | Land Details & Peace Engineer + coordinateur | implémenté, 5 tests ciblés OK (`test_armies_and_global_peace`) + non-régression `test_peace` (13 OK) |
| 10 | Carnet d'actions datées, arbre d'embranchements, export Markdown/JSON et rejeu intégral bit-à-bit (`hoi/dossier.py`) | Player Dossier & Replay Engineer | implémenté, 4 tests ciblés OK (`test_dossier_and_replay`) |
| Transversal | Intégration finale (`test_final_implementation_integration.py`, 5 OK) et suite complète après intégration | coordinateur | **353 tests OK en 430,707 s** (`output/final_impl_tests_complets.log`) |

L'ensemble des briques logicielles des lots 0 à 10 (y compris guerres civiles, élections, armées, trains/usure, modèle rapide, position défendable, optimisation CEM/EA et dossier/rejeu joueur) est désormais codé et testé dans le simulateur. Les campagnes complètes d'optimisation 1936–1948 (historique et non historique) restent à exécuter pour produire les conduites finales et valider le tout face au jeu réel HOI4.

## Exécution et interface du 6 décembre 2026 (soir)

- **Accélération moteur mesurée** : `89,44 s → 32,98 s` sur le scénario de référence de 213 jours (~2,7× plus rapide via caches `ctrl_rev`/`borders` dans `war.py`, `_IDEA_MODS` dans `modifiers.py`, `_merged_advisors` dans `characters.py`, `_entries_cache` dans `ai.py`, et `journal=False` dans `optimise.run`).
- **Interface HTML interactive & vidéo d'exemple** : tableau de bord autonome [viewer.py](../hoi/viewer.py) ([test_viewer.py](../tests/test_viewer.py) : `1` test OK en `0,033 s`), généré dans `output/interface_campagne_allemagne.html` (`404 883` octets), complété par la vidéo d'exemple historique `output/exemple_historique_1936_1941.mp4` (`599` images, `9,33 Mo`, graine `1`, `--baseline`) et `output/exemple_historique_1936_1941_fin.png`.
- **Pipeline multi-fidélité (`tools/run_full_optimization.py`) et blocage concurrent** :
  - Stage A rapide (`fast_sim`) exécuté pour les deux modes : `output/optimisation_historical_fast.json` et `output/optimisation_non_historical_fast.json` (`5/5` victoires sur modèle rapide, IC Wilson 95 % `[0,566 ; 1,0]`).
  - Stage B détaillé 1948 (`task-544`, mode `historical` ~48 min) : score intermédiaire `0/2` victoires (`0,5` survie) sur `(DEFAULT, best_fast)`, puis interruption propre à l'export (`RuntimeError: Code or game inputs changed during the search`) en raison d'éditions parallèles de `NUIT.md` dans `sim/hoi/` entre `18:12` et `18:43`.
- **Suite complète de tests (`output/goal_final_tests.log`)** : `404` tests exécutés en `459,862 s` — `400` OK, `3` échecs (`test_armies_and_global_peace`, `test_civil_war`, `test_final_implementation_integration`) et `1` erreur (`test_peace`), tous liés à la porte de tension ajoutée dans `world.join_faction` à `18:37` lorsque `w.tension == 0`.
