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
Faits : **A1** `hoi/objective_ger.py` (11 tests). **T1** `hoi/stats_tools.py` (20). **A2** `hoi/seed_roles.py` (8 ; à brancher aux lots S1, S3, G1). **B1** `tools/build_registry.py` (6) : registre de 20 entrées (6 actives + 14 candidates), **liste validée par l'utilisateur le 2026-12-08** ; notes pour B2 : `RETREAT_ORG` compilée par numba à passer en argument, deux nombres écrits en dur dans `industry.py` (lignes 465 et 489) à nommer. **C1** (2026-12-08) `hoi/schema.py` + `tests/test_schema.py` (7 tests) : 58 créneaux (41 champs de la stratégie + 17 poids de production), avec type, domaine, défaut, modules touchés et coordonnées du décodeur qui les écrivent (calculées en perturbant le décodeur ; `output/schema.json`).
**Constat de C1, à connaître** : les « 42 paramètres » sont les 42 coordonnées d'un point u ∈ [0,1]^42 décodé en un dictionnaire de ~45 champs, avec des couplages (15 coordonnées pilotent plusieurs créneaux : u[7] fait à la fois l'anti-aérien et l'anti-char, u[5] l'artillerie et les roquettes, u[14] les bombardiers navals et les avions de transport). Π₀ est donc l'image du décodeur, un sous-ensemble strict de l'espace des 58 créneaux ; deux manières d'étendre en gardant l'emboîtement : ajouter des créneaux (défaut = comportement actuel) ou découpler une coordonnée. La stratégie de base `_make_strat()` n'est pas dans l'image du décodeur pour deux créneaux (garnison côtière 0,10 ; plancher de menace neutre 0,25), le domaine les contient.
**C2** (2026-12-08, porte GC passée) : `schema.strategy_from_slots` (inverse exact de `slot_values` : le dictionnaire reconstruit est égal à l'original sur 300 stratégies décodées, la base et les 30 archétypes ; deux dictionnaires égaux donnent la même partie, donc GC est l'égalité), `schema.outside_menus` (preuve qu'une politique est hors Π₀ : valeur hors des menus du décodeur), `schema.in_pi0` (renvoie trouvé avec les coordonnées vérifiées par décodage exact, hors Π₀ prouvé, ou inconnu ; sur 30 membres tirés au hasard, 30 retrouvés en 1 s en moyenne). 13 tests au total dans `tests/test_schema.py`. **Constats** : la branche `upgrade_panzer_to_heavy` n'est jamais atteinte par le décodeur (il faudrait u[11] ≥ 1,05) ; la stratégie de base est prouvée hors Π₀ (garnison côtière 0,10, menace neutre 0,25). La recherche reste sur les 42 coordonnées ; les créneaux servent à décrire, comparer et étendre.
**P1** (2026-12-08) : `tools/p1_bench.py` (chronomètre + empreinte du résultat d'une campagne, déterministe avec `PYTHONHASHSEED=0`, sans quoi l'évaluation de défendabilité varie d'un processus à l'autre ; `tests/test_replay_identity.py` aussi n'est déterministe qu'avec cette variable). Mesure : 1936→1938 en 102 s ; deux micro-optimisations testées (`war.stats`, `world.factories`) : empreinte identique et gain nul (102,3 s contre 101,9 s), donc abandonnées. Conclusion : les gains viennent de la statistique (S1 : graines communes, passes) et du parallélisme, pas de réécritures locales ; numba sur les noyaux reste possible (gain 1,2–1,4× sur 2–3 noyaux) mais pas justifié avant S3.
**S1** : `hoi/funnel.py` + `tests/test_funnel.py` (5 tests) : entonnoir à interface commune (`evaluate(u, graine, niveau)`), graines fraîches à chaque passe (rôle select), graines communes entre candidats, estimation finale sur graines test avec intervalle de Hoeffding, arrêts budget/unique/stagnation. Branchement au moteur réel : avec S3 (porte GD, accord requis).
**B2** : `hoi/psi.py` + `tests/test_psi.py` (5 tests) : 20 constantes branchées (11 defines, RETREAT_ORG dans `combat.constants` c[12], 2 littéraux d'industrie, 6 multiplicateurs historiques). **Porte GB passée** : ψ = 1 (absent ou explicite) donne la même empreinte que le moteur d'avant (0f32f1ecff1d01ac sur 1936→1938) ; ψ ≠ 1 la change. `tools/build_registry.py` retrouve les littéraux par clé.
**C3, C4** : `hoi/slot_space.py` + `tests/test_slot_space.py` (6 tests) : échantillonneur valide par construction, distance de nouveauté à la stratégie de base (par famille), espaces emboîtés par familles (identité sur les valeurs, projection idempotente, même stratégie donc même partie), admissibilité.
**H1** `hoi/conv_quantities.py` (5 tests) : t_k, écart audité, ν̂ (minorant), h_k (sur sondes), L_H et L_A (minorants empiriques), δ_k et borne de perte 2δ_k+ε_k ; rapport étiqueté `certified = False`. **H3** `hoi/audit_rule.py` (6 tests) : maximin + terme ζ̂. **Constat H3** : dans l'espace complet (58 créneaux, surtout catégoriels) les distances se concentrent autour de 0,5, donc maximin et hasard réduisent h_k de façon à peine sensible avec ≤ 48 audits ; maximin gagne nettement sur un sous-espace réel de dimension 4. La Remarque « Convergence (c) » du papier est donc confirmée : le sup de (i) n'est pas certifiable sur tout l'espace. **S4** `hoi/candidates.py` (4 tests) : hypercube latin, entropie croisée, MAP-Elites (interface ask/tell). **D3, porte GE passée** `hoi/growth.py` (5 tests) : stagnation TOST, stagnation du moteur, classement de Morris, registre α/m, acceptation par borne inférieure unilatérale appariée ; sur cas planté le bon groupe est trouvé et le taux de fausse acceptation reste ≤ α. **G1** `hoi/loop_driver.py` (3 tests) : pilote B3→B2→B1 avec tests C1–C5, règle maximin, journal, rôles de graines séparés ; tourne de bout en bout sur un jeu planté jouet (ν = 0), perte ≤ 2δ_k ; C4 faux tant que le contrôle planté n'est pas fourni. Le branchement au moteur réel et au jeu reste à faire (H2, S3, E).
**Règle (2026-12-08)** : chaque résultat de lot, y compris sur jeu planté, est consigné dans le papier (section « Checks of the machinery », `tab:checks` et `fig:fill`), avec figure si pertinent ; H2 y ajoutera ses courbes (δ_k, ψ̂ vers ψ*, perte) avant d'être déclaré terminé.
## Les 5 prochains lots
1. **H2** Jeu planté avec Athena comme jeu caché (calcul réel ≈ 2–4 h ; **exige ton accord**).
2. **S3** Arbre à rollouts contre entonnoir à budget égal (calcul 1–2 h ; **exige ton accord**).
3. **B3** Branchement du module de recherche (S1/S3) au pilote G1 avec le moteur réel (travail ≈ 3 h ; calcul de test ≈ 10 min).
4. **B4** Calibration de ψ̂ sur les audits (pénalité, ensemble actif) (travail ≈ 4 h ; calcul < 5 min sur données planté).
5. **B5** Expansion du registre ψ par Morris (travail ≈ 3 h ; calcul ≈ 10 min).

## 6. Décisions de l'utilisateur (2026-12-08) et ce qui reste
Tranchées :
1. **Registre ψ : on commence petit et on étend** (c'est la règle de croissance du papier). Registre initial = une courte liste de constantes par module, en commençant par le combat, le ravitaillement et l'industrie, que je propose et que tu valides au lot B1 ; la procédure d'expansion ajoute des entrées seulement quand la calibration stagne.
2. **42 créneaux : on garde les 42 d'abord** (les plus importantes), puis on étend avec des créneaux tirés des fichiers du jeu quand la recherche stagne. Aucun test coûteux en plus : les 42 forment Π_0 et chaque extension contient l'espace précédent ; un créneau nouveau prend par défaut le comportement historique ou IA actuel, donc toute politique de Π_0 reste identique dans Π_1 (test d'emboîtement au lot C4 : même empreinte, 3 graines). L'acceptation d'un groupe de créneaux se fait sur graines fraîches (D3), sans rien refaire sur les 42.
3. **ε_eq : 0,10 en recherche, 0,05 en final** (confirmé).
4. **Échéances : 1946-01-01 pour le résultat final, 1944-01-01 pour les essais de méthode** (je lis « 46 et 44 » ainsi ; correction bienvenue). Conséquence : une campagne coûte environ 25 min par cœur pour le final et environ 15 min pour un essai (extrapolation des profils, non mesurée au-delà de 1941).
Reste :
5. **Accord avant les deux premières exécutions numériques** de calcul sans jeu (S3 arbre/plat, H2 jeu planté) : à demander quand ces lots seront prêts, après P1 ; rien n'est lancé d'ici là.

## 7. Extensions : non historique, autres objectifs (multijoueur en réserve)
Les deux premières extensions ne sont **pas** réalisées avant que ω_GER soit validé (porte GF, puis lots E). Mais le code des lots actuels doit leur laisser la porte ouverte ; c'est le coût réel à payer maintenant (contraintes C-x ci-dessous), le reste vient après.

### 7.1 Contraintes à respecter dès maintenant (peu coûteuses)
- **C-1 Objectif générique** : A1 écrit `objective_ger.py` derrière une interface `Objective(omega) -> score ∈ [0,1], deadline` ; ω_GER n'en est qu'une instance. Aucun module ne code « GER » en dur hors de l'objectif et de l'extraction des créneaux.
- **C-2 Pays en paramètre** : C1 (créneaux) et B1 (registre) prennent le pays en argument ; le registre ψ est celui du moteur, indépendant de ω et du pays.
- **C-3 Mode de jeu en paramètre** : chaque résultat enregistre `historical` (vrai ou faux) avec l'empreinte du moteur ; les audits et le seuil δ_k sont rangés par mode.
- **C-4 Politiques par pays** : le moteur accepte déjà un dictionnaire {pays : politique} (`Engine(w, ai, {"GER": policy})`) ; G1 et les modules de recherche gardent cette interface (une politique évaluée = celle du joueur ; les autres sont « l'environnement »).
- **C-5 Environnement dans J** : J(θ ; ω, environnement) où l'environnement = modèle des autres pays (IA historique, IA non historique, autre optimiseur). Il figure dans l'identifiant de chaque résultat.

### 7.2 Mode non historique (lots NH, après GF)
Problèmes : (a) les événements et l'IA des autres pays changent, donc ψ calibré en mode historique n'est pas garanti ; (b) la cible territoriale de l'arbre de focus (C_tree) peut devenir inatteignable ; (c) l'environnement n'est plus unique : la stratégie doit tenir sur les deux modes d'IA (robustesse, déjà dans le papier par la valeur robuste).
- **NH1 État de la bascule** : vérifier que chaque module d'Athena respecte le drapeau `historical` (il apparaît dans plusieurs modules de `hoi/`) et lister ce qui ne le respecte pas. Travail 3 h, sans calcul.
- **NH2 Audit non historique** : jeu de scénarios A_nh dans le jeu en mode non historique, niveaux 0 à 3 refaits. Jeu ≈ 4–6 h, travail 4 h. Critère : δ_k mesuré séparément.
- **NH3 Objectif adapté** : définition de C_tree pour le mode non historique (cibles par proximité plutôt que par histoire) comme variante de ω ; à décider avec toi. Travail 2 h.
- **NH4 Recherche robuste sur deux environnements** (valeur sur les deux modes, pire cas ou moyenne pondérée, à choisir). Travail 3 h, calcul ≈ 2× celui d'un mode.

### 7.3 Autres objectifs et autres pays (lots X)
Le papier traite chaque ω fixé ; le théorème de convergence vaut pour chaque ω avec ses constantes. Le moteur calibré ψ̂ est réutilisable d'un objectif à l'autre (seul ν peut changer) ; le schéma des créneaux dépend du pays ; ν, L_H et δ_k dépendent de ω.
- **X1 Registre d'objectifs** : `objectives/` avec ω_GER et deux autres (exemple : capitulation de la France avant une date ; survie d'un autre pays majeur). Travail 3 h (inclus dans A1 pour l'interface).
- **X2 Test sur un second objectif** (sans jeu d'abord, via le jeu planté H2 pour ω₂) : la procédure et ses portes passent sans changer le code hors objectif. Travail 4 h, calcul ≈ 2 h. Accord avant exécution.
- **X3 Autre pays** : extraction des créneaux (C1) et des audits pour un autre pays ; les niveaux de validation de V6 existent pour 7 puissances au niveau 0, mais les audits de la boucle externe sont à refaire pour ce pays. Travail ≈ 6 h par pays, jeu ≈ 10–20 h par pays.

### 7.4 Multijoueur : en réserve (décision du 2026-12-08)
Mis de côté : bien plus compliqué que le cas à un joueur. Il change la nature du problème (équilibre de Nash approché au lieu d'un optimum ; les garanties du papier valent pour un joueur contre un environnement fixé, et aucune garantie de convergence n'est connue pour deux optimiseurs qui s'adaptent) et le jeu réel ne se pilote pas avec plusieurs pays humains (seul le pays par défaut avec `-hands_off`), donc aucun audit en jeu n'est possible. **Aucun lot n'est planifié, aucune heure n'est comptée.** Seule trace conservée dans le code : les contraintes C-4 et C-5 (dictionnaire de politiques par pays ; environnement dans l'identifiant des résultats), peu coûteuses. Pistes pour plus tard, sans engagement : formalisation par exploitabilité, moteur à plusieurs politiques contrôlées, meilleures réponses alternées, joueur humain bruité (`HumanPolicy`) comme environnement.

### 7.5 Estimation et ordre
Contraintes C-1 à C-5 : ≈ 4 h réparties dans A1, B1, C1, G1 (déjà comptées pour moitié). Lots NH ≈ 12 h de travail + 4–6 h de jeu ; X ≈ 7 h + 10–20 h de jeu par pays ; multijoueur : en réserve, non compté. Ordre : GF → lots E pour ω_GER historique → NH → X. Chaque extension passe les mêmes portes que ω_GER (GB, GF, V6) avant d'être utilisée.

### 7.6 Toujours hors périmètre
Réseau résiduel pour absorber un écart nommable ; machine distante avant P1 ; réécriture complète du moteur avant mesure (voir P1/P2).
