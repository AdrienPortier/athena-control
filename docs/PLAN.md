# Ce qu'il reste à faire

Mis à jour le 10 déc. 2026. Le détail de chaque lot est dans `PLAN_V11.md`. HOI4 ne fait pas partie de ce plan.

## J. Banc complet, à faire maintenant
- [ ] Coder le jeu de contrôle complet et son Athena (`hoi/control_game.py`) : 8 périodes, répartition continue, 3 choix discrets avec prérequis, règle de réaction, délai, saturation, adversaire, bruit non gaussien.
- [ ] Calculer son optimum vrai.
- [ ] Vérifier les 6 critères (`tools/control_check.py`) : optimum intérieur ; hasard à G\* ≥ 0,05 ; coins et coordonnées à G\* ≥ 0,03 ; Athena imparfaite pour tout ψ ; candidat utile −30 %, leurre −10 % au plus ; moins de 100 µs par partie.
- [ ] Faire une figure de présentation du banc et écrire son paragraphe dans le papier.

## K. Expériences sur le banc complet, après J
- [ ] Ajouter deux comparateurs à budget égal : CMA-ES et une optimisation bayésienne simple.
- [ ] Rejouer six expériences :
  - [ ] convergence ;
  - [ ] trois critères de calibration ;
  - [ ] étape 4 automatique ;
  - [ ] boucle contre recherche directe ;
  - [ ] couverture du certificat sur 1000 runs ;
  - [ ] adversaire incertain.
- [ ] Pour chaque expérience : question, attente à la main, référence, résultat, figure.

## L. Théorie, en parallèle de K
- [ ] Comparer le Théorème 5.6 à la règle « garder le meilleur audité », et dire quand le simulateur apporte quelque chose.
- [ ] Comparer la Prop. 2.12 au certificat direct.
- [ ] Prop. 2.15 : utiliser un σ estimé, et corriger l'étiquette de la figure.
- [ ] Remplacer « certificate correct » par ce qui est vraiment montré.
- [ ] Citer la régression isotone pour la forme close de δ_rank.

## M. Statistiques, en parallèle de K
- [ ] Ajouter un intervalle de Wilson sur chaque proportion citée.
- [ ] Faire au moins 20 runs par comparaison citée, et 5 runs par variante sur la copie secrète du moteur.
- [ ] Choisir les variantes de l'étape 4 sur des graines de mise au point, puis les rapporter sur des graines neuves.

## N. Resserrer le papier, à la fin
- [ ] Réduire le petit jeu à une démonstration de deux pages (Figures 6 et 7).
- [ ] Déplacer en annexe le découpage des audits, leur placement, les duels et l'appariement.
- [ ] Viser environ 40 pages de corps, puis relire le résumé, l'introduction et la table de la discussion.

## Fait
- [x] Lot 0 : G\* est mesuré contre le vrai optimum et « regret » a disparu (`CORRECTION_GAP.md`).
- [x] Lots à lettres A à I.
