# Comment atteindre la trajectoire optimale

Proposition à valider. Rien n'est implémenté.

## En bref

- L'objectif n'est **pas une somme pondérée**. C'est la probabilité d'atteindre un **état final gagné** avant une date.
- La capacité industrielle entre dans cet état final par un **test de défense**, pas par un poids.
- On **n'énumère pas** toutes les parties. On énumère les **grandes stratégies**, on optimise à l'intérieur de
  chacune, et on garde la meilleure de chaque famille : c'est « l'ensemble des trajectoires ».
- Une trajectoire est une **règle de conduite** (« si ceci, alors cela »), pas un calendrier fixe.

## 1. Quel problème on résout

Contre l'IA, les autres pays suivent des règles tirées au hasard, écrites dans les fichiers (`ai_will_do`,
`ai_strategy`, `ai_chance`). Un seul acteur décide vraiment : toi. C'est un **problème de décision en information
partielle**. Contre des humains, ce serait un jeu à plusieurs, à traiter ensuite.

## 2. Les factions : l'unité de la victoire

- On ne bat pas un pays mais un camp. D'après ma connaissance du jeu, une guerre se conclut quand **toutes les
  puissances majeures** du camp adverse ont capitulé. Cette règle est dans le moteur : je ne l'ai pas vérifiée.
- Lu dans les fichiers : capitulation à 80 % d'occupation ; sont majeurs les 7 pays ayant le plus d'usines, et
  d'autres assez gros.
- Conséquence : si les États-Unis rejoignent les Alliés avant la chute du Royaume-Uni, faire tomber Londres ne
  suffit plus. Si l'URSS les rejoint, deux étapes n'en font qu'une. **Qui est dans quel camp, et quand**, est la
  variable stratégique centrale. Elle se pilote en partie : dates des guerres, cibles, tension mondiale, pactes.
- La faction allemande a ses propres choix : règles d'adhésion, d'appel aux armes et de paix, objectifs, influence.
  La faction de l'Axe par défaut interdit par exemple l'adhésion des pays communistes.

## 3. La fonction objectif

Ce qu'un joueur a en tête : faire capituler ses ennemis principaux, régler le sort des ennemis probables, et finir
assez fort pour ne plus rien craindre d'un adversaire moyen.

**Victoire à la date t** = A et S.

- **A, les ennemis principaux sont hors de combat** : Royaume-Uni (et sa faction), URSS, et tout pays devenu
  ennemi majeur en cours de partie.
- **S, la position tient** : pour chaque agresseur possible `e` parmi les pays hors de notre faction, on simule son
  attaque. Notre camp doit résister avec une probabilité d'au moins 1 − ε.

`S` répond aux deux autres souhaits. Un « ennemi futur » est un agresseur contre lequel le test échoue : il faut
alors soit le battre avant, soit produire assez pour réussir le test. L'optimiseur choisit. Et « une industrie
forte » devient mesurable : la **marge de sécurité** λ est le multiple des forces adverses qu'on peut encore
contenir.

    maximiser sur π :  P[ il existe t ≤ T tel que A(état_t) et S(état_t) ]

où π choisit chaque action d'après ce que le joueur **a pu observer** jusque-là. À probabilité égale, on préfère
la date la plus proche, puis la plus grande marge λ, puis la conduite la plus simple à exécuter.

**Pourquoi pas une somme** (victoires + usines + divisions) : les poids seraient arbitraires et décideraient à ta
place. Une somme sur les usines récompense aussi l'attente indéfinie. On te montrera plutôt le **front des
compromis** : probabilité, date, marge, difficulté.

**Jusqu'à quel point** : on s'arrête quand A et S sont vrais, ou à une date limite (je propose le 1er janvier
1948), ou à la défaite. L'avenir au-delà n'est pas simulé : le test S en tient lieu.

**Changement par rapport à avant** : tu m'avais dit que l'industrie ne comptait que pour gagner. Elle compte ici
dans l'état final (pouvoir se défendre), et toujours pas comme score accumulé en route. À confirmer.

## 4. Optimiser ou énumérer

**Tout énumérer est impossible.** Le jeu contient 438 focus allemands. Même avec seulement 5 choix à chaque fois,
60 focus de suite font environ 10⁴² enchaînements, avant la production, la recherche ou les mouvements.

**Les squelettes, eux, s'énumèrent.** Un squelette fixe les grands choix :

| Choix | Exemples | Nombre |
|---|---|---:|
| Branche politique | historique, monarchiste, démocratique, communiste | 4 |
| Ordre | Royaume-Uni d'abord, URSS d'abord | 2 |
| Moyen contre le Royaume-Uni | débarquement, blocus, Méditerranée | 3 |
| Pacte avec l'URSS | tenu, rompu tôt, rompu tard | 3 |
| Italie | alliée, conquise | 2 |
| Première guerre | tôt, moyenne, tardive | 3 |

Le produit de ces nombres fait 432, mais **ce n'est pas le nombre de parties possibles** : on n'énumère que ce que
le jeu permet. L'impossible est écarté avant toute simulation :

1. **règles statiques** : extensions, prérequis, exclusions entre focus, gouvernement ;
2. **dates** : une stratégie qui ne tient pas dans les durées des focus est écartée ;
3. **état de la partie** : buts de guerre, garanties, factions, ressources, évalués en cours de route.

Une condition qu'on ne sait pas évaluer n'élimine rien. Sur les focus seuls (`FOCUS_AUDIT.md`, autre découpage des
choix), 321 combinaisons sur 1 296 sont possibles : 318 sur 324 en voie historique, 1 sur 324 pour chaque autre
branche, qui demande donc ses propres choix. La liste des squelettes reste à établir de cette façon.

On parcourt les squelettes possibles grossièrement, on élimine les perdants, on concentre le calcul sur les autres.
On conserve **la meilleure conduite de chaque famille**, même si elle n'est pas la meilleure de toutes. En
optimisation, cela s'appelle chercher la qualité et la diversité (par exemple l'algorithme MAP-Elites).

**Les focus sont un ordonnancement, pas une liste.** Ils durent de 14 à 280 jours, s'emboîtent (ET, OU,
exclusions, contournements) et certains donnent des usines : leur date compte autant que leur présence. Détail dans
`FOCUS_AUDIT.md`.

**Ce que le mod avait tenté** n'apprend pas des résultats de parties et n'a pas été confronté au jeu : le bilan est
dans `PROMPT_PLAN.md`, section 7.

## 5. La résoudre

1. **Par étapes, à rebours.** Une valeur `V(situation)` = probabilité de gagner depuis cette situation. On l'estime
   d'abord pour les dernières étapes (guerre contre l'URSS), puis on optimise l'étape précédente pour arriver dans
   une situation de forte valeur. La situation est résumée par la date, les factions, les usines, les divisions,
   les stocks, les ressources et les fronts. On recommence tant que la conduite progresse. C'est ce qui donne leur
   juste prix aux usines, sans poids inventé, et évite de gagner une étape en sacrifiant la suivante.
2. **Dans une étape**, recherche sur les ordres de priorité et les seuils de déclenchement (algorithmes
   évolutionnaires ou arbre de Monte-Carlo).
3. **Le hasard** : réactions de l'IA, combats, et aussi nos hypothèses non vérifiées, tirées dans une plage.
4. **Les comparaisons** se font sur les mêmes tirages, en donnant plus de parties aux candidats encore indécis.
5. **Deux niveaux de précision** : un modèle rapide pour chercher, le simulateur détaillé pour confirmer.

**Coût.** Connaître une probabilité à ±3 points demande environ 1 070 parties. Pour 432 squelettes (majorant avant
élimination), cela ferait 460 000 parties : un mois de calcul sur 11 cœurs si une partie durait une minute. D'où l'élimination progressive et
le modèle rapide. La durée d'une partie mondiale complète est inconnue tant que le simulateur n'existe pas.

## 6. Comment tout prendre en compte

**Tout est simulé, sauf ce qui est démontré mineur. Tout n'est pas cherché.**

Une mécanique n'est écartée que si un modèle grossier ou une borne montre qu'elle ne change ni la décision ni
l'issue, pour la stratégie et la phase considérées (la marine allemande, si le calcul la juge inutile) ; les effets
de la marine adverse restent tant qu'ils pèsent. Le **ravitaillement** n'est pas écartable : il est présent dans le
modèle rapide comme dans le détaillé. Règle complète dans `PROMPT_PLAN.md`, section 3.

- Pour chaque input, on mesure ce qu'on gagne à le changer à partir d'une bonne conduite.
- Les inputs influents sont optimisés ; les autres suivent une règle écrite.
- Régulièrement, on libère un input fixé pour vérifier qu'on ne perd rien.

| Niveau | Contenu | Traitement |
|---|---|---|
| Stratégie | squelette | énuméré |
| Plan | focus, recherche, diplomatie, factions, décisions | cherché |
| Économie et armée | constructions, production, modèles, designs | optimisé localement |
| Opérations | fronts, offensives, débarquements, air, mer | règles à quelques réglages |
| Micro-gestion | ordres unité par unité | non décidée ; résumée par le niveau du joueur |

**Le joueur** : chaque action coûte de l'attention, et certaines sont oubliées ou tardives. On évalue les
conduites avec ces erreurs. Une stratégie fragile à la moindre faute doit sortir du classement.

## 7. Rentable ou non

Pour un choix X : meilleure probabilité **avec** X moins meilleure probabilité **sans** X, en réoptimisant tout le
reste des deux côtés, avec le même effort de calcul. Verdict : rentable, coûteux, ou **indécis** si l'écart est
dans l'incertitude ou change de signe selon les hypothèses.

## 8. Tracer les actions du joueur

Le simulateur tient un **journal** dès sa première version. Une ligne par action : date, domaine, action,
paramètres, condition qui l'a déclenchée, et origine (optimisée, règle fixe ou hypothèse). Tous les tracés en
sortent :

- **frise par pistes** : focus, chaque emplacement de recherche, décisions, lois, déclarations de guerre, pactes,
  nouveaux designs ;
- **allocation dans le temps** : usines par ligne de production, constructions par type et par état, composition de
  l'armée, de l'aviation et de la marine ;
- **cartes datées** : positions des troupes, flèches de déplacement, attaques, fronts, débarquements ;
- **arbre des embranchements** : les points où la partie bifurque, avec leur probabilité ;
- **fiche d'un design** : avion, char ou navire, avec ses modules, sa date d'adoption et ce qu'il remplace.

Un mouvement n'apparaît sur une carte que si le simulateur le décide réellement. Le modèle rapide ne donne que le
résultat d'une guerre : les cartes de mouvements viendront du simulateur détaillé, rejoué sur les trajectoires
retenues.

## 9. Ce qu'on ne pourra pas affirmer

- **Pas d'optimum prouvé.** On donnera des repères : écart avec la voie historique, courbe de progression,
  relances indépendantes, borne optimiste (si tout le monde cédait).
- **Pas de validation en jeu** tant que tu ne le lances pas. Le risque principal est que l'optimiseur exploite les
  trous du simulateur plutôt que le jeu. Parades : faire varier les hypothèses, et te faire relire les
  trajectoires.

## 10. Ordre de construction

1. Le monde, les factions, la fin de guerre et le journal d'actions.
2. La guerre sur plusieurs fronts, avec ravitaillement, carburant et air, et le test de défense S.
3. Une preuve de méthode réduite (jusqu'à la chute de la France) : la recherche converge-t-elle, à quel coût ?
4. Ensuite seulement le Royaume-Uni, l'URSS, puis l'ensemble des squelettes.

## À trancher

- La date limite (proposée : 1948).
- L'« adversaire moyen » du test S. Proposition : tout pays ou groupe hors de notre faction qui ne contient pas la
  plus forte puissance restante ; elle, on la classe parmi les ennemis principaux.
- Le risque ε toléré dans ce test (proposé : 10 %).
