# Storyboard de lecture du papier (lot I, 9 déc. 2026)

Le film est la lecture du papier tel quel, avec des commentaires. Ce document ne change pas le papier : pour chaque partie, il dit ce qu'il faut montrer, ce qu'il faut dire en plus du texte et quelle limite annoncer à voix haute. Les numéros de figures sont ceux du PDF compilé le 9 déc. (69 pages).

## Fil conducteur (à dire au début, 1 minute)

On veut choisir une stratégie dans un jeu fermé et lent. On construit un simulateur rapide (Athena), on cherche dedans, on vérifie quelques politiques dans le vrai jeu (les audits) et on corrige le simulateur. Deux questions : combien perd-on en faisant confiance au simulateur, et est-ce que la boucle finit par prédire le jeu ?

## Ordre de lecture

| Partie du papier | Ce qu'on montre | Ce qu'on dit en plus | Limite à annoncer |
|---|---|---|---|
| Résumé, §1 | le titre et les résultats A à D | « la seule chose qui compte, c'est l'ordre des politiques, pas les niveaux » | le certificat est juste mais vide aux budgets utilisés |
| §1.1 Notations | la table des symboles | un audit = une politique jouée n fois dans le jeu | — |
| §2 Du simulateur au jeu | Théorèmes 2.7 et 2.10, Figure 1 | un simulateur décalé d'une constante ne perd rien ; montrer la courbe du critère de valeur qui se tord pour suivre un niveau impossible | le cas inverse existe (optimum au bord), il est écrit |
| §3 Ajuster le simulateur | les trois critères | ψ bouge d'au plus 0,3 par itération : on le verra sur la Figure 3 (a) | l'extension automatique ne sait pas nommer le paramètre manquant (exp. 5 et 10) |
| §4 Chercher dans Athena | entonnoir, arbre | ce sont des générateurs de candidats ; la valeur annoncée vient toujours d'une réévaluation | les dates de coupe aléatoires n aident que si la grille rate la date qui compte ; la continuation « politique tenue » de la Déf. 4.3 échoue (exp. 11) |
| §5 Les deux boucles | **Figure 2 (schéma de la boucle)**, Théorème 5.6 | relire le schéma case par case ; l'étape 4 n'est prise que si les résidus restent au-dessus du bruit | la borne δ_k reste au-dessus de 1 dans tous les essais |
| §6 Adversaires | Proposition 6.4 | la garantie contre un humain coûte l'erreur de couverture ε_B, non observable sans parties humaines | — |
| §7.1 Petit jeu | **Figure 3 (un run pas à pas)**, puis Figures 4, 5, 7, 9, 10, 14 | (a) les paramètres montent vers la vérité sans la connaître ; (b) le nuage se couche sur la diagonale ; (c) la politique se fige dès l'itération 4 ; les paramètres ne sont pas retrouvés exactement mais la prédiction l'est | la borne théorique ne se resserre pas (Figure 8) ; 30 % de fausses alertes, 10 % avec seuil calibré (Figure 14) |
| §7.2 Copie secrète du moteur | Figure 15 | la prédiction est 3 à 6 fois meilleure ; ψ1 mal retrouvé par les variantes pénalisées | l'échelle de pénalité n'explique qu'une partie |
| §7.3 Boîte noire en formule | Figures 16, 17 | la boucle bat la recherche directe quand D grandit | certificat vide |
| §8 Discussion | la table « établi / pas établi » | la lire ligne par ligne, c'est le résumé honnête | Athena ressemble-t-il au vrai jeu : non établi |

Annexes : ne pas les lire ; dire qu'elles contiennent les détails du jeu réel (HOI4) et des campagnes antérieures.

## Illustrations à garder à l'écran

1. Figure 2, schéma de la boucle (nouveau) : à montrer au début du §5 et à rappeler au début du §7.1.
2. Figure 3, un run pas à pas : la figure qui explique la méthode le mieux.
3. Figure 1, exemple du critère de rang : la figure qui explique le résultat théorique.
4. Figure 10, cinq façons de dépenser les mêmes parties : la figure qui dit à quoi sert la méthode.

## Restructuration en 8 sections (appliquée le 9 déc.)

Les notations sont devenues la sous-section 1.1 de l'introduction, et le petit jeu ouvre les expériences (§7.1), avant la copie secrète du moteur (§7.2) et la boîte noire (§7.3). Les numéros ci-dessus suivent cette version.
