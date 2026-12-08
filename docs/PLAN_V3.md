# Plan consolidé V3 — framework Athena

> 2026-12-08. **Plan uniquement : rien de ce qui suit (sauf la réorganisation des dossiers) n'est implémenté.**
> Document de référence unique. Les détails techniques restent dans `PLAN_BOUCLE_AUTONOME.md` (boucle, registre, preuves de convergence,
> performance) et `CRITIQUE_ARBRE_ET_METHODE.md` (diagnostic de l'arbre v1). En cas de désaccord, ce document prévaut.

---

## 1. Ce que le projet doit démontrer

> Pour un objectif **choisi par le joueur**, un framework autonome converge, de façon **mesurable et vérifiée dans le vrai jeu**,
> vers **l'ensemble des stratégies optimales**, et sait dire **quels ajouts (mécaniques, corrections, choix) y ont le plus contribué**.

Périmètre actuel : **la stratégie de l'Allemagne, IA historique**. Le code reste ouvert à trois extensions, **sans les implémenter** (§6).

## 2. Séparation des projets (faite le 8 décembre)

```
HOI4 Projets/
├── mod/                mon mod HOI4 « Industrial Switch & Production Optimizer » (+ mod/tools/). Projet distinct, hors périmètre.
├── athena/             moteur Athena et framework d'optimisation (dépôt git athena-control)
└── papiers-annexes/    anciens papiers et études sans rapport (lecture seule)
```
- Athena ne lit pas le mod, n'y écrit rien et n'en tire aucune référence. Ses paquets de test en jeu s'appellent `athena_pilot` et `athena_telemetry`.
- Le mod est enregistré dans `Documents/Paradox Interactive/Hearts of Iron IV/mod/industrial_optimizer.mod` (chemin mis à jour).

## 3. Objectif : un paramètre du joueur

- **Ce que chaque partie enregistre** (faits sans poids) : qui capitule et quand, ce qui est sécurisé (allié ou satellite compte), survie du pays joué,
  pertes, position défendable, capacité finale.
- **Ce que le joueur choisit (ω)** : pays joué, ensemble ordonné des buts (par défaut : Europe continentale, puis Royaume-Uni, puis URSS), date limite
  (défaut : avant 1948-01-01), aversion au risque, contraintes de style, IA adverse.
- **Mesure** : J(π ; ω) = probabilité d'atteindre les buts à temps ; départages lexicographiques, sans somme pondérée.
- **Conséquence** : une même base de parties sert tous les objectifs ; changer ω ne demande pas de nouvelles simulations, seulement une recherche
  orientée là où l'ensemble optimal reste incertain.
- L'ancien score « six piliers » et ses 15 poids sont retirés (gardés comme diagnostic).

## 4. Architecture (une seule pile)

| Brique | Rôle | Existant réutilisé |
|---|---|---|
| **A. Registre des choix** | une fiche par choix (domaine, **légalité lue dans les fichiers du jeu**, crochets Athena et HOI4, **interrupteur** d'ablation, pays concernés) | `optimizer.SearchSpace`, `triggers.py` |
| **B. Politiques** | règles « ce que je vois → ce que je fais » sur `view.snapshot`, limites humaines appliquées à l'évaluation | `reactive_rules`, `HumanPolicy` |
| **C. `athena_pilot`** | compile une politique en paquet de test qui la fait exécuter par HOI4 (`-hands_off`), journal des actions, fidélité d'exécution mesurée | `run_hoi4_telemetry.py` |
| **D. Boucle** | règles écrites de « quoi simuler, quoi vérifier en jeu, quoi corriger, quand s'arrêter » | `SuccessiveHalvingEvaluator`, `select_audit_portfolio` |
| **E. Apprentissage du moteur** | constantes lues > formules ajustées > régression symbolique > réseau résiduel en dernier recours | `calibrate_sim.py` |
| **F. Mises à jour d'HOI4** | diff des fichiers, notes du développeur injectées, sondes de non-régression | `game_inputs_fingerprint` |
| **G. Base d'expériences** | SQLite de toutes les parties + **journal des changements** + rapports automatiques | `dossier.py` |

L'arbre de recherche à checkpoints disparaît ; il est remplacé par un **arbre de comportement** (règles et seuils) extrait des parties gagnantes.

## 5. Trois étapes

### Étape 1 — Implémentation (code et tests unitaires rapides, **aucune expérimentation longue**)
| Lot | Contenu | Critère d'acceptation | Estimation |
|---|---|---|---|
| **V3-0** | Reproductibilité : réparer le rejeu de l'arbre v1 (cache par empreinte stratégie + graine + version), test de rejeu identité | un chemin rejoué redonne sa trajectoire bit à bit | 1 séance |
| **V3-1** | Base SQLite, **journal des changements**, rapport automatique minimal, version du moteur gravée dans chaque run | tous les runs existants importables ; un rapport sort sans intervention | 1–2 |
| **V3-2** | Registre des choix : fiches, légalité, **interrupteurs** ; migration des 42 paramètres ; plus aucun « GER » en dur | un choix illégal est refusé par test ; une mécanique se coupe par son interrupteur | 2–3 |
| **V3-P1** | **Performance** : caches par jour (`stats`, `factories`, `reach`) + suite d'équivalence (mêmes trajectoires sur 3 graines) | gain mesuré ≥ 1,3× à trajectoires identiques, ou nouvelle version de moteur inscrite au journal | 1–2 |
| **V3-P2** | Précompilation des scripts du jeu en fonctions | gain mesuré ≥ 1,1×, équivalence vérifiée | 1–2 |
| **V3-3** | Politiques à règles ; recherche des paramètres puis de la structure | une politique à règles égale `lhd_021` sur un banc fixe | 3 |
| **V3-4** | Générateur `athena_pilot` + journal d'exécution ; **un essai de fumée** de ≤ 10 min sur 5 choix (lois, focus, justification, raffineries, production) | fidélité d'exécution mesurée sur 1936 → 1937 | 3–4 |
| **V3-5** | Boucle et ordonnanceur, règles du §D de `PLAN_BOUCLE_AUTONOME.md` | un cycle complet tourne sur un mini-problème | 2 |
| **V3-8** | Module de preuves de convergence (identification des bras ε-bons, courbes à tout instant, relances indépendantes), testé sur **optima plantés** de petite taille | l'optimum planté est retrouvé en quelques minutes | 3 |

Étape 1 ≈ **16–22 séances**, à un facteur 2 près. Fin de l'étape : revue ensemble avant de lancer quoi que ce soit de long.

### Étape 2 — Expérimentation longue (lancée séparément, après validation de l'étape 1)

> **Note (décision utilisateur) :** les longues expériences tourneront sur une machine en ligne à nombreux cœurs, pas sur le poste local. Hors périmètre pour l'instant : l'étape 1 reste dimensionnée pour le poste local, et les estimations de durée de l'étape 2 ci-dessous sont indicatives (6 cœurs) et seront révisées au moment de choisir la machine.
| Expérience | Contenu | Durée estimée (8 parties/h ; ~16/h après V3-P1/P2) |
|---|---|---|
| E1 Banc figé | IA de référence, `lhd_021`, arbre v1 rejoués sur 24 graines de test : premier tableau honnête | ≈ 72 runs, 9 h → 4,5 h |
| E2 Boucle complète, objectif par défaut | course sur les graines 64×2 → 16×6 → 4×16, puis test sur 24 graines | ≈ 14 h → 7 h |
| E3 Relances indépendantes | 3 à 5 boucles avec des graines de recherche différentes | 3 à 5 × E2, soit 21–35 h après gain de vitesse |
| E4 Second objectif | délai 1944 ou aversion au risque plus forte, **réutilisant la base** | peu de calcul nouveau |
| E5 Audits en jeu | 4 campagnes 1936 → 1948 par nuit (~1 h 45 chacune) : S*(ω), un exploit candidat, une sonde | 2 à 4 nuits |
| E6 Bilan d'attribution | avant/après sur banc figé et ablation de chaque choix ajouté | selon le nombre de choix, 1 à 2 jours |

Étape 2 ≈ **une à deux semaines de calcul de fond**, pendant lesquelles je ne bloque pas ton poste ; chaque lancement annonce son heure de fin estimée.

### Étape 3 — Extensions et papier
| Lot | Contenu | Estimation |
|---|---|---|
| **V3-6** | Micro-expériences en jeu et découverte de formules (ajustement, régression symbolique, réseau résiduel) | 3–4 séances |
| **V3-7** | Mises à jour d'HOI4 : instantané des fichiers, index clé → module, sondes de non-régression | 2 |
| **V3-9** | Retrait de `continuous_tree.py` et du score à six piliers ; **papier réécrit autour de la boucle** | 2 |

## 6. Portes laissées ouvertes (sans implémentation)
Adaptations faites dès l'étape 1, avec un test chacune :
1. **Mode non historique** : l'adversaire est le paramètre `ω_IA` ; la politique ne lit que des observations (`view.snapshot`, bruitées) et peut estimer les trajectoires ennemies. *Test :* le même code s'exécute avec un adversaire factice.
2. **Adversaires humains** (bien plus complexe, traité à part) : l'adversaire est une interface `Adversary` ; l'IA native en est la seule implémentation. *Test :* une seconde implémentation triviale est branchée sans toucher au reste.
3. **Autre pays que l'Allemagne** : le pays et ses buts font partie de ω ; registre, légalité et politiques sont indexés par pays. *Test :* le registre se charge pour la France sans erreur, sans optimiser.

## 7. Bilan de ce qui a marché (consigne du 8 décembre)
- Journal des changements : chaque correction, mécanique, recalibration ou nouveau choix = une ligne (commit, module, nature) ; chaque run porte le commit du moteur.
- Attribution : avant/après sur banc figé, ablation par interrupteur, classement des contributions (approximation de Shapley si les effets interagissent).
- Résultats négatifs conservés ; checkpoints élagués (3,1 Go de cache aujourd'hui), trajectoires mensuelles compactes gardées.
- Livrable du papier : un tableau « ce qui a le plus apporté ».

## 8. Performance (mesure du 8 décembre, `tools/profile_segment.py`)
Le temps part dans des millions d'accès à des dictionnaires et des recalculs (117 M `dict.get`, `stats` recalculé 12 fois, interpréteur de scripts à 10 %).
**Cython seul gagnerait peu.** Ordre retenu : caches (V3-P1), précompilation (V3-P2), puis Cython/Numba/Rust seulement si un noyau pèse encore plus de 30 % du total.
Toute optimisation qui change l'ordre des opérations flottantes reçoit une nouvelle version de moteur dans le journal.

## 9. Figures du papier
| Figure | État |
|---|---|
| Arbre v1 tel qu'il a poussé (`tree_v1_actual.png`) | faite, données réelles |
| Optimisme de la sélection sur une graine (`tree_v1_overfitting.png`) | faite |
| Scores par graine et différences appariées (`heldout_seed_scores.png`) | faite |
| Schéma de la méthode (`fig_method`) | faite, à mettre à jour avec le journal et les portes ouvertes |
| Convergence à tout instant, relances indépendantes | à produire à l'étape 2 |
| Ensemble optimal qui se déplace avec ω | à produire (E4) |
| Optimum planté retrouvé | à produire dès l'étape 1 (petite taille) |
| Arbre de comportement extrait | à produire (E2) |
| Confirmation dans le vrai jeu (Athena contre HOI4, bande de bruit) | à produire (E5) |
| Contribution de chaque ajout (attribution) | à produire (E6) |
| Courbe de performance du moteur avant/après caches | à produire (V3-P1) |

## 10. Décisions à confirmer (mon choix par défaut)
1. La boucle lance HOI4 elle-même la nuit, en `-hands_off`. Cela revient sur ta consigne du 5 décembre de ne pas lancer le jeu. Défaut : **oui**.
2. Objectif = paramètre ω avec vecteur d'issues enregistré. Défaut : **oui**.
3. L'IA allemande est pilotée par `athena_pilot` ; la conduite des fronts reste à l'IA native. Défaut : **oui**.
4. Une seule pile : on retire l'arbre continu et l'ancien score. Défaut : **oui**.
5. Séparation stricte Athena / mod. Défaut : **oui** (déjà appliqué).
6. Performance : caches puis précompilation avant tout Cython. Défaut : **oui**.

## 11. Risques
- **Fidélité de `athena_pilot`** : si l'IA native ne respecte pas la production imposée, ces choix restent approximatifs. On mesure la fidélité et on ne juge que ce qui est exécuté.
- **Budget HOI4** : ~4 campagnes par nuit ; plusieurs instances en parallèle : inconnu.
- **Optimalité globale non démontrable** : on promet cinq preuves chiffrées de convergence, pas un certificat.
- **Identifiabilité des formules** : des parties complètes mélangent tout ; micro-expériences à un facteur.
- **Fragilité du déplacement de dossiers** : un seul fichier hors projet est modifié (enregistrement du mod).

## 12. Garde-fous contre le surapprentissage et les optima locaux (ajout du 8 décembre)

Ils sont planifiés, pas implémentés. Ils se rangent dans le lot V3-2 (boucle) et le lot V3-P1 (protocole d'évaluation).

### 12.1 Surapprentissage (choisir du bruit, ou un défaut du simulateur)

| # | Mécanisme | Ce qu'il empêche |
|---|---|---|
| O1 | Trois jeux de seeds disjoints : `S_search`, `S_sel`, `S_test`. `S_test` n'est jamais vu par la recherche. | malédiction du gagnant |
| O2 | Renouvellement : une fraction des seeds de `S_search` est tirée à neuf à chaque génération. | politique taillée pour des seeds fixes |
| O3 | Promotion par bornes de confiance (LCB du candidat > UCB de l'incumbent), seeds appariées. | promotion sur un écart de bruit |
| O4 | Correction des tests multiples (α-spending) sur le nombre de candidats et d'ajouts testés. | « découvertes » fausses par accumulation de tests |
| O5 | Budget de `S_test` compté : chaque consultation est journalisée, au-delà de N consultations on le renouvelle. | fuite lente vers l'ensemble de test |
| O6 | Robustesse au simulateur : randomisation du domaine sur ψ (déjà en place), plus un score de robustesse (pire ψ voisin). | exploitation d'un défaut d'Athena |
| O7 | Confirmation en jeu de tout élément retenu (journal de fidélité, corrélation de rang Spearman). Un écart Athena/jeu significatif met la politique en quarantaine. | exploit qui n'existe que dans le moteur |
| O8 | Parcimonie : pénalité de complexité (nombre de règles actives) et ablation systématique ; une règle dont le retrait ne coûte rien est retirée. | politiques à règles inutiles |
| O9 | Indicateur d'écart : J(S_sel) − J(S_test) suivi par génération ; un écart croissant stoppe la promotion. | surapprentissage non détecté |

### 12.2 Optima locaux (piégé dans un bassin)

| # | Mécanisme | Ce qu'il apporte |
|---|---|---|
| L1 | Redémarrages indépendants (au moins 4, seeds de recherche distinctes) ; si les ensembles quasi-optimaux se recoupent, on a une preuve de convergence. | détecte les bassins |
| L2 | Diversité imposée : élite sélectionnée par niches (distance de comportement entre politiques), pas seulement par score. | évite l'effondrement des lignées |
| L3 | Archive qualité-diversité (de type MAP-Elites) indexée par des descripteurs de stratégie (date d'attaque URSS, ratio militaire, etc.). | garde des stratégies innovantes même moins bonnes à court terme |
| L4 | Bruit d'exploration adaptatif : la variance de q_t remonte quand le gain stagne (réchauffement). | sort des plateaux |
| L5 | Inclusion d'un pourcentage de tirages aléatoires purs à chaque génération. | garantit une couverture minimale |
| L6 | Croisements et sauts de dimension : mutation d'un seul choix à la fois, puis de blocs corrélés. | traverse les vallées |
| L7 | Optima plantés : des cibles connues dans un banc de test, que la boucle doit retrouver. | valide la méthode elle-même |
| L8 | Détecteur de stagnation : plateau sur K générations → déclenche L4, L6, puis l'ajout d'un choix (§ élargissement). | passage automatique à l'élargissement |
| L9 | Reprise depuis l'archive : une politique archivée est réinjectée quand l'espace s'agrandit. | un nouveau choix peut rouvrir une ancienne piste |

### 12.3 Scénario d'ajout de choix (exemple illustratif)
Exemple : `spain_volunteers` (choix hypothétique, chiffres inventés). Déclaration dans le registre avec défaut no-op ; effet inconnu → évaluation « pilot-only » en jeu ou apprentissage de l'effet ; recherche à partir de l'élite avec le nouveau paramètre ; verdict sur `S_sel` (différence appariée avec IC), confirmation sur `S_test`, puis vérification en jeu ; trace et interrupteur d'ablation dans le journal. Les mécanismes O3, O4, O7 s'appliquent à chaque ajout.

### 12.4 Critères mesurés (figures)
Écart J(S_sel) − J(S_test) par génération ; taux de recoupement entre redémarrages ; couverture de l'archive de diversité ; courbe de stagnation et déclencheurs L4/L6/L8 ; taux de rejet en confirmation en jeu.

## 13. Contenu mathématique du papier (ajout du 8 décembre)

Le papier doit être formel là où il fait des affirmations, et honnête sur ce qui est prouvé, ce qui est une hypothèse, et ce qui est empirique. Chaque énoncé ci-dessous est lié à un module de code ou à une figure.

| § papier | Objet formel | Énoncé visé | Statut | Lien code / figure |
|---|---|---|---|---|
| 1. Cadre | Processus de décision partiellement observé (POMDP) : état du jeu s_t, observation `view.snapshot`, politique π de Π_k, objectif ω, vecteur de résultats y | Définitions seulement | définition | `view`, registre |
| 2. Objectif | J(π;ω) = P_{ξ∼Ξ}[y(π,ξ) ∈ G(ω)], où ξ regroupe aléatoire et réglages d'IA | J bien défini, bornes, extension lexicographique | définition + propriété | outcome vector |
| 3. Estimation | Estimateur p̂ sur n graines communes ; intervalle de Wilson ; différence appariée | Couverture ≥ 1−δ ; réduction de variance par graines communes (Var(Δ̂) = Var A + Var B − 2Cov) | **preuve** (classique) | module évaluation |
| 4. Sélection | Identification d'un bras ε-bon par élimination successive | Avec probabilité ≥ 1−δ, le bras retenu est ε-bon ; complexité en échantillons O((K/ε²) log(1/δ)) | **preuve ou citation** (Mason et al. 2020) | V3-8 |
| 5. Biais de sélection | Malédiction du gagnant : E[max p̂_i] ≥ max E[p̂_i] | Quantification du biais ; correction par S_sel/S_test | **preuve** (inégalité de Jensen) | figure écart S_sel/S_test |
| 6. Boucle d'élargissement | Espaces emboîtés Π_0 ⊂ Π_1 ⊂ … ; V_k = sup_{Π_k} J | V_k croissante ; test d'ajout à erreur de type I contrôlée (Bonferroni / α-spending) | **preuve** | registre, ledger |
| 7. Écart simulateur / jeu | δ_t = sup_{π visité} |J_HOI − J_Athena| | Lemme de simulation : J_HOI(π_t) ≥ max J_HOI − 2δ_t | **preuve** (standard) | audits en jeu |
| 8. Calibration | Estimation de ψ sur D_t ; domaine de validité | Consistance de l'estimateur sous hypothèses (à énoncer) ; hors domaine, aucune garantie | **hypothèse explicite** | `calibrate_sim.py` |
| 9. Ensemble quasi-optimal | S*(ω) = {π : J(π;ω) ≥ J* − ε} ; estimé par bornes de confiance | Inclusion S*_vrai ⊂ Ŝ avec probabilité ≥ 1−δ sur les bras évalués | **preuve** | Rashomon, figure |
| 10. Exploration | Recherche à population, redémarrages indépendants | Probabilité qu'au moins un redémarrage entre dans le bassin B : 1 − (1 − p_B)^r ; **pas** de garantie globale | **borne simple + limite assumée** | L1, L7 |
| 11. Dépendance au joueur | Familles ω ↦ S*(ω) | Une base de runs sert tous les ω (réutilisation) ; sensibilité de S* à ω | propriété + expérience | E4 |
| 12. Limites | Non-convexité, espace mixte, HOI4 non déterministe côté jeu | Énoncé de ce que la méthode ne garantit pas | texte | §12 de ce plan |

Règles de rédaction : chaque théorème est précédé de ses hypothèses numérotées ; chaque hypothèse dit comment elle est testée (ou pourquoi elle ne l'est pas) ; aucune affirmation de convergence globale ; les preuves classiques sont citées avec la référence à vérifier, les autres sont données en annexe. Nouvelles figures liées : intervalle de couverture simulé (vérification numérique de l'énoncé 3), écart S_sel/S_test, taux de recoupement entre redémarrages, optima plantés retrouvés.

## 14. Ce qui peut être implémenté dans les prochaines heures (proposition, rien n'est lancé)

Critères : pas de calcul long, pas de lancement de HOI4, tests en quelques secondes ou minutes, chaque lot indépendant des autres, tout réversible.

| Ordre | Lot | Ce qui sera fait | Preuve que ça marche | Estimation |
|---|---|---|---|---|
| 0 | **V3-UI** | Module `hoi/progress.py`, `tools/status.py`, `tools/progress_dashboard.py` (§16) : étape, avancement, temps restant estimé | faux travail de 2 min suivi correctement, panne simulée alertée | 1 h 30 |
| 1 | **V3-0** | Réparer le rejeu de l'arbre v1 (empreinte stratégie + graine + version de moteur) ; test d'identité sur un chemin court | le chemin rejoué redonne la même trajectoire | 1 h 30 |
| 2 | **Module d'évaluation (V3-P1 protocole)** | Trois jeux de graines disjoints, graines communes, intervalle de Wilson, différence appariée, promotion par bornes (O1, O3) ; **sur données déjà calculées** | tests unitaires ; figure de couverture simulée (énoncé 3 du §13) | 1 h 30 |
| 3 | **V3-8 (noyau)** | Élimination successive + identification ε-bon + ensemble Ŝ ; **banc d'optima plantés** de petite taille (fonction simulée, pas Athena) ; relances indépendantes (L1) | l'optimum planté est retrouvé, courbes à tout instant tracées en moins de 5 min | 2 h |
| 4 | **V3-1 (début)** | Schéma SQLite et journal des changements ; import des runs existants (`output/`) | import sans perte, requête « meilleur run par ω » | 1 h 30 |
| 5 | **Papier** | Squelette LaTeX de la section « Cadre formel » (§13, énoncés 1 à 5) avec hypothèses numérotées ; pas de réécriture complète | compile sans erreur | 1 h |

Avec V3-UI (+1 h 30) : total ≈ **8 à 10 h**, et sans lui ≈ **7 à 8 h** de travail si tout s'enchaîne ; les lots 1 à 3 tiennent en ≈ **5 h**. Non retenu pour ces heures : registre des choix (V3-2), politiques à règles (V3-3), `athena_pilot` (V3-4), toute exécution en jeu, toute longue expérience.

Remarque : le lot 1 est la condition préalable de tout le reste, car sans rejeu identique les comparaisons de graines ne sont pas fiables.

## 15. Protocole d'audit en jeu : calibration du moteur (ajout du 8 décembre)

Pourquoi : tout le §13 (lemme de simulation, énoncé 7) suppose qu'on mesure δ_t = écart entre Athena et le jeu. Sans audits en jeu réguliers, δ_t est inconnu et les résultats d'Athena ne valent rien pour le joueur. Les audits ne sont donc pas une option de l'étape 2 : ils font partie de la boucle (boucle externe). Cela lève de fait la décision 1 du §10 (parties HOI4 lancées automatiquement, par nuit), sous réserve des modalités ci-dessous.

### 15.1 Ce qu'on compare
Pas seulement le résultat final : à chaque point de contrôle annuel (1937, 1938, …) on compare l'état Athena et l'état jeu pour la même politique compilée par `athena_pilot` : usines civiles / militaires / raffineries, production et stocks d'équipement, divisions et expérience, main-d'œuvre, dates de conquêtes et de capitulations, ravitaillement. Source : le mod de télémétrie existant (`tools/athena_telemetry_mod`, `tools/run_hoi4_telemetry.py`). Les écarts par variable et par année fondent la recalibration de ψ (et les formules à apprendre, V3-6). L'écart de résultat final sert à δ_t.

### 15.2 Trois niveaux d'audit (multi-fidélité)
| Niveau | Contenu | Coût | Déclencheur |
|---|---|---|---|
| A0 fumée | 1936 → 1937, 5 choix, journal de fidélité | ≤ 10 min | tout changement de moteur, d'interrupteur ou du registre ; avant tout A1/A2 |
| A1 sonde | 1 à 3 ans de jeu, une mécanique isolée (par exemple formule de production, ravitaillement) | 10 à 30 min | résidu A2 anormal ; nouveau choix « pilot-only » ; patch HOI4 |
| A2 campagne | 1936 → 1948 complète, politique compilée | ≈ 1 h 45 (9 min par année de jeu) | cadence ci-dessous |

### 15.3 Fréquence (règle adaptative, pas un chiffre fixe)
1. **Par événement :** A0 à chaque version de moteur ; A1 sur une mécanique modifiée ou ajoutée ; batterie complète A0+A1 sur patch HOI4.
2. **Périodique :** A2 sur l'incumbent à chaque changement d'incumbent, et au moins toutes les 5 générations de la boucle.
3. **Par incertitude :** parmi les K meilleures politiques d'Ŝ, on audite celles où (a) les ψ voisins (ensemble de ψ tirés dans l'incertitude) divergent le plus, ou (b) le gain prédit est le plus grand (une promotion n'est définitive qu'après A2).
4. **Adaptation :** on suit les résidus par un détecteur de dérive (CUSUM). Résidu stable sur M audits consécutifs → on espace (cadence ÷ 2) ; dépassement de seuil → on resserre (cadence × 2) et on déclenche la recalibration.
5. **Budget :** 20 à 30 % du temps machine total, dont au moins un A2 hors-échantillon par cycle. Une nuit de 7 h = ≈ 4 campagnes A2 (une seule instance du jeu à la fois, à confirmer sur ton poste).

### 15.4 Combien d'audits (statistique)
- Bruit du jeu : à mesurer d'abord (A2 répétée 3× sur la même politique et la même graine) ; sans σ_HOI4 on ne sait pas lire un écart.
- Avec une variable d'écart de taille d et un bruit σ, il faut n ≈ (z_{1−α/2} σ / d)² campagnes pour détecter un biais d ; la valeur de σ viendra de la mesure ci-dessus (on ne la suppose pas).
- Pour la corrélation de rang Athena/jeu : au moins 8 politiques distinctes auditées avant de lire un coefficient ; seuil d'alerte par défaut ρ_Spearman < 0,6 → quarantaine de la politique et de la région correspondante.
- Les politiques utilisées pour **ajuster** ψ ne servent pas à mesurer δ_t : on réserve un jeu d'audits hors-échantillon (même logique que S_sel / S_test).

### 15.5 Décisions déclenchées par un audit
| Résultat | Action |
|---|---|
| Écart dans la tolérance, ρ élevé | la politique est confirmée ; cadence ralentie |
| Écart sur une variable d'état (par exemple production) | recalibration de ψ sur tout D_t ; sonde A1 sur la mécanique |
| Écart persistant malgré ψ | la formule manque ou est fausse → micro-expérience (V3-6) |
| Politique excellente dans Athena et mauvaise en jeu | quarantaine (exploit du moteur) ; ajout à la liste des défauts connus |
| Exécution infidèle (le pilote n'a pas réalisé le choix) | correction du compilateur, pas de ψ |

### 15.6 Premier jalon d'étape 2, avant la boucle complète
Campagne de calibration initiale : 3 répétitions A2 de `lhd_021` (σ_HOI4) + 6 à 9 autres politiques variées (ρ) ≈ 10 à 12 campagnes ≈ 18 à 21 h de jeu, soit 3 à 4 nuits. Elle fixe δ_0, les tolérances, et la cadence de départ.

### 15.7 Points à confirmer avec toi
Nombre d'instances HOI4 possibles en parallèle sur ton poste, plages horaires autorisées (nuits ?), et accord explicite pour lancer le jeu automatiquement (le jeu ne tourne pas sur la machine en ligne).

## 16. Interface de suivi des exécutions (ajout du 8 décembre)

Objectif : à tout moment, voir **quelle étape** tourne, **où elle en est**, et **le temps restant estimé**, sans lire de logs. Obligatoire pour toute exécution de plus d'une minute (simulations, boucle, audits en jeu).

### 16.1 Principe
- Chaque exécuteur écrit un fichier d'état (`state/progress/<run_id>.json`, écriture atomique) via un petit module `hoi/progress.py` (gestionnaire de contexte). Aucun lien avec le moteur : il ne fait qu'écrire un état.
- Deux vues lisent ce fichier : `python tools/status.py` (tableau en terminal, rafraîchi) et `python tools/progress_dashboard.py` (page HTML locale `http://localhost:8765`, rafraîchie toutes les 2 s, ouvrable dans le volet navigateur de l'application).

### 16.2 Contenu affiché
| Champ | Exemple |
|---|---|
| Exécution et étape | « Boucle · génération 7/20 · phase 2 : 16 candidats × 6 graines » |
| Avancement | barre globale et barre de l'étape, éléments faits / total |
| Temps | écoulé, **restant estimé avec fourchette** (moyenne mobile des durées d'étapes ; l'incertitude est affichée), heure de fin prévue |
| Audit en jeu | date de jeu actuelle vs date cible (1936-01-01 → 1948-01-01), instance HOI4 vivante ou non, dernière ligne du journal de fidélité |
| Résultats provisoires | incumbent : J avec intervalle, écart S_sel / S_test, nombre d'audits restants avant décision |
| Ressources | cœurs utilisés, instance(s) du jeu |
| Santé | dernière activité (alerte si > N min sans progrès), erreurs, relances automatiques |
| Historique | durées de chaque étape déjà passée |

### 16.3 Calcul de l'estimation du temps restant
- Simulations : durée moyenne par run sur les 10 derniers (fenêtre glissante), × runs restants ; fourchette = écart-type de cette moyenne.
- Audit en jeu : progression = (date_jeu − date_début) / (date_fin − date_début), avec le débit réel mesuré par les 2 premières minutes (≈ 9 min par année de jeu, valeur de départ) ; l'instance doit rester en vie, sinon alerte.
- Boucle : somme des étapes restantes, chacune estimée avec les durées observées aux générations précédentes ; les audits A2 prévus par la cadence (§15.3) sont comptés à part.
- Toute estimation affiche sa base (« sur 10 runs, ± 2 min ») : pas de chiffre sans source.

### 16.4 Alertes
Fin de run, échec, absence de progrès, écart Athena/jeu au-delà de la tolérance (§15.5), dépassement du budget d'audits. Écrites dans l'interface et dans `state/progress/events.log`.

### 16.5 Intégration avec cette conversation
Pendant mes sessions, je tiens la liste de tâches à jour et j'annonce l'heure de fin estimée à chaque lancement (consigne déjà en vigueur) ; l'interface couvre les exécutions qui continuent quand je ne suis pas là (nuits, machine en ligne : même format, l'état est un simple fichier à rapatrier ou à lire à distance).

### 16.6 Critère d'acceptation et estimation
Un faux travail de 2 min (étapes factices) s'affiche correctement, l'estimation converge, une panne simulée déclenche l'alerte. Lot **V3-UI** ≈ 1 h 30, à faire avant tout autre lot qui lance quelque chose (il sert à tous les suivants).

## 17. Journal d'avancement (8 décembre)
- **V3-UI** fait : `hoi/progress.py`, `tools/status.py`, `tools/progress_dashboard.py`, 5 tests.
- **V3-0** : test de reprise identique (sérialisation + application du patch) **réussi** : l'état après reprise est identique à l'exécution continue (empreinte date + état du générateur aléatoire sur 2 mois). Le cache par nom de nœud est remplacé par une clé de contenu (`hoi/replay_identity.py`). **Reste ouvert :** la cause exacte de l'écart de rejeu de l'arbre v1 n'est pas établie ; les points de reprise datent d'une seule exécution (13:31–14:03), donc l'hypothèse « cache d'un tirage antérieur » est peu probable ; la piste suivante est un effet de ψ appliqué ou non en temps de guerre (la recherche tournait avec `psi_path=None`), à tester sur un scénario de guerre court (étape 2).
- **Module d'évaluation** fait : `hoi/evaluation.py` (graines disjointes, Wilson, appariement, promotion, malédiction du gagnant), 12 tests, figure `eval_protocol_checks.png`.
- **V3-8 noyau** fait : `hoi/racing.py` (élimination successive, ensemble ε-bon, CEM, redémarrages, banc d'optima plantés), figure `planted_bench_restarts.png`. **Limite mesurée :** sur un optimum étroit en dimension 6, le CEM échoue même avec 6 redémarrages ; en dimension 4 (largeur 0,25), un lancement seul réussit 1 fois sur 3 et 8 redémarrages 5 fois sur 6. La dimension du vrai problème impose donc des moyens plus forts (niches, archive de diversité, L2/L3) : à traiter au lot V3-3 / V3-5.
- **V3-1 (début)** fait : `hoi/experiment_db.py` (SQLite : politiques, runs avec version du moteur, audits, journal des changements) ; importeurs athena_v2 et arbre v1 ; base `state/athena.db` remplie (64 politiques, 79 runs, 1 changement). Rapport minimal : `experiment_db.report`.
- **Papier** : squelette `docs/paper_formal_framework.tex` (compile) : hypothèses A1–A2, propositions 1 à 7 avec preuves courtes, remarques sur les limites.
- **V3-2** fait : `hoi/choices.py` (62 fiches couvrant toutes les clés de `player.DEFAULT`, légalité avec contexte des fichiers du jeu, filtre par pays, interrupteurs de groupe, profils qui reproduisent exactement `compact_german_space` et `default_german_space`), 9 tests.
- **V3-3 (début)** fait : `hoi/rules.py` (règles « si observation, alors patch » en JSON, conditions fermées sur `view.snapshot`, `RuleDrivenPlayer`). Constat : `Player.update_strategy` ne revalide ni ne rebranche `choose_law`, `choose_research`, etc. (liées à la construction) : les patchs de règles passent par une re-validation complète et un rebranchement. Test moteur (3 mois de jeu) : un patch identique au départ ne perturbe pas la trajectoire ; un vrai patch la modifie. `Player.observe` n'est appelé que si une règle réactive existe : le déclencheur quotidien est posé sur `choose_construction`, `choose_production`, `scheduled_*`.
- **V3-5 (noyau)** fait : `hoi/loop.py` — cycle proposer (40/30/20/10) → évaluer (élimination successive, graines renouvelées) → promotion démontrée sur `S_sel` → archive par cases de comportement → réaction à la stagnation (bruit, reprise depuis l'archive) ; branché sur `Progress` et la base SQLite. Mesure sur le banc d'optima plantés (dim 4, largeur 0,25, 6 paysages, aucun réglage fin) : **5 paysages sur 6 en 25 cycles (≈ 5 800 évaluations)**, contre 1 sur 3 pour un CEM seul (≈ 3 800) et 5 sur 6 pour 8 redémarrages (≈ 30 000). Le paysage 1 échoue pour les deux méthodes. **Non démontré :** dimension 6 ou plus, bruit non binaire, vrai moteur. Tests : monotonie de l'incumbent, déterminisme, coût, journal de consultation de `S_test`.
- **Suivi : type d'exécution.** Chaque exécution déclare son type : `athena` (moteur Python), `hoi4` (en jeu, HOI4 réel), `mixte`, `bench` (banc mathématique sans moteur), `analyse`. Le type et un détail libre (graine, politique, version du moteur) s'affichent en étiquette colorée dans la page et en ligne `type` dans le terminal. La date affichée s'appelle « date de jeu HOI4 » ou « date simulée (moteur) » selon le type. L'a priori de ≈ 9 min par année ne s'applique qu'au jeu réel ; pour le moteur Athena le temps restant n'est affiché qu'après 20 s de mesure, car son débit dépend de la guerre (un 1936→1939 à vide ≈ 3 min par année simulée). **Référence d'équivalence produite** (`docs/engine_evolution/equivalence_baseline.json`, moteur 6611084f2446, graine 104729) : 31,5 s pour 5 mois de paix, 11,8 s pour 50 jours de guerre.
- **V3-4 (compilateur, sans lancement)** fait : `hoi/pilot.py` compile une stratégie vers un paquet `athena_pilot` (lois, ordre de focus, déclaration de guerre à l'URSS, raffineries), déclare ce qu'il ne compile pas (production, recherche, conseillers, doctrines : risque principal) et la fidélité attendue de chaque action (`exact` / `approx` avec la raison). Les noms d'effets et de déclencheurs sont vérifiés contre la documentation du jeu (`effects_documentation.md`, `triggers_documentation.md` de l'installation) ; le journal `ATHENAPILOT|date|id|executed` est analysé et la fidélité d'exécution se mesure à ± N jours. `tools/run_pilot_audit.py` enchaîne compilation, paquet, lancement et rapport, **mais ne lance HOI4 qu'avec `--confirm-launch`** (jamais lancé ici ; un `--dry-run` a été exécuté : 4 actions, 1 choix non compilé). Limites : la complétion des focus est instantanée (ignore durée et prérequis), les lois sont à cible statique, la province des raffineries est tirée au hasard. 7 tests.
- **Adaptateur boucle ↔ moteur Athena** (`hoi/athena_problem.py`) : un bras est un vecteur de [0,1]^d décodé par le registre en stratégie légale ; le score par défaut (usines totales à l'horizon) n'est qu'une mesure de **plomberie**, pas l'objectif ω (qui exige l'horizon complet, `optimise.score`). Tests avec un faux moteur ; test de fumée sur le vrai moteur (`tools/smoke_loop_engine.py`).
- **Convergence de la boucle (banc planté)** : `tools/plot_loop_convergence.py`, 6 paysages × 4 relances indépendantes, 25 cycles : **79 % des relances atteignent le pic** (paysages : 100 %, 50 %, 25 %, 100 %, 100 %, 100 %). Le recoupement des relances n'est calculé que parmi celles qui réussissent (critère faible, à durcir avant le papier) ; les paysages 1 et 2 restent difficiles.

## 18. Lexique (en langage simple)
| Terme | Sens |
|---|---|
| **Paysage** (ou banc d'essai) | Problème fabriqué dont je connais la meilleure réponse ; sert à tester la méthode avant HOI4. |
| **Pic planté / leurre** | Le meilleur choix caché dans le paysage / de faux bons choix qui piègent une recherche paresseuse. |
| **J** | Valeur d'une stratégie, de 0 à 1. Dans le vrai problème : probabilité d'atteindre les buts du joueur à temps. |
| **Graine** | Numéro qui fixe le hasard d'une partie ; la même graine rejoue la même partie. |
| **S_search / S_sel / S_test** | Trois jeux de graines : pour chercher, pour choisir, pour juger à la fin (jamais vu avant). |
| **Cycle** | Un tour de la boucle : proposer, tester, garder la meilleure seulement si le gain est démontré. |
| **Incumbent** | La meilleure stratégie gardée à cet instant. |
| **Relance** | Nouveau lancement complet de la recherche, de zéro, avec un autre hasard. |
| **Recoupement** | Les relances réussies retrouvent-elles la même réponse ? |
| **Ensemble quasi-optimal (S\*)** | Toutes les stratégies dont on ne peut pas dire qu'elles sont moins bonnes que la meilleure. |
| **Audit en jeu** | Faire jouer une stratégie dans HOI4 réel pour vérifier que le simulateur Athena a raison. |
| **Fidélité d'exécution** | Part des décisions prévues que le jeu a réellement exécutées à la bonne date. |
| **ψ (psi)** | Les 6 réglages du simulateur qu'on ajuste pour le rapprocher du jeu. |
- **V3-7 (début)** fait : `hoi/patchdiff.py` — instantané des fichiers du jeu (empreintes), différence entre deux versions, index « module du moteur → dossiers du jeu lus » **extrait du code** (19 modules, 41 chemins), rapport d'impact (modules concernés, fichiers modifiés que personne ne lit). 5 tests. Pas encore fait : sondes de non-régression en jeu et injection des notes de patch.
- **V3-6 (début)** fait : `hoi/formula_fit.py` — régression parcimonieuse (STLSQ) sur bibliothèque de termes, formule lisible, erreur hors échantillon, **refus de conclure** si elle est trop grande. Sur données synthétiques : retrouve `3a + 0,5ab` et `2 + 1,5 log x`, refuse une fonction hors bibliothèque. Pas encore branché sur des mesures réelles du jeu (exigent des parties).
- **Bilan d'attribution (§7)** fait : `hoi/attribution.py` — ablation par groupe de choix (différence appariée, correction de Bonferroni) et valeurs de Shapley approchées (ordres d'ajout aléatoires depuis la stratégie de base) ; sur un score jouet avec synergie connue, l'ablation donne 0,3 / 0,2 et Shapley répartit la synergie (0,25 / 0,15), somme exacte du gain total. Pas encore branché sur le vrai moteur (coût : (K+1) × graines parties pour l'ablation).
- **V3-3 (recherche de structure)** fait : `hoi/rule_search.py` — mutations légales d'un livre de règles (ajouter, supprimer, seuil, patch, condition), sélection (1+λ), promotion seulement si le gain pénalisé par la complexité est démontré sur `S_sel`. Sur un problème jouet à règle cachée (« tension > 0,5 → stratégie précoce »), retrouve la règle avec un livre minimal. Pas encore branché sur le moteur (chaque évaluation = une partie).
- **Suivi : la barre dépend du temps écoulé** (demande de l'utilisateur) : avancement = écoulé / (écoulé + restant estimé). Sans estimation de durée (début d'étape), repli sur la part d'éléments faits, et la base de la barre est affichée à côté. Le champ `item_fraction` garde la part d'éléments pour mémoire.
- **Test de fumée de la boucle sur le moteur Athena** (horizon 1936-02-15, 2 cycles, 22 parties, 4 min 12 s) : la chaîne complète fonctionne (registre → stratégie légale → moteur → score → promotion → archive → base SQLite, suivi en direct). Aucune promotion en 2 cycles : le score de plomberie (usines totales à 6 semaines) varie trop peu entre stratégies pour qu'un gain soit démontrable, ce qui est le comportement attendu. **Ce n'est pas un résultat scientifique** : horizon trop court, score sans lien avec ω.
- **Objectif ω** fait : `hoi/objective.py` — pays joué, buts ordonnés ou non (ensembles de pays à faire capituler avec crédit), échéance, survie exigée, départages lexicographiques. Vecteur de faits `y` calculé depuis un résultat de partie ; `J_hat` (Wilson) et clé de classement. Les mêmes parties servent plusieurs ω (testé : J = 1/3 pour l'objectif complet, 1 pour « France seule »). Aucun « GER » codé en dur (test avec le joueur FRA). 7 tests. Pas encore branché sur `optimise.score` (à remplacer au moment des vraies expériences).
- **Portes ouvertes (§6) : les trois tests existent.** (1) `hoi/adversary.py` : interface `Adversary` avec deux implémentations (`NativeAdversary`, `PassiveAdversary` : aucun focus, aucune guerre), exécutées dans un monde **non historique** (6 semaines de jeu simulé) ; (2) le registre se charge pour la France (`choices.for_country("FRA")`, ses choix propres à l'Allemagne en sont absents) ; (3) l'objectif ω s'évalue pour un joueur FRA sans « GER » codé en dur. Aucun contenu implémenté pour ces modes : seulement les points d'entrée testés. Adversaires humains : même interface, travail à part.
- **V3-8 (critères de convergence)** fait : `hoi/convergence.py` — plateau (aucune promotion sur les K derniers cycles), accord entre relances indépendantes (différences appariées sur graines fraîches, Bonferroni sur les paires, effet minimal toléré) et recoupement des niches. Sur le banc planté : le critère **passe** quand les 4 relances atteignent le pic (paysage 0) et **échoue** quand elles divergent (paysage 2 : 1 sur 4), c'est-à-dire qu'il détecte bien la non-convergence.
- **Version du moteur** : `engine_version()` exclut désormais l'outillage (`NON_ENGINE` : suivi, évaluation, boucle, base, objectif, compilateur, etc.), sinon chaque nouveau module aurait changé la « version du moteur » sans changer aucune trajectoire. Les empreintes d'état de la référence d'équivalence restent valides. Rapport automatique en Markdown : `docs/BILAN.md` (`experiment_db.report_markdown`).
- **V3-P1 / V3-P2 (performance) : mesuré, volontairement non fait.** Profil de 50 jours de guerre (1939-09 → 10, 49,5 s sous profileur, 20,9 s sans) : `war.day` 30 s, `script.check` 9,6 s (596 000 appels), `war.stats` 6,5 s (396 000 appels, dont 3,3 s pour recalculer la clé de cache `obsolete` à chaque appel), `supply.reach` 3,5 s. Chaque cache plausible pèse 5 à 7 % : le « 1,3 à 1,6× » annoncé au §8 n'est **pas** étayé ; réalistiquement 1,1 à 1,2× pour plusieurs jours de travail et un risque d'invalidation de cache (la clé `obsolete` ne se contrôle pas par `len(variants)` seul). Décision : ne pas optimiser avant d'avoir une expérience réelle bloquée par le coût ; la référence d'équivalence (`tools/equivalence_suite.py`) est prête pour le moment où il le faudra.
- **Arbre de comportement extrait** (`hoi/behavior.py`) : arbre de décision peu profond sur « état observé → patch choisi », feuilles converties en règles légales, fidélité rapportée. Sur données synthétiques à structure connue : fidélité > 0,97 avec profondeur 3 et seuil `tension > 0,6` retrouvé ; sur du bruit sans structure : fidélité < 0,6 (il ne fabrique pas de règles). Pas encore appliqué à de vraies parties.
- **V3-3 acceptation validée** : sur lhd_021 (1936→1937, graine 104729), la politique pilotée par règles avec liste vide et avec une règle « noop » (déclenchée le 1936-03-01) donne exactement la même empreinte d'état que le joueur de référence (9891aa35…). Les règles n'altèrent donc pas le moteur quand elles ne font rien.
- **Tests visibles dans le suivi** : `tests/conftest.py` publie chaque lancement de pytest comme une exécution de type « Tests automatiques » (une étape par fichier, barre au fil des tests, alerte sur chaque échec). Coupe-circuit : `ATHENA_NO_PROGRESS=1`.
- **Suite complète de tests** : 6 échecs, tous antérieurs à l'étape 1 (reproduits 20 commits plus tôt) et tous liés aux sujets/suzerains (`autonomy_puppet` : part de main-d'œuvre à 0) ou à l'approvisionnement aérien/camions. Aucun test des modules V3 n'échoue. À corriger dans un lot dédié (« dette moteur ») : l'échec sujets est un vrai défaut de fidélité au jeu, pas du bruit.
- **Dette moteur : sujets corrigée.** Cause des 4 échecs : `World.subjects()` mettait ses liens suzerain→sujets en cache avec la clé (date, nombre de pays), et `set_overlord` / capitulation ne l'invalidaient pas. Un lien créé ou rompu dans la même journée n'était donc pas vu (main-d'œuvre et ressources du satellite à 0, troupes non commandées). Correctif : invalidation explicite du cache dans `world.set_overlord`, dans la suppression d'un pays et dans `peace`. **Effet attendu** : les résultats du moteur changent légèrement pour les parties avec satellites (la version du moteur change, donc le cache de checkpoints est invalidé). Reste ouvert : `test_..._peace_handles_defeated_faction` appelle `_peace` directement alors que le hook de faction vaincue se trouve dans la capitulation ; test et moteur divergent depuis le premier commit, à trancher (règle du jeu : les membres d'une faction continuent le combat).
- **V3-0 : cause du désaccord de rejeu TROUVÉE et corrigée.** Ce n'était pas ψ None contre ψ0 (les deux donnent exactement le même résultat : `calibration.get` renvoie 1,0 dans les deux cas, vérifié). La cause : le combat (`hoi/combat.py`, numba) tire ses nombres aléatoires dans un générateur interne à numba, amorcé une seule fois à la création du monde et **absent du checkpoint**. Après une reprise, ou même pour deux copies identiques du même monde lancées dans le même processus, les pertes divergeaient dès le 1er jour de guerre (≈ 20 hommes d'écart par pays). Correctif : un flux `random.Random` appartenant au théâtre (donc sauvegardé), qui réamorce numba avant chaque combat. Vérification sur un checkpoint de guerre (1941-06-01, 114 guerres, 15 jours) : continu = continu bis = reprise = ψ0, empreinte identique (`tools/check_wartime_replay.py`, test `test_wartime_replay_is_deterministic_and_resumable`). **Conséquence** : tout résultat de guerre produit avant ce correctif n'était pas reproductible ; la version du moteur change, les checkpoints existants se rechargent mais les nouveaux tirages diffèrent. À rejouer avant toute conclusion.
- **Objectif ω → score** : `objective.omega_score(ω)` donne à l'optimiseur un `score_fn` lisse dans [0,1] (buts atteints, bonus d'avance, 0 si mort), branchable sur `AthenaProblem`. Le classement final reste sur J, pas sur ce proxy.
- **Critère de convergence durci.** Avant : « aucune paire de relances significativement différente » ; avec peu de graines l'intervalle est large, donc on réussissait sans rien prouver. Maintenant `converged` exige l'**équivalence** (tout l'IC de chaque paire dans ±marge, correction de Bonferroni), ≥ 3 relances, un plateau et un recouvrement de niches ; les paires non tranchées sont listées (`underpowered_pairs`). Effet mesuré : paysage 0 (4 relances au pic) ne converge plus avec 200 graines à marge 0,05 — 3 paires sous-puissantes ; il faut ≈ 1 000 graines (`convergence.seeds_needed(0,3 ; 0,05 ; 6 paires)`, avec écart-type des différences supposé 0,3) ou une marge de 0,10 (≈ 250). Paysage 2 (1 relance sur 4 au pic) : désaccord détecté, comme avant. À budgéter dans les futures expériences : prouver la convergence coûte plus que la constater.
- **Dette moteur : ravitaillement aérien et faction vaincue.** (1) Le cache de ravitaillement (`war.supply_all`) mémorisait les ratios *après* livraison aérienne, sans les avions de transport dans sa signature : le jour suivant, les livraisons étaient rejouées gratuitement (pas de carburant brûlé) et un changement de flotte n'avait aucun effet. Correctif : le cache ne garde que le résultat terrestre ; `_air_resupply` s'applique chaque jour. Limite connue : le nombre de camions n'est pas dans la signature du cache (résultat terrestre légèrement périmé tant que la carte et la demande ne changent pas). (2) Test de faction vaincue réécrit sur le vrai chemin (`Theatre.capitulate`) : le moteur était correct, le test ne l'était pas. Effet : la version du moteur change de nouveau.
- **Convergence** : voir ligne précédente. Prochain : dépréciation V3-9, revue de fin d'étape 1.
- **V3-9** : `hoi.continuous_tree` émet un `DeprecationWarning` (rien de supprimé). **Revue de fin d'étape 1** rédigée : `docs/REVUE_ETAPE1.md` (3 décisions à toi : §10, autorisation de lancer HOI4 + modalités, marge d'équivalence).
- **Validation de l'utilisateur (8 décembre) : « je valide tout », exécution autonome de tout le plan.** Décisions §10 : 1 à 6 validées, y compris le lancement automatique de HOI4 en `-hands_off` par la boucle (confirmation écrite pour `--confirm-launch`). Non précisés, défauts retenus : **une seule instance HOI4 à la fois**, toutes plages horaires, marge d'équivalence **0,10 en recherche / 0,05 pour une conclusion finale**.
- **Camions dans le cache de ravitaillement** : la signature contient maintenant la tranche de 50 camions (`war.supply_all`). **Suite complète : 0 échec** (tous les tests passent, y compris ceux qui échouaient avant l'étape 1). `tools/run_pilot_audit.py` et `run_hoi4_telemetry.py` lisent maintenant un `dlc_load.json` avec BOM (le premier lancement avait échoué avant de toucher au fichier, l'original est intact).
- **Audit A0 lancé en jeu** (1936→1937, 6 actions : 4 raffineries et 2 focus), instance unique, moteur 4f194dc13775.
- **A0 en jeu (1936→1937) : fidélité d'exécution 1,00** (6 actions sur 6 exécutées à la date prévue, ±7 jours). Premier audit réel ; il ne mesure pas encore l'écart d'état Athena/jeu (A1/A2).
- **Journaux du jeu (rapports que tu reçois)** : `logs/error.log` d'un lancement = 62 lignes, **aucun plantage** (`crashes/` : dernier dossier du 2 décembre, avant ces lancements). Presque tout vient du jeu de base ou de ses DLC (entités graphiques manquantes, sons dupliqués, `IRQ_kamil_shabib`, icône du Hs 123, MIO chilien) et de mods du Workshop installés (`ugc_*`) ; aucune ne vient de nos paquets. Une seule venait de nous : `supported_version="1.*"` invalide dans `athena_pilot.mod` et `athena_telemetry.mod` → corrigé en `1.20.*` (version du jeu 1.20.1). « incorrect checksum for DLC » : à toi de voir si un DLC est incomplet (réparer les fichiers dans Steam).
- **Mode spectateur** : aucune option de ligne de commande ni effet de mod documenté ; seule la commande console `observe` existe, qu'on ne peut pas passer sans simuler des frappes dans la fenêtre. Ouvert. Le lancement se fait désormais fenêtre réduite sans prendre le focus, `-nosound`.
- **Rejeu des résultats de guerre** : la base d'expériences contenait 81 parties, toutes de version de moteur « inconnue ». Les 61 d'horizon ≥ 1939 sont maintenant marquées `pre-fix-unreproducible` (correction du combat consignée dans `changes`). Elles ne servent plus de preuve ; le rejeu complet (jusqu'à 1944, ≈ 25 min de moteur chacune) se fera sur la machine à nombreux cœurs de l'étape 2, pas maintenant.
- **Bruit de HOI4** : 3 lancements identiques de l'audit A0 (même politique) en cours, `tools/compare_game_logs.py` donnera l'écart-type de chaque variable de télémétrie.
- **INCIDENT du 8 décembre 18:58 : plantage du jeu en boucle de relances.** Rapport `crashes/hoi4_20261208_185819` : `EXCEPTION_ACCESS_VIOLATION` pendant le chargement (avant `1936.01.01`), pile dans les rappels de `steam_api64.dll`, 1 min après la fin de l'instance précédente ; `--start_speed=""` dans les arguments enregistrés. Cause exacte non établie (candidats : relance immédiate d'une instance après une autre pendant que Steam libère la précédente ; lancement fenêtre réduite). Mon erreur : j'ai enchaîné 3 lancements sans garde-fou, et un arrêt de ma tâche a laissé `dlc_load.json` modifié (restauré à la main). **Mesures** : (1) verrou `output/NO_GAME_LAUNCH` posé : plus aucun lancement tant que tu ne l'as pas supprimé ; (2) `tools/game_guard.py` : refuse si le verrou existe, si hoi4.exe tourne, ou si un plantage date de moins d'une heure ; sauvegarde et restauration automatique de `dlc_load.json` ; un plantage pose le verrou et n'est jamais retenté ; (3) mods Athena retirés de `Documents/.../mod`. **Plus aucune simulation en jeu avant ton accord** ; le bruit de HOI4 (σ) reste à mesurer.
- **Bruit du jeu, estimé sans relancer HOI4** (`tools/game_noise_from_logs.py`) sur les deux parties 1936→1942 déjà enregistrées (`output/hoi4_telemetry_1936_1943_run1/2.log`, Allemagne, n = 2, donc ordre de grandeur seulement). Écart relatif entre les deux parties : **à 1 an** usines civiles 2 %, militaires 0 %, divisions 6 %, main-d'œuvre 1,6 % ; **à 3 ans** divisions 9 %, main-d'œuvre 29 %, pétrole 12 % ; **fin 1942** nombre d'États 30 %, pertes 8 %. Le jeu est donc déjà chaotique à l'échelle de 3 ans : un seul audit A2 ne tranche rien, il faut comparer des distributions. Réserve : je suppose les deux parties de configuration identique (non vérifié).
- **Première mesure de δ (écart Athena/jeu) à 1 an**, sans jeu : au 1er janv. 1937, jeu (2 parties, IA) usines civiles 49–50, militaires 30, divisions 47–50 ; Athena (4 raffineries, 4 graines, résultat identique à chaque graine en paix) civiles **45**, militaires **28**, divisions 47. Athena sous-estime les usines civiles d'environ 10 % et les militaires d'environ 7 %, soit **plusieurs fois le bruit du jeu à 1 an (2 %)** : biais réel, pas du bruit. Réserve : la politique des parties de jeu est celle de l'IA native, pas celle d'Athena (écart de politique non nul). Piste : calibrer `industry_speed_scale` (ψ) sur cet écart. Athena est déterministe entre graines en paix : sa variance est nulle avant la guerre, donc le bruit à comparer est surtout celui du jeu.
- **Balayage `industry_speed_scale`** (1,0 à 2,0, `tools/psi_industry_scan.py`, sans jeu) : usines civiles à 1937-01-01 = 45 pour **toutes** les valeurs (militaires 28, docks 10 = jeu, divisions 48). Le paramètre ψ n'est donc **pas** le levier du biais de 4 à 5 usines civiles ; la cause est ailleurs (règle de construction, état initial ou politique de l'IA : à chercher par A1 ou par lecture des règles). Aucune recalibration de ψ justifiée à ce stade.
- **Retour en arrière sur le lancement du jeu** (remarque de l'utilisateur : l'auditeur marchait avant, silencieusement) : retrait de la fenêtre réduite (`STARTUPINFO`) et de `supported_version="1.20.*"`, deux changements que j'avais ajoutés à la chaîne de lancement juste avant les plantages. Les lancements précédant ces changements (A0, 7 min) ont tous réussi ; le premier plantage est le premier lancement chaîné après eux. Restent : le verrou, `game_guard.py` (aucun effet sur le jeu), la lecture du `dlc_load.json` avec BOM. Verrou toujours posé : aucun lancement sans ton accord.
- **CORRECTION de la ligne « premier δ » ci-dessus : le biais civil n'existe pas.** Cause trouvée (`tools/civ_bias_probe.py`) : j'avais comparé le jeu (IA native, sans raffineries) à Athena **avec** 4 raffineries, qui occupent des capacités de construction. Athena en IA pure : usines civiles **51** au 1937-01 (jeu : 49–50, bruit du jeu 2 %), soit +1 à +2 %, dans le bruit ; avec 4 raffineries : 45, ce qui est l'effet de la politique, pas une erreur du moteur. Reste un vrai écart : usines **militaires** 28 contre 30 dans le jeu (+2 en octobre 1936, probablement un focus ou une règle d'IA absents d'Athena) : à examiner. Docks (10) et divisions (47–48 contre 47–50) concordent. Leçon : comparer à politique égale avant de parler de biais ; je l'avais conclu trop vite.
- **Usines militaires 28 contre 30 : cause de modélisation, pas une erreur de calcul.** L'IA native du jeu construit en 1936 environ 14 usines civiles et 2 militaires (≈ 1 militaire pour 7 civiles) ; l'IA d'Athena ne construit que des civiles jusqu'à `civ_until` (1937-07-01 par défaut, `ai.choose_construction`). Conséquence plus grave pour l'étape 2 : `athena_pilot` ne compile pas l'ordre de construction (`civ_until`, cibles de bâtiments) ; en jeu c'est l'IA native qui construit, donc les audits comparent une politique Athena à une exécution que le jeu décide lui-même (risque n° 1 du §11). Pistes : compiler la construction par effets (`add_building_construction`, comme les raffineries) ou ajouter au registre un choix « part militaire de l'IA ».
- **Référence de guerre du jeu** (IA native, 2 parties, Allemagne) : États 24 en 1938-01, 33 en 1939-01, 45 en 1940-01, 70–77 en 1940-07 ; la France capitule en 1940-06 dans les deux parties ; Pologne, URSS et Angleterre ne capitulent pas avant 1943. Comparaison avec Athena en cours (`tools/war_timing_probe.py`).
- **Test de lancement demandé par l'utilisateur (8 décembre, après l'incident)** : un seul lancement, réglages d'origine (fenêtre normale, `-hands_off -start_speed=4 -debug -nolauncher -nosound`), 1936-01-01 → 1936-02-01, ~1 min : **réussi**, fidélité d'exécution 1,00, aucun nouveau dossier `crashes/`, `hoi4.exe` fermé, `dlc_load.json` restauré. Cela écarte une panne du mod ; cela **ne tranche pas** la cause du plantage de 18:58 (fenêtre réduite et relance immédiate restent les suspects). Option ajoutée : `--user-approved-after-crash` (le garde-fou refusait un lancement < 1 h après un plantage). Verrou reposé.
- **Verrou `NO_GAME_LAUNCH` levé par l'utilisateur (8 décembre).** Règles maintenues : une seule instance, aucune relance automatique après un plantage (le verrou se repose seul), au moins 10 minutes entre deux lancements, fenêtre normale (pas de mode réduit), tout lancement visible dans le suivi.
- **Dates de guerre d'Athena (IA pure, graine 104729, jusqu'en 1941-01)** : Pologne 1939-10-03, Luxembourg 1939-11-13, Pays-Bas 1939-12-09, Belgique 1939-12-17, **France 1940-02-11** ; usines civiles 172, militaires 304, 233 divisions, 155 000 pertes allemandes à 1940-12. Jeu (2 parties, IA native) : **France 1940-06** dans les deux, États allemands 45 (1940-01) puis 70–77 (1940-07). Athena conquiert donc la France environ 4 mois trop tôt (une seule graine, à confirmer sur 10 graines : niveau 3 du papier). Mesure d'entrée pour `PLAN_V5_METHODOLOGIE.md`.
- **Papier : correction temporaire (8 décembre).** `docs/paper_outline.tex` : bandeau de correction (combat non reproductible avant le 8 décembre ; objectif à six piliers remplacé par J(θ;ω) ; bruit du jeu n = 2) et section 1 « Preliminaries » qui énonce, **avant usage**, notations, définitions, propriétés et techniques, chacune avec sa référence. Références ajoutées et vérifiées par recherche (existence, volume, pages) : Wilson 1927, Dunn 1961, Schuirmann 1987, Spearman 1904, Page 1954, Powell 1964, Kaelbling et al. 1998, Even-Dar et al. 2006, Mason et al. 2020, Jamieson et Talwalkar 2016, Smith et Winkler 2006 (avec erratum de leur Figure 3), Kearns et Singh 2002, Rockafellar et Uryasev 2000. **Six points marqués « to verify » en rouge** : énoncé exact du lemme de simulation (Kearns–Singh), formule de complexité (Even-Dar), correspondance avec l'élimination successive (Jamieson–Talwalkar), pages/volume de Rockafellar–Uryasev (sources divergentes), erratum de Smith–Winkler. L'inégalité de simulation est **démontrée** dans le texte (3 lignes), l'hypothèse |J_H − J_A| ≤ δ sur tout l'ensemble est déclarée non établie. Sauvegarde de l'ancien papier : `docs/paper_outline.before_correction.tex`. Reste à faire : réécrire les sections suivantes avec le moteur reproductible (après les étapes de PLAN_V6).

- **N0 / G1 (2026-12-08)** — niveau 0, 7 puissances, 1936-01-01, `tools/level0_check.py` (Athena seed 1 vs journal jeu `hoi4_telemetry_1936_1943_run1.log`). Défaut réel trouvé et corrigé : Athena ne chargeait pas la flotte initiale (`forces.load_oob` ignorait `fleet/task_force/ship`) ; après correction, navires exacts pour les 7 pays (38/239/135/154/194/85/230). `free_civ` retiré du critère : le jeu donne un instantané 12:00 après allocation (ENG 17), Athena `eco["free"]` une capacité (ENG 33) — définitions non comparables ; GER 20/19. Écarts restants (6 compteurs ≥1 %) : ENG civ 32 vs 30 (+2), mil 14 vs 15 (−1) ; FRA civ 35 vs 33 (+2) ; JAP civ 26 vs 24, mil 17 vs 16, dock 15 vs 14 ; USA civ 129 vs 128 (0,8 %). Compteurs exacts : tout le reste (GER, SOV, ITA entiers). G1 : NON atteint (6 écarts structurels, tous à l'état initial ⇒ origine probable : effets de démarrage/bâtiments par `history/states` vs jeu) → candidat N2.

- **Z3 (2026-12-08)** — bruit propre d'Athena σ_A, GER, IA pure, 10 graines, moteur 3cfb2bd0ee51 (`output/z3/summary.txt`). Écart-type/moyenne : 1937-01 civ 0,8 %, mil 0 %, div 0 % ; 1939-01 civ 9,3 %, mil 7,9 %, div 1,1 % ; 1940-01 civ 21,9 %, mil 22,1 %, div 2,6 %, pertes allemandes 50,7 %. POL capitulée par GER 10/10 (1939-07-20 → 1939-12-19), FRA 10/10 (1939-10-25 → 1940-05-13). Conséquence : σ_A est déjà ≈9 % en 1939 ; tout écart Athena–jeu inférieur à cette valeur n'est pas attribuable à un défaut (Déf. « bruit intrinsèque » du papier). Z2 (σ_H, jeu) reste à mesurer pour comparer.

- **N2 diagnostic (2026-12-08)** — origine des 6 écarts du niveau 0. Fait : tous les pays en écart (ENG, FRA, JAP, USA) possèdent des états **non-core** avec usines (ENG 8 civ, FRA 6, JAP 4 civ/3 mil/1 dock, USA 1) ; les pays sans état non-core à usines (GER, SOV, ITA) sont exacts. Écart Athena−jeu : ENG civ +2, FRA civ +2, JAP civ +2/mil +1/dock +1, USA civ +1 ; ENG mil −1 (jeu supérieur) n'entre pas dans cette hypothèse. Hypothèse H_nc (NON démontrée) : le jeu ne compte pas une partie des usines des états non-core. Aucune règle simple (slots, catégorie, contrôleur) ne sépare les états perdus des autres avec les données disponibles ; la sauvegarde GER_1936_01_01_12.hoi4 est binaire (v1.19.2), non lisible. Réparation impossible sans donnée par état du jeu → lot suivant : ajouter au mod de télémétrie un dump par état (propriétaire, bâtiments) et le lire sur UNE seule exécution du jeu (règles du verrou). Impasse écrite pour G1.
- **N1 provisoire, GER (2026-12-08)** — Athena Z3 (10 graines) vs jeu (2 campagnes, IA historique ; politiques non appariées donc comparaison indicative). Usines civ : 1937-01 50,8±0,4 vs 49/50 ; 1938-01 63,5±0,7 vs 62/65 ; 1939-01 84,7±7,8 vs 88/89 ; 1939-08 105,7±11,8 vs 99/103. Usines mil : 28,0 vs 30/30 ; 37,8±0,4 vs 39/39 ; 71,3±5,6 vs 70/69 ; 118,2±8,1 vs 86/85 (+37 %, hors σ_A≈7 %). Écart net seulement sur les usines militaires à l'été 1939 (politique de production d'Athena ≠ jeu ?). Niveau 1 : civ dans 5 % jusqu'en 1939-01, mil non validé à 1939-08.

- **N2 — dump par état du jeu (2026-12-08, une exécution, `output/hoi4_states_1936.log`, `tools/state_dump_check.py`)** : au 1936-01-01, les bâtiments de chaque état possédé par ENG/FRA/JAP/USA/GER sont **identiques** entre Athena et le jeu (aucun écart d'état hors saturation du seuil de mon dump). L'écart des compteurs vient donc de la **définition du compteur du jeu**, pas de l'état initial. Faits : les usines manquantes correspondent exactement aux états dont le core est KOR (JAP : civ 2 = états 527+1031, mil 1 = 525, dock 1 = 1030), VIN (FRA : civ 2 = états 671+1066), PUE (USA : civ 1 = 686) et, pour ENG, EGY (civ 2 = 447+907) ou CAN+MAL (331+1021) — deux explications possibles ; ENG mil −1 reste inexpliqué. Règle générale inconnue : TUN/MOR/CAM/CMR/SRL/KEN/SUD/NGA ne sont pas retirés alors que leurs fichiers pays existent aussi. Pas de correctif ad hoc (interdit : jamais absorber dans un multiplicateur sans règle). Impasse G1 maintenue, écart borné : ≤2 usines civiles par pays (<8 %), traité comme discrepancy structurelle documentée.
- **Lancement fantôme (2026-12-08)** : l'utilisateur veut le jeu invisible (comme lors des tests de la veille). `game_guard.hide_game_windows(pid)` cache (SW_HIDE) toute fenêtre du processus, donc aussi le bouton de barre des tâches ; appelé par `run_hoi4_telemetry.py` et `run_pilot_audit.py`. Non encore vérifié en conditions réelles.

- **Formalisation des paramètres (2026-12-08, sur demande : « 6 paramètres pour Athena c'est peu »)** : papier §4 « Parameter spaces » : (a) registre de paramètres moteur (toute constante numérique des fichiers du jeu est candidate ; échelle ψ_j = v_j/v_j⁰, ψ₀ = 1) avec sensibilité, identifiabilité (Prop.), calibration pénalisée (unicité), calibration emboîtée monotone, procédure d'expansion du modèle (réparer le code d'abord ; sinon criblage de Morris ; accepter seulement si la perte hors-ajustement baisse de plus que σ_H) et incertitude de calibration (Seber & Wild) ; (b) schéma de décision extrait des données du jeu (focus, décisions, lois, lignes de production, templates, recherche, doctrines, diplomatie ; produit dépendant), nouveauté d'une politique par rapport à l'historique, espaces emboîtés par dégel de créneaux ; (c) procédure bi-niveau et garantie. État du code : seuls 6 paramètres ψ sont implémentés ; le registre étendu est à implémenter (non fait). Aucun essai numérique lancé (consigne utilisateur). L'arbre à rollouts (`hoi/rollout_tree.py`, `tools/tree_vs_flat.py`) est écrit, non évalué.

- **Cadre à croissance adaptative (2026-12-08)** : papier §4.3. Deux espaces emboîtés qui croissent seulement sur test : moteur (registre ψ, réparer le code d'abord, puis ajouter des paramètres, accepté seulement si la perte sur audits NON utilisés à l'ajustement baisse de plus que σ_H) et stratégie (dégel de groupes de créneaux, seulement si le moteur est validé pour leurs mécaniques ; accepté seulement si la borne basse de l'écart apparié à niveau 1−α/m est positive). Stagnation = équivalence (TOST) du meilleur sur r itérations + restarts équivalents. Garanties démontrées : terminaison, valeur monotone, erreur globale ≤ α (Bonferroni). Références : tamis (Chen 2007), élargissement progressif (Chaslot 2008), Hyperband (Li 2018). Non implémenté ; aucun essai numérique.
