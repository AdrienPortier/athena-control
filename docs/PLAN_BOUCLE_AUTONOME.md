# Plan — refonte du framework : une boucle d'amélioration autonome

> 2026-12-08. **Plan uniquement : rien n'est implémenté.** Remplace `docs/PROCEDURE_ARBRE_ROBUSTE.md` et prolonge
> `docs/CRITIQUE_ARBRE_ET_METHODE.md`. Les durées « mesurées » viennent de ce PC (6 cœurs physiques) ; les autres sont des estimations.

---

## 0. En bref

Aujourd'hui, la direction de la recherche vient de toi. Tu regardes des graphiques, tu interprètes, tu dis où aller. Les poids de
l'objectif, les niches du beam et les dates de coupe sont aussi des choix humains. Le plan remplace cela par **une boucle qui décide
seule où chercher, quoi vérifier dans HOI4 et quoi corriger dans le moteur**, selon des règles écrites à l'avance. Tu n'interviens que
sur des « cartes de décision » (changement d'objectif, ajout d'une famille de choix, validation d'un exploit).

La boucle tourne à quatre cadences :

| Cadence | Ce qu'elle fait | Coût | Fréquence |
|---|---|---|---|
| **Rapide** (minutes) | propose et évalue des stratégies dans Athena (course sur les graines) | ~8 runs/h sur 6 cœurs | en continu |
| **Moyenne** (heures) | met à jour le modèle du moteur avec les nouvelles données HOI4 (calibration, formules apprises) | quelques minutes CPU | à chaque nouvelle donnée de jeu |
| **Lente** (nuit) | joue dans le vrai HOI4 les stratégies choisies automatiquement et compare | ~1 h 45 par campagne 1936→1948 | chaque nuit |
| **Événement** | nouvelle version d'HOI4 : diff des fichiers, notes de patch, suite de sondes de non-régression | une nuit | à chaque patch |

Sept composants, dont une bonne partie existe déjà dans le dépôt (§3). Le travail neuf le plus important et le plus risqué est le
**compilateur de politique vers HOI4** : un mod généré qui fait exécuter *notre* stratégie par le vrai jeu (§3.C).

---

## 1. Pourquoi le framework actuel est pénible (et pourquoi ce n'est pas un problème de réglage)

| Symptôme | Cause | Où c'est dans le code |
|---|---|---|
| Tu dois tracer et interpréter pour donner la direction | Aucune règle n'écrit « quoi tester ensuite » : chaque campagne (V1, V2-A, V2-B, V2-C, arbre) a été conçue à la main après lecture de la précédente | `athena_v2.py`, `continuous_tree.py`, `PROCEDURE_ARBRE_ROBUSTE.md` |
| L'objectif reflète ton interprétation | Z̄ = 0,10 C_tree + 0,45 C_maj + … + 0,15 Q, avec 15 poids choisis à la main, alors que ton objectif réel est « UK et URSS capitulent avant 1948 » | `athena_v2.victorious_peace_outcome` |
| L'espace de choix est figé | Les 42 paramètres sont codés en dur dans des échantillonneurs ; ajouter un choix demande de toucher 4 fichiers | `_sample_full_day1`, `_retune_continuous`, `Player.DEFAULT` |
| Les stratégies trouvées ne sont pas « sincères » | Des dates absolues (`ussr_date`, `civ_until`) plutôt que des réactions à ce que le joueur voit | `player.py` (alors que `reactive_rules` et `view.snapshot` existent) |
| La vérification en jeu ne vérifie pas nos stratégies | La télémétrie HOI4 est en lecture seule : l'Allemagne y est jouée par l'IA. L'audit MF-UCB n'a comparé que des profils de lois sur un an | `tools/athena_telemetry_mod/`, `tools/calibrate_sim.py` |
| Les résultats ne sont pas fiables | Pas de jeu de test, CVaR sur 4 graines = la pire, rejeu non reproductible | voir `CRITIQUE_ARBRE_ET_METHODE.md` §1 |
| Deux piles concurrentes | `optimizer.py` (espace déclaratif, successive halving avec CRN, held-out, ablation : **déjà écrit, non utilisé par le papier**) et `athena_v2.py`/`continuous_tree.py` | `hoi/optimizer.py` |

---

## 2. Principes

1. **Une seule cible, écrite une fois.** L'objectif est celui que tu as fixé le 5 décembre : P(UK et URSS capitulent avant le 1er janvier 1948,
   Allemagne en position défendable), pour un joueur confirmé en information asymétrique, IA historique et non historique. Aucun poids choisi à la main.
2. **Toute décision de la boucle suit une règle écrite.** « Quoi simuler », « quoi vérifier en jeu », « quoi corriger » et « quand s'arrêter »
   sont des fonctions explicites (§3.D). Si une règle se trompe, on change la règle, pas la direction au cas par cas.
3. **Le vrai jeu tranche.** Athena propose et HOI4 dispose. Un gain qu'HOI4 ne reproduit pas est un défaut du simulateur. Un gain qu'HOI4
   reproduit et qu'aucune règle du jeu n'explique est un exploit candidat.
4. **L'espace de choix est ouvert.** Ajouter un choix revient à écrire une fiche déclarative et un test, puis la boucle s'en sert (§3.A).
5. **Tout est rejouable.** Chaque run est enregistré avec sa graine, son ψ, la version du moteur et la version du jeu ; un rejeu redonne le même résultat bit à bit.

---

## 3. Architecture cible

```
            ┌──────────── A. Registre des choix (fiches déclaratives, légalité lue dans les fichiers du jeu)
            │
            ▼
   B. Politiques = règles « observation → action » (+ limites humaines)
            │
      ┌─────┴──────────────┐
      ▼                    ▼
 Athena (simulateur)   C. Compilateur → mod HOI4 → vrai jeu (journal d'exécution)
      │                    │
      └────────┬───────────┘
               ▼
   G. Base d'expériences (SQLite) ──► rapports automatiques, cartes de décision
               │
     ┌─────────┼──────────────┐
     ▼         ▼              ▼
 D. Boucle   E. Apprentissage du moteur   F. Mises à jour du jeu
 (quoi tester) (calibration, formules ML)  (diff, notes de patch, sondes)
```

### A. Registre des choix : un espace de décision ouvert
- **Une fiche par choix** (YAML ou Python déclaratif) : nom, type (catégoriel, réel, entier, date, ordre), domaine, **condition de légalité
  lue dans les fichiers du jeu** (déclencheur `allowed`/`available`/`cost` du focus, de la décision ou de la loi), crochet Athena, crochet HOI4
  (§C), et variables d'observation autorisées pour le déclencher.
- **Base existante :** `optimizer.SearchSpace` et ses `Param` font déjà la moitié du travail ; à étendre avec la légalité et le crochet HOI4.
- **Génération assistée :** l'audit de couverture (`coverage_script.py`) liste les focus, décisions, lois, justifications et opérations présents dans
  les fichiers. La boucle produit chaque semaine la liste « actions du jeu sans fiche », classée par valeur d'information estimée (§D).
  Créer la fiche reste une action humaine (ou assistée par moi) validée par un test de légalité : c'est la porte d'entrée des stratégies innovantes.
- **Exploits admis** (consigne du 5 décembre) : tout ce que les fichiers permettent est dans l'espace, y compris ce qu'un joueur fait
  rarement. On ne filtre pas a priori.

### B. Politiques : se comporter comme un vrai joueur
- Une politique est **un ensemble de règles** `si condition(observation) alors action` et de **priorités** (production, recherche, ordre des
  conquêtes). Ce n'est pas un calendrier de dates. Les conditions ne lisent que `view.snapshot` (ce que tu vois en jeu, brouillard compris).
- Deux niveaux de recherche :
  1. **Paramètres** des règles (seuils, poids) : CEM / CMA-ES / successive halving sur l'espace du registre.
  2. **Structure** des règles (quelles conditions déclenchent quelles actions) : programmation génétique guidée par une grammaire, avec
     des règles construites uniquement à partir des fiches du registre. C'est ce qui permet de **découvrir** des stratégies qu'on n'a pas écrites.
- Limites humaines : `HumanPolicy` existant (une action sur 20 oubliée ou retardée, joueur confirmé). Elles sont appliquées à l'évaluation, pas seulement au rapport.
- Base existante : `reactive_rules` (3 règles), `view.snapshot`, `HumanPolicy`.

### C. Compilateur de politique vers HOI4 : le chaînon manquant
**Objectif :** faire jouer à HOI4 *notre* Allemagne, sans toi et sans clic, puis mesurer ce qui s'est passé.

**Approche proposée : « IA pilotée ».** On lance HOI4 en `-hands_off`, l'Allemagne reste aux mains de l'IA native, mais un mod généré
à partir de la politique **lui impose les décisions stratégiques** et la laisse exécuter la tactique (fronts, divisions), comme un joueur confirmé
qui pose des plans de bataille :

| Décision de la politique | Moyen dans le mod | Fidélité attendue |
|---|---|---|
| Lois (économie, commerce, conscription) | effets de script dans des événements/`on_actions` conditionnés | exacte |
| Focus nationaux (ordre) | poids `ai_will_do` remplacés par la politique, ou chaîne d'événements | élevée |
| Justifications et déclarations de guerre | effets de script sous conditions observables | exacte si légal |
| Construction (usines, raffineries) | effets de construction de bâtiments | à mesurer |
| Production militaire (répartition) | stratégies IA (`ai_strategy`, `ai_equipment`), éventuellement effets de production | **à mesurer, risque principal** |
| Recherche (priorités) | `ai_strategy` (poids de recherche) | moyenne |
| Conduite des fronts | IA native | non contrôlée, documentée |

- **Journal d'exécution :** le mod écrit dans `game.log` chaque décision appliquée (date, action, succès). La boucle calcule une
  **fidélité d'exécution** = part des actions de la politique effectivement exécutées à ±N jours. Une stratégie auditée avec une fidélité
  insuffisante n'est pas jugée : c'est le compilateur qu'il faut corriger.
- **Automatisation :** reprend `tools/run_hoi4_telemetry.py`, qui installe le mod, active uniquement ce mod dans `dlc_load.json` (restauré
  dans un `finally`), lance, surveille `game.log` puis ferme `hoi4.exe`. Graine du jeu : à vérifier (option de lancement ou réglage de
  partie) ; sinon, plusieurs parties par politique pour mesurer la dispersion.
- **Alternative écartée :** piloter l'interface par captures d'écran et clics. Trop lent et trop fragile pour une boucle.
- **Livrable de la première étape :** démonstration sur 5 choix (lois, ordre de focus, une justification, raffineries, répartition de production),
  avec la fidélité mesurée sur une partie 1936→1939 (~27 min).

### D. La boucle et ses règles de décision (ce qui remplace tes graphiques)
Chaque cycle rapide :
1. **Proposer** : mélange fixé de candidats (40 % autour des meilleurs, 30 % nouveaux par recherche de structure, 20 % dans des niches
   comportementales peu explorées, 10 % uniformes). Les niches sont **apprises** par regroupement automatique des trajectoires (ordre des
   conquêtes, date de la première guerre contre un majeur, front principal). Elles ne sont pas choisies à la main.
2. **Évaluer** : successive halving avec nombres aléatoires communs sur (graine, ψ, mode d'IA). Code existant : `SuccessiveHalvingEvaluator`.
   Un candidat n'est éliminé que s'il est **significativement** dominé.
3. **Enregistrer** dans la base (§G).

Chaque cycle moyen et lent suit des règles écrites :

| Question | Règle |
|---|---|
| Quoi jouer dans HOI4 cette nuit ? | Portefeuille : (1) la meilleure politique actuelle ; (2) les politiques qui maximisent score Athena + incertitude de transfert (MF-UCB, déjà formulé) ; (3) un **exploit candidat** ; (4) une **sonde de non-régression** tournante |
| Quoi corriger dans Athena ? | Le mécanisme dont l'écart Athena/HOI4, **pondéré par la sensibilité de l'objectif à ce mécanisme**, est le plus grand. On corrige ce qui change les décisions, pas ce qui fait de jolis graphiques |
| Quelle fiche de choix ajouter ? | Les actions du jeu sans fiche, classées par valeur d'information (fréquence dans les stratégies de l'IA native, effets dans les fichiers) |
| Quand une stratégie est-elle « validée » ? | Écart Athena/HOI4 sur l'issue inférieur au bruit propre d'HOI4 (σ_HOI4 mesuré) sur au moins 3 parties, et fidélité d'exécution suffisante |
| Quand s'arrêter ? | Aucune amélioration significative du meilleur depuis K cycles **et** meilleure stratégie validée en jeu |

### E. Apprentissage du moteur : découvrir les formules qu'on ne connaît pas
Pour les parties du moteur C++ qui ne sont pas dans les fichiers (combat fin, IA de front, usure, certains arrondis), on procède dans cet ordre,
du moins cher au plus cher :
1. **Constantes et règles lues dans les fichiers** (`defines`, scripts) : jamais apprises, toujours lues.
2. **Familles de formules connues + ajustement** : quand la forme est connue (wiki collé par toi, structure des `defines`), on n'estime que
   les paramètres (moindres carrés).
3. **Régression symbolique** (PySR, Cranmer 2023) ou **régression creuse sur une bibliothèque de termes** (SINDy, Brunton et al. 2016) quand
   la forme est inconnue. On garde une formule lisible, qui se transporte d'un patch à l'autre et qu'un joueur peut comprendre.
4. **Réseau de neurones résiduel** δ_φ seulement en dernier recours, avec un indicateur « hors du domaine des données » qui augmente l'incertitude ψ.

**Données :** (a) la télémétrie des audits (gratuite, produite par la boucle lente) ; (b) des **micro-expériences en jeu** générées par mod
(scénario isolé : deux corps d'armée sur un terrain donné, un convoi face à des sous-marins, une loi seule) avec un journal à haute fréquence,
où on fait varier un facteur à la fois pour que la formule soit identifiable ; (c) les sauvegardes en texte clair.
**Acceptation :** erreur hors échantillon inférieure à σ_HOI4 sur des expériences non utilisées pour l'ajustement ; chaque formule
apprise est versionnée avec sa provenance (données, version du jeu).

### F. Mises à jour d'HOI4
On suppose aujourd'hui une version fixe (1.20.1.0). Le cadre doit néanmoins accepter un patch :
1. **Diff des fichiers** : instantané haché des fichiers du jeu par version (`game_inputs_fingerprint` existe). Un index « quel module Athena lit
   quelle clé » (construit à partir des accès du parseur) donne les modules touchés. Les données changées sont reprises **automatiquement**,
   puisqu'Athena lit les fichiers.
2. **Notes de patch** (informations du développeur, que tu colles, le fetch étant bloqué) : je les transforme en liste structurée
   « mécanique X modifiée », et chaque ligne devient une hypothèse à tester.
3. **Suite de sondes de non-régression** : 10 à 20 micro-scénarios courts en jeu, avec leurs sorties de référence. Après un patch, on les rejoue ;
   tout écart au-delà du bruit relance la calibration ou la découverte de formule de cette mécanique (§E), puis la ré-évaluation des meilleures stratégies.

### G. Base d'expériences et rapports automatiques
- **SQLite** : une ligne par run (politique, graine, ψ, mode d'IA, version du moteur, version du jeu, moteur Athena ou HOI4, issue, trajectoire résumée).
  Tout ce que la boucle décide est reconstructible.
- **Rapport quotidien généré** (Markdown + un jeu de figures **fixe**, produit par la boucle) :
  - classement avec intervalles ;
  - accord Athena/HOI4 par mécanique ;
  - nouvelles niches de stratégies ;
  - exploits candidats ;
  - formules apprises ;
  - cartes de décision en attente.

  Tu lis ce rapport. Tu n'as plus à tracer toi-même.

---

## 4. Objectif : écrit une fois, sans poids à la main
- **Critère principal :** p̂ = P(UK et URSS capitulent avant 1948-01-01 et position défendable), estimé sur (graine, ψ, IA historique / non historique).
- **Départage lexicographique, sans pondération :** (1) p̂ ; (2) date médiane de la seconde capitulation ; (3) pertes.
- **Signal de progression quand p̂ = 0 partout** (début de recherche) : un classifieur appris sur les trajectoires de la base prédit
  P(succès | état) ; il sert à guider, jamais à rapporter. Il remplace les scores intermédiaires écrits à la main (usines + 15 × capitulations, etc.).
- L'ancien Z̄ « six piliers » n'est conservé que comme diagnostic.

## 5. Exploits
- Chaque gain attribué à un comportement rare est d'abord marqué **exploit candidat**.
- Il est validé en jeu, avec ou sans lui. S'il se reproduit dans HOI4 et se rattache à une règle des fichiers, c'est un **exploit admis**.
  S'il ne se reproduit pas, c'est un **défaut d'Athena**, et il est corrigé en priorité.
- Chaque résultat final est rapporté avec et sans exploits (consigne du 5 décembre).

## 6. Budget et cadence réalistes
| Ressource | Mesure / estimation | Conséquence |
|---|---|---|
| Athena, 1936→1944-06 | mesuré aujourd'hui : 5 runs en parallèle en 31 min | ~8 runs/h jusqu'en 1948, soit ~190 runs/jour |
| HOI4, `-hands_off` | mesuré : 83 mois en ~60 min, soit ~9 min par année de jeu | campagne 1936→1948 ≈ 1 h 45 ; une nuit de 8 h = 4 campagnes, ou ~16 sondes de 3 ans |
| Plusieurs instances d'HOI4 en parallèle | **inconnu** (lanceur, Steam) | à tester tôt : cela multiplie le budget de la boucle lente |

Les vérifications en jeu sont rares et précieuses. D'où l'importance des règles de §D pour bien les allouer.

## 7. Feuille de route (aucune ligne n'est commencée)
| Lot | Contenu | Réutilise | Effort | Critère d'acceptation |
|---|---|---|---|---|
| **V3-0** | Reproductibilité : réparer le rejeu de l'arbre v1, cache par empreinte (stratégie + graine + version), test de rejeu identité | `repro.py`, `checkpoints.py` | 1 séance | un chemin rejoué redonne sa trajectoire bit à bit |
| **V3-1** | Base d'expériences SQLite et rapport automatique minimal | `dossier.py`, `plots.py` | 1–2 | chaque run existant importable ; rapport généré sans intervention |
| **V3-2** | Registre des choix : fiches déclaratives + légalité lue dans les fichiers ; migration des 42 paramètres V2-C | `optimizer.SearchSpace`, `triggers.py` | 2–3 | les 42 paramètres sont des fiches ; un choix illégal est refusé par test |
| **V3-3** | Politiques à règles sur `view.snapshot` ; recherche paramètres puis structure | `reactive_rules`, `HumanPolicy`, `optimizer.py` | 3 | une politique à règles égale `lhd_021` sur 24 graines de test |
| **V3-4** | **Compilateur → mod HOI4** + journal d'exécution, démonstration sur 5 choix | `run_hoi4_telemetry.py`, mod de télémétrie | 3–4 | fidélité mesurée sur une partie 1936→1939 |
| **V3-5** | Boucle et ordonnanceur (4 cadences, règles du §D) | `SuccessiveHalvingEvaluator`, `select_audit_portfolio` | 2 | une nuit sans intervention produit un rapport et un audit en jeu |
| **V3-6** | Micro-expériences en jeu + découverte de formules (ajustement, régression symbolique, résidu) | `calibrate_sim.py`, `validate_hoi4.py` | 3–4 | une mécanique non scriptée retrouvée sous σ_HOI4 hors échantillon |
| **V3-7** | Mises à jour : instantané des fichiers, index clé → module, suite de sondes | `policy.game_inputs_fingerprint` | 2 | un faux patch (define modifié) est détecté et la sonde concernée relancée |
| **V3-8** | Retrait de `continuous_tree.py` et de l'objectif à six piliers ; papier réécrit autour de la boucle | — | 2 | une seule pile ; le papier décrit ce qui tourne |

Ordre conseillé : V3-0 → V3-1 → V3-4 (le risque principal, à lever tôt) → V3-2 → V3-3 → V3-5 → V3-6 → V3-7 → V3-8.
Total ≈ 20–24 séances, à un facteur 2 près.

## 8. Décisions qui te reviennent (avec mon choix par défaut)
1. **Lancement automatique d'HOI4 par la boucle** (sans toi, la nuit, `-hands_off`), ce qui contredit ta consigne du 5 décembre de ne pas lancer
   le jeu. Défaut : **oui**, puisque tu demandes des vérifications en jeu et que l'outillage existe déjà.
2. **Objectif** : p̂ (UK et URSS avant 1948) remplace Z̄ six piliers. Défaut : **oui**.
3. **« IA pilotée »** comme moyen d'exécuter nos politiques dans HOI4, la tactique de front restant à l'IA native. Défaut : **oui**, avec la fidélité mesurée.
4. **Une seule pile** (on garde `optimizer.py` et le moteur ; on retire `continuous_tree.py` et l'objectif à six piliers). Défaut : **oui**.

## 9. Risques
- **Fidélité du compilateur :** si l'IA native ne respecte pas la répartition de production imposée, la vérification de ces choix reste
  approximative. Parade : mesurer la fidélité, et ne juger que ce qui est exécuté.
- **Budget en jeu :** ~4 campagnes par nuit. Parade : sondes courtes, instances multiples si possible, allocation MF-UCB.
- **Identifiabilité des formules :** des données de parties complètes mélangent tout. Parade : micro-expériences à un facteur.
- **Recherche de structure trop libre :** beaucoup de politiques absurdes. Parade : grammaire limitée aux fiches légales, et successive halving.

## 10. Effet sur le papier
Le papier devient la description de cette boucle : un problème, un objectif, une méthode, une validation en jeu. L'historique V1→V2-C
passe en annexe, et l'arbre v1 reste un résultat négatif motivant. Les extraits LaTeX de `CRITIQUE_ARBRE_ET_METHODE.md` §4 restent valables.

### Références à vérifier avant citation
- Cranmer, M. (2023). Interpretable machine learning for science with PySR and SymbolicRegression.jl. *arXiv:2305.01582*.
- Brunton, S. L., Proctor, J. L., & Kutz, J. N. (2016). Discovering governing equations from data by sparse identification of nonlinear dynamical systems. *PNAS*, 113(15), 3932–3937.
- Koza, J. R. (1992). *Genetic Programming*. MIT Press. (recherche de structure)
- Mouret & Clune (2015), Kandasamy et al. (2016), Jamieson & Talwalkar (2016) : déjà cités ou proposés.
