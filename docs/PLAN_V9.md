# PLAN V9 — Reproductible d'abord, puis l'application (9 décembre 2026)

Rôle : complète PLAN_V8. Il corrige trois défauts relevés : (1) la preuve numérique reposait sur un seul run de 2,5 h avec un moteur à moitié calibré, non répétable ; (2) la méthode de calibration du code et celle du papier n'étaient pas identiques ; (3) le papier ne traitait ni l'implémentation, ni le jeu non historique, ni les joueurs humains.

## Principes
1. **Un test générique d'abord** : toute propriété du papier est vérifiée sur la boîte noire synthétique (`hoi/synthetic_game.py`, `tools/generic_bench.py`, quelques minutes, 20 répétitions, perte exacte car J_H connu). Le moteur Athena (planté ou réel) n'est lancé qu'ensuite, comme application, jamais comme preuve unique.
2. **Un seul code de calibration** : `hoi/psi_update.py` = Procédure « Computation of ψ̂_{k+1} » du papier (programme linéaire du pire cas, région de confiance, vérification par re-simulation, rayon divisé par 2 si l'écart n'baisse pas). H2 et le banc générique l'utilisent.
3. **Le papier décrit ce que le code fait**, y compris ses écarts (le run H2 ν=0 utilisait une grille 71×71 sans réduction de rayon).

## Lots (ordre d'exécution, estimation de calcul)
| Lot | Contenu | Calcul |
|---|---|---|
| **R1** (fait) | banc générique + figure + tableau dans le papier (`sec:generic`), test `tests/test_psi_update.py` | 3 min |
| **R2** | banc générique : (a) critère pénalisé contre minimax sous bruit (le minimax ajuste le bruit : ψ̂ à 0,15–0,23 de ψ*), (b) vitesse mesurée vs B^{-1/(D+2)} en variant B et D, (c) test du certificat gap_k (Prop. cert) : fréquence où perte ≤ gap_k | 10–15 min |
| **R3** | banc générique : expansion de J par Morris (B5) et croissance de l'espace des politiques (G1 complet, α/m), avec fausses alarmes mesurées | 15 min |
| **R4** | banc générique avec adversaires variables (Déf. `def:opp`) : B de dimension D_B, critères J^μ et J^rob, vérification de Prop. `opp` et `human` (couverture ε_B) ; adversaire qui réagit (meilleure réponse dans B) | 20 min |
| **R5** | H2 refait avec `psi_update.py` (3 parties → 10 par audit), ν=0 puis ν>0, comparé au banc générique ; `nupos` en cours reste comme illustration (ancien code) | ≈ 2,5 h chacun, accord déjà donné |
| **S3** | arbre contre recherche à plat (accord requis avant lancement) | ≈ 1 h 30 |
| **B3, B4** | branchement de la recherche et calibration pénalisée sur Athena | 30 + 40 min de code |
| **A** | modèle d'adversaires pour Athena : modes d'IA, agressivité, choix de cibles ; plans variables (non historique) | à chiffrer |
| **J** | joueurs humains : bibliothèque de comportements types ; estimation de ε_B quand des parties humaines enregistrées seront disponibles | dépend des données |

## Règles
Rien ne devient « résultat » dans le papier sans le banc générique correspondant ; chaque lot ajoute sa figure ou son tableau ; journal lisible à chaque itération pour tout run > quelques minutes ; pas de lancement du jeu HOI4.
