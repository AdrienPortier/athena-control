# Storyboard de lecture du papier (lot I, 9 déc. 2026)

Le film est la lecture du papier tel quel, avec des commentaires. Ce document ne change pas le papier : pour chaque partie, il dit ce qu'il faut montrer, ce qu'il faut dire en plus du texte et quelle limite annoncer à voix haute. Les numéros de figures sont ceux du PDF compilé le 9 déc. (69 pages).

## Fil conducteur (à dire au début, 1 minute)

On veut choisir une stratégie dans un jeu fermé et lent. On construit un simulateur rapide (Athena), on cherche dedans, on vérifie quelques politiques dans le vrai jeu (les audits) et on corrige le simulateur. Deux questions : combien perd-on en faisant confiance au simulateur, et est-ce que la boucle finit par prédire le jeu ?

## Ordre de lecture

| Partie du papier | Ce qu'on montre | Ce qu'on dit en plus | Limite à annoncer |
|---|---|---|---|
| Résumé, §1 | le titre et les résultats A à D | « la seule chose qui compte, c'est l'ordre des politiques, pas les niveaux » | le certificat est juste mais vide aux budgets utilisés |
| §2 Notations | la table des symboles | un audit = une politique jouée n fois dans le jeu | — |
| §3 Du simulateur au jeu | Théorème 3.7 puis 3.10, Figure 1 (exemple 4.4) | un simulateur décalé d'une constante ne perd rien ; montrer la courbe rouge (critère de valeur) qui se tord pour suivre un niveau impossible | le cas inverse existe (optimum au bord), il est écrit |
| §4 Ajuster le simulateur | les trois critères, la Procédure 4.7 | ψ bouge d'au plus 0,3 par itération : on le verra sur la Figure 7 (a) | l'extension automatique (Procédure 4.11) ne sait pas nommer le paramètre manquant (exp. 5 et 10) |
| §5 Chercher dans Athena | entonnoir, arbre | ce sont des générateurs de candidats ; la valeur annoncée vient toujours d'une réévaluation | les dates de coupe aléatoires ne sont pas testées |
| §6 Les deux boucles | **Figure 2 (schéma de la boucle)**, Théorème 6.6 | relire le schéma case par case ; l'étape 4 n'est prise que si les résidus restent au-dessus du bruit | la borne δ_k reste au-dessus de 1 dans tous les essais |
| §7 Adversaires | Proposition 7.4 | la garantie contre un humain coûte l'erreur de couverture ε_B, non observable sans parties humaines | — |
| §8.1 Copie secrète du moteur | Figure 3 | la prédiction est 3 à 6 fois meilleure ; ψ1 mal retrouvé par les variantes pénalisées | l'échelle de pénalité n'explique qu'une partie |
| §8.2 Boîte noire en formule | Figures 4, 5, 6 | la boucle bat la recherche directe quand D grandit | certificat vide |
| §8.3 Petit jeu | **Figure 7 (un run pas à pas)**, puis Figures 8, 9, 11, 12, 14, 18 | (a) les paramètres montent vers la vérité sans la connaître ; (b) le nuage rouge se couche sur la diagonale ; (c) la politique se fige dès l'itération 4 ; puis montrer que les paramètres ne sont pas retrouvés exactement mais que la prédiction l'est | la borne théorique ne se resserre pas (Figure 12) ; 30 % de fausses alertes (Figure 18) |
| §9 Discussion | la table « établi / pas établi » | la lire ligne par ligne, c'est le résumé honnête | Athena ressemble-t-il au vrai jeu : non établi |

Annexes : ne pas les lire ; dire qu'elles contiennent les détails du jeu réel (HOI4) et des campagnes antérieures.

## Illustrations à garder à l'écran

1. Figure 2, schéma de la boucle (nouveau) : à montrer au début du §6 et à rappeler au début du §8.3.
2. Figure 7, un run pas à pas : la figure qui explique la méthode le mieux.
3. Figure 1, exemple du critère de rang : la figure qui explique le résultat théorique.
4. Figure 14, cinq façons de dépenser les mêmes parties : la figure qui dit à quoi sert la méthode.

## Proposition de restructuration en 8 sections (non appliquée)

Le papier a aujourd'hui 9 sections et 6 annexes. Une version en 8 sections fusionnerait §2 dans §1 (les notations tiennent en une page) et garderait le reste dans l'ordre :
1. Problème et notations ; 2. Du simulateur au jeu ; 3. Ajuster le simulateur ; 4. Chercher dans Athena ; 5. Les deux boucles ; 6. Adversaires ; 7. Expériences (avec le petit jeu en premier, puisqu'il explique la méthode) ; 8. Discussion.
Le changement principal serait de mettre le petit jeu (§8.3) **avant** la copie secrète du moteur et la boîte noire, car c'est l'expérience la plus lisible. C'est un choix de forme qui touche tous les renvois : à décider par l'utilisateur.
