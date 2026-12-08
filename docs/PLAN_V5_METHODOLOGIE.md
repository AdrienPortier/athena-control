> **Remplacé par PLAN_V6.md** (écrit selon PROMPT_RIGUEUR.md §9).
# Plan de la suite, selon la méthodologie du papier (remplace PLAN_V4_SUITE)

Source : `paper_outline.tex` (§ « Aligning Athena with real HOI4 » : validation à 5 niveaux, procédure en 4 temps, boucle externe active, portefeuille MF-UCB) et `PLAN_V3.md` §13 à §15, `PLAN_BOUCLE_AUTONOME.md` §4 bis (cinq preuves de convergence). Rien n'est lancé.

## 1. Les deux boucles couplées (notation du papier)
- **Boucle interne (calibration, bleue)** : réduire l'écart entre `f_Athena(·;ψ)` et `f_HOI` selon 4 temps, dans cet ordre : (T1) corrections **structurelles** dans le code, jamais absorbées par un multiplicateur ; (T2) calibration inverse de ψ sur la guerre ; (T3) audit **métamorphique** (signe et amplitude de paires d'interventions) ; (T4) résidu irréductible injecté dans un CVaR à ψ randomisé.
- **Boucle externe (active, verte), itération k = 0, 1, 2…** : (E1) optimiser dans Athena → θ*_k ; (E2) construire le portefeuille d'audit U^(k) = θ*_k + éliteMAP-Elites choisis par MF-UCB (borne Ĵ + ζ̂, ζ_scale = 0,25) ; (E3) les rejouer dans HOI4 ; (E4) mesurer le résidu **sur la politique** r_t(θ*_k) ; (E5) recalibrer (boucle interne), élargir P̂_ψ, puis k+1.
- **Optimisation dans Athena (E1)** : les trois boucles imbriquées de `PLAN_V3` (CEM + élimination successive à graines communes ; espaces emboîtés avec correction de Bonferroni ; relances indépendantes).
- **Discipline des données** : les audits qui servent à ajuster ψ ne servent jamais à mesurer δ_k ; jeux S_search / S_sel / S_test disjoints côté Athena ; jeu d'audits hors échantillon réservé côté HOI4.

## 2. Portes de validation (niveaux du papier, critères d'acceptation chiffrés)
| Niveau | Portée | Critère | Où on en est (mesuré) |
|---|---|---|---|
| 0 | État initial 1936-01-01, 7 grandes puissances | < 1 % sur tous les compteurs discrets | **non mesuré** (télémétrie des 7 pays déjà enregistrée : mesurable sans jeu) |
| 1 | Paix déterministe 1936–1939 | < 5 % usines et stocks, ±3 j techs | usines civiles 51 contre 49–50 (OK) ; **militaires 28 contre 30 = 6,7 % (échec)** ; ravitaillement, stocks, techs non mesurés |
| 2 | Combat et logistique isolés (Pologne 1939, air, sous-marins, occupation) | durée ±20 %, pertes ±25–30 % | non mesuré |
| 3 | IA historique complète 1936–1943 | parties réelles dans l'enveloppe [P10, P90] de 10 graines d'Athena | non mesuré ; bruit du jeu : 2 parties seulement |
| 4 | Transfert stratégique | Spearman ρ ≥ 0,80 sur 4 politiques contrastées (papier) ; alerte à ρ < 0,6 (plan V3 §15.4, sur ≥ 8 politiques) | non mesuré |

Règle : on ne passe au niveau n + 1 que si le niveau n est franchi ; un échec renvoie à T1 (code), pas à ψ.

## 3. Phase préalable (une fois)
| Lot | Contenu | Critère de sortie | Jeu |
|---|---|---|---|
| M0.1 | **σ_HOI4** : 3 répétitions A2 courtes d'une même politique (1936→1937), plus relecture des 2 parties longues déjà faites | σ par variable et par date ; nombre d'audits n ≈ (z σ / d)² pour détecter un biais d | oui (3 lancements, ≥ 10 min d'écart) |
| M0.2 | **Niveau 0** sans jeu, sur la télémétrie existante (7 pays au 1936-01-01) | tableau d'écarts ; chaque écart > 1 % tracé jusqu'à sa règle | non |
| M0.3 | **Compilation de la construction** dans `athena_pilot` (ordre civiles / militaires, raffineries, silos), puis des lois et conditions réactives | fidélité d'exécution ≥ 0,9 ; aucune politique « non exécutée » sans trace | non, puis 1 audit |

## 4. Itération k = 0 : calibration sur IA neutre (boucle interne seule)
| Lot | Temps | Contenu | Critère de sortie |
|---|---|---|---|
| M1.1 | T1 | **Niveau 1** : corriger structurellement l'écart des usines militaires (part militaire de l'IA) puis ravitaillement, stocks, techs, main-d'œuvre 1936→1939 | niveau 1 franchi (< 5 %) ; chaque correction : règle citée, test, écart avant/après |
| M1.2 | T1 | **Niveau 2** : combat et logistique isolés (Pologne 1939 : durée, pertes) | durée ±20 %, pertes ±25–30 % |
| M1.3 | T2 | Calibration de ψ (pertes terrestres, poches, air, sous-marins, attrition) par Powell sur 2 à 3 trajectoires ; **au moins 1 trajectoire gardée hors ajustement** | δ hors échantillon < δ avant ; ψ dans ses bornes |
| M1.4 | T3 | Paires métamorphiques (commerce limité → libre, plan quadriennal → croissance) | signe correct ; amplitude relative dans la tolérance |
| M1.5 | T4 | Estimation de σ̂_ψ et CVaR à ψ randomisé | σ̂_ψ publié ; ψ randomisé branché sur l'évaluation |
| M1.6 | gate | **Niveau 3** : 10 graines d'Athena contre 3 à 5 parties réelles | parties réelles dans [P10, P90] |
**Sortie de l'itération 0** : δ_0 mesuré, tolérances et cadence d'audit de départ fixées (campagne de calibration initiale du §15.6 : 3 répétitions plus 6 à 9 politiques variées, 3 à 4 nuits).

## 5. Itération k ≥ 1 : boucle externe active (répétée jusqu'au critère d'arrêt)
| Étape | Lot | Contenu | Sortie |
|---|---|---|---|
| E1 | M2.k.1 | Optimiser dans Athena avec ω (boucle emboîtée), ψ randomisé autour de ψ̂_k | θ*_k, ensemble quasi-optimal Ŝ_k, courbes « à tout instant » |
| E2 | M2.k.2 | Portefeuille U^(k) : θ*_k + éliteMAP-Elites par MF-UCB ; ajouter les ensembles où les ψ voisins divergent le plus | liste d'audits, budget ≤ 20–30 % du temps machine |
| E3 | M2.k.3 | Exécution en jeu (pilote compilé), une instance, un audit hors échantillon par cycle | journaux de télémétrie, fidélité d'exécution |
| E4 | M2.k.4 | Résidu sur la politique r_t(θ*_k) ; test du lemme de simulation : J_HOI(θ*_k) ≥ max J_HOI − 2δ_k | δ_k avec intervalle |
| E5 | M2.k.5 | Décision selon la table §15.5 : écart dans la tolérance → ralentir ; écart d'état → T2 sur tout D_t ; persistant → micro-expérience (T1) ; excellente dans Athena et mauvaise en jeu → quarantaine (exploit) ; exécution infidèle → corriger le compilateur | ψ̂_{k+1}, P̂_ψ élargie, liste des défauts connus |
| E6 | M2.k.6 | Détecteur de dérive (CUSUM) : résidu stable sur M audits → cadence ÷ 2 ; dépassement → cadence × 2 et recalibration | cadence de l'itération k+1 |

## 6. Critère d'arrêt (les cinq preuves, toutes requises)
1. **Évaluation** : ensemble ε-bon identifié avec probabilité ≥ 1 − δ (Mason et al.), graines communes.
2. **Plateau** : aucune promotion démontrée sur les K derniers cycles.
3. **Accord entre relances** : 3 à 5 relances indépendantes, équivalence **prouvée** (≈ 250 graines à marge 0,10 ; ≈ 1 000 à marge 0,05) et recouvrement des niches.
4. **Optima plantés** retrouvés dans le budget annoncé (banc déjà passé : 5 paysages sur 6).
5. **Confirmation en jeu** : classement conservé (ρ ≥ 0,80), écart Athena/HOI4 décroissant d'une itération à l'autre jusqu'à σ_HOI4.
Si δ_k ne décroît plus avant d'atteindre σ_HOI4 : le modèle manque une mécanique ; on le déclare au lieu de continuer à optimiser.

## 7. Ordre d'exécution proposé
M0.2 (niveau 0, sans jeu) → M1.1 (niveau 1, sans jeu pour la plupart) → M0.3 (compilation) → M0.1 (σ, jeu) → M1.2 → M1.3 → M1.4 → M1.5 → M1.6 → itération 1 (M2.1.1 à M2.1.6) → itérations suivantes → critère d'arrêt.
Les calculs longs (E1 à grande échelle, rejeu des 61 parties de guerre d'avant le correctif du combat) sont destinés à la machine à nombreux cœurs. Les lots avec jeu respectent : une instance, ≥ 10 min entre lancements, fenêtre normale, aucune relance après plantage.

## 8. Ce qui reste hors méthode (à décider)
- Mode spectateur (`observe`) et cause du plantage du 8 décembre.
- Quelle machine à nombreux cœurs, et quand.
- Marge d'équivalence finale (0,05 ou 0,10).
