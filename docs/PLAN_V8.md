# PLAN V8 — Implémentation alignée sur le papier en quatre parties (8 décembre 2026)

Rôle : remplace PLAN_V7 comme plan d'implémentation. Il garde ses lots, les range selon les quatre parties du papier (`docs/paper_outline.tex`) et ajoute ce que le nouveau théorème de convergence (Thm. « Convergence of the calibrated simulator and near-optimality ») exige : mesurer ses quantités et le tester sur un jeu planté. PLAN_V6 (boucles avec le jeu, portes G0–G6) reste valable ; PLAN_V7 reste la référence de détail des lots inchangés (A1–C4, D1–D3, E, F).

Règles gardées : aucune exécution numérique ni lancement du jeu sans l'avoir annoncé (et pour D2, H2 sans accord) ; une instance de jeu, ≥ 10 min d'écart, fenêtre cachée, pas de relance après plantage ; pas de ligne d'attribution Claude dans les commits ; état vivant dans `docs/ETAT_PLAN.md`, mis à jour après chaque lot avec les 5 lots suivants.

## 1. Correspondance papier → code

| Partie du papier | Ce qu'il faut dans le code | Lots |
|---|---|---|
| I. Cadre : objets, objectif Allemagne | `hoi/objective_ger.py` (Z_GER, J), séparation des graines | A1, A2 |
| I. Paramètres du moteur ψ et de la stratégie θ, croissance | registre ψ, schéma de créneaux, pilote de croissance | B1–B5, C1–C4, D3 |
| I. Procédure à deux boucles, critères C1–C5 | pilote `tools/loop_driver.py` qui enchaîne B3, B2, B1 et teste l'arrêt | G1 (nouveau) |
| I. Niveaux de validation | lots de V6 avec le jeu | E |
| II. Outils statistiques, garantie de transfert | fonctions testées (Wilson, Hoeffding, TOST, appariement) | T1 (nouveau) |
| II. Convergence et quasi-optimalité | mesure de δ_k, h_k, L_H, L_A, ν ; test sur jeu planté | H1, H2, H3 (nouveaux) |
| III. Méthodes de recherche, une par module | entonnoir, faisceau (comparaison seulement), arbre à rollouts, générateurs de candidats | S1–S4 |
| IV. Leçons des essais passés | rien à coder ; remplacé par les résultats finaux | F2 |

## 2. Portes

| Porte | Condition | Échec → |
|---|---|---|
| GA | bornes de Z_GER : partiel ≤ 0,70 ; paix plus tôt ⇒ score plus grand (le test Z ∈ [0,1] est retiré, jugé évident) | corriger l'adaptateur de score |
| GB | ψ = 1 donne la même empreinte que le moteur actuel (3 graines) | trouver la constante dont le branchement change le calcul |
| GC | la politique en créneaux reproduit la stratégie actuelle correspondante | corriger l'extraction |
| GD | arbre vs plat à budget égal, graines hors recherche, intervalle apparié | si l'arbre n'est pas meilleur, garder le plat et le dire |
| GE | la croissance adaptative termine sur un cas planté | revoir les seuils de stagnation |
| GF (nouvelle) | sur un jeu planté, δ_k → ν et la perte de la politique finale est ≤ 2δ_k + ε_k avec la fréquence annoncée (Thm. de convergence) | corriger l'estimation de δ_k ou revoir l'hypothèse (L) |
| V6 G0–G6 | voir PLAN_V6 | voir PLAN_V6 |

## 3. Lots (durée : travail = ma session ; calcul = machine 12 cœurs ; jeu = HOI4 caché ; ± 50 %)

### Partie I — Cadre (sans jeu)
- **A1 Objectif Z_GER** : `hoi/objective_ger.py` (score, valeur 0,7 moyenne + 0,3 CVaR_0,25, interface « score ∈ [0,1] »). Test : porte GA. 3 h.
- **A2 Séparation des graines** : recherche / sélection / test, accès au test journalisé. 1 h.
- **B1–B5 Registre ψ** : extraction (`tools/build_registry.py`), branchement par module avec ψ = 1 (porte GB), sensibilité et Morris, calibration pénalisée avec covariance, procédure d'expansion acceptée sur audits non utilisés à l'ajustement. 21 h au total ; calcul 1–2 h (B3).
- **C1–C4 Schéma de stratégie** : extraction des créneaux depuis les fichiers du jeu, correspondance avec les 42 paramètres (porte GC), échantillonneur et distance de nouveauté, espaces emboîtés et admissibilité. 18 h.
- **G1 Pilote des deux boucles (nouveau)** : `tools/loop_driver.py` : itération k = B3 (via un module S), B2 (lots de V6, ou jeu planté en test), B1, test de croissance, test d'arrêt C1–C5, journal, registre de α. Test : tourne de bout en bout sur le jeu planté de H2. 8 h.

### Partie II — Propriétés mathématiques (sans jeu)
- **T1 Outils statistiques (nouveau)** : `hoi/stats_tools.py` (Wilson, Hoeffding n, TOST, différences appariées, Bonferroni, CVaR) avec tests sur cas connus. 3 h.
- **H1 Quantités du théorème de convergence (nouveau)** : estimer, sur les audits : δ_k (max des écarts), distance de remplissage h_k (maximin sur l'espace des politiques avec la distance du schéma), constantes de Lipschitz L_H, L_A (par paires de politiques voisines à graines communes), proxy de ν (écart minimal après réparation). Sortie : un rapport par itération. 5 h.
- **H2 Jeu planté (nouveau)** : Athena avec un ψ* caché joue le rôle de f_H (bruit de graines réaliste, ψ* hors de ψ = 1) ; on lance G1 et on vérifie : δ_k décroît vers ν, ψ̂ réduit l'écart, la politique finale est à ≤ 2δ_k + ε_k de l'optimum de f_H planté, avec ν = 0 puis ν > 0 (une constante absente du registre). C'est le test numérique du théorème et le contrôle C4. 5 h de travail, calcul ≈ 2–4 h. **Exige ton accord avant exécution.**
- **H3 Règle d'audit (nouveau)** : choix de A_k par maximin (réduit h_k) plus terme d'exploration ζ̂ du papier ; test : h_k décroît plus vite qu'un tirage aléatoire sur l'espace planté. 3 h.

### Partie III — Méthodes de recherche (une par module, interface commune `search(omega, space, budget, seeds) -> candidats + estimations`)
- **S1 Entonnoir** (`athena_v2.py` adapté) : dernières passes sur graines fraîches, valeur J. 3 h.
- **S2 Faisceau continu** (`continuous_tree.py`) : conservé uniquement pour la comparaison (Remarque « Limit of a short-horizon beam »). 1 h.
- **S3 Arbre à rollouts** (`hoi/rollout_tree.py`, écrit non évalué) : test de fumée, puis comparaison avec S1 à budget égal (porte GD ; ancienne D2). Calcul 1–2 h. **Exige ton accord avant exécution.** 2 h de travail.
- **S4 Générateurs de candidats** (LHS, CEM, MAP-Elites) comme sources de candidats de l'entonnoir. 4 h.
- **D3 Croissance adaptative** : stagnation TOST, Morris sur J_A, dégel du meilleur groupe admissible, registre de α (porte GE). 5 h.

### Calcul (nouveau)
- **P1 Profil et accélération.** Mesurer où va le temps d'une année simulée (profileur Python, une exécution de quelques minutes, annoncée avant), puis agir dans cet ordre : (1) économies statistiques (graines communes et différences appariées, arbre à préfixe partagé, entonnoir) qui divisent le nombre de parties ; (2) numba sur les noyaux qui pèsent plus de 30 % du total, en passant les dictionnaires à des tableaux (numba est déjà utilisé dans `combat.py` ; Cython n'est pas retenu : il gagne peu sur des dictionnaires et exige un compilateur C sous Windows) ; (3) parallélisme local (12 cœurs, déjà utilisé). Test : même empreinte avant et après (porte GB). Travail 4 h, calcul ≈ 10 min.
  *Mesure du 2026-12-08 (1 année simulée, 1936, 1 graine, profileur, 145 s)* : ≈ 58 % du temps est l'interpréteur de scripts du jeu (`script.py` 19 %, `clausewitz.get` 5,6 %, `triggers.py` 4,4 %, et la majeure partie des 26 % de fonctions natives dict.get/isinstance), 7 % `war.py`, 4,6 % `industry.py`, 4,5 % `world.py`, 5 % le chargement initial des fichiers. Aucun noyau numérique unique ne domine. Année de paix, à refaire sur 1939–1941 (guerre) avant de décider d'une réécriture.
  *Profil complet du 2026-12-08 (1936 → 1941, graine 104729, 1 cœur)* : temps réel sans profileur 525 s (61, 72, 86, 124, 172 s par année : le coût croît avec la guerre). Répartition du temps propre, natifs attribués à l'appelant : `war.py` 27 % (19 % en paix, 35 % en guerre), interpréteur de scripts (`script.py` 21 %, `clausewitz.py` 5 %, `triggers.py` 3 %) ≈ 29 % (25 % en guerre), `world.py` 7 %, `industry.py` 5 %, `supply.py` 4 % (7 % en guerre), `modifiers.py` 4 %, `air.py` 3 %. Gains estimés par Amdahl : cache et compilation des scripts 1,2–1,3× ; numba sur `war.py` 1,15–1,25× ; les deux 1,4–1,6× ; réécriture compilée de l'interpréteur, de la guerre, de `world`, `industry`, `supply`, `modifiers`, `air` (≈ 79 % du temps) 3,5–4,5× ; réécriture complète 10–20×. Campagne 1936→1948 extrapolée ≈ 35 min par cœur (et non 19 : le coût par année croît).
- **P2 Machine distante (décidée plus tard).** Seulement pour la recherche sans jeu, après P1 et seulement si le budget de H2/S3/E en a besoin : machine louée à beaucoup de cœurs, plutôt que Google Colab (voir la réponse du 8 décembre). Le jeu et les audits restent sur ton PC.

### Avec le jeu (V6)
- **E** : Z2 (σ_H, 3 parties identiques ≈ 3,5 h de jeu), C1 compilation du pilote, C2 audit A0, N1 paix à politique égale, N3 combat isolé, N4 calibration ψ avec le registre, N5 paires métamorphiques, N6 σ̂_ψ et CVaR, N7 enveloppe P10–P90, puis les itérations A_k pilotées par G1. Jeu ≈ 20–40 h, travail ≈ 30 h.
- **F1** rejeu complet avec le moteur reproductible (plusieurs heures de calcul). **F2** papier : remplacer la partie IV par les résultats mesurés, lever les six « à vérifier » (4 h).

## 4. Ordre et dépendances
`A1 → A2` ; `A1 → P1` (avant S3, H2) ; `A1 ∥ B1 ∥ C1 ∥ T1` ; `B1 → B2 → B3 → B4 → B5` ; `C1 → C2 → C3 → C4` ; `A1, C2, S1 → G1` ; `T1, H1, G1 → H2` ; `H1 → H3` ; `A1, C2 → S1` ; `S1 → S3` ; `B5, C4, S1 → D3` ; `B2 (GB) → E (N4)` ; `H2 (GF), D3 → E (A_k)` ; `E → F`.

Estimation : travail sans jeu ≈ 82 h (A 4, B 21, C 18, G1 8, T1 3, H 13, S 10, D3 5) ; lots avec le jeu E ≈ 30 h et F ≈ 4 h de travail : total ≈ 116 h en séquentiel, ≈ 90 h avec le parallélisme A/B/C/T1 et S/H. Calcul sans jeu ≈ 8 h ; jeu ≈ 20–40 h. Les durées sont des estimations (± 50 %), à corriger dans l'état au fil des mesures.

## 5. Les 5 prochains lots (dans l'ordre)
1. **A1** Objectif Z_GER (sans calcul).
2. **T1** Outils statistiques testés (sans calcul).
3. **B1** Extraction du registre ψ (dépend de la décision n°1).
4. **C1** Extraction des créneaux (dépend de la décision n°2).
5. **A2** Séparation des graines.

## 6. Ce qui exige l'utilisateur
1. Registre ψ : toutes les constantes des fichiers du jeu, ou une liste choisie par module ?
2. Les 42 créneaux de V2-C : gardés puis traduits, ou regénérés depuis les fichiers ?
3. Marges ε_eq (0,10 recherche, 0,05 final : défauts non confirmés).
4. Échéances : T_ω = 1948-01-01 pour le résultat final, 1943-06 pour les essais de méthode.
5. Accord avant les deux premières exécutions numériques : S3 (arbre vs plat) et H2 (jeu planté).

## 7. Hors périmètre
Pas d'extension multi-pays ni multi-joueur avant validation de ω_GER ; pas de réseau résiduel pour absorber un écart nommable ; pas de machine distante (étape 2 plus tard).
