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

## Structure (version en parties, ≈ 35 pages)
Demandes du 11/12/2026 : structure en parties de la version du 9/12, avec table des matières ; idée directrice : une boîte blanche (Athena, lisible) réplique une boîte noire testable (le jeu) ; concis.
| Partie | Fichier | Sections |
|---|---|---|
| — | `sections/s1_intro.tex` | introduction (scope complet A–D), tableau des garanties, tableau des résultats empiriques majeurs, travaux liés, plan |
| I | `sections/p1_problem.tex` | cadre ; le jeu test **Forge** (cas fil rouge, macro `\Forge`) |
| II | `sections/p2_tools.tex` | outils statistiques ; alignement simulateur–jeu (résultat A) ; existence |
| III | `sections/p3_adjusted.tex` | deux familles de paramètres : constantes du moteur, choix de la stratégie ; ce qui grandit (la dimension, jamais le domaine) |
| IV | `sections/p4_search.tex` | principe ; entonnoir ; arbre évalué par déroulés ; trois méthodes ML ; archive comportementale QD + mutations LLM guidées par les rapports sur $\mathcal H$ ; choix de la méthode |
| V | `sections/p5_loop.tex` | double boucle (+ calcul de ψ) ; convergence (B) ; arrêt ; croissance des deux espaces et évolution moteur à deux niveaux (C, Niv. 1 / Niv. 2) ; adversaires ; implémentation |
| VI | `sections/p6_experiments.tex` | 7 expériences sur Forge (dont exploits plantés, Exp. VI.6) ; **une seule section pour tout ce qui est propre à HOI4** (moteur, objectif de l'Allemagne, niveaux de validation, stratégies & grammaire $\mathcal H$, constantes et coût, ce qui a tourné, ce qui reste) |
| VII | `sections/p7_beyond.tex` | ce qui est établi et pourquoi pas AlphaZero/AlphaStar directement ; autres jeux ; directions |
| A–B | `sections/s11_appendix.tex`, `sections/refgame.tex` | A : toutes les preuves, dans l'ordre des énoncés ; B : banc de référence. Sous chaque résultat du corps, une ligne « Proof: Appendix A, p. N » générée par `tools/paper_links.py` |

Le banc unique est le **banc de référence** (`hoi/control_game.py`) : assez riche pour que les résultats ne soient pas triviaux, et rapide. Chaîne : `tools/control_check.py` (6 tests d'acceptation), `tools/control_loop.py` (3 variantes × 20 runs), `tools/control_strategy.py` (chaîne Π0 ⊂ … ⊂ Π3 et un leurre, 20 tests par extension), `tools/control_figures.py` (4 figures), puis `tools/paper_numbers.py`.

## Règles propres à la version courte
- Tout ce qui est propre à *Hearts of Iron IV* va dans la section HOI4 de la Partie VI (demande de l'auteur, 13/12/2026) ; les Parties I à V restent générales et ne citent HOI4 que pour motiver ou renvoyer.
- Le jeu de référence s'appelle **Forge** (macro `\Forge`), demande de l'auteur du 13/12/2026.
- Un seul banc d'essai, présenté en cinq lignes dans le corps, en détail en annexe. Pas de second banc.
- Au plus cinq figures dans la section des expériences. Chaque figure dit ce qu'elle montre dans son titre.
- Aucune expérience qui ne serve pas A, B ou C (le certificat sert A et B, la croissance des stratégies sert C).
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
