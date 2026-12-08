# PLAN V6 — Aligner Athena sur HOI4 et optimiser, par boucles de rétroaction

Remplace `PLAN_V4_SUITE.md` et `PLAN_V5_METHODOLOGIE.md`. Écrit selon `PROMPT_RIGUEUR.md` §9. **Ce document est un plan : il ne contient aucune implémentation et rien n'y est lancé.** L'état d'avancement est dans `ETAT_PLAN.md`, le journal dans `PLAN_V3.md` §17.

## 0. Notation
| Symbole | Définition (en une phrase) | Domaine / unité | Origine |
|---|---|---|---|
| ω | Objectif du joueur : pays joué, buts (capituler la France, le Royaume-Uni, l'URSS), échéance 1948-01-01, survie | structure | choisi par le joueur |
| θ | Une politique : l'ensemble des choix du joueur (focus, production, lois, déclarations de guerre…) | élément d'un espace Π_k | choisi |
| Π_0 ⊂ Π_1 ⊂ … | Espaces de politiques emboîtés : on ajoute des choix à Π_k pour obtenir Π_{k+1} | ensembles | choisi |
| ξ | Aléa d'une partie : graine, comportements d'IA | graine entière | tiré au sort |
| f_A(θ,ξ;ψ), f_H(θ,ξ) | Une partie simulée par Athena (avec paramètres ψ) / jouée par HOI4 | partie → vecteur de résultats y | calculé / mesuré |
| ψ | Six paramètres de calibration d'Athena : échelles des pertes terrestres, des poches, des pertes aériennes, du raid sous-marin, de l'attrition de ravitaillement, de la vitesse industrielle | ℝ⁶, bornes dans `hoi/calibration.py` | estimé |
| y | Vecteur de résultats d'une partie : dates de capitulation des cibles, survie, pertes, usine-jours | structure | mesuré |
| J(θ;ω) | Probabilité qu'une partie atteigne tous les buts de ω avant l'échéance : P_ξ[y ∈ G(ω)] | [0,1], sans unité | inconnue ; estimée par Ĵ |
| Ĵ, n | Estimateur de J (proportion de succès) sur n graines, avec intervalle de Wilson au niveau 1 − α | [0,1] | calculé |
| ε-bon, S*(ω) | Une politique est ε-bonne si J ≥ max J − ε ; S*(ω) est l'ensemble des ε-bonnes | ensemble | à estimer |
| δ_k | Écart simulateur/jeu à l'itération k : max sur les politiques auditées de \|J_H − J_A\| ; pour les variables d'état, écart relatif à la même date | [0,1] ou % | mesuré par audit |
| σ_H, σ_A | Bruit propre du jeu / d'Athena : dispersion d'une variable entre répétitions identiques | unité de la variable | à mesurer |
| ε_eq | Marge d'équivalence : deux politiques sont jugées équivalentes si l'intervalle de leur différence est dans ±ε_eq | [0,1] | **à fixer par l'utilisateur avant toute donnée** (0,05 ou 0,10) |
| α, δ_stat | Niveau d'erreur des intervalles / probabilité d'erreur de l'identification des ε-bonnes | 0,05 | choisi |
| ρ | Corrélation de rang de Spearman entre classement Athena et classement jeu | [−1,1] | calculé |
| k | Indice d'itération de la boucle externe | entier ≥ 0 | compteur |

Définitions en langage courant : un **audit** = rejouer dans HOI4 une politique déjà évaluée dans Athena pour comparer les deux ; une **porte** = seuil chiffré à franchir pour passer à l'étape suivante ; une **relance** = nouvelle recherche indépendante de la meilleure politique.

## 1. But et critère d'arrêt
**But :** pour un objectif ω donné, obtenir un ensemble de politiques Ŝ(ω) dont chacune est ε-bonne avec probabilité ≥ 1 − δ_stat **dans Athena**, et dont le classement est **confirmé dans HOI4**.
**Fini quand les cinq conditions suivantes sont vraies ensemble** (pas de garantie d'optimalité globale : seulement ε-optimalité avec probabilité d'erreur explicite) :
- C1 *Évaluation* : Ŝ obtenu par identification d'ensemble ε-bon à graines communes (n fixé par le calcul de puissance, §6), δ_stat = 0,05.
- C2 *Plateau* : aucune promotion démontrée (borne basse de la différence appariée > 0, Bonferroni) sur les K derniers cycles ; K à fixer avant de lancer (valeur de départ du code : 5).
- C3 *Accord entre relances* : ≥ 3 relances indépendantes ; équivalence prouvée de leurs politiques finales à ±ε_eq ; recouvrement de niches ≥ 0,5.
- C4 *Optima plantés* : la boucle retrouve l'optimum connu sur le banc (déjà : 5 paysages sur 6, `docs/figures/loop_convergence.png`).
- C5 *Confirmation en jeu* : ρ ≥ 0,80 sur ≥ 4 politiques contrastées (papier) ; δ_k décroissant d'une itération à l'autre jusqu'à σ_H ; ou **constat d'impasse écrit** si δ_k cesse de décroître avant σ_H (mécanique manquante).

## 2. Les boucles (ce qu'elles mesurent, corrigent, quand elles s'arrêtent, ce qui les relance)
| Boucle | Mesure | Corrige | S'arrête quand | Relancée par |
|---|---|---|---|---|
| **B1 — Calibration (interne)** | écart relatif Athena − jeu, par variable et par date, au bruit σ_H près | dans l'ordre : T1 code (règle du jeu manquante ou fausse) → T2 ψ → T3 paires métamorphiques → T4 résidu injecté dans un CVaR | porte du niveau en cours franchie (§3) | un audit dont le résidu dépasse la tolérance |
| **B2 — Audit actif (externe), indice k** | résidu sur la politique θ*_k rejouée en jeu ; test du lemme de simulation J_H(θ*_k) ≥ max J_H − 2δ_k | recalibration (B1) et élargissement de la distribution de ψ ; quarantaine d'une politique qui exploite un défaut d'Athena | C5 vérifiée ou impasse écrite | une nouvelle θ*_k issue de B3 |
| **B3 — Optimisation (dans Athena)** | Ĵ sur graines communes ; promotions par bornes ; ensemble Ŝ | politique θ ; espace Π_k → Π_{k+1} (ajout testé avec Bonferroni) | C1 à C4 vérifiées | un nouveau ψ̂_k (sortie de B1) ou une nouvelle porte franchie |

**Liens :** B3 produit θ*_k → B2 la rejoue en jeu → B2 produit le résidu → B1 produit ψ̂_{k+1}, et d'éventuelles corrections de code → B3 repart avec ψ̂_{k+1}. Chaque tour est indexé par k ; à chaque tour on enregistre entrée, mesure, décision, sortie, et la ligne de la table de décision appliquée (§4).

## 3. Portes (chiffrées) et routes d'échec
| Porte | Critère (source) | Si échec |
|---|---|---|
| G0 | Mesures de base valides : deux exécutions identiques ont la même empreinte ; σ_H et σ_A connus (n ≥ 3) | corriger la reproductibilité avant toute comparaison ; ne pas interpréter d'écart |
| G1 (niveau 0) | écart < 1 % sur tous les compteurs discrets à 1936-01-01, 7 puissances (papier, tab. validation) | tracer chaque écart jusqu'à sa règle ; corriger le code (T1) |
| G2 (niveau 1) | paix 1936→1939 : < 5 % sur usines et stocks, ± 3 jours sur les technologies (papier) | T1 : règle manquante ; **jamais** absorbé par ψ |
| G3 (exécution) | fidélité d'exécution du pilote ≥ 0,9 (part des actions exécutées à ± 7 jours) | corriger le compilateur, pas ψ |
| G4 (niveau 2) | combat et logistique isolés : durée ± 20 %, pertes ± 25–30 % (papier) | T1 sur la mécanique isolée, puis T2 |
| G5 (niveau 3) | parties réelles dans l'enveloppe [P10, P90] de ≥ 10 graines d'Athena (papier) | T2 sur les variables hors enveloppe ; si persistant : T1 |
| G6 (arrêt) | C1 à C5 (§1) | itération k+1 ou constat d'impasse |

## 4. Table de décision d'un audit (ligne appliquée consignée à chaque tour)
| Résultat de l'audit | Action |
|---|---|
| écart dans la tolérance, ρ élevé | confirmer la politique ; cadence d'audit ÷ 2 |
| écart sur une variable d'état | T2 sur l'ensemble des audits d'ajustement ; sonde sur la mécanique |
| écart persistant malgré ψ | formule manquante ou fausse : T1, micro-expérience à un facteur |
| excellente dans Athena, mauvaise en jeu | quarantaine (exploit) ; ajout à la liste des défauts connus |
| exécution infidèle (le pilote n'a pas réalisé le choix) | corriger le compilateur |

## 5. Ce qui est déjà établi, et ce qui ne l'est pas (au 8 décembre 2026)
| Constat | Type | Effectif / source |
|---|---|---|
| Combat reproductible : continu = copie = reprise = ψ0 (empreinte identique) | **mesuré** | checkpoint 1941-06-01, 15 jours, graine 104729 : `tools/check_wartime_replay.py` |
| Pilote : 6 actions sur 6 exécutées à ± 7 j | **mesuré** | 1 partie, 1936→1937, `docs/PLAN_V3.md` §17 |
| Usines au 1937-01-01, Athena IA pure contre jeu : civiles 51 contre 49–50, militaires 28 contre 30, divisions 48 contre 47–50 | **mesuré** | Athena n = 1 graine (104729) ; jeu n = 2 parties (`output/hoi4_telemetry_1936_1943_run1/2.log`) ; **aucun intervalle possible** |
| France capitule 1940-02-11 dans Athena, 1940-06 dans le jeu | **mesuré** | Athena n = 1 ; jeu n = 2 ; non concluant |
| Bruit du jeu à 1 an : usines civiles 2 %, divisions 6 % ; à 3 ans, main-d'œuvre 29 % | **mesuré, n = 2** | ordre de grandeur seulement |
| Niveaux 0, 2, 3, 4 | **non mesurés** | — |
| ψ améliore l'accord avec le jeu | **non établi** | `industry_speed_scale` n'a aucun effet sur les usines civiles (balayage 1,0–2,0) |

## 6. Plan de puissance statistique (à fixer avant les données)
- Effectif d'audits en jeu : n ≈ (z_{1−α/2} σ_H / d)² pour détecter un biais d ; **σ_H à mesurer (lot Z2)**, aucune valeur devinée.
- Graines pour prouver l'équivalence à ±ε_eq : n ≈ (z σ_Δ / (ε_eq (1 − r)))², r = marge de puissance (0,5 par défaut du code) ; avec σ_Δ = 0,3 supposé et 6 paires (Bonferroni) : ≈ 250 pour ε_eq = 0,10 et ≈ 1 000 pour ε_eq = 0,05 (**σ_Δ supposé, à remplacer par la valeur mesurée**).

## 7. Étapes et lots
Chaque lot : fiche `ID · étape/boucle · entrée · action · sortie · test de réussite · statut · reprise · jeu · durée`. « Reprise : à définir à l'écriture du lot » signifie que la commande n'existe pas encore (rien n'est inventé). Aucun lot n'est lancé tant que l'utilisateur n'a pas validé ce plan.

### Étape 0 — Fondations de mesure (porte G0)
**Z1 — Reproductibilité du moteur.** Étape 0 · B1. Entrée : checkpoint de guerre. Action : exécutions identiques, reprises. Sortie : empreintes. Test : continu = copie = reprise. **Statut : fait.** Reprise : `python tools/check_wartime_replay.py cache/continuous_tree/ger_p1_01_HOL_p2_03_p3_00.pkl 15`. Jeu : non. Durée : —. Reste à démontrer : identité **entre processus** (clés de hachage) avant les audits répétés.
**Z2 — σ_H.** Étape 0 · B1. Entrée : politique A0 (`output/strat_a0.json`), pilote compilé. Action : 3 parties identiques 1936→1937, une instance, ≥ 10 min entre lancements, fenêtre normale. Sortie : σ_H par variable et par date (`tools/compare_game_logs.py`, `tools/game_noise_from_logs.py`). Test : 3 journaux complets, aucun plantage. Statut : à faire. Reprise : à définir à l'écriture du lot. **Jeu : oui, accord requis.** Durée : ≈ 25 min de jeu (3 × ≈ 7 min plus pauses).
**Z3 — σ_A.** Étape 0 · B1. Entrée : moteur. Action : 10 graines, IA pure, 1936→1941-01. Sortie : dispersion d'Athena par variable et par date. Test : 10 résultats complets. Statut : à faire. Reprise : à définir. Jeu : non. Durée : ≈ 10 × 15 min de moteur, en parallèle sur 6 cœurs.
**Porte G0 :** Z1 plus Z2 plus Z3 achevés.

### Étape 1 — État initial et paix (portes G1, G2 ; boucle B1, temps T1)
**N0 — Niveau 0.** Entrée : télémétrie 1936-01-01 des 7 puissances (journal du jeu existant) et monde initial d'Athena. Action : comparer compteurs discrets (usines civiles, militaires, chantiers, usines libres, divisions, navires, États). Sortie : tableau écart absolu et relatif par pays et compteur. Test : écart < 1 % ou écart tracé jusqu'à une règle. Statut : à faire. Reprise : à définir. Jeu : non. Durée : 0,5 j.
**N1 — Niveau 1 (paix).** Entrée : N0 passé ; Z3 ; 2 parties du jeu 1936–1939. Action : comparer usines, stocks, ravitaillement, main-d'œuvre, technologies à dates mensuelles, **à politique égale** (IA native des deux côtés). Sortie : tableau d'écarts avec bruit de Z2/Z3. Test : G2. Statut : à faire. Jeu : non. Durée : 1 j.
**N2 — Corrections structurelles (T1).** Entrée : écarts de N1 plus grands que le bruit. Action : par écart, lire la règle du jeu, corriger, ajouter un test, mesurer avant/après. **Premier écart connu : usines militaires 28 contre 30 (IA du jeu en construit ≈ 1 pour 7 civiles).** Sortie : correctifs, tests, ligne de journal. Test : G2 franchie. Statut : à faire. Jeu : non. Durée : 1 à 2 j. Bouclage : N1 est refait après chaque correction (B1, indice de passage consigné).

### Étape 2 — Le jeu exécute la politique d'Athena (porte G3)
**C1 — Compiler la construction et les lois dans `athena_pilot`.** Entrée : registre de choix, documentation des effets du jeu. Action : compiler l'ordre de construction et les lois ; chaque effet vérifié contre `effects_documentation.md`. Sortie : paquet pilote, liste des choix non compilés (vide ou justifiée). Test : `python -m pytest tests/test_pilot.py -q` et vérification des effets sans « non documenté ». Statut : à faire. Jeu : non. Durée : 1 à 2 j.
**C2 — Audit A0 de validation.** Entrée : C1. Action : 1 partie 1936→1937 avec construction compilée. Sortie : fidélité d'exécution, usines du jeu contre Athena à politique égale. Test : G3 et écart usines < 5 %. Statut : à faire. **Jeu : oui, accord requis.** Durée : ≈ 8 min.

### Étape 3 — Combat, enveloppe, calibration (portes G4, G5 ; B1, temps T1 à T4)
**N3 — Niveau 2 (combat isolé).** Entrée : N2 passé ; journaux de la Pologne 1939. Action : comparer durée et pertes. Test : G4. Statut : à faire. Jeu : à décider (journaux existants d'abord). Durée : 1 à 2 j.
**N4 — T2 : calibration de ψ.** Entrée : ≥ 3 trajectoires de guerre du jeu, dont **≥ 1 réservée hors ajustement**. Action : minimiser l'écart (Powell). Sortie : ψ̂, écart hors échantillon avant et après. Test : écart hors échantillon avant > après, ψ dans ses bornes. Statut : à faire. Jeu : non (si les trajectoires existent) sinon oui. Durée : 1 j.
**N5 — T3 : paires métamorphiques.** Action : commerce limité → libre, plan quadriennal → croissance, dans Athena et en jeu. Test : même signe, amplitude relative dans la tolérance. Statut : à faire. Jeu : oui (paires courtes). Durée : 1 j.
**N6 — T4 : σ̂_ψ et CVaR randomisé.** Action : estimer σ̂_ψ sur les résidus restants ; brancher ψ randomisé dans l'évaluation. Test : σ̂_ψ publié ; l'évaluation accepte ψ échantillonné. Statut : à faire. Jeu : non. Durée : 0,5 j.
**N7 — Porte G5.** Action : 10 graines d'Athena contre 3 à 5 parties réelles 1936–1943. Test : parties réelles dans [P10, P90] sur chaque variable retenue. Statut : à faire. Jeu : oui si moins de 3 parties réelles disponibles. Durée : 0,5 j plus parties.

### Étape 4 — Boucle externe active (B2 couplée à B3, indice k ≥ 1)
Pour chaque k, six lots dans cet ordre, **chacun consignant entrée, mesure, décision, sortie, ligne de §4** :
**A_k.1 Optimiser** (B3) avec ω, ψ randomisé autour de ψ̂_k : sortie θ*_k, Ŝ_k, courbes « à tout instant ». Jeu : non. Machine : à nombreux cœurs.
**A_k.2 Portefeuille d'audit U^(k)** : θ*_k plus élites diversifiées choisies par MF-UCB (borne Ĵ + ζ̂, ζ_scale = 0,25) ; budget d'audit ≤ 20–30 % du temps machine. Jeu : non.
**A_k.3 Exécuter en jeu** U^(k), une instance, un audit hors échantillon par cycle. **Jeu : oui, accord requis.**
**A_k.4 Résidu** r_t(θ*_k) et test J_H(θ*_k) ≥ max J_H − 2δ_k. Jeu : non.
**A_k.5 Décider** (§4) et recalibrer (B1) : sortie ψ̂_{k+1}, P̂_ψ élargie, liste des défauts connus. Jeu : non.
**A_k.6 Cadence** : détecteur de dérive (CUSUM) ; résidu stable sur M audits → cadence ÷ 2, dépassement → ÷ 0,5 et recalibration. Jeu : non.
**Sortie d'une itération** : δ_k avec intervalle ; si δ_k ne décroît plus avant σ_H, constat d'impasse écrit et arrêt de la boucle (§9.4 du prompt).

### Étape 5 — Arrêt et rédaction (porte G6)
**R1 Rejeu des 61 parties de guerre d'avant le correctif du combat** (version de moteur « pre-fix-unreproducible » dans la base) : jeu non, machine à nombreux cœurs. **R2 Vérifier C1 à C5** et écrire le constat. **R3 Régénérer `docs/BILAN.md`, figures et sections du papier** (section Cadre formel, étape 2 du §13 du plan V3). Jeu : non.

## 8. Ordre et dépendances
Z1 ✓ → (Z2 ‖ Z3) → G0 → N0 → N1 → N2 ⟲ N1 → G2 → C1 → C2 → G3 → N3 → N4 → N5 → N6 → N7 → G5 → [A_k.1 → … → A_k.6]_{k=1,2,…} → R1 ‖ R2 → R3.
En parallèle sans jeu : Z3, N0, N1, N2, C1, R1 (sur la machine à cœurs). Le premier lancement du jeu est Z2.

## 9. Ce qui exige l'utilisateur
1. **Fixer ε_eq (0,05 ou 0,10) avant toute donnée** (§0 et §6).
2. Autoriser Z2 (3 parties), puis C2, N5, N7 et les audits de l'étape 4 : une instance, ≥ 10 min entre lancements, fenêtre normale, aucune relance après plantage, verrou `output/NO_GAME_LAUNCH` absent.
3. Choisir et fournir la machine à nombreux cœurs pour A_k.1, R1.
4. Décider du mode spectateur (commande console `observe` par simulation de frappes ; seule voie documentée) et de l'enquête sur le plantage du 8 décembre (deux hypothèses non testées : fenêtre réduite, relance immédiate).
5. Valider ou corriger ce plan.

## 10. Hors périmètre
Garantie d'optimalité globale ; modification du mod simple (`HOI4 Projets/mod`) ; optimisation d'un pays autre que ω tant que l'étape 4 n'a pas convergé pour l'Allemagne ; compilation Cython avant qu'une expérience réelle soit bloquée par le temps de calcul.
