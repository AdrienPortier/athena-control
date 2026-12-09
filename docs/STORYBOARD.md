# Storyboard de lecture du papier (lot I, mis à jour le 9 déc. 2026)

Le film est la lecture du papier tel quel, avec des commentaires. Ce document ne change pas le papier : pour chaque partie, il dit ce qu'il faut montrer, ce qu'il faut dire en plus du texte et quelle limite annoncer à voix haute. Les numéros de figures, de sections et d'expériences sont ceux du PDF compilé le 9 déc. (80 pages, 8 sections, §7.1 découpé en quatre sous-parties).

## Fil conducteur (à dire au début, 1 minute)

On veut choisir une stratégie dans un jeu fermé et lent. On construit un simulateur rapide (Athena), on cherche dedans, on vérifie quelques politiques dans le vrai jeu (les audits) et on corrige le simulateur. Deux questions : combien perd-on en faisant confiance au simulateur, et est-ce que la boucle finit par prédire le jeu ? Montrer la Figure 1 (les résultats A, B, C en un schéma).

## Ordre de lecture

| Partie du papier | Ce qu'on montre | Ce qu'on dit en plus | Limite à annoncer |
|---|---|---|---|
| Résumé, §1 | Figure 1 (A, B, C) | « la seule chose qui compte, c'est l'ordre des politiques, pas les niveaux » | le certificat global est juste mais vide ; celui sur les audits est informatif |
| §1.1 Notations | la table des symboles | un audit = une politique jouée n fois dans le jeu | — |
| §2 Du simulateur au jeu | **Figure 2 (décaler ne change pas le choix)**, Théorème 2.10, Figure 3 (parties nécessaires), Prop. 2.15 (certificat par duels) | gauche et milieu : grosse erreur de valeur, perte nulle ; droite : un pic inventé coûte 0,26 | l'hypothèse sous-gaussienne divise les parties par 13, mais c'est une hypothèse |
| §3 Ajuster le simulateur | les trois critères, Figure 4 (exemple du critère de rang) | ψ bouge d'au plus 0,3 par itération : on le verra sur la Figure 6 (a) | — |
| §4 Chercher dans Athena | entonnoir, arbre, Déf. 4.3 | la règle de continuation compte plus que les dates de coupe (exp. 15) | l'arbre n'est pas testé sur le moteur |
| §5 Les deux boucles | **Figure 5 (schéma de la boucle)**, Théorème 5.6 | relire le schéma case par case ; l'étape 4 se déclenche par un test sur un ajustement des moindres carrés | la borne δ_k reste au-dessus de 1 |
| §6 Adversaires | Propositions 6.2 et 6.4 | la garantie contre un humain dépend de la couverture ε_B, non observable sans parties humaines | — |
| §7.1 Petit jeu : la méthode | **Figure 6 (un run pas à pas)**, Figure 7 (extension du domaine) | (a) les paramètres montent vers la vérité sans la connaître ; (b) le nuage se couche sur la diagonale ; (c) la politique se fige dès l'itération 4 | les paramètres ne sont pas retrouvés exactement, la prédiction l'est |
| §7.1.1 Calibration (exp. 1–11) | Figures 8, 10, 12, 13, 17, 18, 19 | départ neutre ; la borne ne se resserre pas mais l'erreur baisse en pente −0,72 ; moindres carrés : beaucoup d'audits courts ; étaler les audits ; les duels suffisent pour décider et donnent un certificat 2,5 fois plus large | les duels ne donnent pas les niveaux |
| §7.1.2 Extension (exp. 12–13) | Figure 21 | la boucle détecte le paramètre manquant et le nomme 4 fois sur 5 par erreur hors échantillon ; test sur moindres carrés : 2,5 % de fausses alertes | le leurre ψ5 compense en partie |
| §7.1.3 Recherche (exp. 14–15) | Figures 22, 23, 24 | à budget égal la boucle bat la recherche directe si Athena peut reproduire le jeu ; l'arbre bat la recherche à plat | la continuation « politique tenue » échoue |
| §7.1.4 Adversaires (exp. 16) | Figure 25 | le critère robuste ne coûte presque rien | aucune protection contre un comportement non modélisé |
| §7.2 Copie secrète du moteur | Figure 26 | prédiction 3 à 6 fois meilleure | ψ1 mal retrouvé par les variantes pénalisées |
| §7.3 Boîte noire en formule | Figures 27, 28, 30 | la boucle bat la recherche directe quand D grandit ; choix final : Athena seul s'il est complet, sinon concentrer les parties | certificat global vide |
| §8 Discussion | la table « établi / pas établi » | la lire ligne par ligne, c'est le résumé honnête | Athena ressemble-t-il au vrai jeu : non établi |

Annexes : ne pas les lire ; dire qu'elles contiennent les compléments statistiques, les détails du jeu réel (HOI4) et les campagnes antérieures.

## Illustrations à garder à l'écran

1. Figure 1, les résultats A, B, C : au début et à la fin.
2. Figure 2, décaler ne change pas le choix : la figure qui explique le résultat théorique.
3. Figure 5, schéma de la boucle : au début du §5, rappelée au début du §7.1.
4. Figure 6, un run pas à pas : la figure qui explique la méthode le mieux.
5. Figure 22 (cinq façons de dépenser les mêmes parties, exp. 14) : la figure qui dit à quoi sert la méthode.

## Structure

Restructuration en 8 sections appliquée le 9 déc. : notations en sous-section 1.1, petit jeu en tête des expériences (§7.1), lui-même découpé par étape de la boucle (calibration, extension, recherche, adversaires), puis copie secrète du moteur (§7.2), boîte noire (§7.3) et vérifications du code (§7.4).
