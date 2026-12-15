> **Terminé le 16/12/2026** : le papier fait 25 pages en 6 sections (voir `SPEC_PAPIER.md`).

# Plan de resserrement du papier (53 pages -> 30–40 pages)

Cible : ramener le **corps principal** (`s1_intro` à `p7_beyond`, hors `s11_appendix` et bibliographie) dans la fourchette **30–40 pages** sans perdre aucun théorème, aucune preuve, ni aucun label LaTeX (`paper_check` à 0 erreur).

## Coupes ciblées par fichier (à exécuter puis vérifier par `pdflatex` + `paper_check`)

| Section / fichier | Gain estimé | Action précise |
|---|---|---|
| `p1_problem.tex` & `refgame.tex` | −3 à −4 p. | Résumer Forge en 1 page dans le corps et renvoyer les équations détaillées vers `Appendix~\ref{app:refgame}` (déjà existante). |
| `p2_tools.tex` | −2 à −3 p. | Regrouper les lemmes de concentration élémentaires déjà couverts par Boucheron (2013) ; garder uniquement les énoncés appelés par `thm:rank` et `thm:conv`. |
| `p4_search.tex` | −2 à −3 p. | Condenser les variantes de l'entonnoir et de l'arbre ; situer clairement QD + générateur sur $\mathcal{H}$ comme méthode de découverte d'exploits. |
| `p5_loop.tex` | −2 p. | Fusionner les paragraphes redondants entre `sec:conv`, `sec:stop` et `sec:extension` ; conserver intactes `sec:code_evolution` (Niv. 1 / Niv. 2) et `tab:samemethod`. |
| `p6_experiments.tex` | −3 à −4 p. | Passer les tables numériques intermédiaires en annexe ; intégrer le résultat synthétique de l'Expérience VI.6 (2 géométries d'exploits plantés sur Forge). |
| Mise en page (`paper_outline.tex`) | −1 à −2 p. | Réduire les grands blancs autour des schémas TikZ (`\resizebox`), conserver `11pt` et des marges lisibles (`2.2cm`–`2.5cm`). |

**Gain total estimé : −13 à −18 pages** (corps ramené à **~35–40 pages**).

## Validation obligatoire après la passe de concision
1. `pdflatex -interaction=nonstopmode paper_outline.tex` + `bibtex paper_outline` + 2 passes `pdflatex`.
2. Exécution de `paper_check` : **0 erreur**, aucun `??`, aucune citation cassée.
