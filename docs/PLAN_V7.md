# PLAN V7 — Implémenter ce que le papier énonce (au 8 décembre 2026)

Rôle : PLAN_V6 organise les boucles Athena ↔ jeu (mesure, portes G0–G6). PLAN_V7 ajoute **l'implémentation des objets du papier** que V6 ne couvre pas : objectif composite de l'Allemagne, registre de paramètres du moteur, schéma de décision de la stratégie, arbre à rollouts, croissance adaptative. Les lots de V6 restent valables ; V7 les référence, il ne les remplace pas. L'état d'avancement est dans `docs/ETAT_PLAN.md`.

Renvois : « Déf./Prop./Proc. » = papier `docs/paper_outline.tex`.

## 1. But et critère d'arrêt
Fini quand, pour l'objectif ω_GER (Déf. « Composite score »), la procédure à deux boucles (Proc. « Two loops ») avec croissance adaptative (Proc. « Adaptive growth ») s'arrête selon C1–C5 (Déf. « Stopping criteria ») : ensemble ε-bon estimé avec la confiance de la Prop. « Selection accuracy », redémarrages équivalents (TOST), écart audité δ ≤ δ_max ou impasse écrite, avec **chaque nombre rejoué par une commande unique** (empreinte de moteur, graines, ψ, date).

## 2. Les boucles (rappel, avec ce que V7 ajoute)
| Boucle | Mesure | Corrige | S'arrête | Relancée par |
|---|---|---|---|---|
| B1 moteur | résidus Athena − jeu | code d'abord ; puis ψ du registre (Proc. expansion) | perte d'audit frais ≤ σ_H | audit B2 qui montre un résidu > σ_H |
| B2 audit | J_H des politiques rejouées | rien (mesure) | δ_k mesuré | nouvel optimum de B3 |
| B3 optimisation | J_A(θ;ψ̂) sur graines fraîches | politique θ dans Π_k | stagnation (équivalence sur r tours) | ψ̂ mis à jour par B1 |
| G croissance | stagnation de B1 ou B3 | dégel de créneaux θ ou ajout de paramètres ψ | espace complet ou budget | test de stagnation (Déf. « Stagnation ») |
Liens : sortie de B3 (θ̂_k) → entrée de B2 ; sortie de B2 (résidus) → entrée de B1 ; sortie de B1 (ψ̂_k, P_ψ) → entrée de B3 ; G décide si B1 ou B3 reçoit plus de dimensions.

## 3. Portes (chiffrées) et routes d'échec
| Porte | Condition | Échec → |
|---|---|---|
| GA | tests de bornes de Z_GER passent (Z∈[0,1], partiel ≤ 0,70, paix plus tôt ⇒ score plus grand) | corriger l'adaptateur de score |
| GB | identité : ψ = 1 donne la **même empreinte** que le moteur actuel, sur 3 graines | trouver la constante dont le branchement change le calcul |
| GC | identité : la politique encodée en créneaux reproduit exactement la partie de la stratégie actuelle correspondante | corriger l'extraction |
| GD | arbre vs recherche à plat à budget égal, évalués sur graines hors recherche, avec intervalle apparié | si l'arbre n'est pas meilleur que le plat, garder le plat et le dire |
| GE | la croissance adaptative termine sur un cas planté (optimum connu) | revoir les seuils de stagnation |
| V6 G0–G6 | voir PLAN_V6 §3 | voir PLAN_V6 |

## 4. Étapes et lots (fiches)
Durées : **travail** = heures de ma session (code + tests, hors calcul), **calcul** = durée machine (12 cœurs, ~1,6 min par année simulée et par cœur d'après Z3), **jeu** = exécution cachée de HOI4 (une instance, ≥ 10 min d'écart). Toutes sont des **estimations** (incertitude ± 50 %), à corriger dans l'état au fil des mesures.

### Étape A — Objectif (sans jeu)
- **A1 · Objectif ω_GER.** Entrée : `hoi/value_learner.py` (`victorious_peace_outcome`), `hoi/rollout_tree.py` (`z_score`, `mean_cvar`). Action : un module `hoi/objective_ger.py` regroupant score, valeur J = 0,7·moyenne + 0,3·CVaR_0,25, et l'interface commune « score ∈ [0,1] » dont l'ancien objectif par indicateur (`objective.py`) est un cas particulier. Sortie : module + `tests/test_objective_ger.py`. Test : Z ∈ [0,1], partiel ≤ 0,70, paix plus tôt ⇒ score ≥. Reprise : `python -m pytest tests/test_objective_ger.py`. Jeu : non. Travail 2 h. Porte GA.
- **A2 · Séparation des graines.** Action : une fonction qui range les graines en recherche / sélection / test et journalise tout accès au test. Test : une graine ne sert jamais à deux rôles. Travail 1 h.

### Étape B — Registre ψ (boucle B1, sans jeu sauf B6)
- **B1 · Extraction du registre.** Entrée : `common/defines` du jeu, constantes déclarées `ASSUMPTIONS` d'Athena. Action : `tools/build_registry.py` produit `output/registry.json` (id, module, valeur nominale, bornes, a priori). Test : chaque entrée a une valeur nominale retrouvée dans un fichier ou une hypothèse déclarée ; aucune n'est inventée. Travail 4 h. *Dépend de la décision utilisateur n°1 (étendue du registre).*
- **B2 · Branchement dans le moteur.** Action : remplacer, module par module (combat, ravitaillement, industrie d'abord), la constante par `calibration.get(clé)`, avec ψ = 1 par défaut. Test (porte GB) : même empreinte qu'avant sur 3 graines. Travail 6 h pour 3 modules, 2 h par module ensuite.
- **B3 · Sensibilité et rang.** Action : jacobien par différences finies à graines communes, matrice de Gauss–Newton H, rang, et statistique de Morris. Test : sur un cas à ψ connu (planté), retrouve l'ordre des sensibilités. Travail 4 h ; calcul ≈ 1–2 h pour 30 paramètres × 3 graines × 3 ans.
- **B4 · Calibration pénalisée + covariance.** Action : Powell sur la perte avec pénalité λ‖ψ−1‖², covariance s²(H+λI)⁻¹ (Prop. « Uncertainty of the calibration »). Test : récupère un ψ planté dans l'incertitude annoncée. Travail 3 h.
- **B5 · Procédure d'expansion.** Action : pilote qui lance B3, ajoute les q meilleurs candidats, recalibre, **accepte seulement si la perte sur audits non utilisés à l'ajustement baisse de plus que σ_H**. Test : sur un moteur dont une constante est volontairement fausse, elle est ajoutée ; sur un moteur correct, rien n'est ajouté. Travail 4 h.
- **B6 · Audits frais.** Dépend de V6 (C1, C2) : chaque acceptation d'expansion consomme des scénarios de jeu frais. Voir étape E.

### Étape C — Schéma de décision de la stratégie (sans jeu)
- **C1 · Extraction des créneaux.** Entrée : arbres de focus, décisions, lois, lignes de production, templates, doctrines, recherche, diplomatie. Action : `hoi/schema.py` produit `output/schema.json` (type, domaine, condition de disponibilité, modules touchés). Test : tout créneau a un domaine non vide et des modules ; aucune disponibilité n'est codée à la main. Travail 8 h. *Dépend de la décision utilisateur n°2 (les 42 créneaux de V2-C : gardés ou regénérés).*
- **C2 · Correspondance avec la stratégie actuelle (porte GC).** Action : table de correspondance des 42 paramètres vers des créneaux, et traducteur dans les deux sens. Test : la politique encodée en créneaux donne la même partie (même empreinte, 3 graines). Travail 4 h.
- **C3 · Échantillonneur et nouveauté.** Action : tirage respectant prérequis et exclusions mutuelles ; distance de nouveauté ν à la politique historique. Test : 100 % des tirages valides ; ν(historique) = 0. Travail 3 h.
- **C4 · Espaces emboîtés et admissibilité.** Action : groupes de créneaux Π_0 ⊂ Π_1 ⊂ …, chaque créneau relié aux niveaux de validation de ses modules (Déf. « Admissible slot »). Test : un créneau dont un module n'a pas passé son niveau n'est jamais proposé. Travail 3 h.

### Étape D — Recherche (sans jeu, puis calcul)
- **D1 · Entonnoir sur ω_GER.** Action : adapter `athena_v2.py` pour que les dernières passes utilisent des graines fraîches (Prop. « Statistical meaning of a funnel ») et la valeur J. Test : aucune graine de la dernière passe n'a servi à sélectionner. Travail 3 h.
- **D2 · Arbre à rollouts : validation puis comparaison.** `hoi/rollout_tree.py` et `tools/tree_vs_flat.py` sont écrits, **jamais évalués**. Action : d'abord un test de fumée de quelques minutes, puis la comparaison arbre/plat à budget de simulation égal, évaluée sur des graines hors recherche, avec intervalle apparié (porte GD). Calcul ≈ 1–2 h (objectif ω_GER à 1943-06). **Demande ton accord avant exécution.** Travail 2 h.
- **D3 · Croissance adaptative.** Action : pilote qui détecte la stagnation (équivalence TOST sur r tours + redémarrages), classe les groupes de créneaux gelés (Morris sur J_A), libère le meilleur groupe admissible, accepte si la borne basse de l'écart apparié à niveau 1 − α/m est positive, tient le **registre de dépense de α**. Test (porte GE) : sur un problème planté où un créneau gelé améliore la valeur, il est libéré et accepté ; sur un problème où aucun ne sert, aucun n'est accepté. Travail 6 h.

### Étape E — Boucles avec le jeu (lots de V6, avec jeu)
Dans l'ordre de PLAN_V6 : Z2 (σ_H, 3 parties identiques cachées, ≈ 3,5 h de jeu en série), C1 compilation de la construction et des lois pour le pilote (travail 6 h), C2 audit A0, N1 paix à politique égale (écart d'usines militaires 1939), N3 combat isolé, N4 calibration ψ avec le registre, N5 paires métamorphiques, N6 σ̂_ψ et CVaR, N7 enveloppe P10–P90, puis les itérations A_k. Durée totale estimée : travail 30 h, jeu 20–40 h cachées (à confirmer après Z2). Le dump par état du niveau 0 est fait ; la règle de comptage des usines du jeu reste une impasse bornée (≤ 2 usines civiles par pays).

### Étape F — Arrêt et rédaction
- **F1 · Rejeu de tout avec le moteur reproductible** (les 61 anciennes parties sont non reproductibles) : calcul ≈ plusieurs heures selon le budget.
- **F2 · Papier** : remplacer la section « Status » par les résultats mesurés, résoudre les six mentions rouges « à vérifier ». Travail 4 h.

## 5. Ordre et dépendances
`A1 → A2` ; `A1 ∥ B1 ∥ C1` (indépendants) ; `B1 → B2 → B3 → B4 → B5` ; `C1 → C2 → C3 → C4` ; `A1, C2 → D1` ; `D1 → D2` ; `B5, C4, D1 → D3` ; `B2 (GB) → E (N4)` ; `D3 → E (A_k)` ; `E → F`.
Parallélisable : A, B et C entre eux ; les lots de calcul sans jeu (B3, D2) peuvent tourner pendant que j'écris le code suivant.
Estimation d'ensemble : **travail ≈ 70 h** (A 3, B 21, C 18, D 11, E 30, F 4 : somme ≈ 87 h si tout séquentiel, ≈ 70 h avec parallélisme), **calcul sans jeu ≈ 5 h**, **jeu ≈ 20–40 h**.

## 6. Ce qui exige l'utilisateur (un seul bloc)
1. **Registre ψ :** toutes les constantes des fichiers du jeu, ou une liste choisie par module ?
2. **Les 42 créneaux de V2-C :** gardés tels quels (puis traduits en créneaux) ou regénérés à partir des fichiers ?
3. **Marges d'équivalence** ε_eq (0,10 en recherche, 0,05 en final : valeurs par défaut non confirmées).
4. **Échéance T_ω et horizon des tests** : 1948-01-01 pour le résultat final, 1943-06 pour les essais de méthode — d'accord ?
5. **Accord avant D2** (comparaison arbre/plat) : la première exécution numérique depuis ton arrêt.
6. Les exécutions du jeu sont déjà autorisées (« toutes les exécutions dont tu as besoin ») ; règles gardées : une instance, ≥ 10 min d'écart, fenêtre cachée, aucun relancement automatique après plantage.

## 7. Hors périmètre
Aucune extension multi-pays ou multi-joueur tant que ω_GER n'est pas validé ; aucun réseau neuronal résiduel pour absorber un écart nommable (Remarque « Alternatives considered ») ; pas de machine distante (étape 2 plus tard).
