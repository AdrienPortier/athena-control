# Correction du gap to the optimum (10 déc. 2026)

**Origine.** Un relecteur externe a montré que, sur le petit jeu, le « regret » était mesuré contre le meilleur d'un tirage de 1500 politiques, et qu'Athena choisissait aussi dans ce tirage. L'optimum vrai est un sommet du cube : (0,0,0,1,1), 0,6589 à nu = 0 ; (0,0,0,0,1), 0,5668 à nu = 0,05. Le meilleur du tirage était 0,065 (nu = 0) et 0,083 (nu = 0,05) en dessous.

**Correction.**
- Le terme « regret » est remplacé partout par « gap to the optimum », noté G* (G*_C quand on compare à un ensemble fini C). Δ n'est pas utilisé, car il désigne déjà l'erreur J_H − J_A.
- `tools/mini_opt.py` : recherche dans Athena et optimum du jeu calculés de la même façon (32 sommets + tirage, affinage L-BFGS-B).
- Les audits incluent désormais la politique préférée d'Athena (son maximum), puis deux du tirage, puis des politiques au hasard.
- Expériences relancées : 6, 9, 10, 11, 13 (toutes les variantes), 14, et la figure du run pas à pas. Les expériences 1–3 (banc générique) mesuraient déjà contre le vrai optimum.
- Expérience 14 : ajout d'une recherche sur les 32 sommets, grille de l'arbre avec les bornes, figure en deux panneaux et en échelle linéaire.

**Ce qui change dans les conclusions.**
- nu = 0 : rien ; G* est 0 partout.
- nu = 0,05 sans psi4 : G* = 0,028 partout. Le papier annonçait 0 à 0,011, ce qui était un artefact de la référence.
- Étape 4 par corrélation : G* médian 0,008 (le bon paramètre n'est nommé qu'une fois sur deux). Par erreur hors échantillon : 0.
- Seuil calibré sur des runs complets : les fausses alertes ne baissent plus que de 5 à 4 sur 20. Test sur un ajustement des moindres carrés : 0 sur 40 (avant 1 sur 40).
- Recherche directe : la recherche sur les 32 sommets et l'usage unique d'Athena sont à G* = 0 dès 200 parties à nu = 0. À nu = 0,05, la boucle reste à 0,028 et la recherche sur les sommets est à 0. Le petit jeu montre la mécanique de la boucle, pas son utilité.

Anciens résultats : `output/mini/before_gapfix/`. Comparatif chiffré (avant / après ; la clé `regret` des fichiers de données est le G*) :

| expérience | quantité | avant | après |
|---|---|---|---|
| Exp. 13 base, kt=0.0, none | err | 0.0032 (n=20) | 0.0038 (n=20) |
| Exp. 13 base, kt=0.0, none | regret | 0.0000 (n=20) | 0.0000 (n=20) |
| Exp. 13 base, kt=0.0, auto | err | 0.0037 (n=20) | 0.0043 (n=20) |
| Exp. 13 base, kt=0.0, auto | regret | 0.0000 (n=20) | 0.0000 (n=20) |
| Exp. 13 base (corr.) | step 4, kt=0.0 | freed 6/20, psi4 0 | freed 5/20, psi4 2 |
| Exp. 13 calibrated thr. | step 4, kt=0.0 | freed 2/20, psi4 0 | freed 4/20, psi4 1 |
| Exp. 13 fit_3 | step 4, kt=0.0 | freed 14/40, psi4 8 | freed 11/40, psi4 3 |
| Exp. 13 fit_3, kt=0.0 | regret | 0.0000 (n=40) | 0.0000 (n=40) |
| Exp. 13 ls_3 | step 4, kt=0.0 | freed 1/40, psi4 1 | freed 0/40, psi4 0 |
| Exp. 13 ls_3, kt=0.0 | regret | 0.0000 (n=40) | 0.0000 (n=40) |
| Exp. 13 fit_6 | step 4, kt=0.0 | freed 13/40, psi4 6 | freed 11/40, psi4 3 |
| Exp. 13 fit_6, kt=0.0 | regret | 0.0000 (n=40) | 0.0000 (n=40) |
| Exp. 13 cv_3 | step 4, kt=0.0 | freed 15/40, psi4 7 | freed 17/40, psi4 11 |
| Exp. 13 cv_3, kt=0.0 | regret | 0.0000 (n=40) | 0.0000 (n=40) |
| Exp. 13 base, kt=0.2, none | err | 0.0136 (n=20) | 0.0135 (n=20) |
| Exp. 13 base, kt=0.2, none | regret | 0.0000 (n=20) | 0.0276 (n=20) |
| Exp. 13 base, kt=0.2, auto | err | 0.0056 (n=20) | 0.0066 (n=20) |
| Exp. 13 base, kt=0.2, auto | regret | 0.0000 (n=20) | 0.0079 (n=20) |
| Exp. 13 base (corr.) | step 4, kt=0.2 | freed 20/20, psi4 11 | freed 20/20, psi4 10 |
| Exp. 13 calibrated thr. | step 4, kt=0.2 | freed 20/20, psi4 10 | freed 20/20, psi4 10 |
| Exp. 13 fit_3 | step 4, kt=0.2 | freed 40/40, psi4 33 | freed 40/40, psi4 31 |
| Exp. 13 fit_3, kt=0.2 | regret | 0.0000 (n=40) | 0.0000 (n=40) |
| Exp. 13 ls_3 | step 4, kt=0.2 | freed 40/40, psi4 33 | freed 39/40, psi4 31 |
| Exp. 13 ls_3, kt=0.2 | regret | 0.0000 (n=40) | 0.0000 (n=40) |
| Exp. 13 fit_6 | step 4, kt=0.2 | freed 40/40, psi4 34 | freed 40/40, psi4 28 |
| Exp. 13 fit_6, kt=0.2 | regret | 0.0000 (n=40) | 0.0000 (n=40) |
| Exp. 13 cv_3 | step 4, kt=0.2 | freed 40/40, psi4 29 | freed 40/40, psi4 30 |
| Exp. 13 cv_3, kt=0.2 | regret | 0.0000 (n=40) | 0.0000 (n=40) |
| Exp. 10 active, kt=0.0, random | err | 0.0016 (n=20) | 0.0015 (n=20) |
| Exp. 10 active, kt=0.0, random | regret | 0.0000 (n=20) | 0.0000 (n=20) |
| Exp. 10 active, kt=0.0, farthest point | err | 0.0018 (n=20) | 0.0012 (n=20) |
| Exp. 10 active, kt=0.0, farthest point | regret | 0.0000 (n=20) | 0.0000 (n=20) |
| Exp. 10 active, kt=0.0, most sensitive to psi | err | 0.0040 (n=20) | 0.0038 (n=20) |
| Exp. 10 active, kt=0.0, most sensitive to psi | regret | 0.0000 (n=20) | 0.0000 (n=20) |
| Exp. 11 duels, kt=0.0, scores | err | 0.0024 (n=20) | 0.0021 (n=20) |
| Exp. 11 duels, kt=0.0, scores | drank | 0.0032 (n=20) | 0.0022 (n=20) |
| Exp. 11 duels, kt=0.0, scores | regret | 0.0000 (n=20) | 0.0000 (n=20) |
| Exp. 11 duels, kt=0.0, duels | err | 0.0326 (n=20) | 0.0286 (n=20) |
| Exp. 11 duels, kt=0.0, duels | drank | 0.0101 (n=20) | 0.0094 (n=20) |
| Exp. 11 duels, kt=0.0, duels | regret | 0.0000 (n=20) | 0.0000 (n=20) |
| Exp. 10 active, kt=0.2, random | err | 0.0124 (n=20) | 0.0121 (n=20) |
| Exp. 10 active, kt=0.2, random | regret | 0.0012 (n=20) | 0.0276 (n=20) |
| Exp. 10 active, kt=0.2, farthest point | err | 0.0132 (n=20) | 0.0125 (n=20) |
| Exp. 10 active, kt=0.2, farthest point | regret | 0.0012 (n=20) | 0.0276 (n=20) |
| Exp. 10 active, kt=0.2, most sensitive to psi | err | 0.0246 (n=20) | 0.0173 (n=20) |
| Exp. 10 active, kt=0.2, most sensitive to psi | regret | 0.0000 (n=20) | 0.0276 (n=20) |
| Exp. 11 duels, kt=0.2, scores | err | 0.0116 (n=20) | 0.0116 (n=20) |
| Exp. 11 duels, kt=0.2, scores | drank | 0.0348 (n=20) | 0.0371 (n=20) |
| Exp. 11 duels, kt=0.2, scores | regret | 0.0012 (n=20) | 0.0276 (n=20) |
| Exp. 11 duels, kt=0.2, duels | err | 0.0340 (n=20) | 0.0315 (n=20) |
| Exp. 11 duels, kt=0.2, duels | drank | 0.0329 (n=20) | 0.0325 (n=20) |
| Exp. 11 duels, kt=0.2, duels | regret | 0.0000 (n=20) | 0.0276 (n=20) |
| Exp. 9 paired loop, minimax, paired=False | regret | 0.0000 (n=20) | 0.0001 (n=20) |
| Exp. 9 paired loop, minimax, paired=False | err | 0.0224 (n=20) | 0.0232 (n=20) |
| Exp. 9 paired loop, minimax, paired=False | drank | 0.0210 (n=20) | 0.0162 (n=20) |
| Exp. 9 paired loop, minimax, paired=True | regret | 0.0000 (n=20) | 0.0000 (n=20) |
| Exp. 9 paired loop, minimax, paired=True | err | 0.0157 (n=20) | 0.0113 (n=20) |
| Exp. 9 paired loop, minimax, paired=True | drank | 0.0103 (n=20) | 0.0106 (n=20) |
| Exp. 9 paired loop, rank, paired=False | regret | 0.0000 (n=20) | 0.0001 (n=20) |
| Exp. 9 paired loop, rank, paired=False | err | 0.5156 (n=20) | 0.5145 (n=20) |
| Exp. 9 paired loop, rank, paired=False | drank | 0.0373 (n=20) | 0.0394 (n=20) |
| Exp. 9 paired loop, rank, paired=True | regret | 0.0000 (n=20) | 0.0002 (n=20) |
| Exp. 9 paired loop, rank, paired=True | err | 0.5148 (n=20) | 0.5092 (n=20) |
| Exp. 9 paired loop, rank, paired=True | drank | 0.0376 (n=20) | 0.0325 (n=20) |
| Exp. 6 split, kt=0.0, worst-case, 3 audits | err | 0.0042 (n=20) | 0.0044 (n=20) |
| Exp. 6 split, kt=0.0, worst-case, 3 audits | regret | 0.0000 (n=20) | 0.0000 (n=20) |
| Exp. 6 split, kt=0.0, worst-case, 6 audits | err | 0.0039 (n=20) | 0.0045 (n=20) |
| Exp. 6 split, kt=0.0, worst-case, 6 audits | regret | 0.0001 (n=20) | 0.0000 (n=20) |
| Exp. 6 split, kt=0.0, worst-case, 12 audits | err | 0.0052 (n=20) | 0.0064 (n=20) |
| Exp. 6 split, kt=0.0, worst-case, 12 audits | regret | 0.0001 (n=20) | 0.0006 (n=20) |
| Exp. 6 split, kt=0.0, worst-case, 24 audits | err | 0.0058 (n=20) | 0.0061 (n=20) |
| Exp. 6 split, kt=0.0, worst-case, 24 audits | regret | 0.0001 (n=20) | 0.0000 (n=20) |
| Exp. 6 split, kt=0.0, least squares, 3 audits | err | 0.0035 (n=20) | 0.0028 (n=20) |
| Exp. 6 split, kt=0.0, least squares, 3 audits | regret | 0.0000 (n=20) | 0.0000 (n=20) |
| Exp. 6 split, kt=0.0, least squares, 6 audits | err | 0.0024 (n=20) | 0.0021 (n=20) |
| Exp. 6 split, kt=0.0, least squares, 6 audits | regret | 0.0001 (n=20) | 0.0000 (n=20) |
| Exp. 6 split, kt=0.0, least squares, 12 audits | err | 0.0020 (n=20) | 0.0021 (n=20) |
| Exp. 6 split, kt=0.0, least squares, 12 audits | regret | 0.0000 (n=20) | 0.0000 (n=20) |
| Exp. 6 split, kt=0.0, least squares, 24 audits | err | 0.0018 (n=20) | 0.0018 (n=20) |
| Exp. 6 split, kt=0.0, least squares, 24 audits | regret | 0.0000 (n=20) | 0.0000 (n=20) |
| Exp. 6 split, kt=0.2, worst-case, 3 audits | err | 0.0146 (n=20) | 0.0147 (n=20) |
| Exp. 6 split, kt=0.2, worst-case, 3 audits | regret | 0.0107 (n=20) | 0.0277 (n=20) |
| Exp. 6 split, kt=0.2, worst-case, 6 audits | err | 0.0142 (n=20) | 0.0137 (n=20) |
| Exp. 6 split, kt=0.2, worst-case, 6 audits | regret | 0.0107 (n=20) | 0.0277 (n=20) |
| Exp. 6 split, kt=0.2, worst-case, 12 audits | err | 0.0159 (n=20) | 0.0151 (n=20) |
| Exp. 6 split, kt=0.2, worst-case, 12 audits | regret | 0.0088 (n=20) | 0.0263 (n=20) |
| Exp. 6 split, kt=0.2, worst-case, 24 audits | err | 0.0147 (n=20) | 0.0150 (n=20) |
| Exp. 6 split, kt=0.2, worst-case, 24 audits | regret | 0.0104 (n=20) | 0.0278 (n=20) |
| Exp. 6 split, kt=0.2, least squares, 3 audits | err | 0.0141 (n=20) | 0.0147 (n=20) |
| Exp. 6 split, kt=0.2, least squares, 3 audits | regret | 0.0104 (n=20) | 0.0276 (n=20) |
| Exp. 6 split, kt=0.2, least squares, 6 audits | err | 0.0119 (n=20) | 0.0117 (n=20) |
| Exp. 6 split, kt=0.2, least squares, 6 audits | regret | 0.0104 (n=20) | 0.0277 (n=20) |
| Exp. 6 split, kt=0.2, least squares, 12 audits | err | 0.0131 (n=20) | 0.0126 (n=20) |
| Exp. 6 split, kt=0.2, least squares, 12 audits | regret | 0.0104 (n=20) | 0.0276 (n=20) |
| Exp. 6 split, kt=0.2, least squares, 24 audits | err | 0.0127 (n=20) | 0.0125 (n=20) |
| Exp. 6 split, kt=0.2, least squares, 24 audits | regret | 0.0104 (n=20) | 0.0276 (n=20) |
