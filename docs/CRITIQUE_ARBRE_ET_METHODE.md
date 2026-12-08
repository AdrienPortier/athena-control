# Critique de `PROCEDURE_ARBRE_ROBUSTE.md` et méthode alternative

> Document de travail (français). Les extraits LaTeX à coller dans `docs/paper_outline.tex` sont en anglais.
> Tous les chiffres viennent des fichiers du dépôt ou de re-calculs faits le 2026-12-08 (scripts cités).

---

## 0. Résumé en cinq lignes

1. L'arbre v1 n'a pas échoué pour cause de « dates de coupe mal choisies » : il a échoué parce qu'**il choisit chaque branche
   après avoir vu l'issue d'une seule graine**. C'est un plan à scénario unique, qui viole la non-anticipativité ; le score in-sample
   (0,414) est donc biaisé vers le haut par construction (malédiction de l'optimiseur).
2. La procédure proposée ajoute six mécanismes heuristiques (temps d'arrêt ad hoc, fragilité à seuils, slots de beam figés, stress à 2
   scénarios, CMA-ES sur 4 élites, déclencheurs) **sans corriger cette cause**, et sans plan d'ablation : le papier ne pourrait motiver aucun d'eux.
3. Le protocole de mesure ne permet de conclure sur rien : avec 4 graines, CVaR₀,₂₅ = la pire graine ; la graine de recherche fait
   partie des graines de « validation » ; le gagnant est choisi sur ces mêmes graines ; l'écart V2-C vs IA (0,435 vs 0,413) n'est pas significatif.
3-bis. **Le rejeu échoue même sur la graine de recherche** : la trajectoire rejouée diffère de celle de l'arbre (ENG capitule en 1941-07 au lieu
   de 1942-06), le score ne coïncide que par hasard. Avant toute nouvelle méthode, il faut réparer la reproductibilité (§1-bis).
4. Proposition : **déplacer l'adaptativité de l'arbre vers la politique** (règles en boucle fermée sur l'état observable), et **déplacer
   la multi-fidélité de l'horizon vers le nombre de graines** (successive halving / racing avec nombres aléatoires communs), avec un jeu de test
   jamais touché. Chaque composant découle d'un diagnostic ci-dessous.
5. Côté papier : un seul objectif, un seul protocole, un seul tableau final où toutes les méthodes (IA, V2-C, arbre v1, nouvelle méthode) sont
   rejouées sur les mêmes graines de test ; l'historique V1/V2-A/V2-B passe en annexe ; l'arbre v1 devient un **résultat négatif instructif** illustré par trois nouvelles figures.

---

## 1. Diagnostic de l'arbre v1 (faits vérifiés)

### D1 — Plan à scénario unique : la cause principale
Dans `hoi/continuous_tree.py`, chaque segment est simulé sur **la même graine 104729** (`_run_segment(..., seed, ...)`), et le beam
est choisi sur l'état réalisé de cette graine. Le chemin retenu (`p1_01_HOL → p2_03 → p3_02 → p4_01`) est une **suite de patchs
optimisée a posteriori sur une trajectoire**. Rejoué depuis 1936 sur d'autres réalisations, il n'a plus aucune raison d'être bon : les patchs
de 1939 ont été choisis parce qu'ils marchaient *dans le monde de 1939 de la graine 104729*.

En programmation stochastique, c'est une violation de la non-anticipativité : une décision prise à $t$ ne doit dépendre que de
$\mathcal F_t$, pas de l'aléa futur. Un arbre de scénarios légitime évalue chaque enfant sur **plusieurs** scénarios partageant le même passé observé.

**Ce que la procédure ne voit pas :** passer à des temps d'arrêt $\tau_k$ (Phase A) rend la *date* de bascule adaptée, mais le *contenu*
des patchs reste choisi sur une seule graine. Le biais est intact.

### D2 — L'écart in-sample / hors-échantillon est systématique, pas propre à l'arbre
| Politique | Score de sélection (graine 104729, ψ̂₀) | Moyenne 4 graines (ψ aléatoire) |
|---|---|---|
| `arch_12_sealion_paradrop` (V2-C) | 0,481 | 0,387 |
| `arch_13_anti_usa_atlantic` (V2-C) | 0,337 | 0,105 (3/4 capitulations allemandes) |
| `lhd_021` (V2-C, gagnant) | 0,458 | 0,444 |
| arbre v1 `…p4_01` | 0,414 | 0,106 (3/4 capitulations allemandes) |
| arbre v1 `…p4_02` | 0,418 | 0,000 (4/4) |

→ Figure `docs/figures/tree_v1_overfitting.png`. Le problème est général : **toute** sélection sur une graine est optimiste ; l'arbre
l'amplifie parce qu'il fait 66 comparaisons successives sur cette graine.

**Test de rejeu** (`continuous_tree_v1_replay.json`) : même chemin, ψ nominal, 4 graines — voir §1-bis. Il sépare l'effet « graine » de l'effet « ψ ».

### D3 — Le beam « diversifié » s'est effondré sur une seule lignée
- Fin phase 2 : 3 nœuds sur 4 descendent de `p1_04_YUG`, 1 de `p1_01_HOL`.
- Fin phase 3 : **les 4** descendent de `p1_01_HOL_p2_03`.
- Phase 4 : sur 12 feuilles, **9 voient l'Allemagne capituler sur la graine de recherche elle-même** (le beam final n'a que 3 nœuds,
  tous enfants de `p3_02`). Déduction : `_select_diverse_beam` ne garde que des nœuds `survived` et remplit jusqu'à B = 4 s'il en reste ;
  3 nœuds ⇒ les 9 autres n'ont pas survécu. Les feuilles de phase 4 n'ont pas de checkpoint, donc la date exacte n'est pas archivée.
  Le signal de fragilité était visible in-sample et a été ignoré.

La diversité était définie sur des métriques (usines, divisions…), pas sur la lignée ni sur le comportement. → Figure `tree_v1_actual.png`.

### D4 — L'optimiseur sort du domaine où Athena est validé
`p1_04_YUG` fait **capituler la France le 1937-01-31** (et n'a plus que 19 divisions en 1938-01, pour 202 k morts), et ce nœud domine le beam en phases 1-2. Aucune calibration
(Iter 0-5) ne couvre une guerre franco-allemande en 1936-37 : la calibration a été faite sur des parties IA historiques. Une recherche
qui récompense les régimes hors calibration trouve des artefacts (c'est exactement le « model gaming » que la Section 5 du papier décrit).
Il faut (i) vérifier dans les fichiers du jeu que la séquence est légale (règles de justification, garanties, tension), (ii) mesurer une
distance au domaine calibré et la traiter comme une contrainte ou une incertitude ψ élargie.

### D5 — Défauts d'implémentation qui faussent la sélection
1. `_phase_metrics` lit `c.air.get("fighter")` et `c.air.get("cas")`, mais les stocks sont indexés par équipement
   (`small_plane_airframe`, `small_plane_cas_airframe`…) : **`fighters` et `cas` valent toujours 0**. Les critères de beam « air / paras »
   n'ont jamais fonctionné (vérifié sur `ger_p1_01_HOL_p2_03.pkl` : 3 363 chasseurs réels, 0 rapporté).
2. Cache phase 1 : `if ckpt_out and ckpt_in is None and os.path.exists(ckpt_out)` réutilise un checkpoint **par nom de nœud** sans
   vérifier la stratégie ni la graine. Le cache contient déjà des `ger_p1_01.pkl … ger_p1_04.pkl` d'un run antérieur au tirage actuel.
3. `_compute_z` applique l'objectif terminal (paix victorieuse, horizon 1944) à des nœuds de 1938 : le score intermédiaire n'a pas de sens
   comme estimateur de valeur ; c'est pourquoi les phases 1-3 utilisent des scores ad hoc.
4. La graine de recherche (104729) est aussi la première graine de validation.
5. (mineur) `update_strategy` saute la validation `_weight_map` des `production_weights` faite au constructeur.
7. Les re-réglages ont un effet presque nul à court terme : les 5 enfants de `p1_10` en phase 2 finissent à Z = 0,1005–0,1011 et
   188 usines chacun ; en phase 1, les 13 branches sans rush finissent toutes à Z = 0,084–0,090. **À 1938, le score intermédiaire ne
   distingue que « rush / pas de rush »** : élaguer sur cet horizon revient à élaguer au hasard parmi les stratégies historiques.
8. La lignée HOL retenue (`p2_03`, Z = 0,123, 212 usines) était le **pire** des 5 enfants HOL (les 4 autres : Z ≈ 0,17, ~270 usines) ;
   elle est entrée dans le beam par le critère « divisions + 0,5 × mil » (198 divisions). Le chemin final hérite de ce choix.
6. Horizon : la feuille `p4_01` a Z = 0,414 avec **64 usines** et l'Italie, la Hongrie, la Roumanie capitulées en 1942-43 : l'objectif terminal
   à 1944-06 ne voit pas l'effondrement imminent (biais de troncature que la section 1.1 du papier évoque pourtant).

### D6 — Le protocole statistique ne permet pas de conclure
- Avec $n=4$ et $\alpha=0{,}25$, $\mathrm{CVaR}_\alpha$ empirique = **le minimum des 4 valeurs** : $J = 0{,}7\,\bar Z + 0{,}3\min Z$.
- `lhd_021` − IA, graine par graine : +0,041 ; +0,075 ; −0,006 ; −0,053. Moyenne +0,014, IC95 % ≈ [−0,08 ; +0,11]. **Non significatif.**
  L'affirmation « V2-C bat l'IA » et le critère de succès de la Phase D (« dépasser 0,435 ») reposent sur du bruit.
- Le gagnant est choisi parmi 4 finalistes **sur les graines qui servent aussi à rapporter sa performance** : pas de jeu de test.
- Z est bimodal (0 si capitulation, ~0,4 sinon) : une moyenne sur 4 graines mélange « probabilité de survie » et « qualité si survie ».

→ Figure `heldout_seed_scores.png`.

---

## 1-bis. Test de rejeu (calculé le 2026-12-08)

Script : `tools/replay_tree_path.py`, résultats archivés dans `docs/engine_evolution/continuous_tree_v1_replay.json`.
Chemin `p1_01_HOL → p2_03 → p3_02 → p4_01` rejoué depuis 1936 via `_eval_piecewise_full`, **ψ nominal (ψ̂₀ = 1)**, 4 graines ; 31 min sur 5 cœurs.

| Graine | Z | Allemagne | Capitulations clés |
|---|---|---|---|
| 104729 (graine de recherche) | 0,414 | survit | POL 1939-07-24, FRA 1940-03-16, **ENG 1941-07-01**, ITA 1942-07 |
| 224737 | 0,000 | **capitule 1942-05-22** | POL 1939-09-30, FRA 1940-07-09 |
| 350377 | 0,000 | **capitule 1942-04-01** | POL 1939-08-28, FRA 1940-06-29 |
| 479909 | 0,426 | survit | ENG 1941-12-06, ITA 1942-02-28 |
| IA de référence, 104729 | 0,440 | survit | SOV 1942-08-26 |

**Trois conclusions :**
1. **Le rejeu identité échoue.** Sur la graine et le ψ de la recherche, l'arbre avait obtenu POL 1939-09-28 et ENG 1942-06-06 ; le rejeu
   donne POL 1939-07-24 et ENG 1941-07-01. Le Z coïncide (0,4136 vs 0,4139) **par hasard**. La politique rejouée n'est donc pas celle que
   l'arbre a évaluée. Causes candidates (à tester dans cet ordre) : le cache de phase 1 réutilisé par nom de nœud (D5.2 ; `ger_p1_01_HOL.pkl`
   peut venir d'un tirage antérieur), un état non sérialisé par `pickle` (RNG hors `w.rng`, caches du `Player`), ou l'ordre d'application du
   patch au checkpoint vs dans `_eval_piecewise_full`. **Tant que ce test échoue, aucun résultat d'arbre n'est interprétable.**
2. **L'effet graine suffit à faire échouer le chemin** : même avec ψ nominal, l'Allemagne capitule sur 2 graines sur 4 (moyenne 0,21).
   La randomisation de ψ aggrave (3/4, moyenne 0,106) mais n'est pas la cause principale. C'est le diagnostic D1.
3. **Le « 0,418 » de l'arbre ne bat même pas l'IA sur sa propre graine** (0,440, sans capitulation allemande ni effondrement de l'Axe).
   Pour les chemins survivants, l'Axe s'effondre (ITA capitulée en 1942) avec 74 usines allemandes à 1944-06 : l'objectif terminal ne le voit pas (D5.6).

---

## 2. Critique de la procédure, phase par phase

| Phase | Idée | Verdict | Raison |
|---|---|---|---|
| A — temps d'arrêt $\tau_k$ | bascules déclenchées par l'état | **Garder l'idée, la déplacer** | Bonne intuition (une décision doit dépendre de $\mathcal F_t$). Mais si les patchs restent optimisés sur une graine, rien ne change (D1). L'endroit naturel d'un déclencheur est **la politique** (C.1), pas l'arbre. |
| B — $\hat V_\phi$ + fragilité + slots | évaluer les nœuds sans myopie | **Rejeter en l'état** | $\hat V_\phi$ a un $R^2$ hors-pli de **0,156** sur V2-C (32 épisodes) : trop faible pour piloter une sélection. La « fragilité » (20 %, 150 k, 40 %) est une récompense façonnée à la main, ce que la section 1.1 du papier dit précisément d'éviter (Ng 1999). Des slots « Sea Lion », « rush », « basse tension » codent des a priori stratégiques, ce qui contredit le principe « sans a priori ». Avec B = 4 et 4 slots, il n'y a plus de sélection dans les niches. |
| C.1 — déclencheurs boucle fermée | Barbarossa conditionnel, repli défensif | **Garder, c'est le cœur** | C'est la seule modification qui s'attaque à la cause : une politique qui réagit à l'état transfère d'une graine à l'autre. À généraliser (rush, Sea Lion, lois) et à justifier par les règles du jeu (ce que le joueur observe vraiment). |
| C.2 — stress à 2 scénarios | robustesse dans l'arbre | **Rejeter** | 2 scénarios ne réduisent pas assez la variance ; la graine de stress 224737 est une graine de validation (fuite) ; les valeurs de ψ de stress sont arbitraires. Mieux : évaluer chaque candidat sur des tirages $(S,\psi)\sim P\times\hat P_\psi$, avec un nombre de tirages croissant (§3). |
| C.3 — CMA-ES « simplifié » | perturbations corrélées | **Rejeter en l'état** | Covariance estimée sur 4–12 élites en dimension ≥ 30 : matrice de rang ≤ 11, dominée par le bruit. « Bassins plats » non démontré. Si on veut CMA-ES, utiliser le vrai (Hansen 2016), avec ses tailles de population, sur des évaluations multi-graines. |
| D — benchmark | arbre v2 vs références | **Refaire le protocole** | Six changements simultanés → aucune attribution possible. Le seuil « > 0,435 » est dans le bruit. Pas de jeu de test. |
| E — papier | §4.4, figure, §7.6 | **Restructurer** | Ajouter un sixième mécanisme à une section qui en contient déjà cinq rend le papier moins cohérent ; cf. §4. |

---

## 3. Méthode proposée : « politique réactive + course sur les graines »

Principe directeur : **chaque composant répond à un diagnostic, et chaque diagnostic est mesuré par une ablation.**

### Étape 0 — Protocole (préalable, sans lequel aucun résultat n'est publiable)
- Trois ensembles de graines disjoints : **recherche** $\mathcal S_{\text{search}}$, **sélection** $\mathcal S_{\text{sel}}$, **test** $\mathcal S_{\text{test}}$
  ($\ge 24$ graines, jamais utilisées avant le tableau final). Chaque évaluation tire aussi $\psi\sim\hat P_\psi$, avec la même paire $(S,\psi)$ pour
  toutes les politiques (**nombres aléatoires communs** → comparaisons appariées, variance divisée).
- Rapporter $\hat p_{\text{surv}}$ (probabilité que l'Allemagne ne capitule pas) et $E[\bar Z_T\mid\text{survie}]$ séparément, puis $J$.
  CVaR estimé avec au moins 20 échantillons (5 dans la queue à α = 0,25), IC par bootstrap apparié.
- Tests unitaires : (a) **rejeu identité** — un chemin rejoué depuis 1936 sur sa graine et ψ de recherche doit redonner son score à 1e-6 près ;
  (b) **légalité** — toute action (justification, déclaration de guerre) passe par la règle lue dans les fichiers du jeu.
- **Motive :** D2, D5.4, D6.

### Étape 1 — Classe de politiques réactive (non anticipative par construction)
$\mathbf u_t=\pi_\theta(\mathbf o_t)$ où **chaque décision stratégique est une règle « déclencheur → action »** sur des variables que le joueur
observe en jeu : remplissage d'équipement, ratio de forces sur le front, main-d'œuvre libre, tension mondiale, capitulations. Les $\tau_k$ de la
Phase A deviennent des **déclencheurs internes à la politique** (`ussr_min_equip_fill`, `ussr_min_force_ratio`, `emergency_def_threshold`,
seuil de tension pour un rush, seuil de supériorité aérienne/navale pour Sea Lion), avec date plancher et plafond.
θ ne contient que des seuils et des poids, pas de dates absolues (sauf planchers légaux).

**Ce n'est pas à partir de zéro :** `hoi/player.py` a déjà `reactive_rules` (`civ_switch_tension`, `ussr_after_france_days`,
`ussr_min_army_ratio`), lues strictement sur `view.snapshot` — donc sur ce que le joueur voit, brouillard de guerre compris — et
`hoi/optimizer.py` les expose comme paramètres. **L'arbre v1 ne les utilise pas** (son échantillonneur fixe `ussr_date` à une date).
L'étape 1 consiste à étendre cet ensemble (repli défensif, rush conditionnel, Sea Lion conditionnel) plutôt qu'à créer un nouveau mécanisme.
- **Motive :** D1. Une politique réactive est évaluable sur n'importe quelle graine ; un plan à dates ne l'est pas.
- **Ablation :** même budget, θ « à dates » vs θ « à déclencheurs ».

### Étape 2 — Recherche : successive halving sur les graines (multi-fidélité = nombre de réplicats)
Au lieu d'économiser du calcul en **tronquant l'horizon** (ce qui a produit la myopie), on l'économise en **réduisant le nombre de graines**
au début, sur horizon complet :

| Barreau | Candidats | Graines (CRN) | Runs | Durée (6 workers, ~10 min/run) |
|---|---|---|---|---|
| r0 | 64 (LHS + archétypes + élites V2-C) | 2 | 128 | ≈ 3,6 h |
| r1 | 16 | +4 (6) | 64 | ≈ 1,8 h |
| r2 | 4 | +10 (16) | 160 | ≈ 4,4 h |
| test | 4 + IA + `lhd_021` + arbre v1 | 24 (test) | 168 | ≈ 4,7 h |

≈ 14 h au total, soit deux nuits. Option : proposer de nouveaux candidats entre r0 et r1 par un vrai CMA-ES ou CEM initialisé sur r0
(pas sur 4 élites). Classement à chaque barreau par $J$ apparié ; éliminer seulement ce qui est **significativement** dominé (racing,
Maron & Moore 1994) pour ne pas jeter un bon candidat sur du bruit.
- **Motive :** D2, D3, D6 ; remplace B et C.2.
- **Ablation :** successive halving vs « 1 graine puis validation » (= ce que font V2-C et l'arbre v1) à budget égal.

### Étape 3 — Domaine de validité
Pour chaque candidat de r2, un indicateur « hors domaine calibré » (ex. guerre contre un majeur avant 1938, capitulation d'un majeur avant
1939) ; ces trajectoires sont rapportées à part et deviennent prioritaires pour l'audit MF-UCB dans HOI4 natif (Section 5). Ne pas les
interdire : les signaler et les vérifier.
- **Motive :** D4.

### Étape 4 — Ensemble de Rashomon et lecture stratégique
Rapporter l'ensemble des politiques **non significativement pires que la meilleure** sur $\mathcal S_{\text{test}}$ (c'est ce que la Section 6 du papier
promet déjà sans l'avoir mesuré). Pour la lecture humaine, extraire de leurs exécutions l'**arbre de décision effectivement déclenché**
(quelle règle s'est activée, quand, sur quelles graines) : c'est la bonne figure « d'arbre » — un arbre de comportements observés, pas un
arbre de recherche.

### Et la fonction de valeur ?
La garder comme **diagnostic** (quelles variables d'état prédisent la survie), en deux têtes (classifieur $P(\text{capitulation})$ + régression
conditionnelle), comme le papier le suggère déjà. Ne l'utiliser pour élaguer que si son $R^2$ hors-pli dépasse un seuil fixé à l'avance.

### Que faire de l'arbre v1 ?
Ne pas le jeter : c'est **l'expérience qui motive toute la méthode**. Dans le papier, il devient une sous-section « A natural idea that fails:
single-scenario checkpointed trees », avec les trois figures et le test de rejeu.

---

## 4. Propositions de modifications du papier (`docs/paper_outline.tex`)

### 4.1 Restructuration (le problème de fond)
Aujourd'hui le papier est une **chronique de versions** (V1, V2-A, V2-B, V2-C, arbre), chacune avec son objectif, son simulateur et sa
graine ; les chiffres ne sont pas comparables entre sections (0,3347 en V1 sous l'objectif de Bolza ; 0,5577 en V2-B avant correction du
Sea Lion ; 0,435 en V2-C sous l'objectif « paix victorieuse »). Plan proposé :

1. Introduction (problème, oracle HOI4, proxy Athena) — inchangé pour l'essentiel.
2. Objectif : **un seul** $\bar Z_T$ (celui de l'éq. `peace_obj`) + $J_{\text{rob}}$ ; la version Bolza passe en annexe.
3. Athena et sa validation (actuelle Section 5 remontée ici : on doit savoir *où* le simulateur est fiable avant d'optimiser dedans).
4. Méthode : protocole (étape 0) → politique réactive (1) → successive halving (2) → domaine de validité (3), chaque sous-section
   ouvrant sur le diagnostic qu'elle corrige.
5. Pourquoi pas un arbre à checkpoints : l'arbre v1 comme résultat négatif (figures ci-dessous).
6. Résultats : **un tableau unique** sur $\mathcal S_{\text{test}}$ : IA, `lhd_021`, arbre v1, nouvelle méthode, + ablations.
7. Existence / non-unicité / Rashomon (mesuré).
8. Annexe : historique V1→V2-C (table 1 actuelle + anciens résultats, explicitement marqués « objectif/simulateur antérieurs »).

### 4.2 Incohérences à corriger (relevées à la lecture)
| Ligne | Problème | Correction |
|---|---|---|
| 17-18 | Titre « Existence of Optimal Policies » : la proposition est triviale (ensemble fini) | Retirer du titre ; garder la remarque sur la non-unicité |
| 43 vs 120 | $\mathbf x_t\in\mathbb R^{60}$ puis $\mathbb R^{55}$ | Une seule dimension |
| 59 vs 164 | Deux définitions différentes de $\bar Z_T$ sous le même symbole | Une seule (cf. 4.1) |
| 99, 112 | « 10–20 min » et « 20–100 runs » ; or chaque campagne en fait 100–200 | Chiffres réels |
| 38 | « ~10 min mono-cœur ou ~1,7 min amorti » | Garder un seul chiffre, mesuré |
| 126 vs 177 | Horizon 1945-06 (V1) vs 1944-06 (V2) | Un seul horizon, justifié |
| 293 | « to guarantee Sim-to-Real policy transfer » | « to reduce sensitivity to residual model error » |
| 367 | « four-stage loop » suivi de 5 items | « five-stage » |
| 132, 178 | Graines « held-out » qui incluent la graine de recherche | Graines disjointes (étape 0) |
| 446, 530 | « +57,7 % », « +0,022 » sans intervalle | IC appariés ; dire « not significant » quand c'est le cas |
| 487 | `gen3_03` (0,5577) obtenu avant la correction du Sea Lion | Le signaler comme artefact du simulateur pré-Iter 3 |
| 545 | « cut search time by ~3× » sans mesure comparable | Retirer ou mesurer à budget égal |
| 226 | « diversified beam … preventing greedy horizon bias » | Faux empiriquement (D3) : réécrire |
| 478, 514, 521 | `fig_v2a_comparaison.png`, `fig_v2b_comparaison.png`, `fig_gen3_04_decisions.png` n'étaient pas suivies dans git (`*.png` ignoré) : le papier ne compilait pas depuis le dépôt | Ajoutées avec `git add -f` (2026-12-08) |
| partout | CVaR sur 4 graines | Écrire explicitement que c'est le minimum ; passer à ≥ 20 graines |

### 4.3 Figures
**Nouvelles (générées, en anglais, `tools/render_tree_diagnostics.py`) :**
- `figures/tree_v1_actual.png` — l'arbre tel qu'il a réellement poussé : 66 segments, couleur = score in-sample, nœuds du beam cerclés,
  croix = capitulation allemande in-sample. Montre l'effondrement de lignée et les 9 feuilles mortes.
- `figures/tree_v1_overfitting.png` — score de sélection (1 graine) vs moyenne hors-échantillon, V2-C et arbre.
- `figures/heldout_seed_scores.png` — scores par graine et différences appariées vs IA avec IC95 %.

**À modifier :**
- `fig:continuous_tree` (TikZ) : la garder, mais en légende dire ce qu'elle était (« as designed ») et mettre `tree_v1_actual.png` juste
  à côté (« as grown »). Le contraste est l'argument.
- `fig:funnel` : remplacer « Pass 1 (1941-01) / Pass 2 (1943-06) » (fidélité = horizon) par les barreaux r0/r1/r2 (fidélité = graines).
- Nouvelle `fig:method` (TikZ, ci-dessous) : la chaîne étape 0 → 4, chaque boîte annotée du diagnostic qu'elle corrige.

### 4.4 Extraits LaTeX prêts à coller

**Sous-section « résultat négatif » (remplace l'actuelle 7.6 et le dernier paragraphe de 4.4) :**

```latex
\subsection{A Natural Idea That Fails: Single-Scenario Checkpointed Trees}
\label{sec:tree_negative}
Checkpointing makes it cheap to branch from mid-campaign states, which suggests growing a tree of
piecewise policies: simulate 18 Day-1 strategies to 1938, keep a beam of $B=4$ states, re-tune their
parameters, and repeat at 1939-09, 1941-06 and 1944-06 (Figure~\ref{fig:continuous_tree}).
We ran this tree with $66$ segments on the search seed $S_0 = 104729$ and $\hat{\boldsymbol{\psi}}_0$
(Figure~\ref{fig:tree_actual}). Three observations explain its failure.

\emph{(i) Selection on a single realisation.} Every child is ranked on the realised state of $S_0$, so the
retained path is a sequence of patches chosen with hindsight of that realisation. Such a path is not a
non-anticipative policy: replayed from 1936 on other realisations, nothing ties its 1939 patch to the
situation it now meets. Its in-sample score ($0.414$) is an upward-biased estimate of its value; under
held-out seeds the mean falls to $0.106$, with Germany capitulating on three of four seeds
(Figure~\ref{fig:overfit}). The same optimism, weaker, affects every method that selects on one seed:
the V2-C pass-3 leader \texttt{arch\_12\_sealion\_paradrop} drops from $0.481$ to $0.387$.

\emph{(ii) Diversity in metrics is not diversity in strategies.} The beam was diversified over factories,
divisions and aircraft, yet from phase~3 on all four retained states descend from one phase-1 node, and nine
of its twelve phase-4 leaves already end in German capitulation on $S_0$.

\emph{(iii) Leaving the validated domain.} The highest phase-1 node defeats France in January 1937 and holds
only 19 divisions a year later, a regime never covered by the calibration runs of Section~\ref{sec:validation}.

\emph{(iv) Replay mismatch.} Replaying the returned path from 1936 on $S_0$ and $\hat{\boldsymbol{\psi}}_0$
reproduces its score ($0.414$) but not its trajectory (the United Kingdom capitulates in July 1941 instead
of June 1942), so the evaluated and the returned policies differ; we therefore add a replay-identity test
to the protocol.

These observations, not the specific cut dates, motivate the design of Section~\ref{sec:method}:
adaptivity belongs in a state-feedback policy rather than in a tree of open-loop patches, and
multi-fidelity should vary the number of replications rather than the horizon.
```

**Paragraphe protocole :**

```latex
\paragraph{Evaluation protocol.} We use three disjoint seed sets: $\mathcal{S}_{\mathrm{search}}$ for
generating candidates, $\mathcal{S}_{\mathrm{sel}}$ for racing, and $\mathcal{S}_{\mathrm{test}}$
($|\mathcal{S}_{\mathrm{test}}| = 24$) used only once, for the final table. Each evaluation draws a pair
$(S, \boldsymbol{\psi})$ with $\boldsymbol{\psi} \sim \hat{P}_{\boldsymbol{\psi}}$, and all policies share the same
pairs (common random numbers), so that comparisons are paired. Because $\bar{Z}_T$ is bimodal
($0$ on German capitulation), we report the survival rate $\hat{p}_{\mathrm{surv}}$ and the conditional
mean $E[\bar{Z}_T \mid \text{survival}]$ alongside $J_{\mathrm{rob}}$, with paired bootstrap intervals.
With $n$ samples and $\alpha = 0.25$, the empirical $\mathrm{CVaR}_\alpha$ averages the $\lceil \alpha n \rceil$
worst outcomes; for $n = 4$ this is the single worst seed, which is why we do not use $n = 4$.
```

**Figure méthode (TikZ) :** `docs/figures/fig_method.tex` (compile en autonome, 0 erreur ; aperçu `docs/figures/fig_method.png`).

**Références à ajouter (vérifiables) :**
- Smith, J. E., & Winkler, R. L. (2006). The optimizer's curse: Skepticism and postdecision surprise in decision analysis. *Management Science*, 52(3), 311–322.
- Jamieson, K., & Talwalkar, A. (2016). Non-stochastic best arm identification and hyperparameter optimization. *AISTATS*, 240–248.
- Li, L., Jamieson, K., DeSalvo, G., Rostamizadeh, A., & Talwalkar, A. (2018). Hyperband: A novel bandit-based approach to hyperparameter optimization. *JMLR*, 18(185), 1–52.
- Maron, O., & Moore, A. W. (1994). Hoeffding races: Accelerating model selection search for classification and function approximation. *NIPS 6*, 59–66.
- Hansen, N. (2016). The CMA evolution strategy: A tutorial. *arXiv:1604.00772*.
- Rockafellar, R. T., & Wets, R. J.-B. (1991). Scenarios and policy aggregation in optimization under uncertainty. *Mathematics of Operations Research*, 16(1), 119–147. (non-anticipativité)

---

## 5. Ordre de travail suggéré
1. Corriger D5 (métriques air, cache, normalisation) + test de rejeu identité + test de légalité des justifications 1936.
2. Fixer les trois ensembles de graines ; rejouer IA + `lhd_021` + arbre v1 sur $\mathcal S_{\text{test}}$ (≈ 72 runs, une nuit) → premier tableau honnête.
3. Implémenter les déclencheurs (étape 1) en rétro-compatibilité.
4. Successive halving (étape 2), ablations, tableau final.
5. Réécrire le papier selon 4.1.
