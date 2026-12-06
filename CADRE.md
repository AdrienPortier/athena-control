# Le cadre de simulation

État réconcilié du code le 6 décembre 2026. Relevé détaillé : [RECONCILIATION.md](RECONCILIATION.md).
Suivi de la reprise : [AVANCEMENT.md](AVANCEMENT.md). Aucun comportement n'est validé dans HOI4.
L'ancien cadre, avec ses mesures et hypothèses historiques, est conservé dans
`output/CADRE_avant_reconciliation_2026-12-06.md` ; ses mentions d'absence ne décrivent plus le code actuel.

## Règles du cadre

1. Un monde commun à tous les pays ; le joueur remplace le choix de l'IA dans les points de décision prévus.
2. Lire les paramètres et restrictions disponibles dans les fichiers du jeu. Documenter les valeurs copiées et les formules reconstruites.
3. Distinguer une donnée chargée, un état stocké, une fonction accessible et une mécanique effectivement appelée.
4. Une action conditionnelle exige des conditions évaluées vraies. Un résultat inconnu doit bloquer ; les écarts repérés restent dans le plan jusqu'à correction.
5. Vérifier la conservation et la cohérence par tests. Un test interne ne démontre ni l'équivalence avec HOI4 ni tous les invariants de campagne.
6. Journaliser date, cause et origine. La présence d'un journal ne prouve pas encore le rejeu complet de toutes les actions.

## État réel des mécaniques

| Domaine | Code actif | Limites encore ouvertes |
|---|---|---|
| Monde et interpréteur | pays/États de 1936, scripts, focus, événements, décisions, journal | gestionnaires partiels ; couverture des noms différente de la complétude mécanique |
| Politique et diplomatie | lois, idées, justifications, factions, stratégies et guerres | hypothèses d'IA, effets manquants, trajectoires non évaluées ; guerres civiles/élections reportées |
| Stratégies | catalogue manuel avec vérification des références et des conditions | pas de génération exhaustive ni politique jouable par famille |
| Construction et production | files, coûts/plafonds, énergie, ressources, efficacité et stocks | efficacité moyenne par ligne ; IA sans politique complète de rails/dépôts/forts ; conception avec XP incomplète |
| Commerce et carburant | ressources, droits, raffineries, réserves et consommation terre/air/mer | achats outre-mer non contraints par les convois/blocus ; marché/subventions/CIC en partie stockés |
| Recherche et doctrines | technologies, partage et bonus de recherche MIO ; doctrines terre/air | doctrine navale absente ; réductions de coût et bonus de maîtrise aériens encore à raccorder |
| Personnages et MIO | chefs/conseillers, modificateurs, généraux agrégés, rôles partiels | choix d'embauche et cycle MIO incomplets ; légalité des conseillers inconnue à corriger |
| Armées et combat | effectifs, équipement, entraînement, renforts, combat horaire, terrain, tactiques, météo, généraux | commandement agrégé, plans heuristiques, capture/fiabilité/attrition matérielle incomplètes |
| Ravitaillement | rails/dépôts/ports, portée/capacité, camions disponibles et pénalités | trains supposés disponibles, camions sans usure ; livraison aérienne non intégrée |
| Occupation | résistance, conformité, lois, garnisons en hommes, rendements | équipement des garnisons, collaboration et sabotage des bâtiments incomplets |
| Air | portée/bases, entraînement, redéploiement, météo, doctrines, combats, appui, bombardement/logistique | escadres agrégées, ordres joueur incomplets, pas de groupes embarqués ni livraison de ravitaillement aérien |
| Marine | navires/convois produits, combats simplifiés, sous-marins, mines, réparations, blocus et torpilleurs | hypothèses fortes ; doctrine, porte-avions et ressources des coques manquants ; commerce non raccordé |
| Débarquements | transports/canaux, côtes vides et assauts préparés sur côtes défendues | préparation/supériorité pas uniformes, rapport naval global plutôt que contrôle des zones de route |
| Parachutages et raids | fonctions de légalité et de capacité | pas de cycle d'ordres/préparation/exécution ; une fonction testée n'est pas une opération jouée |
| Paix et satellites | conférences à la capitulation, autonomie et contributions | pas de conférence globale complète ; commandement du suzerain non intégré ; conservation des ressources à vérifier |
| Renseignement | agence, réseaux, niveaux et vue raccordée dans cette reprise | opérations absentes ; coûts/délais et cibles heuristiques ; collaboration non appliquée à l'occupation |
| Projets spéciaux | effets de complétion, percées et déblocages | pas de cycle de scientifiques/laboratoire/prototypes/recherche |
| Joueur et recherche | heuristique allemande à cinq paramètres, recherche exploratoire sur graines communes | objectif provisoire, pas de modèle humain ni politique entièrement limitée à l'observation ; optimisation finale différée |
| Sorties | cartes, courbes, journal, vidéo et redessin depuis pickle | données écrites à la fin ; pas de reprise périodique du moteur ni de rejeu depuis les seules actions |

## Ordre de travail avant les campagnes

Les consignes récentes du §0 bis de `PLAN.md` priment sur l'ancien ordre de ce cadre.

1. Réconcilier plan/code et corriger les raccordements ciblés, avec tests courts et intégration.
2. Compléter les grosses mécaniques des lots 3 à 8 et leur interface de choix, en parallèle sur des fichiers distincts.
3. Traiter les guerres civiles et détails reportés après ces grosses mécaniques.
4. Implémenter l'objectif réel et la politique sous information limitée ; profiler et prévoir des points de reprise du moteur.
5. Ensuite : calibrage, campagnes multi-graines, recherche et sensibilité ; vidéos des conduites retenues.

Pas de série de campagnes ni de nouvelle simulation longue pendant cette reprise, sauf demande explicite.
Aucun téléchargement, lancement du jeu ou changement des répertoires protégés dans cette passe.

## Preuves et hypothèses

Les hypothèses actuelles sont attachées aux modules : `engine`, `industry`, `forces`, `doctrine`, `air_doctrine`,
`war`, `supply`, `combat`, `weather`, `occupation`, `air`, `navy`, `sea`, `intel`, `view`, `peace` et `subjects`.
Les quatre rapports `output/reconciliation_lots_*.md` relient les sous-lots aux fonctions et tests concernés.
`INTERPRETEUR.md` est un audit statique des noms reconnus : il ne prouve pas qu'une fonctionnalité stockée est exécutée.

La trajectoire antérieure graine 1/hash 0 atteint le 31 décembre 1943 en 1 476,8 secondes, avec 1 693 relevés.
Elle montre cette exécution précise avant les raccordements actuels ; elle ne ferme pas le lot 8 jusqu'en 1948,
ni les critères de fidélité, de probabilité de victoire ou d'optimalité. Les contrôles de cette reprise sont
consignés dans `RECONCILIATION.md` avec leurs journaux de tests.
