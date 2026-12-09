# État du plan V6 (document vivant)

Plan : `PLAN_V6.md`. Journal : `PLAN_V3.md` §17. Règles : `PROMPT_RIGUEUR.md`.

**Reprise après interruption** : lire ce tableau → premier lot « à faire » dont les entrées sont prêtes → lancer sa commande de reprise (définie à l'écriture du lot).

Dernière mise à jour : 2026-12-08 · plan non validé par l'utilisateur · aucun lot en cours

| Lot | Contenu | Statut | Établi | Prochaine action |
|---|---|---|---|---|
| Z1 | Reproductibilité du moteur | fait | combat reproductible (1 checkpoint, 15 j) | identité entre processus à démontrer |
| Z2 | σ_H : 3 parties identiques | à faire (jeu, accord requis) | — | fixer ε_eq puis autoriser |
| Z3 | σ_A : 10 graines IA pure | à faire | — | lancer (sans jeu) |
| N0 | Niveau 0 : 7 puissances 1936-01-01 | à faire | — | écrire la comparaison |
| N1 | Niveau 1 : paix 1936→1939, politique égale | à faire | civ 51/49–50, mil 28/30 (n petit) | après Z3 |
| N2 | Corrections structurelles T1 | à faire | écart usines militaires connu | après N1 |
| C1 | Compiler construction et lois | à faire | pilote 6/6 sans construction | écrire |
| C2 | Audit A0 de validation | à faire (jeu) | — | après C1 |
| N3 | Niveau 2 combat isolé | à faire | — | après N2 |
| N4 | T2 calibration ψ | à faire | industry_speed_scale sans effet | après N3 |
| N5 | T3 paires métamorphiques | à faire (jeu) | — | après N4 |
| N6 | T4 σ̂_ψ et CVaR | à faire | — | après N5 |
| N7 | Niveau 3 enveloppe P10–P90 | à faire | France 1940-02-11/1940-06 (n=1/2) | après N6 |
| A_k | Boucle externe k ≥ 1 | à faire | — | après G5 |
| R1–R3 | Rejeu, arrêt, rédaction | à faire | 61 parties marquées non reproductibles | machine à cœurs |

Règles actives : une instance de jeu, ≥ 10 min entre lancements, fenêtre normale, aucune relance après plantage ; `output/NO_GAME_LAUNCH` absent (levé par l'utilisateur).


**Mise à jour 2026-12-08** : N0 terminé (flotte initiale corrigée ; 6 écarts de compteurs ≥1 % restants : ENG/FRA/JAP/USA, voir PLAN_V3 §17) → N2 à traiter. Z3 en cours.
Z3 terminé (σ_A mesuré, voir PLAN_V3 §17). Prochain : N2.


## Plan V7 (implémentation du papier) — 2026-12-08
| Lot | Contenu | Statut | Prochaine action |
|---|---|---|---|
| A1–A2 | objectif ω_GER, séparation des graines | à faire | écrire `hoi/objective_ger.py` |
| B1–B5 | registre ψ, branchement, sensibilité, calibration, expansion | à faire | décision utilisateur n°1 |
| C1–C4 | schéma de décision, correspondance 42 créneaux, nouveauté, admissibilité | à faire | décision utilisateur n°2 |
| D1–D3 | entonnoir ω_GER, arbre à rollouts (écrit, non évalué), croissance adaptative | D2 écrit, non exécuté | accord avant exécution |
| E | lots de jeu de V6 (Z2, C1, C2, N1, N3–N7, A_k) | à faire | après B2, C2 |
| F | rejeu, papier | à faire | — |
Détail, durées et portes : `docs/PLAN_V7.md`.


## Plan V8 (remplace V7) — 2026-12-08
| Lot | Contenu | Statut | Prochaine action |
|---|---|---|---|
| A1–A2 | objectif Z_GER, séparation des graines | à faire | écrire `hoi/objective_ger.py` |
| T1 | outils statistiques testés | à faire | `hoi/stats_tools.py` |
| B1–B5 | registre ψ | à faire | décision utilisateur n°1 |
| C1–C4 | schéma de stratégie | à faire | décision utilisateur n°2 |
| G1 | pilote des deux boucles | à faire | après A1, C2, S1 |
| H1–H3 | quantités du théorème de convergence, jeu planté, règle d'audit | à faire | H2 : accord avant exécution |
| S1–S4 | une méthode de recherche par module | S3 écrit, non évalué | accord avant exécution |
| D3, E, F | croissance, lots de jeu V6, rejeu et papier | à faire | — |
Détail, durées et portes : `docs/PLAN_V8.md`. Papier : quatre parties, théorème de convergence (Thm. 9.2), partie IV réduite aux leçons.

**Mise à jour 2026-12-08 (V8)** : A1 terminé (objectif Z_GER générique, 11 tests passés, `rollout_tree` branché). Prochains lots : T1, A2, B1, C1, P1. Aucune exécution en cours.
**Mise à jour 2026-12-08 (V8)** : T1 terminé (`hoi/stats_tools.py`, 20 tests ; 31 tests au total avec A1). Prochains lots : A2, B1, C1, P1, S1. Aucune exécution en cours.
**Mise à jour 2026-12-08 (V8)** : A2 terminé (`hoi/seed_roles.py`, 8 tests ; 39 tests au total avec A1 et T1). Prochains lots : B1, C1, P1, S1, B2. Aucune exécution en cours.
**Mise à jour 2026-12-08 (V8)** : B1 terminé (registre de 20 entrées dont 14 candidates, 6 tests ; en attente de validation de la liste par l'utilisateur). Prochains lots : C1, P1, S1, B2, C2. Aucune exécution en cours.
**Mise à jour 2026-12-08 (V8)** : liste ψ validée par l'utilisateur. C1 terminé (`hoi/schema.py`, 58 créneaux, 7 tests ; 53 tests au total). Constat : les 42 paramètres sont des coordonnées couplées (15 pilotent plusieurs créneaux). Prochains lots : C2, P1, S1, B2, C3. Aucune exécution en cours.
**Mise à jour 2026-12-08 (V8)** : C2 terminé (porte GC : aller-retour exact ; appartenance à Π₀ vérifiée ; 13 tests de schéma, 58 au total). Constat : `upgrade_panzer_to_heavy` jamais atteinte par le décodeur. Prochains lots : P1, S1, B2, C3, C4. Aucune exécution en cours.
**Mise à jour 2026-12-08 (V8)** : P1, S1, B2 (porte GB passée), C3, C4 terminés ; tests : schéma 13, funnel 5, psi 5, slot_space 6, registre 6, etc. Mesure P1 : micro-optimisations sans gain, abandonnées ; `PYTHONHASHSEED=0` requis pour l'identité des empreintes. Prochains : G1, H1, H3, S4, D3. Aucune exécution en cours.
**Mise à jour 2026-12-08 (V8, suite)** : H1, H3, S4, D3 (porte GE), G1 terminés ; tout en tests sur données jouets, aucune partie. Constat : h_k presque insensible au nombre d'audits dans l'espace complet. Prochains : H2 et S3 (exigent l'accord de l'utilisateur pour le calcul), puis B3, B4, B5.

## 2026-12-09 : cohérence du papier
- Papier réordonné en 5 parties (cadre, outils mathématiques, espaces de paramètres et recherche, méthode à deux boucles, preuves expérimentales) ; `tools/paper_order.py` : 0 référence vers l'avant.
- Style des énoncés : barre latérale (mdframed), inspiré du mémoire de l'auteur.
- Nouvelle sous-section `sec:blackbox` : précision après chaque ajustement (prop:fit), vitesse B^{-1/(D+2)} (prop:rate), convergence du paramètre sous identifiabilité (prop:paramconv), certificat d'écart (prop:cert).

- H2 nu0 terminé (608 parties, 2,5 h) : psi_hat=(1,24;1,13) pour psi*=(1,25;1,15), erreur sur politiques non auditées 0,0265 -> 0,0047, perte 0 ; C1 jamais vrai (3 parties par audit). Ajouté au papier (tab:planted0, fig:planted0).

## 2026-12-09 : PLAN_V9
- Banc générique (tools/generic_bench.py), hoi/psi_update.py (même procédure que le papier), sections Implémentation et Adversaires/humains dans le papier ; voir docs/PLAN_V9.md.

## Plan V9 (remplace V8) — 2026-12-09
Plan unique avec état par lot : docs/PLAN_V9.md (✅ fait, 🔄 en cours, ⏳ à faire, 🔒 accord requis, 💤 réserve). En cours : H2 nupos, runs longs du banc générique (R1b).
