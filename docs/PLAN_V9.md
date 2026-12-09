# PLAN V9 — plan unique et complet (9 décembre 2026)

Remplace PLAN_V8 (qui reste comme archive détaillée). Ce document contient **tous** les éléments de V8 et de ses extensions, avec leur état, plus les ajouts du 9 décembre. Légende : ✅ fait · 🔄 en cours · ⏳ à faire · 🔒 demande ton accord avant exécution · 💤 en réserve.

## 0. Ce que V9 corrige
1. La preuve numérique reposait sur un seul run de 2,5 h avec un moteur à moitié calibré, non répétable → **le banc générique d'abord** (boîte noire synthétique, minutes, 20 répétitions, perte exacte) ; Athena n'est qu'une application.
2. La calibration du code différait de celle du papier → **un seul module** `hoi/psi_update.py` (Procédure « Computation of ψ̂_{k+1} »).
3. Le papier ne traitait ni l'implémentation, ni le jeu non historique, ni les humains → sections `sec:impl` et `sec:adv` ajoutées.

Règles permanentes : aucun lancement du jeu HOI4 ; rien d'exécuté qui demande un accord sans l'avoir ; une instance de jeu, ≥ 10 min d'écart ; journal lisible à chaque itération et ETA pour tout run long ; chaque résultat est consigné dans le papier (figure si pertinent) ; push GitHub sans ligne d'attribution ; après chaque lot, rappel des 5 suivants avec estimation de calcul.

## 1. Correspondance papier → code (5 parties)
| Partie du papier | Code | Lots |
|---|---|---|
| I Cadre : objets, objectif Allemagne | `hoi/objective_ger.py`, `hoi/seed_roles.py` | A1, A2 |
| II Outils mathématiques : statistique, transfert, validation, existence, propriétés de la boîte noire | `hoi/stats_tools.py`, `hoi/conv_quantities.py` | T1, H1, R2 |
| III Espaces de paramètres et recherche | `tools/build_registry.py`, `hoi/psi.py`, `hoi/schema.py`, `hoi/slot_space.py`, `hoi/funnel.py`, `hoi/candidates.py`, `hoi/rollout_tree.py` | B, C, S |
| IV Méthode à deux boucles, croissance, convergence, implémentation, adversaires et humains | `hoi/loop_driver.py`, `hoi/psi_update.py`, `hoi/growth.py`, `hoi/audit_rule.py` | G1, D3, H3, R3, R4, A |
| V Preuves : leçons passées, banc générique, jeu synthétique de contrôle, contrôles | `hoi/synthetic_game.py`, `tools/generic_bench.py`, `tools/h2_run.py` | H2, R1–R5, F2 |

## 2. Portes
| Porte | Condition | État |
|---|---|---|
| GA | bornes de Z_GER (partiel ≤ 0,70 ; paix plus tôt ⇒ score plus grand) | ✅ |
| GB | ψ = 1 donne la même empreinte que le moteur d'avant branchement | ✅ |
| GC | politique en créneaux ⇄ stratégie : aller-retour exact | ✅ |
| GD | arbre contre plat à budget égal, graines hors recherche | ⏳ 🔒 (S3) |
| GE | la croissance adaptative termine ; fausses acceptations < α | ✅ (jouet) |
| GF | δ_k → ν et perte ≤ 2δ_k + ε_k avec la fréquence annoncée | 🔄 mesurée sur le banc générique (R1 partiel : perte sous la borne) ; fréquence complète = R2 |
| V6 G0–G6 | niveaux de validation avec le jeu | ⏳ (lot E) |

## 3. Lots — Partie I Cadre
| Lot | Contenu | État |
|---|---|---|
| A1 | objectif Z_GER, valeur 0,7·E + 0,3·CVaR_0,25, interface `Objective` | ✅ 11 tests |
| A2 | séparation des graines recherche/sélection/test | ✅ 8 tests |
| B1 | registre ψ : 20 entrées (6 actives + 14 candidates), liste validée | ✅ 6 tests |
| B2 | branchement de 20 constantes avec ψ = 1 (porte GB) | ✅ 5 tests |
| B3 | branchement du module de recherche (S1/S3) au pilote avec le moteur réel | ⏳ ≈ 30 min de code + 10 min de calcul |
| B4 | calibration pénalisée avec covariance (Déf. `def:pen`) : d'abord sur le banc générique (R2), puis moteur | ⏳ ≈ 40 min |
| B5 | expansion du registre par Morris, acceptée sur audits frais | ⏳ ≈ 1 h (banc générique R3 d'abord) |
| C1 | schéma : 58 créneaux ; les 42 paramètres sont des coordonnées couplées | ✅ 7 tests |
| C2 | aller-retour exact ; appartenance à Π₀ (30/30) | ✅ (13 tests de schéma) |
| C3, C4 | échantillonneur valide, distance de nouveauté, espaces emboîtés, admissibilité | ✅ 6 tests |
| G1 | pilote des deux boucles, tests d'arrêt C1–C5, journal | ✅ (jouet, banc générique) |

## 4. Lots — Partie II Mathématiques
| Lot | Contenu | État |
|---|---|---|
| T1 | outils statistiques (Wilson, Hoeffding, TOST, apparié, Bonferroni, CVaR) | ✅ 20 tests |
| H1 | t_k, écart audité, ν̂, h_k, L_H, L_A, δ_k, borne de perte | ✅ 5 tests (+ distances vectorisées, 9 déc.) |
| H3 | règle d'audit maximin + exploration ζ̂ | ✅ 6 tests ; constat : h_k insensible aux audits dans l'espace complet (concentration des distances) |
| H2 | jeu synthétique de contrôle sur Athena (ψ* caché) | ν=0 ✅ (608 parties, 2,5 h : ψ̂ à 0,01 et 0,02 de ψ*, erreur hors audit 0,0265→0,0047, perte 0 ; C1 jamais vrai à 3 parties/audit) ; ν>0 🔄 `nupos` en cours (ancien code de calibration) |
| R1 | banc générique + calibration `psi_update.py` + tableau/figure dans le papier | ✅ |
| R1b | banc générique, runs longs (48 itérations, D=3,6,12,24, ν=0 et 0,05, 10 répétitions, échelle log) | 🔄 en cours ; figure à ajouter au papier |
| R2 | critère pénalisé contre minimax sous bruit (le minimax suit le bruit : ψ̂ à 0,15–0,23, et se dégrade avec N), vitesse mesurée contre B^{−1/(D+2)}, fréquence du certificat gap_k | ⏳ 15 min |
| R3 | expansion de J par Morris, croissance des politiques, fausses alarmes mesurées | ⏳ 15 min |

## 5. Lots — Partie III Recherche
| Lot | Contenu | État |
|---|---|---|
| S1 | entonnoir à graines fraîches, intervalle de Hoeffding | ✅ 5 tests |
| S2 | faisceau continu, conservé pour la comparaison | ✅ (existe) |
| S3 | arbre à rollouts contre entonnoir, budget égal (porte GD) | ⏳ 🔒 ≈ 1 h 30 de calcul |
| S4 | générateurs de candidats (LHS, CEM, MAP-Elites) | ✅ |
| D3 | croissance adaptative (stagnation TOST, Morris, dégel, registre α) | ✅ 5 tests |

## 6. Lots — Calcul
| Lot | Contenu | État |
|---|---|---|
| P1 | profil et accélération du moteur | ✅ mesure faite : ≈ 58 % de l'interpréteur de scripts, aucun noyau dominant ; micro-optimisations sans gain ; `PYTHONHASHSEED=0` requis ; campagne 1936→1948 ≈ 35 min par cœur ; décision : pas de réécriture avant E |
| P1b | diagnostics du pilote vectorisés (le profil du banc générique montrait 54 % du temps dans les distances en Python) | ✅ 9 déc., équivalence testée |
| P2 | machine distante à beaucoup de cœurs, seulement pour la recherche sans jeu | 💤 après R5 |

## 7. Lots — Avec le jeu (V6)
| Lot | Contenu | État |
|---|---|---|
| E | Z2 (σ_H, 3 parties identiques ≈ 3,5 h de jeu), C1 compilation du pilote, C2 audit A0, N1 paix à politique égale, N3 combat isolé, N4 calibration ψ avec le registre, N5 paires métamorphiques, N6 σ̂_ψ et CVaR, N7 enveloppe P10–P90, itérations A_k pilotées par G1 ; **seule étape qui mesure ν et σ_H sur le vrai jeu** | ⏳ 🔒 ≈ 30 h de travail, jeu 20–40 h |
| F1 | rejeu complet avec le moteur reproductible | ⏳ |
| F2 | papier final : remplacer « leçons » par les résultats mesurés, lever les six `\tbv` | ⏳ 4 h |

## 8. Extensions
| Lot | Contenu | État |
|---|---|---|
| R4 | banc générique avec adversaires variables : ℬ, critères J^μ et J^rob, Prop. `opp` et `human`, couverture ε_ℬ, adversaire qui réagit | ⏳ 20 min |
| NH1 | état du drapeau `historical` dans chaque module d'Athena | ⏳ 3 h, sans calcul |
| NH2 | audit non historique A_nh, niveaux 0–3, δ_k séparé par mode | ⏳ 🔒 jeu 4–6 h |
| NH3 | objectif adapté au non historique (cibles par proximité) | ⏳ à décider avec toi |
| NH4 | recherche robuste sur deux environnements (pire cas ou moyenne) | ⏳ = lot A ci-dessous |
| A | modèle d'adversaires d'Athena : modes d'IA, agressivité, choix de cibles, plans variables | ⏳ à chiffrer, après NH1 |
| J | joueurs humains : bibliothèque de comportements types ; estimation de ε_ℬ sur parties enregistrées | 💤 dépend de données |
| X1–X3 | autres objectifs (capitulation de la France…), autre pays (≈ 6 h + jeu 10–20 h par pays) | ⏳ après GF |
| Multijoueur | équilibre de Nash approché ; le cas « humain qui réagit » est traité par la garantie défensive du papier | 💤 en réserve |
| R5 | H2 refait avec `psi_update.py` (10 parties par audit), ν=0 puis ν>0, comparé au banc générique | ⏳ ≈ 2,5 h chacun (accord déjà donné pour H2) |

Contraintes gardées (C-1 à C-5) : objectif générique ; pays, mode (`historical`) et politiques par pays en paramètre ; l'environnement figure dans l'identifiant de chaque résultat (C-5 = ℬ, Déf. `def:opp`). Hors périmètre : réseau résiduel qui absorbe un écart sans nom, réécriture complète du moteur avant mesure.

## 9. Décisions de l'utilisateur (8 décembre) — inchangées
Registre ψ : petit puis étendu (règle de croissance). 42 créneaux d'abord, extension quand la recherche stagne. ε_eq 0,10 en recherche, 0,05 en final. Échéances : 1946-01-01 pour le final, 1944-01-01 pour les essais de méthode. Accord avant S3 et avant tout H2 nouveau type de calcul numérique.

## 10. Points ouverts
Z_GER pré-1939 insensible à ψ ; valeur aberrante Z_GER 0,19 ; six `\tbv` rouges du papier ; registre automatique de tous les defines (proposé, non décidé) ; remplacer la grille de H2 par le programme linéaire (fait dans `psi_update.py`, pas encore relancé sur le moteur).

## 11. Les 5 prochains lots (détail de la succession : § 14)
1. **R1b** figure des runs longs (échelle log) → papier : en cours, ≈ 10 min.
2. **R2** critère pénalisé, vitesse, fréquence du certificat : 15 min de calcul.
3. **R3** Morris et croissance sur banc générique : 15 min.
4. **R4** adversaires variables et humains : 20 min.
5. **R5** H2 avec `psi_update.py` : ≈ 2,5 h ; **S3** (≈ 1 h 30) après ton accord.

## 12. Estimations
Travail restant sans jeu : R2–R4 ≈ 4 h, B3–B5 ≈ 3 h, NH1 3 h, A ≈ 6 h, F2 4 h. Avec le jeu : E ≈ 30 h de travail et 20–40 h de jeu, NH2 4–6 h, F1 plusieurs heures. Calcul sans jeu < 1 h pour R1–R4, ≈ 5 h pour R5 + S3.

## 13. Mise à jour 2026-12-09 (soir)
- **H2 ν>0 (`nupos`) arrêté** à l'itération 1/4 sur décision de l'utilisateur : le comparatif sur le moteur est vain pour l'instant, le banc générique couvre ν>0 de façon répétable. Reste à refaire sous R5 avec `psi_update.py` si utile. Aucun calcul en cours (sauf le tableau de bord).
- **R1b fait** : runs longs (48 itérations, 14 400 parties, D = 3, 6, 12, 24, 10 répétitions) : plateau dès ≈ 2 400 parties pour tous les D ; le minimax se dégrade légèrement avec N sous bruit → motive R2.

## 14. Succession prévue des lots (ordre d'exécution, dépendances, portes)
Convention : → = « doit être fini avant » ; chaque phase se termine par une mise à jour du papier et de ce plan, un commit et un push. Aucun lancement du jeu HOI4 ; 🔒 = accord requis avant exécution.

**Phase 0 — Relecture (en cours, bloquante pour le code).** Tu relis tout le papier (explications ajoutées le 9 décembre). Je ne code ni ne lance rien avant tes retours ; les corrections de ta relecture passent d'abord.

**Phase 1 — Banc générique (sans jeu, ≈ 1 h de calcul au total).**
1. R2a critère pénalisé contre pire cas sous bruit (λ = s²/σ_π²) → 2. R2b vitesse mesurée contre B^{−1/(D+2)} → 3. R2c fréquence du certificat gap_k et du Cor. fini-k (**porte GF**) → 4. R-dur : banc difficile (plusieurs maxima, interactions, ψ non linéaire, bruit non uniforme, ν grand) → 5. R3 expansion de J par Morris et croissance des politiques, fausses alarmes contre α → 6. R4 adversaires variables, critères J^μ et J^rob, couverture ε_ℬ, adversaire qui réagit → 7. mise à jour du papier (figures, tableaux, récapitulatif des garanties).
Dépendances : R2a → B4 ; R3 → B5 ; R4 → lot A ; 4 (R-dur) doit passer ou être documenté avant la phase 2.

**Phase 2 — Athena sans jeu réel (≈ 6 h de travail, ≈ 6 h de calcul).**
8. NH1 état du drapeau `historical` dans chaque module (3 h, sans calcul) → 9. B3 branchement recherche ↔ pilote (30 min) → 10. B4 calibration pénalisée sur le moteur (40 min) → 11. B5 expansion de ψ par Morris (1 h) → 12. R5 H2 refait avec `psi_update.py`, 10 parties par audit : ν=0 puis ν>0 (≈ 2,5 h chacun, accord déjà donné pour H2) → 13. papier.
Porte : GF doit être passée sur le banc générique avant R5.

**Phase 3 — Arbre contre plat.** 14. S3 (≈ 1 h 30, 🔒) : **porte GD** → papier. Indépendante des phases 1–2 ; peut s'insérer dès que les accords sont donnés.

**Phase 4 — Avec le jeu (🔒, seule étape qui mesure ν et σ_H sur le vrai jeu).** 15. E dans l'ordre : Z2 (σ_H, 3 parties identiques) → C1 compilation du pilote → C2 audit A0 → N1 paix à politique égale → N3 combat isolé → N4 calibration ψ avec le registre → N5 paires métamorphiques → N6 σ̂_ψ et CVaR → N7 enveloppe P10–P90 → itérations A_k pilotées par le pilote. ≈ 30 h de travail, 20–40 h de jeu. Chaque niveau de validation (G0–G6) est une porte : un échec renvoie à la réparation du code, pas à un multiplicateur. 16. NH2 audit non historique (4–6 h de jeu, 🔒) après E niveaux 0–3.

**Phase 5 — Extensions (après GF et les niveaux 0–3 de E).** 17. A modèle d'adversaires d'Athena (modes d'IA, agressivité, cibles ; plans variables) après NH1 et R4 → 18. NH3 objectif non historique (décision avec toi) → 19. NH4 recherche robuste sur deux environnements = A + R4 sur le moteur → 20. X1–X3 autres objectifs puis autre pays → 21. J joueurs humains (bibliothèque de comportements, estimation de ε_ℬ sur parties enregistrées, 💤 dépend de données).

**Phase 6 — Final.** 22. F1 rejeu complet avec le moteur reproductible → 23. F2 papier : remplacer « leçons » par les résultats mesurés, lever les six `\tbv`. P2 (machine distante) seulement si le budget de R5, S3 ou E l'exige.

**Chemin critique.** Relecture → R2a–R2c (GF) → R-dur → B3–B5 → R5 → E → F1 → F2. S3, R3/R4, NH1 et les extensions s'insèrent en parallèle selon les accords.
**Estimation totale restante** : travail ≈ 45 h hors jeu + ≈ 30 h pour E ; calcul sans jeu ≈ 8 h ; jeu 20–40 h (E) + 4–6 h (NH2).

## 15. Étoffer le papier : exemples numériques et expériences (demande du 9 décembre)
Principe : chaque définition, procédure et théorème reçoit au moins un exemple chiffré à la main ou une expérience, avec figure ou tableau. Ces lots s'ajoutent à la phase 1 du § 14 ; ceux sans calcul lourd sont faits avant la relecture finale.
**Exemples chiffrés liés au moteur et à ses propriétés (pas de jouets abstraits ; données réelles d'Athena et des fichiers du jeu déjà sur le PC, sans lancer HOI4).**
1. Z_GER : le score d'une trajectoire réelle d'Athena (campagne historique 1936–1938) décomposé en C_tree, C_maj, p_ind, p_lives, p_health, ς, avec les valeurs lues dans les sorties archivées.
2. J = (1−η)E[Z] + η CVaR : sur les scores réels de l'entonnoir (politique trouvée contre base, 0,56 contre 0,23 en queue), effet de η.
3. Registre ψ : trois entrées réelles (par exemple vitesse de construction civile, militaire, efficacité), leurs bornes, leur effet mesuré sur une sortie d'Athena ; la matrice de sensibilité S et le conditionnement de H sur les 6 paramètres déjà calibrés (identifiabilité réelle, pas supposée).
4. Schéma de décision : nombre réel de créneaux (58) et de coordonnées (42) ; un exemple de politique tirée du décodeur, sa nouveauté ν(θ) contre la politique historique et la distance du schéma entre deux audits.
5. Budget de parties : n(K, t, δ) avec les K et t des campagnes déjà faites (jeu synthétique de contrôle : 3 parties par audit, t ≈ 1) ; ce que coûterait C1 à 0,12 sur le moteur, en heures de calcul mesurées (≈ 100 s par partie courte).
6. ψ-update : l'itération du jeu synthétique de contrôle (H2) refaite en détail : points de design, pentes mesurées, solution du programme linéaire, vérification, δ avant/après.
7. δ_k : application du théorème de convergence aux mesures du jeu synthétique de contrôle (ν̂, t_k, L̂, ĥ_k) et du corollaire à k fini, avec le statut « non certifié » de chaque terme.
8. Arbre à rollouts : coût en années de jeu pour les phases et le nombre de rollouts réellement prévus, contre recherche à plat, avec les durées mesurées de simulation.
9. Reproductibilité : l'exemple de l'incident du générateur aléatoire de combat (deux copies d'un état de guerre qui divergent), chiffré.
**Expériences sur le banc générique (≈ 1 h de calcul).** R2a critère pénalisé contre pire cas ; R2b vitesse contre B^{−1/(D+2)} ; R2c fréquence du certificat ; R-dur banc difficile ; R3 croissance ; R4 adversaires et humains ; ajout de la figure à grand k (échelle logarithmique) et d'un tableau de synthèse « garantie annoncée / observée ».
**Expériences sur le moteur (phases 2 et 4).** R5 jeu synthétique de contrôle refait (ν=0 et ν>0, 10 parties par audit) ; S3 arbre contre plat ; E niveaux 0–3 ; mesure de σ_H et de ν sur le jeu réel.

### Constat du 9 déc. (lot 1) : écart entre scores archivés et Z_GER
Les scores archivés (`output/tree_search_results.json`, calcul `athena_v2.victorious_peace_outcome`) diffèrent de `ObjectiveGer.score_features` de −0,007 en moyenne (de −0,034 à +0,015 sur 42 parties). **Résolu (9 déc.)** : les archives (07:37, 7 déc.) précèdent la fonction de score finale (commit e9b2079, 23:01 le même jour). Les 42 parties de `tree_search_results.json` re-notées exactement avec `ObjectiveGer` (`tools/rescore_archive.py`, sortie `output/rescore_archive.json`) : écart moyen +0,007, Pearson 0,997, Spearman 0,994 ; les deux premières politiques inchangées, la troisième change. Les valeurs à 4 graines n'ont pas d'état final archivé : restent dans l'ancienne unité. Exemple chiffré ajouté au papier (Exemple « worked score », section Objectif) ; script : `tools/examples_engine.py`.

### Avancement de la nuit du 9→10 déc.
Fait : écart de scoring (résolu) ; exemples Z_GER/J, créneaux, certificat du jeu synthétique de contrôle, budget/coût, sensibilité du jeu synthétique de contrôle (cond H = 12,3) ; R2a (critère pénalisé meilleur que pire cas sur le banc générique, D=6, 10 répétitions ; figure en annexe). Code : `affine_ridge` (hoi/psi_update.py), `--crit/--procs` dans tools/generic_bench.py. Reste : R2b (vitesse contre B^{−1/(D+2)}), R2c (fréquence du certificat), banc difficile.
Résultats R2b/R2c (nuit du 9→10 déc., banc générique, critère pénalisé) : l'écart sup. cesse de baisser après ≈ 1 500 parties (plancher 1,5–1,8 ν) : le taux B^{−1/(D+2)} n'est pas observable ; le certificat 2δ̂_k vaut 1,5–1,7 (> 1) avec 400 parties par audit, dominé par le terme de Lipschitz estimé (≈ 0,5). À faire : certificat de la Prop. cert (résidu mesuré du point choisi) et estimation de L plus serrée ; banc difficile.
Suite de la nuit : banc difficile (R-dur) fait (la calibration échoue à reproduire le jeu, écart ≈ 0,3, mais la politique renvoyée bat « sans calibration » et, à D=6, la recherche directe ×3) ; R4 adversaires (tools/adv_bench.py : la politique robuste perd 0,10 contre l'adversaire historique, gagne 0,22 contre le pire ; ε_ℬ décroît avec m ; hors plage la garantie ne tient pas) ; R3 croissance (tools/growth_bench.py : ψ4 trouvé 80 % du temps, 0/200 fausses acceptations dans le cas nul). Reste : plus de dimensions du registre avec effets faibles/corrélés ; NH1 (drapeau historical par module) ; B3–B5 sur le moteur ; R5.
R5 (ν=0, critère pénalisé, 10 parties/audit, 9 déc.) fait : ψ̂ = (1,121 ; 1,166) contre (1,25 ; 1,15), MAE non audité 0,0087 (×3,0 contre ψ=1), même politique finale ; moins précis que le premier run (3 parties, grille) sur ψ_civ (mal identifié). ν>0 non lancé ; piste : plan d'audit qui excite ψ_civ (politiques à forte construction civile) avant de comparer les critères.
R5 variante « audits excitants » (9 déc.) : ψ̂ = (1,128 ; 1,177), erreur civ −0,122 inchangée ; MAE non audité 0,0059 (×4,5, mieux que 0,0087) ; ψ figé après l'itération 0 ; ψ_civ pratiquement non identifiable à cette précision. Reste : ν>0 (jamais lancé avec la nouvelle procédure) ; test dédié de non-identifiabilité (balayage ψ_civ à politiques fixes).
Test dédié (tools/identif_sweep.py, 144 parties) : ψ_civ 1,12 → 1,25 change le score de 0,005–0,012 pour un bruit de 0,0013 (moyenne de 10 parties) : détectable, l'hypothèse de non-identifiabilité est réfutée. Piste suivante testée : J_A évalué sur 1 seule graine (bruit 0,0043 ≈ effet) viole H4 ; run R5 avec J_A moyenné sur 3 graines lancé (`--ja-seeds 3`, sortie output/h2/nu0_ridge_ja3, ≈ 4-5 h).
R5 avec J_A moyenné sur 3 graines (9 déc.) : ψ̂ = (1,132 ; 1,194), MAE 0,0080 (×3,6) : pas d'amélioration de ψ_civ. Cause trouvée : λ calculé avec s = 0,15 (bruit du banc générique) au lieu de 0,0043 mesuré pour ce score → pénalité ≈ 1 200× trop forte. Run avec `--sd 0.0043` lancé (output/h2/nu0_ridge_sd0.0043). À retenir : le bruit s doit être mesuré sur le moteur (lot Z2) avant tout λ.
Figures (9 déc.) : toutes les figures de données redessinées en langage clair (`tools/paper_figures.py`), lexique « How to read the figures » en tête d'annexe, légendes autonomes (ce qui est lancé, axes, lecture), 4 nouvelles figures (R5, balayage ψ_civ, certificat contre regret, adversaires) ; données du banc générique régénérées (identiques aux anciennes). Règle : toute figure doit se comprendre seule.
Principe de rédaction (9 déc., Adrien) : texte autonome ; toute définition nécessaire AVANT l'usage ; rappeler les notions techniques ou à terminologie trompeuse. Lot à faire : audit du papier (termes utilisés avant d'être définis — voir tools/paper_order.py, 25 renvois en avant —, rappels en place, notation ν, δ_k, t_k, h_k, ρ_k, certificat, audit, fenêtre).
Contributions (9 déc.) : tableau « standard / ajouté » dans l'introduction ; la boucle à deux étapes est une instance de space mapping (Bandler 2004) et de la gestion de modèles par région de confiance (Alexandrov 1998), pas une nouvelle famille. Ajouts : (1) inégalité de simulation invariante par le rang, écart de rang en forme fermée (Thm rank, hoi/psi_update.rank_discrepancy) ; (2) dates de coupe aléatoires dans l'arbre à rollouts (Def randcut, rollout_tree.tree_search(jitter_days)), à mesurer w = 0/30/90 jours à budget égal après R5. Pistes restantes : critère de calibration par rang (isotonique) à tester sur le banc dur ; recherche à région de confiance dans la métrique du schéma avec acceptation par audit ; borne de convergence locale (couverture du seul voisinage des candidats).
Partie VII « Beyond this game » (9 déc.) : classe de problèmes (5 propriétés), tableau de jeux candidats (non testés), paragraphe « les conflits réels ne sont pas un cas de la méthode » (une seule réalisation, adversaire adaptatif, dérive), 5 directions : (1) audits dirigés vers le classement (OCBA), (2) certificat unilatéral (audit de ce qu'Athena sous-estime), (3) politiques limitées à κ déviations (limites humaines, nombre de couverture de Hamming), (4) ligue d'adversaires et transfert d'exploitabilité, (5) valeur de l'information et dépendance à l'IA scriptée. Aucune n'est lancée.
R5, run 5 (9 déc., sd = 0,0043, 730 parties, 2,8 h) : erreur ψ_civ −0,085 (−0,12 pour les runs pénalisés 2 à 4, −0,010 sans pénalité), ψ_mil +0,021, erreur sur 10 politiques non auditées 0,0048 (×5,5, comme le run 1). L'explication « pénalité trop forte » est donc en partie confirmée (prédiction rétablie) mais ψ_civ reste à 0,085 de la vérité ; reste à tester : pénalité résiduelle ou faible identifiabilité le long de la direction civ/mil (nombre de condition 12). Papier mis à jour (tableau, figure, tableau d'état).
