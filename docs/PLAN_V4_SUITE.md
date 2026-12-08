> **Remplacé par PLAN_V5_METHODOLOGIE.md** (ce plan n’enchaînait pas les lots selon la boucle Athena↔jeu du papier).
# Plan de la suite (étape 2) — à valider, rien n'est lancé

Légende « Jeu » : **non** = moteur Athena seul, aucune fenêtre HOI4 ; **oui** = lance HOI4 (une instance, fenêtre normale, ≥ 10 min entre lancements, jamais de relance après plantage).

## Étape 2A — Fidélité du moteur, sans jeu
| Lot | Contenu | Livrable / critère de fin | Jeu | Durée |
|---|---|---|---|---|
| F1 | Comparer les dates de guerre d'Athena (IA pure, 1936→1941, en cours) aux 2 parties du jeu enregistrées | Tableau : capitulation FRA / POL, États allemands par date, écarts chiffrés | non | 0,5 j |
| F2 | Ajouter au registre de choix une « part militaire de l'IA » | Usines militaires d'Athena = 30 à 1937-01 (jeu : 30) | non | 0,5 j |
| F3 | Comparer divisions, main-d'œuvre, ravitaillement 1936→1938 à politique égale | Écarts < 2 × bruit du jeu, ou liste des variables hors bruit | non | 0,5 j |
| F4 | Corriger les écarts hors bruit, un par un (règles du jeu lues avant) | Chaque correction : test + ligne de journal + écart avant/après | non | 1 à 2 j |

**Sortie de l'étape :** liste chiffrée de ce qu'Athena reproduit et de ce qu'il ne reproduit pas.

## Étape 2B — Le jeu exécute la politique d'Athena
| Lot | Contenu | Livrable / critère de fin | Jeu | Durée |
|---|---|---|---|---|
| P1 | Faire compiler au pilote l'ordre de construction (civiles / militaires, raffineries, silos) | Actions vérifiées contre la documentation des effets | non | 1 j |
| P2 | Compiler les lois et les conditions réactives (guerre, seuils) | Choix non compilés = liste vide ou justifiée | non | 1 j |
| P3 | Audit A0 de validation : 1936→1937 avec construction compilée | Usines du jeu = usines d'Athena ± bruit ; fidélité d'exécution ≥ 0,9 | **oui** (1 lancement, 8 min) | 0,5 j |

## Étape 2C — Audits en jeu : mesurer l'écart moteur/jeu
| Lot | Contenu | Livrable / critère de fin | Jeu | Durée |
|---|---|---|---|---|
| G1 | Bruit du jeu : 3 répétitions identiques (1936→1937) | σ par variable, comparé aux 2 parties anciennes | **oui** (3 lancements, ≥ 10 min d'écart) | 0,5 j |
| G2 | Sonde A1 : une mécanique isolée (production ou ravitaillement), 1 à 3 ans | Résidu Athena/jeu de cette mécanique, avec incertitude | **oui** (1 à 2 lancements) | 1 j |
| G3 | Audit A2 : 1936→1941 avec la politique compilée | Écart sur dates de guerre, États, usines ; premier δ réel | **oui** (≈ 45 min) | 0,5 j |
| G4 | Calibration de ψ sur G1–G3, validée sur audits tenus à l'écart | δ avant/après sur audits non utilisés pour ajuster | **oui** (2 à 3 audits) | 1 j |
| G5 | Cadence adaptative (détecteur de dérive CUSUM) | Règle écrite et testée : quand relancer un audit | non | 0,5 j |

**Sortie de l'étape :** δ mesuré (écart Athena/jeu) avec son intervalle ; sans lui, aucun résultat d'optimisation n'a de valeur pour le joueur.

## Étape 2D — Optimisation réelle (machine à nombreux cœurs)
| Lot | Contenu | Livrable / critère de fin | Jeu | Durée |
|---|---|---|---|---|
| O1 | Rejouer les 61 parties de guerre d'avant le correctif du combat | Base d'expériences à jour, version de moteur tracée | non | ≈ 1 nuit (6 cœurs : ≈ 25 min par partie) |
| O2 | Boucle emboîtée sur le moteur réel avec l'objectif ω (France, Royaume-Uni, URSS avant 1948) | Au moins une promotion démontrée (borne basse > 0, corrigée) | non | 1 à 3 nuits |
| O3 | Audit en jeu des meilleures politiques (A2, hors échantillon) | Rang Athena/jeu (Spearman ≥ 0,6) sur ≥ 8 politiques | **oui** | 1 nuit |
| O4 | Critère de convergence : relances indépendantes équivalentes | Équivalence prouvée (≈ 250 graines à marge 0,10 ; ≈ 1 000 à 0,05) | non | 1 nuit |
| O5 | Bilan, figures, article | `docs/BILAN.md` régénéré ; sections de l'article avec les résultats | non | 1 à 2 j |

## Hors chaîne (à décider)
| Lot | Contenu | Jeu |
|---|---|---|
| S1 | Mode spectateur (commande console `observe` par simulation de frappes ; aucune autre voie documentée) | oui |
| S2 | Script de lancement pour la machine à nombreux cœurs | non |
| S3 | Cause du plantage du 8 décembre (fenêtre réduite ou relance immédiate ?) : un test chacun | oui |

## Ordre et dépendances
F1 → F2 → F3 → F4 → P1 → P2 → P3 → G1 → G2 → G3 → G4 → G5 → O1 → O2 → O3 → O4 → O5.
F1 à F4 et P1 à P2 n'ont pas besoin du jeu : on peut les faire tout de suite. Le premier lancement du jeu est P3.

## Décisions à prendre avant l'étape 2D
1. Quelle machine à nombreux cœurs, et quand.
2. Marge de convergence finale : 0,05 (plus sûr, 4 fois plus de graines) ou 0,10.
