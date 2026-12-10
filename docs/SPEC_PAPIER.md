# Spécification du papier (version courte)

La référence de `paper_outline.tex`. Toute modification qui s'en écarte commence par mettre ce fichier à jour.

## Public et but
Un projet personnel posté sur LinkedIn. Il doit ressembler à un vrai papier et se lire d'une traite, en une vingtaine de pages annexes comprises. On ne garde que ce qui sert l'histoire. La version longue reste dans l'historique git (commit 4a4c38e).

## L'histoire en une phrase
Une partie de Hearts of Iron IV prend des heures. On reconstruit le jeu dans un simulateur rapide, Athena, en retrouvant ses constantes de moteur et la meilleure stratégie à partir de quelques parties seulement, et on borne ce que l'on perd à jouer la stratégie trouvée dans Athena.

## Résultats
| | Énoncé | Montré par |
|---|---|---|
| A | Ce qu'on perd à transférer une politique d'Athena au jeu : au plus $2\delta$, et $2\delta_{\mathrm{rank}}$ si seul l'ordre compte | exp. `error` |
| B | La boucle converge jusqu'à $2\nu$, à une vitesse en nombre de parties | figure asymptotique |
| C | Quand Athena manque un mécanisme, les résidus le signalent, et l'extension le répare | figure de l'extension en une dimension |

## Structure et budget
| § | Fichier | Contenu | Pages |
|---|---|---|---|
| — | résumé | 8 lignes | — |
| 1 | `sections/s1_intro.tex` | l'enjeu (une heure par partie), l'idée, les résultats A–C, les travaux liés en un paragraphe | 1,5 |
| 2 | `sections/s2_setting.tex` | jeu, stratégie, valeur, Athena et $\psi$, audit et résidu, $G^\star$, $\delta$, $\nu$ | 1 |
| 3 | `sections/s3_method.tex` | la boucle en 4 étapes, sa figure, pourquoi cette forme | 1,5 |
| 4 | `sections/s4_guarantees.tex` | A transfert (2δ, rang), B convergence et vitesse, C extension | 2,5 |
| 5 | `sections/s5_experiments.tex` | le banc de référence, 3 expériences (convergence, erreur, extension) | 4 |
| 6 | `sections/s6_hoi.tex` | HOI4 : ce qui est reconstruit, coûts, ce qui est fait, ce qui reste | 1,5 |
| 7 | `sections/s7_discussion.tex` | limites et suite | 0,5 |
| A–C | `sections/s8_appendix.tex`, `sections/refgame.tex` | preuves, banc de référence et ses tests, score de l'Allemagne | ≤ 3 |

Le banc unique est le **banc de référence** (`hoi/control_game.py`) : assez riche pour que les résultats ne soient pas triviaux, et rapide. Chaîne : `tools/control_check.py` (6 tests d'acceptation), `tools/control_loop.py` (3 variantes × 20 runs), `tools/control_figures.py` (3 figures), puis `tools/paper_numbers.py`.

## Règles propres à la version courte
- Un seul banc d'essai, présenté en cinq lignes dans le corps, en détail en annexe. Pas de second banc.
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
