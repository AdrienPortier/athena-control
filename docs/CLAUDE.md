# Règles du papier (docs/)

Ce fichier est relu à chaque session qui touche `docs/`. Il remplace les consignes qu'on répétait à chaque prompt.

## Où est quoi
- `paper_outline.tex` : le fichier maître. Il ne contient que le préambule et les `\input`. Le texte est dans `sections/NN_nom.tex`, un fichier par section.
- `SPEC_PAPIER.md` : la thèse, les résultats, la structure cible et la table des notations. **C'est la référence.** Toute modification qui s'en écarte met d'abord la spec à jour.
- `PLAN.md` : les lots restant à faire, cochés au fur et à mesure.
- `RELECTURE.md` : la grille de relecture (problèmes majeurs, structure). On relit avec cette grille à la fin de chaque lot.
- `sections/numbers.tex` : les nombres générés depuis les résultats (`tools/paper_numbers.py`). Ne jamais l'éditer à la main.

## On itère sur le papier, on ne le refait pas
Le papier s'améliore par retouches successives sur une base qui reste potable à chaque commit. La référence de structure est la version en six sections de `SPEC_PAPIER.md` (refonte acceptée par l'auteur le 16/12/2026) ; elle a remplacé la version en sept parties en gardant tous les théorèmes et propositions. La version de 12 pages du 10/12, qui avait jeté 77 énoncés sur 86, reste l'exemple à ne pas refaire.
- Une remarque sur une partie (« trop d'expériences », « trop long », « illisible ») se traite **sur cette partie** : on coupe, on fusionne, on réécrit des paragraphes. On ne repart pas d'une page blanche et on ne supprime pas la théorie, la structure ni les figures qui marchent.
- Toute refonte (changer la table des matières, retirer une section, supprimer plus de quelques énoncés) se propose d'abord à l'utilisateur, avec la table des matières avant/après, et ne se fait qu'avec son accord explicite.
- Ce qu'on retire reste récupérable : on le déplace plutôt qu'on ne l'efface, et on dit dans le récapitulatif ce qui est sorti.
- `paper_check` refuse un état qui perd plus de 15 % des énoncés ou des sections du dernier commit ; `--refonte` ne s'utilise qu'après accord explicite de l'utilisateur.

## Règles d'écriture
1. **Aucune notion avant son introduction.** Chaque définition est précédée d'une phrase « pourquoi ». Le corps n'utilise aucune définition placée en annexe : l'annexe ne contient que des exemples, l'implémentation, l'historique et des outils que les énoncés n'utilisent pas.
2. **Chaque sous-section s'ouvre sur le problème qu'elle résout**, en une ou deux phrases de texte courant (le bloc `opening` à étiquettes est abandonné).
3. **Les expériences** utilisent `\exper{titre}{exp:label}`, puis quatre paragraphes **sans étiquette en italique** (l'auteur trouve « Question. », « What failed. »… robotiques, 12/12/2026 ; de même, aucune puce ni paragraphe ne commence par un petit titre en italique : on écrit une vraie phrase) : la question (avec le résultat testé, s'il y en a un), *Setting*, *Prediction* (ce que la théorie prédit, écrit si possible **avant** le run ; pas de dague : une seule phrase du protocole dit quelles prédictions ont été écrites après coup), *Result* (le résultat, puis ce qu'il dit, et si la prédiction était juste).
4. **Chaque figure** redéfinit ses quantités dans sa légende et montre une référence : 0, le bruit d'un audit, ou une borne.
5. **Vocabulaire imposé.**
   - On dit *gap to the optimum*, noté $G^\star$, mesuré contre le vrai optimum. Jamais « regret », et jamais $\Delta^\star$ (car $\Delta$ désigne déjà $J_{\mathrm H}-J_{\mathrm A}$).
   - Les constantes libres de Forge sont $\psi_1,\dots,\psi_6$ ; $\psi_7$ est la règle manquante (bonus de mélange) et $\psi_8$ le leurre.
   - Le jeu de contrôle synthétique ne contient aucune notion propre à HOI.
6. **Source dans le titre de chaque énoncé (demandé deux fois par l'auteur).** Toute définition, proposition, théorème ou procédure qui vient d'un autre article cite sa source **dans son titre**, à la suite du sous-titre : `\begin{theorem}[Simulation inequality, \citealp{kearns2002}]`, ou `[Transfer by rank, after \citealp{ho2007}]` si l'énoncé est adapté. Un énoncé propre au papier n'a pas de citation. **Un outil classique (inégalité de concentration, test statistique, plan d'expériences, vitesse minimax, bandits, rollout…) se cite par un manuel de référence** (Lehmann–Romano, Boucheron–Lugosi–Massart, Tsybakov, Lattimore–Szepesvári, Bertsekas, Ljung…), pas par l'article d'origine de chaque résultat (demande de l'auteur, 12/12/2026) ; l'article d'origine ne se garde que pour une idée que le papier reprend telle quelle (lemme de simulation, space mapping). `paper_check` refuse un énoncé dont le paragraphe d'introduction cite un article sans que son titre cite quoi que ce soit.
7. **Preuves en annexe A, renvoi visible sous chaque énoncé** (choix de l'auteur, 11/12/2026). Aucune preuve dans le corps ; chaque théorème, proposition ou corollaire est suivi de `\stmtlinks{label}` (« Proof: Appendix A, p. N », sans « Used in », retiré à la demande de l’auteur), généré par `tools/paper_links.py` ; chaque preuve de l'annexe est titrée `Proof of …\ref{label}` et porte `\pflabel{label}`. `paper_check` refuse un énoncé sans preuve ou des liens périmés.
7 bis. **Expliquer, ne pas laisser deviner.** Chaque mécanisme (comment on choisit, comment on étend, ce qui garantit quoi) est écrit dans le texte et, si c'est une étape de la méthode, montré dans la figure qui en parle. Un lecteur ne doit rien reconstituer.
7 ter. **Pas de style « IA »** (demande de l'auteur, 12/12/2026 : « ça pue l'IA »). Aucun intertitre en ligne, ni en gras (`\paragraph{…}`) ni en italique (`\emph{Label.}`) : on structure par `\section`/`\subsection` quand le contenu change vraiment, sinon par une phrase de transition. Tics proscrits : « X is what Y », « not X but Y », « This is why », les enchaînements de deux-points (« A: B; C: D »), « Two lessons follow », « the price is », « at no cost », « in other words », les triades rhétoriques, les guillemets d'ironie. On écrit comme un article de mathématiques : phrases déclaratives, « we », renvois numérotés.
8. **Notations réservées** (voir la table de `SPEC_PAPIER.md`). Les remplacements qui suivent ont déjà été faits ; ne pas réintroduire les anciennes formes.

   | Objet | Notation | Ne pas réutiliser |
   |---|---|---|
   | erreur de modèle | $\nu$ | pour un nœud ($\chi$) ou la nouveauté ($\mathrm{nov}$) |
   | ensemble actif du registre | $\mathcal J$ | $J$, qui désigne la valeur |
   | perte de calibration | $\mathcal L$ | $L$, réservé aux constantes de Lipschitz |
   | budget | $B$ | pour la largeur du faisceau ($b$) |
9. **Les nombres** cités dans le texte viennent d'un run archivé dans `output/`. Un nombre nouveau passe par `tools/paper_numbers.py` dès que c'est possible.
10. **Athena et le mod sont deux projets distincts** : on ne les mélange jamais, et on ne touche pas au répertoire du mod.
11. **Aucun pays nommé comme pays joué** (demande de l'auteur, 16/12/2026). Le papier ne cite ni l'Allemagne ni son score ; il dit « one major power ». Le score $Z$ est quelconque (demande de l'auteur, 16/12/2026) : toute fonction de la partie à valeurs dans $[0,1]$, sans forme ni poids imposés ; `def:score` le construit à partir des préférences du joueur. Les essais archivés ont été faits avec l'Allemagne : ne jamais les attribuer à un autre pays.

## Avant chaque commit du papier
`python tools/paper_check.py` doit passer. Le hook `.githooks/pre-commit` le lance automatiquement quand un fichier `.tex` du papier est indexé (`PAPER_REFONTE=1 git commit …` lui passe `--refonte`, seulement après accord explicite de l'auteur). Le script vérifie :
- la compilation et les références indéfinies ;
- l'ordre (aucune référence vers une définition placée plus loin dans le corps, sauf exemples et annexes) ;
- les mots interdits et les notations en collision ;
- que `numbers.tex` est à jour.

Après une compilation du papier, lancer `python tools/publier.py` ; pour le poster (page HTML et figures écrites dans `tools/poster.py`, imprimée par Edge), `python tools/poster.py`. Sont recopiés `Papier.pdf`, `Poster.pdf` et l'image du poster.

Commit et push à la fin de chaque lot, **sans** ligne Co-Authored-By ni Generated-with.

## Faire un lot
Lancer `/lot-papier` : la commande lit `PLAN.md`, prend le premier lot non coché, le fait, lance les vérifications et la relecture, compile, envoie le PDF et pousse.
