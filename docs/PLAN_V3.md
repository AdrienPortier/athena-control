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
