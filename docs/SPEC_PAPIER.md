# Spécification du papier

La référence de `paper_outline.tex`. Toute modification qui s'en écarte commence par mettre ce fichier à jour.

## Thèse
On cherche une politique pour un jeu fermé et coûteux (Hearts of Iron IV) en optimisant dans un simulateur rapide (Athena), corrigé par quelques parties jouées dans le jeu (les audits). La perte de la politique transférée se mesure par le *gap to the optimum* $G^\star$. Ce qui compte, c'est l'**ordre** qu'Athena donne aux politiques, pas leurs niveaux. Cet ordre peut être certifié à partir des audits, avec un prix explicite en nombre de parties.

## Résultats
| | Énoncé | Étiquettes | Testé par |
|---|---|---|---|
| A | Transfert par le rang : perte au plus $2\delta_{\mathrm{rank}}$, avec une forme close | `thm:rank`, `prop:rankform` | exp. `crit`, `genrank`, `duels` |
| B | Certificats à partir des audits, ou des seuls duels | `prop:certfinite`, `prop:duelcert`, `prop:cert` | exp. `duelcert`, `certaud`, `genrate` |
| C | Convergence jusqu'à $2\nu$ ; certificat à chaque itération ; vitesse ; garantie locale | `thm:conv`, `prop:fit`, `cor:finite`, `prop:rate`, `prop:paramconv` | exp. `conv`, `bound`, `tight`, `rate`, `genconv` |
| D | La méthode : une boucle en 4 étapes ; extension validée (déclencheur aux moindres carrés, nommage hors échantillon) | `proc:loops`, `proc:expand` | exp. `morris` à `falsealarm`, `search` |

## Structure
| § | Fichier | Contenu |
|---|---|---|
| 1 | `sections/01_intro.tex` | problème, approche, résultats A–D, figure `fig:abc`, travaux liés et leur table, table des garanties `tab:guar`, plan |
| 2 | `sections/02_setting.tex` | objectif, valeur (CVaR), registre, $\mathcal J$, audit, résidu, bruit, $G^\star$, ensemble ε-bon, observation, notations ; §2.1 estimer des valeurs (Hoeffding, union, sélection, malédiction du vainqueur, Wilson, appariement, Bonferroni, équivalence) |
| 3 | `sections/03_transfer.tex` | inégalité de simulation, sélection à partir d'estimations, écart de rang, certificats |
| 4 | `sections/04_method.tex` | la boucle en 4 étapes (`proc:loops`), la règle d'audit, la figure de la boucle |
| 5 | `sections/05_search.tex` | étape 1 : entonnoir, arbre évalué par rollouts, dates de coupe aléatoires |
| 6 | `sections/06_fit.tex` | étapes 3–4 : paramètres de stratégie, critères, identifiabilité, calcul de $\hat\psi$, extension |
| 7 | `sections/07_guarantees.tex` | arrêt, convergence, précision à chaque itération, certificat, vitesse, garantie locale |
| 8 | `sections/08_opponents.tex` | adversaires, valeur robuste, couverture |
| 9 | `sections/09_experiments.tex` | protocole et liste des expériences, bancs, démonstration, groupes par étape, vérifications du code |
| 10 | `sections/10_discussion.tex` | établi / pas établi, autres jeux, directions |
| A–F | `sections/11_appendix.tex` | outils statistiques non utilisés par le corps, score de l'Allemagne et niveaux de validation, implémentation, exemples, campagnes antérieures, figures |
| — | `sections/12_bibliography.tex` | bibliographie |

## Notations
| Symbole | Sens |
|---|---|
| $f_{\mathrm H}$, $f_{\mathrm A}(\cdot;\psi)$ | le jeu ; Athena |
| $\theta\in\Pi$, $\xi$ | politique ; graine |
| $Z$, $J$, $\JH$, $\JA$ | score d'une partie ; valeur ; valeur dans le jeu ; valeur dans Athena |
| $\mathcal R$, $\mathcal J$, $\psi$, $\Psi_{\mathcal J}$ | registre ; ensemble actif ; échelles ; leur domaine |
| $a$, $\mathcal A_k$, $n$, $r_a(\psi)$ | audit ; audits jusqu'à l'itération $k$ ; parties par audit ; résidu |
| $\sigma_{\mathrm H}$, $\sigma_{\mathrm A}$ | bruit d'une partie |
| $\delta$, $\delta_{\mathrm{rank}}$, $\Delta_\psi$ | écart en valeur ; écart de rang ; $\JH-\JA(\cdot;\psi)$ |
| $G^\star$, $G^\star_{\mathcal C}$ | gap to the optimum ; même chose contre un ensemble fini |
| $\nu$ | erreur de modèle (H1) |
| $t$, $t_k$, $\gamma$ | précision d'une estimation ; sa valeur à l'itération $k$ ; risque |
| $h_k$, $L_{\mathrm H}$, $L_{\mathrm A}$ | distance de remplissage ; constantes de Lipschitz |
| $\mathcal L$ | perte de calibration |
| $B$, $N$, $D$ | budget en parties ; nombre d'audits ; dimension |
| $\chi$, $b$, $R$ | nœud de l'arbre ; largeur du faisceau ; nombre de rollouts |
| $\mathcal B$, $\beta$, $\varepsilon_{\mathcal B}$ | comportements adverses ; un comportement ; erreur de couverture |

## Expériences
28 expériences numérotées par `\exper`, regroupées par étape : calibration (1–12), extension (13–16), recherche (17–19), adversaires (20), autres bancs (21–28). La liste complète est la table `tab:explist`.
