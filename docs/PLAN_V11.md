# Plan V11 (10 déc. 2026)

## Vue synthétique (à lire en premier)

**But du papier.** Montrer qu'on peut choisir une bonne stratégie dans un jeu fermé et lent en cherchant dans un simulateur rapide (Athena) corrigé par quelques parties réelles (les audits), et dire combien on perd au plus.

**Où on en est.** La théorie (résultats A, B, C) et la méthode sont écrites. Les expériences tournent sur trois bancs : le petit jeu, la copie secrète du moteur et la boîte noire en formule. La relecture externe a montré que ces bancs sont trop simples. Dans chacun, le jeu est presque dans la famille du simulateur. L'optimum du petit jeu est un coin du cube, si bien qu'une recherche naïve sur les coins bat la boucle. La mesure du gap to the optimum G\* est corrigée (lot 0, fait).

**Ce qu'on fait maintenant, dans l'ordre :**

| Lot | Quoi | Livrable | Statut |
|---|---|---|---|
| 0 | Mesurer G\* contre le vrai optimum, renommer « regret » | papier corrigé, `CORRECTION_GAP.md` | fait |
| J | **Banc complet** : un jeu de contrôle non trivial et rapide, que le simulateur ne contient pas | `hoi/control_game.py`, critères vérifiés, une figure de présentation | à faire, **prochain** |
| K | Rejouer les expériences clés sur ce banc, avec de vrais comparateurs (recherche aléatoire, coordonnée, CMA-ES, optimisation bayésienne) | 5–6 expériences, figures | après J |
| L | Théorie : dire honnêtement ce que A, B, C apportent face à « garder le meilleur audité » ; σ estimé dans le certificat par duels | §2 et §5 réécrits | en parallèle de K |
| M | Statistiques : intervalles sur les proportions, graines de validation séparées pour les variantes de l'étape 4 | papier | en parallèle de K |
| N | Resserrer le papier : le petit jeu devient une démonstration courte, le banc complet porte les résultats | papier de 40 pages environ, annexes | à la fin |

**Ce qu'on ne fait pas maintenant :** HOI4, la machine distante, l'optimisation finale du joueur.

---

## Lot J : banc complet (détail)

### Ce que « complet » veut dire

1. **Pas trivial.** L'optimum n'est ni un coin ni une politique évidente. Il mélange des choix continus et des choix discrets, et plusieurs politiques différentes s'en approchent.
2. **Non linéaire.** Les rendements sont décroissants, avec des seuils lisses, des interactions entre périodes (un délai entre la décision et l'effet) et une interaction entre deux types de ressources.
3. **Hors de la famille du simulateur.** Aucun réglage de ψ ne rend Athena exact. Le jeu a des formes fonctionnelles différentes, pas seulement un terme qu'on peut allumer. Certains manques peuvent se réparer par un paramètre candidat (étape 4), d'autres non.
4. **Bruité de façon réaliste.** Le bruit dépend de la politique, il a des chocs partagés et ses queues sont plus épaisses qu'une gaussienne.
5. **Un adversaire.** Son comportement est tiré parmi quelques types, ce qui permet le critère robuste.
6. **Rapide.** Vectorisé en numpy : moins de 100 µs par partie, de sorte qu'un million de parties prend moins de 2 minutes.
7. **Aucune notion propre à un jeu existant.** Les paramètres sont nommés ψ1…ψk, sans interprétation, comme dans le petit jeu.

### Forme proposée

- **Politique θ**, sur 8 périodes :
  - chaque période, une répartition continue des ressources entre trois usages (investir, produire A, produire B), sur un simplexe ;
  - trois choix discrets à des dates fixes, chacun parmi 4 options. Certaines options ne sont accessibles qu'après une autre (prérequis), ce qui donne environ 40 combinaisons valides ;
  - une règle de réaction : si l'écart observé avec l'adversaire dépasse un seuil τ, la répartition bascule. C'est une politique en boucle fermée.
- **Dynamique du jeu.** Le capital croît avec saturation. A et B arrivent avec un délai de 2 périodes et se déprécient. A et B ont une efficacité croisée contre le mélange de l'adversaire (un cycle de type pierre-feuille-ciseaux). Le score final est une probabilité de victoire lisse dans [0, 1].
- **Athena.** Même structure, mais sans délai et avec des formes plus simples. Elle a 6 paramètres ψ, plus 2 candidats gelés pour l'étape 4 : un qui répare une partie de l'écart, et un leurre.
- **Vérité connue.** L'optimum vrai est calculé une fois pour toutes : énumération des combinaisons discrètes, puis optimisation continue à multiples départs.

### Critères d'acceptation, fixés avant tout calcul

Le banc n'est retenu que s'il vérifie tous les points suivants :

| # | Critère | Seuil |
|---|---|---|
| 1 | Optimum à l'intérieur pour les parts continues | aucune coordonnée à 0 ou 1 |
| 2 | Le meilleur de 1000 politiques au hasard reste loin | G\* ≥ 0,05 |
| 3 | La recherche sur les sommets et la recherche coordonnée à 200 parties restent loin | G\* ≥ 0,03 |
| 4 | Athena avec le meilleur ψ possible garde une erreur | erreur de valeur ≥ 0,02 et G\* > 0 |
| 5 | Le candidat utile de l'étape 4 réduit l'erreur, le leurre non | réduction ≥ 30 %, contre < 10 % |
| 6 | Vitesse | < 100 µs par partie, vectorisé |

S'il échoue sur un critère, on modifie le banc et on revérifie, sans regarder les résultats de la méthode entre-temps.

### Livrables

- `hoi/control_game.py` (jeu, Athena, optimum vrai)
- `tools/control_check.py` (les 6 critères)
- une figure qui présente le banc : la forme de J selon deux coordonnées, la distribution des valeurs de 1000 politiques au hasard, la position de l'optimum
- un paragraphe du papier : la question, pourquoi ce banc, les critères et leur vérification

## Lot K : expériences sur le banc complet

On rejoue seulement ce qui porte les résultats :

1. la convergence depuis des paramètres neutres ;
2. les trois critères de calibration ;
3. l'étape 4 automatique (déclencheur sur moindres carrés, nommage hors échantillon) ;
4. la boucle contre la recherche directe à budget égal, avec CMA-ES et une optimisation bayésienne simple comme comparateurs ;
5. le certificat : couverture sur 1000 runs, et cas où la perte vaut 0,05 à 0,2 ;
6. l'adversaire de comportement incertain.

Chaque expérience pose sa question, donne son attente à la main et sa référence avant le résultat. Les graines de validation sont séparées des graines de mise au point.

## Lot L : théorie (relecture externe, §2.3)

- Comparer explicitement le Théorème 5.6 et le Corollaire 5.9 à la règle « garder le meilleur audité » (L_H·h + 2t), et dire quand le simulateur apporte quelque chose (L_Δ < L_H).
- Comparer la Prop. 2.12 au certificat direct, et le dire.
- Prop. 2.15 : utiliser un σ estimé (sur des scores) et le dire. Corriger l'étiquette de la figure.
- Remplacer « certificate correct » par ce qui est vraiment montré (Remarque 5.12).
- Citer la régression isotone L∞ pour la forme close de δ_rank.

## Lot M : statistiques

- Un intervalle de Wilson sur chaque proportion.
- Au moins 20 runs pour toute comparaison citée. La copie secrète du moteur passe à 5 runs par variante.
- Les variantes de l'étape 4 sont choisies sur des graines de mise au point, puis rapportées sur des graines neuves.

## Lot N : resserrer

Le petit jeu devient une démonstration de deux pages (figures 6 et 7). Les expériences annexes (découpage, placement, duels, appariement) passent en annexe. Le banc complet porte les résultats. Visé : 40 pages de corps.
