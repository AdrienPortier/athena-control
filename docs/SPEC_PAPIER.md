# Spécification du papier — Architecture « Scroll-First » (6 sections, ~25 pages)

La référence de `paper_outline.tex`. Toute modification qui s'en écarte commence par mettre ce fichier à jour.

## Public et objectif de lecture (« Scroll Test »)
Un lecteur pressé (chercheur ML/optimisation ou lecteur technique sur LinkedIn/arXiv) doit pouvoir **comprendre toute la méthode et tous les résultats majeurs en 90 secondes de scroll**, uniquement à partir :
1. des **titres de sections auto-porteurs** (chaque titre énonce l'idée ou le résultat, jamais une étiquette vague comme *« Setting »* ou *« Two families »*) ;
2. des **schémas TikZ épurés** (**maximum 6–8 mots par boîte**, code couleur constant : **Bleu** = boîte blanche Athena, **Gris/Noir** = boîte noire du jeu, **Orange** = audits / diagnostic LLM, **Vert** = politique certifiée / gain validé, **Violet** = croissance grammaire $\mathcal G_d, \mathcal H_d$) ;
3. de **~10 encadrés mathématiques piliers uniquement** (seuls les théorèmes et propositions clés portent un filet latéral ; les définitions restent en texte courant sans boîte pour ne pas noyer l'œil) ;
4. des **figures qui portent un seul message**, sans titre ni bandeau dans l'image ; la légende commence par ce message. Ce qui se compare en quelques nombres va dans un tableau (16/12/2026) ; une figure donne la vue d'ensemble des méthodes de recherche.

## L'histoire en une phrase
Une campagne d'un jeu fermé (*Hearts of Iron IV*) coûte plus d'une heure : nous construisons un simulateur boîte blanche rapide à partir de ses fichiers de règles (Athena), cherchons les stratégies dedans (par arbres à préfixes partagés et par une archive comportementale couplée à un LLM local guidé par des rapports diagnostiques), recalibrons le simulateur de façon invariante au niveau sur une poignée d'audits du vrai jeu, faisons grandir le simulateur et l'espace des stratégies uniquement sur tests hors échantillon, et bornons la perte réelle par l'écart de rang $2\delta_{\mathrm{rank}}$ et des certificats appariés Empirical Bernstein.

## Architecture en 6 sections (en place depuis le 16/12/2026, 25 pages)

| Section | Fichier | Contenu |
|---|---|---|
| **1. Introduction** | `s1_intro.tex` | Le problème, la double boucle (figure 1), quatre questions et **un seul tableau** de résultats (prouvé / observé) |
| **2. The calibrated double loop** | `p1_problem.tex` | Objets, algorithme complet et schéma, Forge |
| **3. Guarantees** | `p2_tools.tex`, `p3_adjusted.tex`, `p5_loop.tex` | Transfert par rang, certificats, calibration et convergence, arrêt, croissance d'Athena, croissance de la stratégie, exploits |
| **4. Searching inside Athena** | `p4_search.tex` | Graines fraîches, arbre, archive et LLM local, choix de la méthode |
| **5. Experiments on Forge** | `p6_experiments.tex` | Sept expériences de quatre paragraphes et une figure |
| (noms) | | « Athena » désigne seulement le réplica de HOI4 dans les sections 5 et 6 ; sur Forge on écrit « the replica ». La section 2 dit par un tableau quel jeu et quel réplica servent à chaque résultat (demande de l’auteur, 16/12/2026) |
| **6. Hearts of Iron IV** | `p7_beyond.tex` | État exact, score quelconque construit à partir des préférences du joueur, sans pays nommé, copie cachée, mesure d’un mécanisme dans des batailles contrôlées (16/12/2026), puis une règle de production précisée en laboratoire (pénurie de ressources le long de la file, certifiée sur le seul tirage, 16/12/2026), adversaires, self-play, limites |
| **Annexes A–C** | `s11_appendix.tex`, `refgame.tex` | Preuves ; Forge ; certificat par duels, critères de calibration, identifiabilité, optimiseurs standards, implémentation |

## Notations réservées
| Symbole | Sens |
|---|---|
| $f_{\mathrm H}$, $f_{\mathrm A}(\cdot;\psi)$ | le jeu (boîte noire) ; Athena (boîte blanche) |
| $\theta\in\Pi$, $\mathcal H_d$ | stratégie ; grammaire de choix et règles réactives |
| $J$, $\JH$, $\JA$ | valeur ; dans le jeu ; dans Athena |
| $\psi$, $\mathcal J$, $\mathcal G_d$ | constantes d'Athena ; constantes actives ; grammaire d'extensions neutres |
| $c_0^\star(\psi)$ | décalage de niveau explicite rendant la calibration invariante aux constantes additives |
| $a$, $n$, $r_a(\psi)$, $\sigma_{\mathrm H}$ | audit ; parties par audit ; résidu ; bruit d'une partie |
| $\delta$, $\delta_{\mathrm{rank}}$ | écart en valeur ; écart de rang (moitié de la plus grande inversion) |
| $G^\star$ | gap to the optimum ($\sup_\Pi \JH - \JH(\hat\theta)$) |
| $\nu$ | erreur de modèle irréductible |
| $B$ | budget total en parties du vrai jeu |
| $\mathcal L$ | perte de calibration |
