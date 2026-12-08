# Procédure — Découpage rigoureux par temps d'arrêt ($\tau_k$) & Génération de stratégies robustes (Athena / HOI4)

> **Destinataire :** document autonome destiné à un agent / chatbot reprenant le projet sur le dépôt `athena-control`.

---

## 1. Contexte et état actuel du dépôt

- **Chemin local :** `c:\Users\porti\Desktop\Mod HOI4\sim` (branche `main`, dernier commit de référence : `55f4f3f`).
- **Architecture actuelle :**
  - Simulateur boîte blanche Python : `hoi/` (`engine.py`, `player.py`, `war.py`, `calibration.py`, `athena_v2.py`, `continuous_tree.py`).
  - Outils : `tools/run_athena_v2.py`, `tools/run_continuous_tree.py`, `tools/decision_sheet.py`, `tools/validate_hoi4.py`, `tools/calibrate_sim.py`.
  - Calibration active Sim-to-Real : `docs/engine_evolution/calibrated_psi0.json` ($\hat{\boldsymbol{\psi}}_0 = \mathbf{1}_6$, $\hat{\boldsymbol{\sigma}}_0 = [0.25, 0.25, 0.25, 0.25, 0.12, 0.04]$).
  - Article LaTeX : `docs/paper_outline.tex` → `docs/paper_outline.pdf` (18 pages).
- **Benchmarks de référence à battre (horizon `1936-01-01 → 1944-06-01`, 4 graines premières `{104729, 224737, 350377, 479909}`, CVaR *domain-randomized* $\alpha = 0{,}25$, $\eta = 0{,}30$) :**
  - `01_baseline_ai` (IA de base) : $E[\bar{Z}_T] = 0{,}430$, **$J_{\mathrm{CVaR}} = 0{,}413$**, pertes `1 419 k`, `538` usines.
  - **`lhd_021` (gagnant V2-C 42D calibré)** : $E[\bar{Z}_T] = 0{,}444$, **$J_{\mathrm{CVaR}} = 0{,}435$**, pertes `959 k` (−32 %), `562` usines.
  - 1er arbre continu à dates fixes (`p1_01_HOL_...`) : a bien découvert le rush `HOL 1936` + capitulation `ENG` (`1942-06-06`, $Z = 0{,}418$ sur 1 graine), mais s'est effondré hors-échantillon (**$J_{\mathrm{CVaR}} = 0{,}074$**) pour deux raisons identifiées :
    1. **Myopie d'horizon :** les dates de coupe fixes (`1938-01`, `1939-09`, `1941-06`) et le tri ad hoc sur les usines ont évincé les trajectoires basse tension hors du *Beam*.
    2. **Fragilité boucle ouverte + mono-graine :** la recherche s'est faite sur 1 seule graine nominale avec des dates fixes (`ussr_date`) et des perturbations gaussiennes indépendantes.

---

## 2. Contraintes strictes du projet (à respecter impérativement)

1. **Langue :** communiquer en **français** avec l'utilisateur ; rédiger le code, les commentaires et `docs/paper_outline.tex` (+ figures du papier) en **anglais**.
2. **Rigueur LaTeX / notations :**
   - Espérance notée `E` (jamais `\mathbb{E}`).
   - Vecteurs et matrices multidimensionnels en gras (`\mathbf`, `\boldsymbol`).
   - **Jamais** inventer une citation bibliographique, un numéro de théorème ou un résultat non vérifié.
3. **Exécution & livrables :**
   - Toujours fixer `PYTHONHASHSEED=0` pour la reproductibilité (`$env:PYTHONHASHSEED="0"` en PowerShell 5.1 Windows — ne pas utiliser `&&` ni `||`, utiliser `;`).
   - **Pas de vidéo** sauf demande explicite de l'utilisateur.
   - Pour toute stratégie gagnante, générer la **fiche verticale complète des variables de décision** via `tools/decision_sheet.py`.
   - Ne jamais laisser `hoi4.exe` ouvert si des tests HOI4 sont lancés, et toujours restaurer `dlc_load.json`.

---

## 3. Procédure étape par étape

### Phase A — Découpage rigoureux par temps d'arrêt endogènes ($\tau_k$)

**Objectif :** remplacer les dates calendaires arbitraires (`1938-01`, `1939-09`, `1941-06`) de `hoi/continuous_tree.py` par des **temps d'arrêt mesurables $\tau_k$** (par rapport à la filtration $\mathcal{F}_t$ du simulateur) qui découpent chaque trajectoire au moment exact où son régime dynamique change.

1. Définir dans `hoi/continuous_tree.py` une fonction `_stop_condition(w, eng, tag, phase_idx, start_date)` avec garde-fou calendaire $\Delta_{\max}$ :
   - **Phase 1 ($t_0 \to \tau_1$) :** arrêt dès que **l'une** des conditions suivantes est vraie (avec $\tau_1 \le \text{1938-01-01}$) :
     - `tag` entre en guerre (`bool(w.enemies(tag))`) — capture immédiatement un rush 1936 (`HOL`, `POL`, `BEL`, `YUG`, etc.) ;
     - la bascule industrielle `civ_until` est atteinte et `w.date >= 1937-06-01` ;
     - ou date plafond `1938-01-01`.
   - **Phase 2 ($\tau_1 \to \tau_2$) :** arrêt dès l'entrée en guerre contre un majeur (`any(w.is_major(e) for e in w.enemies(tag))`) ou plafond $\tau_1 + 24\text{ mois}$ (borné à `1939-10-01`).
   - **Phase 3 ($\tau_2 \to \tau_3$) :** arrêt dès la première capitulation d'un majeur ennemi (`FRA`, `ENG`, `SOV` ou `POL` + `FRA`) ou plafond `1941-06-01`.
   - **Phase 4 ($\tau_3 \to T = \text{1944-06-01}$) :** fin d'horizon (ou paix victorieuse totale).
2. Stocker $\tau_k$ dans chaque nœud de l'arbre afin que le rejeu hors-échantillon (`_eval_piecewise_full`) déclenche chaque mise à jour `player.update_strategy(patches[k])` sur les **mêmes conditions d'arrêt $\tau_k$** (et non sur des dates figées !).

---

### Phase B — Sélection non-myope par valeur de continuation $\hat{V}_\phi$ + *Beam* stratifié

**Objectif :** supprimer la myopie d'horizon qui a éliminé les trajectoires historiques au profit de rushs 1936 condamnés en 1943.

1. **Entraîner / charger un modèle de valeur de continuation $\hat{V}_\phi(\mathbf{x}_t, t)$** (déjà implémenté dans `hoi/athena_v2.py` via `ValueModel`) à partir des trajectoires complètes archivées (`output/athena_v2_ger_results.json` + runs précédents) afin d'estimer en tout nœud $\tau_k$ :
   $$S(\mathbf{x}_{\tau_k}) = \hat{V}_\phi(\mathbf{x}_{\tau_k}, \tau_k) + \beta\,\hat{\sigma}_\phi(\mathbf{x}_{\tau_k}, \tau_k) - \lambda_{\mathrm{frag}}\,\mathrm{Fragility}(\mathbf{x}_{\tau_k}),$$
   où la pénalité de fragilité $\mathrm{Fragility}(\mathbf{x}_{\tau_k})$ sanctionne :
   - déficit d'équipement $> 20\,\%$,
   - main-d'œuvre libre $< 150\text{ k}$,
   - tension mondiale élevée ($> 40\,\%$) sans couverture suffisante à l'Est.
2. **Stratification stricte du *Beam* ($B = 4$ ou $B = 6$) à chaque $\tau_k$ :**
   - **Slot 1 (obligatoire) :** meilleure trajectoire **basse tension / sans guerre précoce** (`early_rush is None`).
   - **Slot 2 :** meilleure trajectoire **rush précoce 1936** (`early_rush is not None`, si survivante).
   - **Slot 3 :** meilleure trajectoire **aérienne / maritime / paras** (potentiel *Sea Lion*).
   - **Slot 4 (+ slots supplémentaires) :** meilleur score global non-myope $S(\mathbf{x}_{\tau_k})$.
3. **Vérification unitaire :** confirmer qu'à l'issue de Phase 1 et Phase 2, le *Beam* contient **au moins 1 branche sans rush précoce** et **au moins 1 branche avec rush précoce**.

---

### Phase C — Génération de stratégies intrinsèquement robustes

Appliquer les **3 mécanismes complémentaires** suivants :

#### C.1. Déclencheurs en boucle fermée sur l'état (`hoi/player.py`)
Remplacer les engagements rigides en boucle ouverte par des règles continues conditionnelles à l'état $\mathbf{x}_t$ :
1. **Barbarossa conditionnel (`ussr_min_equip_fill ∈ [0.65, 0.95]`, `ussr_min_force_ratio ∈ [0.80, 1.60]`, fenêtre `[1941-05, 1943-01]`) :**
   - Dans `Player.scheduled_wars(w)`, ne déclencher la guerre contre `SOV` que si la date minimale est atteinte **et** que le taux de remplissage moyen des divisions dépasse `ussr_min_equip_fill` **et** que le ratio de divisions disponibles face à `SOV` dépasse `ussr_min_force_ratio` (avec date de repli maximale si le délai expire).
2. **Bascule défensive d'urgence (`emergency_def_threshold ∈ [0.05, 0.25]`) :**
   - Si `surrender_progress > emergency_def_threshold` ou `manpower_free < 150k`, relever automatiquement le `attack_exchange_ratio` (posture défensive économe), prioriser la production d'infanterie/anti-air et monter la loi de conscription.

#### C.2. Stress-test CVaR progressif dès l'intérieur de l'arbre (`hoi/continuous_tree.py`)
Ne plus attendre la toute fin de Phase 4 pour évaluer la robustesse :
- À partir de **Phase 3 ($\tau_2 \to \tau_3$)** et **Phase 4 ($\tau_3 \to T$)**, évaluer les meilleurs candidats du *Beam* sur **2 scénarios contrastés** :
  1. **Nominal :** graine `104729`, $\boldsymbol{\psi} = \hat{\boldsymbol{\psi}}_0 = \mathbf{1}_6$.
  2. **Stress adverse :** graine `224737`, $\boldsymbol{\psi}_{\mathrm{stress}}$ tiré dans la queue défavorable de $\hat{P}_{\boldsymbol{\psi}}$ (ex. `land_casualty_scale = 1.25`, `supply_attrition_scale = 1.20`, `pocket_loss_scale = 1.15`).
- Classer les nœuds survivants selon le **CVaR empirique à 2 scénarios** : $0{,}7\,\bar{Z} + 0{,}3\,\min(Z_{\mathrm{nom}}, Z_{\mathrm{stress}})$. Les stratégies fragiles sont éliminées dès $\tau_3$.

#### C.3. Perturbations corrélées (*CMA-ES* simplifié / covariance empirique)
Remplacer les perturbations gaussiennes indépendantes dans `_retune_continuous` par une **adaptation de covariance sur le vecteur continu normalisé $\mathbf{u} \in [0, 1]^{d_c}$** :
- Sur les $m$ meilleurs enfants de la phase précédente (ou sur les élites de `output/athena_v2_ger_results.json`), calculer la moyenne pondérée $\boldsymbol{\mu}_k$ et la covariance régularisée $\mathbf{C}_k = (1 - \alpha)\,\mathrm{diag}(\boldsymbol{\sigma}^2) + \alpha\,\mathrm{Cov}(\mathbf{u}_{\text{élites}})$ ($\alpha \approx 0{,}5$).
- Échantillonner $\Delta\boldsymbol{\theta}^{(k)} \sim \mathcal{N}(\mathbf{0}, \sigma_k^2\,\mathbf{C}_k)$ afin de préserver les couplages (ex. `paradrop_share` $\leftrightarrow$ `small_plane_airframe` + `transport_plane_equipment` ; `spearhead_concentration` $\leftrightarrow$ `medium_tank_chassis`) et converger vers des **bassins plats (*flat maxima*)**.

---

### Phase D — Exécution du benchmark comparatif & livrables

1. **Tests unitaires rapides** avant le gros run :
   ```powershell
   cd "c:\Users\porti\Desktop\Mod HOI4\sim"
   $env:PYTHONHASHSEED="0"
   python -m unittest tests.test_politics tests.test_doctrine
   ```
2. **Lancer la campagne arbre robuste** (`workers=6`, `beam=4` stratifié, stress-test actif, `calibrated_psi0.json`, validation finale sur les **4 graines premières** `{104729, 224737, 350377, 479909}` avec *domain randomization*) :
   ```powershell
   cd "c:\Users\porti\Desktop\Mod HOI4\sim"
   $env:PYTHONHASHSEED="0"
   python tools/run_continuous_tree.py --tag GER --workers 6 --beam 4 --branches 18 5 4 3
   ```
3. **Critère de succès empirique :**
   - Comparer dans un tableau clair : `01_baseline_ai` (`CVaR = 0,413`), `V2-C lhd_021` (`CVaR = 0,435`), `Arbre v1 dates fixes` (`CVaR = 0,074`) vs **`Arbre v2 temps d'arrêt + CVaR en ligne + boucle fermée`**.
   - Vérifier que l'écart `single-seed Z` vs `held-out CVaR` se réduit fortement (preuve de robustesse) et que le meilleur chemin dépasse `0,435` (ou améliore le compromis pertes / capitulation `ENG` + `SOV`).
4. **Générer la fiche verticale complète des variables de décision** du gagnant (via `tools/decision_sheet.py` → `output/continuous_tree_v2_best_fiche_decisions.png`, sans vidéo).
5. **Archiver** le JSON des résultats dans `docs/engine_evolution/continuous_tree_v2_ger_results.json` et générer une figure comparative en anglais dans `docs/figures/continuous_tree_v2_comparison.png`.

---

### Phase E — Mise à jour du papier LaTeX, compilation et push Git

1. Mettre à jour `docs/paper_outline.tex` :
   - **Section 4.4 :** formaliser les temps d'arrêt endogènes $\tau_k$, la sélection par Bellman/$\hat{V}_\phi$ + *Beam* stratifié, le stress-test CVaR en ligne à 2 scénarios, la covariance adaptative (`CMA-ES`) et les déclencheurs boucle fermée (`ussr_min_equip_fill`, `emergency_def_threshold`).
   - **Figure TikZ `fig:continuous_tree` :** remplacer les dates fixes par $\tau_1, \tau_2, \tau_3, T$ et indiquer le *Stratified Beam* + stress-test CVaR en ligne (en précisant bien que tout s'exécute dans Athena $f_{\mathrm{Athena}}$).
   - **Section 7.6 :** ajouter les résultats comparatifs `Arbre v1` vs `Arbre v2` vs `V2-C lhd_021` vs `Baseline` + insérer `figures/continuous_tree_v2_comparison.png`.
2. Compiler `docs/paper_outline.tex` (2 passes `pdflatex`, **0 erreur**, **0 référence indéfinie**), puis supprimer les fichiers temporaires (`.aux`, `.log`, `.out`, `.toc`).
3. Vérifier `git status`, forcer l'ajout des PNG de `docs/figures/` si `.gitignore` les filtre (`git add -f`), committer et pousser sur `origin/main`.

---

## 4. Checklist de vérification finale

- [ ] Temps d'arrêt $\tau_k$ utilisés à la fois pendant la recherche ET pendant le rejeu CVaR hors-échantillon.
- [ ] *Beam* stratifié vérifié : au moins 1 branche sans rush précoce conservée jusqu'en Phase 3.
- [ ] Déclencheurs boucle fermée (`player.py`) rétro-compatibles avec les anciennes stratégies.
- [ ] Stress-test CVaR actif dès Phase 3 + covariance adaptative dans `_retune_continuous`.
- [ ] Fiche verticale des décisions générée pour le gagnant (aucune vidéo générée).
- [ ] `docs/paper_outline.pdf` compilé proprement (0 erreur, notations `E` et vecteurs en gras respectées).
- [ ] Tout committé et poussé sur `origin/main`.
