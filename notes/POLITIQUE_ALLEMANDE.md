# Politique allemande et adversaires — consigne du 6 décembre 2026

## Cible retenue

L'Allemagne doit choisir une politique calculée pour son objectif de campagne. Les focus, recherches, modèles,
équipements, allocations d'usines, décisions diplomatiques et opérations sont des décisions à optimiser. Une
hausse de production ou une capitulation de petit pays ne remplace pas l'objectif de victoire.

Les autres pays doivent reproduire l'IA standard du jeu, avec ses réglages historique/non historique. Ils ne sont
pas optimisés pour faciliter la victoire allemande. Le code actuel est encore une reconstruction Python d'après
les fichiers vanilla ; il n'exécute pas l'IA native du moteur. L'écart est détaillé dans
[l'audit des adversaires](../output/ia_vanilla_ecarts.md).

## Changements effectivement implémentés

| Partie | Comportement actuel |
|---|---|
| Objectif de recherche | `hoi.optimise` classe d'abord la fréquence de victoire conjointe ENG/SOV avant le 1er janvier 1948, puis survie allemande, date moyenne des victoires, pertes allemandes et coût industriel approximatif. Aucun nombre de petits pays ni production brute dans le score. |
| Horizon | Un résultat court ne peut pas être classé comme s'il couvrait l'objectif final. Le jour du 1er janvier 1948 est exclu des actions évaluées. |
| Comparaison | Mêmes graines distinctes et même mode pour les candidats ; une égalité conserve la politique déjà retenue. Plusieurs passages locaux sont possibles. Ce n'est pas une exploration exhaustive ni une garantie d'optimalité. |
| Production allemande | Profils candidats `ai` et `retain`, plus calendriers explicites d'allocations par date et équipement, et parts paramétriques optionnelles (`air_share`, `armor_share`). Les changements de modèle, pertes d'efficacité, dilution et progressions sont exécutés par `industry.allocate`. |
| Espace de décision joueur | Extension rétrocompatible de `hoi.player.Player` : `focus_priorities`, `silos`, `air_share`, `armor_share`, `research_priorities`, `training_cap_factor`, `armor_training_weight`, `law_priorities`, `advisors`, et règles réactives (`reactive_rules`) lues uniquement via `view.snapshot`. |
| Méthode d'optimisation | `hoi.optimizer` fournit une recherche stochastique boîte-noire sur `SearchSpace` mixte (`compact` 7 params / `full` 17 params) via méthode d'entropie croisée (`CEMOptimizer`) ou algorithme évolutionnaire (`EvolutionaryOptimizer`), avec *racing* multi-fidélité sur graines communes (`SuccessiveHalvingEvaluator`), points de reprise `pickle` (`save_checkpoint`/`load_checkpoint`), validation indépendante (`evaluate_held_out`) et étude d'ablation marginale (`ablation_study`). |
| Calendriers | Une liste de chemins proposée via `--candidates` est comparée à la référence avant les autres paramètres. Les poids sont normalisés sur la capacité réellement disponible ; un matériel actif doit être disponible. Les changements de modèle, pertes d'efficacité, dilution et progressions sont exécutés par `industry.allocate`. |
| Chargement | Les sorties de campagne demandent par défaut un artefact de recherche versionné, pour le bon mode et le bon horizon, avec résultats de la candidate retenue, graines, empreintes du code et des fichiers de règles/histoire/carte. Un ancien résultat au score provisoire est refusé. |
| Diagnostic | `--baseline` permet explicitement une conduite heuristique. Sa provenance est enregistrée et affichée dans les courbes/cartes/vidéos ; aucun retour silencieux à cette référence si une politique calculée manque. |
| Identité | `Settings.player="GER"` est fixé avant création du monde dans les entrées de recherche et de suivi. Une politique unique passée à `Engine` définit aussi l'identité si elle manque ; les autres pays conservent le décideur par défaut. |

L'empreinte des fichiers du jeu couvre les données de l'installation de base lues par ce simulateur, pas les
autres mods éventuellement activés dans HOI4. Les empreintes détectent les changements accidentels ; les règles
du moteur et l'adversaire reconstruit restent à valider.

## Une coupure de production est une décision à comparer

Fermer une ligne peut détruire une progression en cours, perdre de l'efficacité à sa réouverture ou priver une
armée de renforts. Cela peut aussi être utile si le matériel n'est plus pertinent ou si une autre production permet
de gagner. Le simulateur applique les conséquences représentées ; l'optimiseur compare les trajectoires jusqu'à
l'objectif. Un calendrier qui réduit la fréquence de victoire sur les mêmes scénarios ne peut pas compenser cette
baisse par davantage de production ou par un coût inférieur.

Cette propriété porte sur les évaluations réalisées. Elle ne garantit pas qu'un choix améliorera la vraie
probabilité de victoire sur de nouvelles graines ou dans HOI4. Les intervalles de Wilson exportés décrivent la
fréquence observée ; l'échantillon de sélection n'est pas encore une validation indépendante.

## Limites encore ouvertes

- L'espace automatique compare les paramètres économiques/diplomatiques disponibles et deux profils de
  production, plus les calendriers explicitement proposés. Il ne génère pas tous les modèles, toutes les
  répartitions et tous les ordres opératifs possibles.
- Le critère opérationnel actuel cumule deux événements de capitulation crédités et évalue en fin de trajectoire
  la position défendable `evaluate_defensibility(w, "GER")` ; il ne certifie pas encore que les deux pays restent
  occupés simultanément après des libérations. Le crédit allié est approché par les alliances avant/après la journée.
- Le coût est un proxy en usines militaires-jours et chantiers-jours, avec les pertes humaines séparées. Ce n'est
  pas une comptabilité complète des ressources, du matériel détruit et de tous les coûts d'opportunité.
- Des limites humaines simulables (`HumanPolicy`: `"expert"`, `"confirmed"`, `"distracted"`) et un jeu élargi de
  règles réactives sous `view.snapshot` sont disponibles ; les micro-ordres tactiques terrestres restent toutefois
  délégués au théâtre commun.
- Les comportements adverses de construction, production, recherche et guerre restent en partie reconstruits.
  Les fichiers vanilla non encore lus et les hypothèses sont inventoriés dans l'audit.

## Commandes disponibles, depuis sim/

Ces commandes de campagne sont destinées à l'étape de calcul après le codage des mécaniques. Elles ne sont pas
exécutées pendant cette passe d'implémentation.

```powershell
python -m hoi.optimise 1948-01-01 --mode historical --method cem --space compact --pop-size 12 --generations 5 --seeds 1 2 3 --val-seeds 4 5 --racing --human-profile confirmed --workers 3
python -m hoi.optimise 1948-01-01 --mode non_historical --method evo --space full --pop-size 12 --generations 5 --seeds 1 2 3 --val-seeds 4 5 --workers 3
python -m hoi.optimise 1948-01-01 --mode historical --seeds 1 2 3 --workers 3
python -m hoi.optimise 1948-01-01 --mode historical --candidates mes_candidats.json
python -m hoi.optimise --evaluate output/optimisation_historical.json --mode historical --seed 4
python -m hoi.dashboard 1943-12-31 1 --policy output/optimisation_historical.json
python -m hoi.dashboard 1943-12-31 1 --mode non_historical --policy output/optimisation_non_historical.json
python -m hoi.dashboard 1943-12-31 1 --baseline
```

Le fichier `mes_candidats.json` contient une liste d'objets de stratégie, chacun remplaçant les paramètres par
défaut. Un objet peut contenir `production_schedule`, de forme `{date_ISO: {équipement: poids}}`. Ce sont des
candidats à mesurer, pas des recommandations préalablement établies. Les exports indiquent les limites et
fournissent les commandes de rejeu.

## État de validation de cette passe

Suite complète après intégration finale : **353 tests OK en 430,707 s** (`output/final_impl_tests_complets.log`), incluant tous les nouveaux modules (`naval_doctrine`, `operations`, `defensibility`, `optimizer`, `fast_sim`, `civil_war`, `majors`, `armies`, `dossier`) et les tests d'intégration (`test_teamwork_integration`, `test_final_implementation_integration`). Un benchmark court diagnostique de `CEMOptimizer` sur checkpoint moteur (`1936-01-01` → `1936-03-01`, `pop_size=3`, `generations=2`, `workers=2`) s'est exécuté en `111,823 s` pour `7` simulations (`output/benchmark_cem_smoke.json`). L'option `--fast` (`fast_sim.run_fast`) permet des recherches préliminaires rapides dans un artefact séparé (`*_fast.json`, refusé par `policy.load_search`), en attendant l'exécution complète 1936–1948 sur le simulateur détaillé. Aucune vidéo n'a été produite pendant cette passe.

## Mise à jour d'exécution du 6 décembre 2026 (soir)

- **Accélération moteur et nouveaux outils** : gains ~2,7× sur 213 jours (`89,44 s → 32,98 s`), orchestrateur multi-fidélité `tools/run_full_optimization.py` et interface HTML interactive autonome `hoi/viewer.py` (`output/interface_campagne_allemagne.html`, `404 883` octets ; `tests/test_viewer.py` : `1` test OK en `0,033 s`).
- **Exemples produits** : recherches rapides CEM (`5/5` victoires `fast_sim`, IC Wilson 95 % `[0,566 ; 1,0]`) dans `output/optimisation_historical_fast.json` et `output/optimisation_non_historical_fast.json` ; vidéo historique `output/exemple_historique_1936_1941.mp4` (`599` images, `9,33 Mo`, graine `1`, `--baseline`).
- **Blocages constatés avant certification 1948** :
  - L'exécution détaillée `Stage B` `historical` (~48 min, graines `1` et `2`) a donné `0/2` victoires (`0,5` survie) pour `(DEFAULT, best_fast)` puis a été refusée à l'export (`RuntimeError: Code or game inputs changed during the search`) en raison d'éditions concurrentes dans `sim/hoi/` (`NUIT.md`, `18:12`–`18:43`).
  - La suite complète `output/goal_final_tests.log` compte `404` tests en `459,862 s` (`400` OK, `3` échecs + `1` erreur sur `world.join_faction` à tension nulle).
  - En conséquence, `output/optimisation_historical.json` et `output/optimisation_non_historical.json` conformes à `policy.load_search` restent à générer une fois le code `sim/hoi/` stabilisé, les 4 tests corrigés et la calibration UK/URSS effectuée.
