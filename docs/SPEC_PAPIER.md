# Spécification du papier — Architecture « Scroll-First » (6 sections, ~28–30 pages)

La référence de `paper_outline.tex`. Toute modification qui s'en écarte commence par mettre ce fichier à jour.

## Public et objectif de lecture (« Scroll Test »)
Un lecteur pressé (chercheur ML/optimisation ou lecteur technique sur LinkedIn/arXiv) doit pouvoir **comprendre toute la méthode et tous les résultats majeurs en 90 secondes de scroll**, uniquement à partir :
1. des **titres de sections auto-porteurs** (chaque titre énonce l'idée ou le résultat, jamais une étiquette vague comme *« Setting »* ou *« Two families »*) ;
2. des **schémas TikZ épurés** (**maximum 6–8 mots par boîte**, code couleur constant : **Bleu** = boîte blanche Athena, **Gris/Noir** = boîte noire du jeu, **Orange** = audits / diagnostic LLM, **Vert** = politique certifiée / gain validé, **Violet** = croissance grammaire $\mathcal G_d, \mathcal H_d$) ;
3. de **~10 encadrés mathématiques piliers uniquement** (seuls les théorèmes et propositions clés portent un filet latéral ; les définitions restent en texte courant sans boîte pour ne pas noyer l'œil) ;
4. des **figures empiriques avec bandeau `Takeaway:` en gras** et rythme régulier (1 expérience concise de 12–15 lignes + sa figure).

## L'histoire en une phrase
Une campagne d'un jeu fermé (*Hearts of Iron IV*) coûte plus d'une heure : nous construisons un simulateur boîte blanche rapide à partir de ses fichiers de règles (Athena), cherchons les stratégies dedans (par arbres à préfixes partagés et par une archive comportementale couplée à un LLM local guidé par des rapports diagnostiques), recalibrons le simulateur de façon invariante au niveau sur une poignée d'audits du vrai jeu, faisons grandir le simulateur et l'espace des stratégies uniquement sur tests hors échantillon, et bornons la perte réelle par l'écart de rang $2\delta_{\mathrm{rank}}$ et des certificats appariés Empirical Bernstein.

## Architecture en 6 sections directes (sans `\part{}`)

| Section | Fichier | Contenu essentiel |
|---|---|---|
| **1. Introduction** | `sections/s1_intro.tex` | Problème (1h/partie), Boîte Noire vs Boîte Blanche, **Figure 1 « Hero » dès la p. 2**, les 4 questions & 1 table unique des résultats théoriques et empiriques |
| **2. The Calibrated Double Loop: Fast White Box, Slow Black-Box Judge** | `sections/p1_problem.tex` | Objets essentiels ($f_{\mathrm H}, f_{\mathrm A}(\cdot;\psi), \theta\in\Pi, G^\star$), **l'algorithme complet en 1 encadré + 1 schéma épuré** (calibration centrée invariante au niveau $c_0^\star$, alarme hybride, arrêt), cas fil rouge **Forge** |
| **3. Three Guarantees That Make the Loop Work** | `sections/p2_tools.tex`, `sections/p3_adjusted.tex`, `sections/p5_loop.tex` | **3.1.** Seul l'ordre compte : perte $\le 2\delta_{\mathrm{rank}}$ (`thm:rank`) et certificats appariés Empirical Bernstein + Racing (`prop:certpaired`). **3.2.** Calibration centrée invariante au niveau, convergence vers $2\nu$ (`thm:conv`, `prop:rate`) et arrêt (`thm:stop`). **3.3.** Croissance sûre du moteur ($\mathcal G_d$ + score $T_g$ + édition du code) et de la stratégie ($\mathcal H_d$, `thm:growth`, explorateurs `prop:reach`) |
| **4. Searching Inside Athena: Prefix-Sharing Trees and Diagnostic-Guided Local LLM** | `sections/p4_search.tex` | **4.1.** Rejouer sur graines fraîches (`prop:union`, `prop:select`, `prop:funnel`), arbres à préfixes partagés (`prop:rtree`) et baselines ML. **4.2.** Archive comportementale MAP-Elites + LLM local (`qwen2.5-coder:7b`) guidé par rapports diagnostiques causaux à 3 jalons + **exemple visuel concret Avant/Après (JSON + Rapport $\to$ Règle réactive)** |
| **5. Experiments on Forge** | `sections/p6_experiments.tex` | Vue concrète de ce qu'Athena découvre sur Forge + expériences concises : (1) Régimes de budget de recherche, (2) Convergence et calibration avec extension, (3) Bornes de rang vs certificats appariés Racing, (4) Découverte des règles cachées du moteur sans liste, (5) Croissance de la stratégie sans leurre, (6) Exploits avec **vrai LLM local `qwen2.5-coder:7b`** (avec vs sans rapport diagnostique), (7) Exploit caché hors d'Athena à budget strictement égal |
| **6. Application to *Hearts of Iron IV* and Discussion** | `sections/p6_experiments.tex`, `sections/p7_beyond.tex` | État exact sur HOI4 (moteur, score $Z_{\mathrm{GER}}$, niveaux de validation, constantes retrouvées et score $T_g$ avec `h4_discover.png` épurée, ce qui reste ouvert), pourquoi pas AlphaZero/AlphaStar directement, robustesse à l'adversaire (`prop:opp`, `prop:human`) et transfert à d'autres jeux |
| **Annexes A & B** | `sections/s11_appendix.tex`, `sections/refgame.tex` | **A :** Toutes les preuves dans l'ordre exact des énoncés (`tools/paper_links.py`). **B :** Équations et tests d'acceptation de **Forge** |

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
