# Spécification du papier (version courte)

La référence de `paper_outline.tex`. Toute modification qui s'en écarte commence par mettre ce fichier à jour.

## Public et but
Un projet personnel posté sur LinkedIn. Il doit ressembler à un vrai papier et se lire d'une traite, en une vingtaine de pages annexes comprises. On ne garde que ce qui sert l'histoire. La version longue reste dans l'historique git (commit 4a4c38e).

## L'histoire en une phrase
Une partie de Hearts of Iron IV prend des heures. On reconstruit le jeu dans un simulateur rapide, Athena, en retrouvant ses constantes de moteur et la meilleure stratégie à partir de quelques parties seulement, et on borne ce que l'on perd à jouer la stratégie trouvée dans Athena.

## Résultats
| | Énoncé | Montré par |
|---|---|---|
| A | Ce qu'on perd à transférer une politique d'Athena au jeu : au plus $2\delta$, et $2\delta_{\mathrm{rank}}$ si seul l'ordre compte | figure d'analyse de l'erreur |
| B | La boucle converge jusqu'à $2\nu$, à une vitesse en nombre de parties | figure asymptotique |
| C | Quand Athena manque un mécanisme, les résidus le signalent, et l'extension le répare | figure de l'extension en une dimension |

## Structure et budget
| § | Fichier | Contenu | Pages |
|---|---|---|---|
| — | résumé | 6 lignes | — |
| 1 | `sections/01_intro.tex` | l'enjeu (heures par partie), l'idée, une figure d'ensemble, les résultats A–C, les travaux liés en un paragraphe | 1,5 |
| 2 | `sections/02_setting.tex` | jeu, politique, valeur, Athena et $\psi$, audit et résidu, $G^\star$ | 1,5 |
| 3 | `sections/04_method.tex` | la boucle en 4 étapes et sa figure ; la recherche dans Athena en un paragraphe | 1,5 |
| 4 | `sections/07_guarantees.tex` | transfert, convergence et vitesse, extension ; preuves en annexe | 3 |
| 5 | `sections/09_experiments.tex` | un seul banc (le petit jeu à deux phases) ; asymptotique ; erreur ; extension en une dimension | 4–5 |
| 6 | `sections/10_hoi.tex` | application à HOI4 : ce qui est reconstruit, coûts, ce qui a été fait et ce qui reste | 1,5–2 |
| 7 | `sections/10_discussion.tex` | limites et suite, une demi-page | 0,5 |
| A | `sections/11_appendix.tex` | preuves, implémentation | ≤ 5 |

Les fichiers `03_transfer`, `05_search`, `06_fit` et `08_opponents` sont fondus dans les sections ci-dessus, ou supprimés.

## Règles propres à la version courte
- Un seul banc d'essai, défini en cinq lignes. Pas de second banc.
- Au plus quatre figures dans la section des expériences. Chaque figure dit ce qu'elle montre dans son titre.
- Aucune expérience qui ne serve pas A, B ou C.
- Une notion n'entre que si un résultat ou une figure l'utilise.

## Notations
| Symbole | Sens |
|---|---|
| $f_{\mathrm H}$, $f_{\mathrm A}(\cdot;\psi)$ | le jeu ; Athena |
| $\theta\in\Pi$ | politique |
| $J$, $\JH$, $\JA$ | valeur ; dans le jeu ; dans Athena |
| $\psi$, $\mathcal J$ | constantes d'Athena ; ensemble des constantes libres |
| $a$, $n$, $r_a(\psi)$, $\sigma_{\mathrm H}$ | audit ; parties par audit ; résidu ; bruit d'une partie |
| $\delta$, $\delta_{\mathrm{rank}}$ | écart en valeur ; écart de rang |
| $G^\star$ | gap to the optimum |
| $\nu$ | erreur de modèle |
| $B$ | budget en parties |
| $\mathcal L$ | perte de calibration |
