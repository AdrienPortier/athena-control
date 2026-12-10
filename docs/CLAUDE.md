# Règles du papier (docs/)

Ce fichier est relu à chaque session qui touche `docs/`. Il remplace les consignes qu'on répétait à chaque prompt.

## Où est quoi
- `paper_outline.tex` : le fichier maître. Il ne contient que le préambule et les `\input`. Le texte est dans `sections/NN_nom.tex`, un fichier par section.
- `SPEC_PAPIER.md` : la thèse, les résultats, la structure cible et la table des notations. **C'est la référence.** Toute modification qui s'en écarte met d'abord la spec à jour.
- `PLAN.md` : les lots restant à faire, cochés au fur et à mesure.
- `RELECTURE.md` : la grille de relecture (problèmes majeurs, structure). On relit avec cette grille à la fin de chaque lot.
- `sections/numbers.tex` : les nombres générés depuis les résultats (`tools/paper_numbers.py`). Ne jamais l'éditer à la main.

## Règles d'écriture
1. **Aucune notion avant son introduction.** Chaque définition est précédée d'une phrase « pourquoi ». Le corps n'utilise aucune définition placée en annexe : l'annexe ne contient que des exemples, l'implémentation, l'historique et des outils que les énoncés n'utilisent pas.
2. **Les sections théoriques s'ouvrent sur le bloc `opening`** : Why / Where it comes from (l'article d'origine, ce qu'il a fait et comment) / What is done here / What to expect.
3. **Les expériences** utilisent `\exper{titre}{exp:label}`, puis quatre paragraphes : *Question* (avec le résultat testé, s'il y en a un), *Setting*, *Expectation* (écrite à la main **avant** de lire le résultat ; si elle a été écrite après coup, on met `$^\dagger$`), *Result* (le résultat, puis ce qu'il dit, et si l'attente était juste). Chaque nouvelle expérience a sa ligne dans `tab:explist`.
4. **Chaque figure** redéfinit ses quantités dans sa légende et montre une référence : 0, le bruit d'un audit, ou une borne.
5. **Vocabulaire imposé.**
   - On dit *gap to the optimum*, noté $G^\star$, mesuré contre le vrai optimum. Jamais « regret », et jamais $\Delta^\star$ (car $\Delta$ désigne déjà $J_{\mathrm H}-J_{\mathrm A}$).
   - Les paramètres du petit jeu sont $\psi_1,\dots,\psi_4$, et $\psi_5$ est le leurre. Ils n'ont aucune interprétation.
   - Le jeu de contrôle synthétique ne contient aucune notion propre à HOI.
6. **Notations réservées** (voir la table de `SPEC_PAPIER.md`). Les remplacements qui suivent ont déjà été faits ; ne pas réintroduire les anciennes formes.

   | Objet | Notation | Ne pas réutiliser |
   |---|---|---|
   | erreur de modèle | $\nu$ | pour un nœud ($\chi$) ou la nouveauté ($\mathrm{nov}$) |
   | ensemble actif du registre | $\mathcal J$ | $J$, qui désigne la valeur |
   | perte de calibration | $\mathcal L$ | $L$, réservé aux constantes de Lipschitz |
   | budget | $B$ | pour la largeur du faisceau ($b$) |
7. **Les nombres** cités dans le texte viennent d'un run archivé dans `output/`. Un nombre nouveau passe par `tools/paper_numbers.py` dès que c'est possible.
8. **Athena et le mod sont deux projets distincts** : on ne les mélange jamais, et on ne touche pas au répertoire du mod.

## Avant chaque commit du papier
`python tools/paper_check.py` doit passer. Le hook `.githooks/pre-commit` le lance automatiquement quand un fichier `.tex` du papier est indexé. Le script vérifie :
- la compilation et les références indéfinies ;
- l'ordre (aucune référence vers une définition placée plus loin dans le corps, sauf exemples et annexes) ;
- les mots interdits et les notations en collision ;
- que `numbers.tex` est à jour.

Commit et push à la fin de chaque lot, **sans** ligne Co-Authored-By ni Generated-with.

## Faire un lot
Lancer `/lot-papier` : la commande lit `PLAN.md`, prend le premier lot non coché, le fait, lance les vérifications et la relecture, compile, envoie le PDF et pousse.
