# Prochaine session : où on en est, ce qui reste, ce qu'il faut décider

Écrit le 13/12/2026 au soir. À lire en premier à la reprise (`/statut` le résume aussi).

## Où on en est

**Papier** (53 pages, 6 expériences, `paper_check` à 0 erreur, tout est poussé)
- **Expérience 1 « Comparing the search methods »** (Partie VI, p. 34–36) : 9 méthodes + l'étalon sur Forge, budgets 3·10³–3·10⁶, 20 graines, constantes par défaut et calibrées. Figure `search_compare.png` en log, étalon visible.
  - L'arbre gagne au budget du vrai jeu (0,10 contre 0,14–0,23).
  - L'optimisation bayésienne gagne au grand budget (0,053).
  - Aucune méthode ne descend sous 0,05 ; l'étalon finit à 0,022.
  - La prédiction était fausse presque partout, et le papier le dit.
- **Méthode de la boucle** : l'arbre aux budgets du vrai jeu, l'optimisation bayésienne si le budget est cent fois plus grand. C'est écrit dans « Choosing a search method » et à la ligne 3 de la double boucle.
- Le papier dit maintenant que les expériences de la boucle sur Forge cherchent avec l'étalon.
- Toutes les figures ont leurs écarts et erreurs en échelle log.

**Code**
- `tools/search_compare.py`, `tools/search_refined.py` et `tools/search_compare_figure.py` : comparaison sur Forge.
- `tools/h2_bench.py` : banc du moteur répliqué.
  - La boîte noire est la copie cachée, avec 6 facteurs secrets (`output/h2bench/secret.json`).
  - 4 méthodes : `local`, `cmaes`, `bo`, et `tree` (4 phases, états sauvés de 49 Mo).
- Commande `/statut` avec le choix « Grosse fournée ». Le compte rendu de la fournée est dans `docs/fournees/2026-12-13_17h45.md`.

**Pilote à lancer une nuit** (arrêté le 13/12 à 18 h 20 à la demande de l'auteur, avant la fin de sa première phase ; rien n'en est gardé). Lancer avec `powershell -File tools/h2_bench_night.ps1` (13 à 14 h, HOI4 fermé). Ce qu'il fera :
- L'arbre, puis l'optimisation bayésienne : 96 campagnes chacune, graine 0, puis 12 campagnes dans la copie cachée et 12 dans Athena.
- Journaux : `output/h2bench/bench_tree_B96_s0.log` et `bench_bo_B96_s0.log`. Résultats : `bench_*_B96_s0.json`.
- C'est un **pilote** : une seule graine, il sert à vérifier que tout marche à l'échelle réelle, pas à conclure.

## À faire en premier à la reprise
1. **Lancer puis lire le pilote** (`tools/h2_bench_night.ps1`, une nuit).
   - Les scores montent-ils au fil des lots ? Combien de capitulations ?
   - Quel écart entre le z de la copie cachée et celui d'Athena, sur les mêmes graines ? C'est l'erreur d'Athena.
   - L'arbre bat-il l'optimisation bayésienne sur cette graine ?
   - Ajouter le résultat à la section HOI du papier (« What has been run »).
2. Selon le pilote : corriger, puis lancer le banc à l'échelle choisie (décisions ci-dessous).

## Implémentation future (par ordre de gain)

### Accélérer Athena
Profil mesuré le 13/12 sur six mois de guerre (1939-09 → 1940-03). Le temps ne part pas dans le calcul numérique.
- **~30 % : interprétation des conditions de script** (`hoi/script.py`, `check`/`condition`, environ 1,2 million d'appels sur six mois). Les conditions des focus, décisions et événements sont réévaluées chaque jour en relisant l'arbre de syntaxe.
  - Correction : les compiler une fois en fonctions Python, et ne pas réévaluer celles qui ne peuvent pas changer.
- **~15 % : totaux recalculés à chaque appel** (`war.stats`, `world.factories`, `modifiers.total` ; 62 millions de `dict.get`).
  - Correction : un cache par jour, invalidé quand une usine, une division ou un modificateur change.
- **Gain estimé du cache et de la compilation : ×2 à ×3**, pour 1 à 2 jours de travail. Il faut un **test d'identité** : mêmes z au bit près sur 5 graines et 3 stratégies, avant et après.
- **PyPy** : une heure de test suffit pour savoir. Gain possible de ×2 à ×4 sur ce code à dictionnaires.
  - Numba (combat) et scikit-learn n'y tournent pas : le combat repasserait en Python pur sous PyPy.
- Cython et numba sur le reste : peu d'intérêt (×1,2 à ×1,5, ou une réécriture en tableaux).
- Le combat est déjà en numba et ne ressort pas du profil.

### Banc du moteur répliqué (H2c)
- **Garde-fous** :
  - arrêter un run si tout un lot capitule ou si les scores sont tous égaux (signe d'un bug) ;
  - tableau de bord avec l'étape en cours et l'heure de fin estimée.
- **Mélange** (moitié entonnoir local, moitié arbre, puis duel) : pas encore codé dans `h2_bench.py`.
- **Choix final plus sûr** pour les méthodes sans arbre : rejouer les 3 meilleures 4 fois au lieu de prendre la meilleure observée une fois.
- **u par phase** (4 × 42 = 168 coordonnées) : seul l'arbre l'utilise. L'étendre aux autres méthodes serait la comparaison juste, mais 168 dimensions sont trop pour l'optimisation bayésienne avec environ 100 évaluations.

### Suite du plan (`docs/PLAN.md`, lot H)
- **H3** : la Partie VI refaite en comparaisons de méthodes. Restent VI.2 à VI.7, dont l'exploit caché : quelle méthode le trouve le plus vite ?
- **H4** : mesurer le bruit σ_H dans HOI4 sur campagnes complètes (une nuit, HOI4 seul, donc pas la même nuit qu'un banc) ; niveau 0 ; `hoi/grammar.py`.
- **H5** : passe finale du papier.

## Choix qui t'attendent
1. **Échelle du banc du moteur répliqué.** Une graine par méthode ne donne pas de statistique.
   - 2 méthodes × 3 graines : environ 2 jours sur ta machine, ou environ 3 h sur une machine louée.
   - 4 méthodes × 5 graines : environ 5 jours sur ta machine, ou environ 8 h louée.
2. **Accélérer d'abord, ou louer d'abord ?**
   - Accélérer coûte 1 à 2 jours de travail, pour ×2 à ×4, et sert pour toujours.
   - Louer donne ×16 tout de suite. Prix de mémoire, à vérifier : AWS c7a.48xlarge (192 fils) environ 10 $/h à la demande, 3 à 4 $/h en préemptible, soit 30 à 80 $ pour le banc complet ; serveur dédié Hetzner de 48 cœurs environ 200 €/mois.
   - Les deux s'additionnent. Mon conseil : le test PyPy (1 h), puis le cache, puis la location pour le banc complet.
3. **HOI4 la nuit** : le bruit σ_H et le banc se disputent les nuits, puisque HOI4 doit tourner seul. Choisir l'ordre.
4. HOI4 lui-même ne s'accélère presque pas : vitesse déjà maximale (environ 9 min par année de jeu), une seule instance par compte Steam. C'est sans conséquence, puisque la méthode ne demande qu'une dizaine de parties par nuit.

## Rappels
- Machine : Ryzen 5 3600, 6 cœurs, 12 fils. Une campagne d'Athena 1936 → 1946 dure 38 à 47 min quand 12 tournent ensemble (environ 16 campagnes/h, 380/jour).
- 8 stratégies tirées au hasard sur 12 capitulent : partir d'une stratégie qui survit.
- Ne pas lancer HOI4 pendant un run d'Athena.
