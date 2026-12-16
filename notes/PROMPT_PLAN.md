# Directive à l'agent : plan de la stratégie totale de l'Allemagne (HOI4)

## Ta mission

Écris `sim/PLAN.md` : le plan d'un travail qui détermine la stratégie complète de l'Allemagne pour un joueur de
Hearts of Iron IV, c'est-à-dire quelles actions faire en jeu à chaque instant et dans chaque situation, et quelles
stratégies sont rentables ou non.

**N'écris aucun code et ne modifie aucun autre fichier.** Quand le plan est écrit, résume-le et arrête-toi : il doit
être validé avant toute implémentation. Réponds en français et tutoie.

## 1. Lis d'abord

Dossier du projet : `C:\Users\porti\Desktop\Mod HOI4`. Jeu (1.20.1.0) :
`E:\SteamLibrary\steamapps\common\Hearts of Iron IV`.

| Fichier | Ce qu'il contient | Confiance |
|---|---|---|
| `sim/METHODE.md` | proposition d'objectif et de méthode | **non validée** : suis-la ou critique-la |
| `sim/FOCUS_AUDIT.md`, `focus_audit.py` | durées, emboîtement, usines, combinaisons impossibles | calculé sur les fichiers, pas vérifié en jeu |
| `sim/RULES.md` | voies des focus allemands vers chaque pays d'Europe, garanties | table des voies écrite à la main |
| `sim/MECANIQUES.md` | les mécaniques du jeu et ce qui manque | dossiers tous classés ; poids jugés, non calculés |
| `sim/COVERAGE.md`, `README.md` | ce que le simulateur lit et simule | à vérifier |
| `sim/CAMPAIGN.md` | campagne européenne | **incomplète, ne pas s'y fier** |
| `sim/FOCUS_SEARCH.md`, `CHAIN.md` | recherches sur les focus et enchaînement | calculés avant une correction de `game.py` : à relancer |

## 2. L'objectif

Ce que le joueur a en tête : faire capituler ses ennemis principaux, régler le sort de ses ennemis probables futurs,
et avoir une capacité industrielle assez forte pour faire levier et se défendre face à tout ennemi modéré. Jalons :

1. sécuriser **tout le continent européen** (un allié ou un satellite compte comme sécurisé) ;
2. **faire capituler le Royaume-Uni** et sa faction ;
3. vaincre l'**URSS** ;
4. tenir la position face aux agresseurs restants.

La mesure est la probabilité d'atteindre cet état final avant une date limite, puis la date, la marge de sécurité
et la difficulté d'exécution. Pas de somme pondérée : l'industrie ne rapporte rien en route, elle compte dans l'état
final. La logique des **factions** (membres, majeurs, capitulation d'un camp, entrée en guerre) est au centre. Les
décisions se prennent avec une information incomplète et asymétrique, par un joueur aux capacités limitées
(attention, erreurs, respect imparfait du plan).

Les étapes ne sont pas indépendantes. Ne les optimise pas séparément sans mesurer ce que la séparation fait perdre.
Si un autre ordre (l'URSS avant le Royaume-Uni) donne de meilleures chances, montre-le et demande.

## 3. Règles obligatoires

- **Avant de modéliser une action, lis dans les fichiers ce qui la permet ou l'interdit, et montre-le.** Une
  première campagne a été rejetée parce qu'elle attaquait n'importe quel voisin à n'importe quelle date.
- **Ne lance pas le jeu** et ne demande pas de le lancer. On travaille avec les fichiers et les journaux présents.
- Rien de mémoire ou d'un wiki sans le signaler. Ce qui est codé dans le moteur (combat, ravitaillement, une partie
  de l'IA, fin de guerre) est une hypothèse : dis quelles conclusions en dépendent.
- Aucune simplification silencieuse. Chaque affirmation est marquée : lue, simulée, vérifiée, ou supposée.
- En lecture seule : le mod (`common/`, `interface/`, `localisation/`), `papier claude/`, `paper/`.
- Pour Python : `PYTHONDONTWRITEBYTECODE=1`, 12 cœurs disponibles.

### Tout simuler, sauf ce qui est démontré mineur

**Par défaut, chaque mécanique du jeu entre dans le simulateur.** En écarter une demande une démonstration :

- un modèle grossier ou une borne de son effet, montrant que ni la décision ni l'issue ne changent au-delà du bruit
  de simulation. Ne pas avoir de modèle ne prouve rien ;
- une exclusion **par stratégie et par phase**, revérifiée quand la stratégie change. Exemple : si le calcul montre
  que la marine allemande est inutile, on ne la simule pas dans les calculs de cette stratégie ; elle redevient à
  examiner pour un débarquement, un blocus ou un théâtre ravitaillé par mer ;
- renoncer à investir soi-même n'efface pas l'adversaire : ses effets (convois coupés, blocus, débarquements)
  restent représentés tant qu'ils pèsent ;
- la démonstration figure dans le tableau de couverture.

Le modèle rapide qui sert à chercher respecte la même règle, au besoin sous forme agrégée. Sinon la recherche
choisit des stratégies que le jeu ne permet pas de tenir.

### Le ravitaillement est obligatoire

Aucune conclusion sur une guerre sans lui. Les résultats actuels (`WAR.md`, `CHAIN.md`, `CAMPAIGN.md`) n'en ont
pas. Dans les fichiers :

- `00_defines.lua`, bloc `NSupply` : ravitaillement de la capitale (5 + 0,3 par usine civile + 0,6 par militaire +
  0,4 par chantier), portée depuis la capitale, les dépôts et les ports, débit des rails (10 + 5 par niveau),
  infrastructure, points de victoire, fleuves, motorisation des dépôts (60 camions), trains, camions et leurs pertes,
  conversion des rails capturés, déplacement de la capitale de ravitaillement ;
- `map/supply_nodes.txt` et `map/railways.txt` : le réseau de départ ;
- `common/terrain/00_terrain.txt` : pénalités de flux et usure des camions ;
- `common/units/` : consommation par bataillon, réduction par la compagnie logistique ;
- bloc `NMilitary` : 72 heures de réserve, puis pénalités d'organisation, de vitesse, d'attaque et de défense,
  attrition, pénalités de carburant ;
- `common/buildings/` : coût des dépôts, des rails, des ports.

Les constantes sont lues ; **la propagation du flux et le partage entre unités sont dans le moteur**. Le modèle sera
une reconstruction : dis comment tu l'encadres et quelles conclusions en dépendent. Les décisions du joueur sur le
ravitaillement (rails, dépôts, ports, motorisation, trains et camions produits, taille des armées par front) sont
des inputs à optimiser.

### Le moteur : approcher, sans prétendre au détail

Les données et les constantes sont en fichiers texte ; les algorithmes (ordre des calculs, choix des cibles,
propagation du ravitaillement, code de l'IA) sont compilés dans `hoi4.exe`. Ne le décompile pas. Le détail exact
n'est pas requis : **une règle approchée suffit si les conclusions tiennent quand on la fait varier**. Sources, dans
l'ordre :

1. les fichiers du jeu : constantes et leurs commentaires, `documentation/` (conditions, effets, modificateurs) ;
2. les journaux de développement de Paradox et les analyses de joueurs, datés et marqués « seconde main ». Le wiki
   officiel et le forum bloquent la lecture automatique : ne contourne pas ce blocage ; une recherche web donne des
   résumés. Le dossier `wiki/` livré avec le jeu est ancien et presque vide sur ces sujets ;
3. les sauvegardes déjà présentes (78, au format binaire), pour confronter le modèle à des parties réelles. Les lire
   demande un décodeur tiers (la bibliothèque `hoi4save` du projet rakaly) et une liste de noms de champs, dont je
   n'ai vérifié ni la disponibilité ni la compatibilité avec la 1.20. **Demande avant tout téléchargement** ;
4. à défaut, une hypothèse avec une plage de valeurs.

## 4. Tous les inputs du joueur

`sim/MECANIQUES.md` relève 45 mécaniques : 31 absentes du simulateur, 14 partielles. Le plan doit placer **chacune**
dans un lot, ou donner la démonstration qui permettra de l'écarter. Parmi les oubliées les plus lourdes : plan de
bataille et encerclement, expérience (elle limite les changements de modèles et de variantes), attrition et
fiabilité, bombardement stratégique, maîtrise des doctrines, satellites, plans et modèles de divisions de l'IA.

Fais ensuite l'inventaire de tout ce que le joueur peut faire, tiré des fichiers. Au moins :

| Domaine | Inputs |
|---|---|
| Politique | focus (toutes les branches, focus continus), décisions et missions, événements, lois, conseillers, état-major, esprits nationaux, bons MEFO, pouvoir politique |
| Diplomatie | buts de guerre, garanties, pactes (dont Molotov-Ribbentrop), accès militaire, volontaires, prêt-bail, commerce, marché international, appels aux armes, conférences de paix |
| Faction | création et modèle, règles (adhésion, guerre, appel aux armes, paix), objectifs, influence, améliorations |
| Occupation | lois d'occupation, résistance, collaboration, garnisons |
| Économie | constructions (type, état, ordre), lignes de production, conversions, réparations, ressources, énergie, carburant, organisations militaro-industrielles |
| Recherche | emplacements et ordre, doctrines, projets spéciaux |
| Conception | chars, avions, navires, modules, variantes |
| Terre | modèles de divisions, entraînement, déploiement, généraux, armées, fronts, plans, offensives, ravitaillement, forts, débarquements, parachutages, raids |
| Air et mer | escadres, zones et missions, flottes, convois, mines, supériorité pour débarquer |
| Renseignement | agence, agents, opérations, chiffrement |
| Temps | le moment de chaque action |

Pour chaque ligne : fichiers sources, ce qui autorise ou interdit, statut prévu (variable optimisée, règle fixée et
pourquoi, ou écartée avec la démonstration de la section 3). Ajoute les mécaniques que le joueur subit sans les
choisir : ravitaillement, carburant, météo, terrain, attrition, ressources, effectifs. Dis à quel grain chaque domaine est décidé, surtout les
ordres tactiques, et comment mesurer ce que ce grain fait perdre.

## 5. Les focus : durées, emboîtement, récompenses

Faits tirés des fichiers (`FOCUS_AUDIT.md`) :

- **Durées** : coût × 7 jours. Sur les 387 focus accessibles : 13 de 14 jours, 5 de 28, 225 de 35, 124 de 70,
  15 de 140, 5 de 280. La guerre ne change pas la vitesse ; au plus 10 jours sont mis de côté sans focus choisi.
- **Emboîtement** : 438 focus dans un seul arbre, dont 51 masqués avec les extensions installées. 31 exigent
  plusieurs branches (ET), 83 offrent des routes au choix (OU), 87 en excluent un autre, 81 ont un contournement
  (`bypass`), 13 une annulation, 14 un effet dès la sélection.
- **Usines civiles** : 16 focus accessibles peuvent en donner, 8 de façon sûre et jusqu'à 20 de plus sous condition.
  Ces totaux additionnent des branches exclusives : aucune partie ne les obtient tous. Exemples : plan de quatre ans
  ou croissance économique (2, exclusifs, dès 1936-02), Reichswerke (2), réforme monétaire (2), barrage de la Ruhr
  (2, 70 jours), Philipp Holzmann (2, 140 jours), nationalisations (3), miracle économique (2, au plus tôt 1937-05,
  490 jours de chaîne).
- D'autres donnent des usines militaires, des chantiers navals, des emplacements de construction ou un emplacement
  de recherche.

Exigences pour le plan :

- traiter l'ordre des focus comme un **ordonnancement** : durée réelle, date de chaque récompense, coût de ce qu'on
  repousse, et non un simple nombre de focus (`optimize.chain` minimise aujourd'hui le nombre, pas les jours) ;
- compter aussi les décisions et les esprits nationaux qui changent les usines, la vitesse ou les biens de
  consommation (non recensés) ;
- combler les manques connus du simulateur : conditions non évaluées (`check_variable`, `has_tech`,
  `is_special_project_completed`, `has_wargoal_against`, `is_on_continent`, `has_state_flag`, `has_character`,
  `controls_province`…), emplacements de recherche, contournements, jours mis de côté ;
- garder le contrôle croisé de `focus_audit.py` (comptage indépendant contre simulateur) après chaque changement.

## 6. N'énumérer que des parties possibles

Élimine l'impossible **avant** de simuler, dans cet ordre :

1. **Statique et exact** : extensions, focus masqués, prérequis ET/OU, exclusions, gouvernement. C'est fait pour les
   focus (`Audit.solve` dans `focus_audit.py`) ; étends-le aux doctrines, recherches, décisions et lois.
2. **Dates** : une stratégie qui ne tient pas dans les durées avant son échéance est écartée.
3. **État** : conditions de disponibilité, buts de guerre, garanties, factions, ressources, évaluées pendant la partie.

N'élimine jamais sur une condition que tu ne sais pas évaluer : marque-la « indéterminée ».

Résultat actuel : 1 296 combinaisons de grands choix testées, 321 possibles, 975 écartées.

- Voie historique : 318 sur 324. Les 6 écartées réunissent Danzig contre la Slovaquie, l'Axe Rome-Berlin,
  l'influence sur le Benelux et le focus de débarquement en Angleterre.
- Monarchiste, démocratique, communiste : 1 sur 324 chacune, parce que tous les choix testés sont des focus de la
  voie historique. **Ces branches ont leurs propres choix, à définir** avant toute comparaison.
- Seules des combinaisons **de focus** sont écartées : une guerre ou un débarquement peut rester possible sans le
  focus correspondant.
- Durées minimales (focus seuls, conditions ignorées) : Pologne et France, 7 focus et 343 jours ; avec le
  débarquement, 8 et 378 ; pacte puis guerre contre l'URSS, 15 et 728.

Le « 432 » de `METHODE.md` est le produit brut d'une table de squelettes : établis la liste de ceux qui passent ces
tests.

## 7. Ce que le mod a déjà tenté, et ce que ça vaut

D'après la lecture des scripts, des résultats et du seul journal de partie. Rien n'a été rejoué en jeu.

| Tentative | Ce qu'elle fait | Verdict |
|---|---|---|
| Conseiller en jeu (`opt_advisor_math.txt`) | cherche le mois de bascule des usines civiles vers militaires en maximisant une production pondérée | maximise une production, pas la victoire ; justesse non vérifiée |
| « Auto-apprentissage » (`tools/hoi4_self_learner.py`) | optimise par entropie croisée l'économie de 7 pays dans un modèle mensuel sans combat ; objectif : production militaire cumulée | **n'apprend rien des parties** : le chemin de `game.log` est déclaré mais jamais lu, la graine est fixe. Le « +68 % » pour l'Allemagne se mesure contre sa propre référence, dans son propre modèle |
| Réseau de neurones (`tools/hoi4_ml_trainer.py`) | 8 → 12 → 4, affiche en jeu une « probabilité de victoire » et des parts de chars et d'avions | les réponses à apprendre viennent de **formules écrites à la main** ; le R² de 0,99 mesure la copie de ces formules, pas le jeu. Ce n'est pas une probabilité de victoire |
| Apprentissage avec les parties | ajoute les états du journal aux données | seuls les états entrent, jamais l'issue ; d'après les effectifs, les mêmes lignes sont répétées 11 fois avant la séparation entraînement/test |
| Journal de partie (`tools/match_logs`) | 326 relevés, une seule partie allemande, 1936-01 à 1941-02 | le journal fonctionne, mais ne note ni les actions ni le résultat. Le délai avant la guerre y reste à 44 mois pendant cinq ans ; le script actuel, plus récent que ce journal, le corrige peut-être (non vérifié) |
| Guerre complète (`tools/hoi4_full_war_sim.py`) | Pologne, France, Royaume-Uni comme des barres de points de vie | seuils et vitesses choisis à la main : la préférence pour le débarquement (764 contre 548) en découle |
| Brouillard de guerre (`opt_advisor_intel_exploits.txt`) | masque les données ennemies selon `intel_level_over` | **à garder** comme modèle de ce que voit le joueur (non vérifié en jeu) |

Non examinés : le classement des améliorations d'agence, l'interface, les articles de `paper/` et la réplication de
`papier claude/`. Ne les utilise pas comme source sans les vérifier.

**Conclusion** : à ma lecture, aucune partie du mod n'apprend des résultats de parties et aucune n'a été confrontée
au jeu. À reprendre : le brouillard de guerre, l'idée d'un journal en jeu (avec actions et issue), la recherche par
entropie croisée comme algorithme. À ne pas reprendre : les probabilités et les guerres tirées de formules inventées.

## 8. Le monde réagit

Rien n'est acquis. Les autres pays suivent les règles du jeu : focus, `ai_will_do`, `ai_strategy`, poids
`ai_chance` des événements, tension mondiale, garanties, factions, règles de partie. À traiter au minimum : le pacte
avec l'URSS, le partage temporaire de la Pologne puis la rupture ; l'Espagne (guerre civile, pas d'adhésion sur
simple demande) ; la Finlande (elle peut refuser, son sort dépend de l'URSS) ; l'Italie, les Balkans, la
Scandinavie ; le Royaume-Uni et la France (garanties, offensives), dominions et colonies ; l'URSS ; les États-Unis
et le Japon.

## 9. Ce que le travail devra livrer

- **L'ensemble des trajectoires optimales** : par famille de stratégie, la meilleure trouvée et ses embranchements.
- Pour chacune, un **carnet d'actions daté** et reproductible en jeu.
- Le **tracé de toutes les actions du joueur** : allocations, troupes et déplacements, attaques, déclarations de
  guerre, constructions, focus, recherche, changements de production, nouveaux designs. Le journal d'actions existe
  dès la première version du simulateur.
- Des **cartes** à chaque étape.
- Un **verdict de rentabilité** par stratégie et par choix important : écart de probabilité de victoire avec la
  meilleure alternative, incertitude, tenue face aux hypothèses.
- Plus tard seulement, un article lisible par un joueur et intéressant pour un chercheur.

Stratégies à comparer au minimum : voie historique ; Royaume-Uni par débarquement, blocus ou Méditerranée ; URSS
avant ou après ; alliance durable avec l'URSS ; conquérir ou allier ; branches alternatives ; guerre précoce ou
tardive ; doctrines et compositions. Propose celles qui manquent.

## 10. Méthode attendue

Recherche **hiérarchique** (grande stratégie, puis focus, recherche et décisions, puis production et armée, puis
opérations), avec retour d'un niveau à l'autre. Parties nombreuses avec réactions tirées au sort, en parallèle ;
stratégies comparées sur les mêmes tirages, avec intervalles de confiance. Rentabilité mesurée en retirant un choix
et en réoptimisant le reste. Un modèle du joueur qui change réellement les trajectoires. Aucune « optimalité »
annoncée sans mesure de la qualité de la recherche.

## 11. Avant de planifier : cinq questions

Pose-les en une fois, chacune avec ta réponse par défaut :
1. Réglages de partie : IA historique, difficulté, règles de comportement des pays ?
2. « Vaincre » le Royaume-Uni et l'URSS : capitulation, ou une paix suffit-elle ? Date limite ?
3. Toutes les branches idéologiques de l'Allemagne sont-elles permises ?
4. Les exploits du jeu sont-ils autorisés ?
5. Quel joueur modéliser : débutant, confirmé, expert ? Pause illimitée ?

## 12. Format de `sim/PLAN.md`

1. Les réponses obtenues ou les défauts retenus.
2. Ce qu'on garde, réécrit et jette (simulateur et mod).
3. L'inventaire des inputs, des réactions et des mécaniques de `MECANIQUES.md`, avec leur statut et leur lot.
4. Le problème de décision, en clair puis en mathématiques.
5. L'architecture du simulateur et de la recherche, dont l'ordonnancement des focus et l'élimination de
   l'impossible, avec une estimation du temps de calcul.
6. Des lots ordonnés : dépendances, livrable visible, critère d'acceptation, effort estimé.
7. Les risques, ce qui est hors d'atteinte, et ce qu'on ne pourra pas conclure.

À garder en tête sur l'existant : dans `CAMPAIGN.md`, toutes les alliances sont acceptées (faux pour l'Espagne et la
Finlande), le pacte avec l'URSS est absent et la Pologne prise entière, les Alliés sont passifs, l'armée atteint
environ 300 divisions, toutes les guerres réussissent, et il n'y a ni air, ni marine, ni ravitaillement, ni forts.
