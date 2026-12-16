# Un moteur d'Athena généré par programme (version 4)

## La méthode en dix lignes (17/12/2026, **proposée, pas encore approuvée** ; rapports : AVIS_AGENTS.md)

1. Copier par le jeu lui-même : comparer à un pas, depuis l'état vrai d'une sauvegarde. Oui pour l'économie ; non, sauf en statistique, pour la guerre et l'IA.
2. Premier moteur : Athena tel qu'il est, au lieu de repartir de rien (les agents ne le connaissaient pas).
3. Ne copier que ce dont l'objectif dépend : construction, usines, biens de consommation, focus, recherche.
4. Variable fausse : chercher ses causes en faisant varier une chose à la fois (mod), puis la formule ; accepter seulement sur des situations neuves.
5. Copie suffisante quand elle classe les stratégies comme le jeu (au moins 8 paires sur 10).
6. Stratégie : recherche en masse **dans la copie** (évolution ou arbre), puis les meilleures rejouées dans le jeu ; chaque écart corrige la copie.
7. La recherche directe dans le jeu n'est qu'un concurrent et une mesure du hasard. On annonce « la meilleure trouvée », jamais « optimale ».
Pas encore essayés : la découverte des causes par variation, le modèle local, la marche en roue libre, le classement de deux stratégies.

## Contexte : ce qui ne va pas

Aujourd'hui Athena est écrit à la main, règle par règle, et le papier cherche les règles manquantes à partir du **score d'une campagne entière**. Ce signal est trop pauvre : une partie d'une heure donne un nombre, où toutes les règles et constantes se masquent (dans le papier, l'alarme reste muette quand on cache une constante).

Or le jeu écrit son état complet dans ses sauvegardes, en texte. Cela donne **une erreur par variable et par jour**. C'est ce signal général qu'il faut exploiter. Les règles écrites à la main et le tableau des interrupteurs de combat en étaient des substituts.

**Que font les physiciens ?** Ils fixent d'abord ce qui est observable, cherchent ce qui se conserve, font varier une chose à la fois, ne modélisent qu'à la précision utile au but, et laissent les erreurs désigner l'expérience suivante. Nous avons deux avantages sur eux : on peut fabriquer les situations (mods), et peut-être modifier l'état puis le recharger.

## D'où vient la méthode

Quatre agents indépendants, sans connaître notre approche.
- **Trois convergent** (physique, apprentissage automatique, analyse de programmes) : un moteur fait de petites règles générées, corrigées automatiquement à chaque écart avec le jeu.
- **Le quatrième conteste la copie** : chercher les stratégies directement dans le jeu. On le garde comme **concurrent à battre**.

Aucun ne promet une copie exacte ni une stratégie prouvée optimale.

## La méthode

**Un seul programme** (`python -m autoengine build`), sans clic de votre part. Entrées : le dossier du jeu et le jeu lui-même. Sorties : un moteur et un rapport de ce qu'il couvre.

1. **Lire** les fichiers du jeu : données, constantes, scripts. Cette partie est compilée, pas apprise.
2. **Découvrir** les variables d'état à partir des sauvegardes. Aucune liste écrite à la main.
3. **Une petite règle par famille de variables**, avec ses entrées déclarées. L'ensemble forme le graphe de dépendances : la structure de fonctionnement.
4. **Boucle :**
   - lancer des situations dans le jeu ;
   - comparer à un pas, en partant du vrai état, pour que les erreurs ne s'accumulent pas ;
   - isoler la première variable fausse ;
   - réparer cette seule règle par **recherche automatique de formules** (voir ci-dessous) ;
   - n'accepter que si la réparation tient sur toutes les expériences passées et sur des pays jamais vus ;
   - quand deux règles restent possibles, fabriquer la situation qui les sépare.
5. Après une mise à jour du jeu : relancer la découverte des variables (les mécaniques nouvelles n'apparaissent pas en rejouant les anciennes expériences), rejouer les expériences, réparer ce qui casse.

**Trois mesures, et non une.** Une erreur à un pas peut être bonne alors que le moteur dérive. On suit : l'exactitude à un pas **par famille**, avec sa tolérance ; l'erreur quand le moteur tourne seul sur des mois ; et surtout sa capacité à **classer deux stratégies comme le jeu**.

**Qui trouve les formules : gratuit, chez vous.**
- **Le programme d'abord, sans modèle de langage.** Il essaie des formules bâties avec quelques formes (stock + entrées − sorties ; compteur qui avance et se déclenche à un seuil ; valeur de base × modificateurs ; somme, minimum, maximum sur une liste ; arrondis). Vérifier une formule est rapide, il peut donc en essayer des millions. Les entrées d'une variable sont trouvées en modifiant le jeu et en regardant ce qui bouge.
- **Le modèle local en renfort** (`qwen2.5-coder:7b`, déjà installé) : quelles variables et quelles constantes des fichiers essayer en premier, quoi tenter quand la recherche échoue. Une réponse fausse ne coûte rien, elle est rejetée par les tests.
- **Règle non trouvée :** elle est écrite dans un rapport. Vous pouvez, quand vous voulez, me la confier dans une séance normale. Rien d'automatique.
- Essayer un modèle plus gros (environ 9 Go, plus lent) reste possible ; je vous demanderai avant de le télécharger. Le jeu et le modèle se partagent la carte graphique, donc ils tournent l'un après l'autre.

**Ce qu'on n'apprend pas :** la suite des tirages au hasard (lois statistiques), le code de l'IA (modèle statistique, ou le vrai jeu), l'affichage.

**Stratégie, menée dès le début et non à la fin.**
- **Objectif :** votre phrase → le modèle local la traduit en un score sur les variables, à partir de modèles de scores ; il vous le redit en clair et vous confirmez.
- **Stratégie :** une suite d'actions de menu (focus, recherche, construction, production, modèles de divisions), chacune avec une date ou une condition.
- **Recherche :** variantes générées, essayées, mutées ; les finalistes sont rejoués sur au moins 10 parties à hasard différent.
- **Exécution :** la stratégie est traduite en mod. On mesure l'obéissance du pays **par type d'action**.
- **Promesses :** d'abord des objectifs économiques seulement. Les objectifs militaires viennent quand le combat est mesuré.
- **Sortie :** la liste ordonnée d'étapes. La meilleure peut être rejouée à la main par vous, seul contrôle qu'elle vaut pour un joueur.

**Athena actuel** (41 000 lignes) : gelé. Le programme part sans lui, ce qui prouve qu'il régénère. Il sert ensuite de point de comparaison ; si une famille échoue, son ancien code peut être donné en indice, et c'est noté.

## Étapes, avec porte d'arrêt à chacune

Durées approximatives, non mesurées pour ce qui est nouveau.

| Étape | On vérifie | Si ça échoue | Durée |
|---|---|---|---|
| **0. Prises sur le jeu** | charger une sauvegarde sans clic ; deux relances identiques ; comparer continu et « sauver puis recharger » ; une sauvegarde modifiée se charge ; au moins 90 % des choix imposés sont suivis | sans chargement : repartir de situations créées par mod, plus lent. Sans obéissance du pays : pas de stratégie vérifiable, on en parle avant de continuer | une demi-journée |
| **1. Pilote dans le vrai jeu** | deux règles retrouvées par le programme seul, sur votre machine : une simple (stocks d'équipement) et une difficile (partage d'une pénurie), exactes sur au moins 95 % des situations neuves ; on mesure le temps de calcul et ce que le modèle local apporte | **risque principal** : si la difficile échoue, la méthode ne trouvera que les règles simples, et on le dit avant d'aller plus loin | une demi-journée, plus la recherche en fond |
| **1 bis. Recherche directe, en parallèle** | première liste d'étapes sur un objectif économique, sans moteur ; bruit entre parties mesuré | si le hasard masque les écarts entre stratégies, plus de parties ou objectif plus large | quelques heures de préparation, puis des parties en fond |
| **2. Économie dans le jeu** | chaque famille économique exacte à un pas sur au moins 90 % des cas, sur des pays jamais vus ; stocks sous 5 % d'erreur à 90 jours en tournant seul ; 10 paires de stratégies classées comme le jeu dans au moins 8 cas | abandon ou changement de grammaire des règles | chiffrée après le pilote |
| **3. Stratégie avec moteur** | **doit battre la recherche directe à nombre d'heures égal** | on garde la recherche directe et le moteur ne sert plus qu'à filtrer | à chiffrer après l'étape 2 |
| **4. Guerre et IA** | lois statistiques, précision seulement là où le score y est sensible | **peut ne jamais converger** ; on le dira | à chiffrer |

## Limites à accepter

- Copie exacte : visée pour l'économie, la recherche, la politique. Pas pour le combat ni l'IA.
- Stratégie : « la meilleure trouvée, vérifiée dans le jeu », pas « optimale prouvée ».
- Les ordres de front ne sont sans doute pas imposables par script (à vérifier) : la conduite des batailles resterait à l'IA du jeu.
- Une information absente de la sauvegarde ferait échouer certaines règles ; l'étape 0 la cherche.

## Le papier (réécrit seulement après la porte de l'étape 2)

| Avant | Après |
|---|---|
| 1 Introduction | 1 Introduction, réécrite |
| 2 La double boucle et Forge | 2 Le jeu comme système observable : état, actions, objectif |
| 3 Garanties (calibration, arrêt, croissance) | **3 Générer le réplica** (nouveau cœur ; règles de rejet, d'identification et certificat actuels) |
| 4 Chercher dans Athena | 4 D'un objectif à une liste d'étapes (ordre des scores, certificats, graines neuves) |
| 5 Sept expériences sur Forge | 5 Résultats sur Hearts of Iron IV, mesurés seulement |
| 6 Hearts of Iron IV | 6 Limites |
| Annexes A, B, C | Preuves ; Forge comme banc d'essai à vérité connue, raccourci |

Sortent du papier, rangés dans le dépôt : convergence de la calibration et arrêt (3.3, 3.4), croissance de la stratégie (3.6), comparaison des méthodes de recherche (4.3, 4.4), expériences 1, 5, 6, tableau des interrupteurs de combat. C'est plus de 15 % des énoncés : **approuver ce plan vaut accord pour cette refonte**.

## Vos décisions (approuver vaut accord sur les trois)

1. **Aucune dépense :** le programme tourne hors ligne, avec le modèle local. Pas de Claude Code automatique, pas de clé d'API.
2. **Refonte du papier** selon le tableau ci-dessus.
3. **Athena écrit à la main gelé.**

Point à vérifier de votre côté ou du mien : les conditions d'utilisation de Paradox sur l'automatisation. Rien n'est décompilé.

## Technique

- Nouveau dossier `autoengine/`. Repris : `clausewitz.py`, `tools/run_probe.py`, `tools/game_guard.py`, `tools/save_guard.py`, `tools/lab_lines.py`, `tools/save_lines.py` ; `hoi/control_game.py` (Forge) comme simple test de la boucle, sans valeur de preuve sur HOI4. `mod/` n'est pas touché.
- Sauvegardes protégées à chaque lancement, jeu caché et sans son, durée annoncée avant.
- Précédents trouvés par recherche, **non relus** (à lire avant de les citer) : WorldCoder, PoE-World (règles écrites par modèle de langage et corrigées sur observations).
- Critique par un second agent à chaque porte ; comptes rendus courts en fin d'étape.

## Vérification

Chaque porte du tableau a son critère chiffré, fixé ici. Le programme écrit à chaque tour sa couverture (variables expliquées sur variables qui changent) : c'est la mesure unique d'avancement.

## Résultats au 16/12/2026 (soir)

**Étape 0.**
- Charger une sauvegarde : échec avec quatre lignes de commande (`-start_save` seul, sans extension, avec `-auto_run`, `--continuelastsave`), Steam fermé puis ouvert. On part donc de situations créées par mod ; la modification d'une sauvegarde n'a pas pu être testée.
- Répétition : deux lancements du même mod n'ont pas la même graine ; au 12 janvier, 2,9 % des variables diffèrent (0,4 % pour la production). Toute comparaison de stratégies demande des répétitions.
- Obéissance (France, partie témoin sans ordres contre deux parties avec ordres) : focus, recherche (3 sur 3) et construction en file suivis 2 fois sur 2, absents du témoin ; production partielle 2 fois sur 2 (5 usines demandées, 2 actives). Non testés : modèles de divisions, ordres de front. `add_building_construction` donne le bâtiment au lieu de le mettre en file.

**Étape 1.** Parts exactes sur les pays non vus, règle contre « rien ne change ».
- Reliquat d'une chaîne : 99,3 % contre 6,4 % (paix) ; 90,4 % contre 12,4 % (guerre, règle de paix appliquée telle quelle).
- Stocks : 95,8 % contre 60,6 % (paix) ; 84,3 % contre 69,8 % (guerre). Une recherche refaite sur la guerre ne la retrouve pas : le plafond de formules est atteint avant.
- Vitesse d'une chaîne : forme retrouvée après avoir élargi le langage, donc pas à l'aveugle ; 44,8 %.
- Partage d'une pénurie (règle difficile) : **non tentée**, ses entrées (ressources de chaque matériel dans les fichiers, ordre des chaînes) ne sont pas fournies au chercheur. La porte de l'étape 1 n'est donc pas franchie.

**Étape 1 bis** (recherche directe) : pas commencée.
