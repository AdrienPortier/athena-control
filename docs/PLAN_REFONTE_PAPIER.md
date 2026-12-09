# Plan de refonte du papier : un texte mathématique, pas un rapport

## 1. Diagnostic (état au 9 déc., 60 pages, 7 parties, ~25 sections, ~150 étiquettes)

- Plusieurs fils à la fois : théorie du transfert, statistique, paramétrage, recherche, algorithme, expériences, historique des essais, généralisation. Le lecteur ne voit pas quel résultat porte quoi.
- Trop de niveaux de titres (partie, section, sous-section, paragraphes titrés) : la table des matières décrit un catalogue, pas un argument.
- Des résultats noyés dans des remarques, des exemples longs, des notes sur l'état d'avancement (« not run », « planned »).
- Des expériences racontées (chronologie des runs) au lieu d'être résumées par un tableau et une conclusion.
- Des éléments d'ingénierie (implémentation, niveaux de validation, historique des campagnes) au même rang que les théorèmes.

## 2. Le fil rouge (une phrase, une chaîne de résultats)

**Question unique** : une politique trouvée dans un simulateur imparfait, corrigé par quelques parties jouées dans le jeu, vaut combien de moins que la meilleure politique du jeu, et peut-on le certifier ?

Chaîne :

1. **Transfert** : perte de valeur ≤ 2δ (lemme de simulation, connu) ; **≤ 2 δ_rank** (résultat nôtre, seul le classement compte).
2. **Mesure** : δ_rank n'est connu qu'à travers des parties bruitées ; précision t des audits, certificat 2(δ̂_rank + t), forme unilatérale.
3. **Ajustement** : quelles constantes du simulateur ajuster et par quel critère (pire cas, pénalisé, rang) ; identifiabilité.
4. **Recherche** : comment produire les candidats dans le simulateur (entonnoir, arbre à rollouts, dates de coupe aléatoires), sans biaiser la valeur rapportée.
5. **Boucle** : alterner recherche et audit ; arrêt ; garantie de convergence et ses limites (couverture impossible dans un schéma catégoriel, d'où une garantie locale).
6. **Preuves expérimentales** : chaque énoncé est confronté à une vérité connue (jeu synthétique de contrôle, boîte noire générique).
7. **Portée** : adversaires, autres jeux, limites.

Chaque section commence par la phrase « ce qui est établi ici » et finit par « ce que la suivante en tire ».

## 3. Plan cible (corps ≈ 35 pages, annexes ≈ 15)

| § | Titre | Contenu | Sort de l'existant |
|---|---|---|---|
| — | Résumé + Introduction (2 p.) | problème, **trois résultats annoncés** (A : inégalité de rang ; B : certificat à échantillon fini ; C : convergence/garantie locale), tableau standard/ajouté, plan | réécrit ; fusionne l'intro actuelle et le tableau de contributions |
| 1 | Cadre et notations (2 p.) | jeu, simulateur, politique, valeur J, constantes ψ ; **tableau de notations unique** ; score de l'Allemagne en une demi-page | fusionne Setting + Objective ; le détail de Z_GER va en annexe |
| 2 | Du simulateur au jeu (4 p.) | lemme de simulation, **théorème de rang**, forme unilatérale, version à échantillon fini (Hoeffding, borne uniforme, sélection) | remplace Statistical tools + Alignment ; le reste de la statistique va en annexe A |
| 3 | Ajuster le simulateur (4 p.) | critères, pénalisation = ridge, identifiabilité, croissance du modèle (règle d'acceptation, grand livre d'erreur) | fusionne Parameter spaces (engine) + psi update + growth |
| 4 | Chercher dans le simulateur (4 p.) | principe « proposer puis évaluer sur graines fraîches », entonnoir, arbre à rollouts + dates aléatoires ; l'arbre à faisceau devient une remarque | fusionne la Partie IV actuelle |
| 5 | La boucle et sa garantie (5 p.) | procédure, tests d'arrêt, théorème de convergence (H1–H4), certificat, taux (résultat négatif), garantie locale, borne finie en k | fusionne Two-loop + Convergence |
| 6 | Adversaires et joueurs humains (2 p.) | erreur de couverture ε_B, une proposition, un exemple | raccourci de la section actuelle |
| 7 | Expériences (8 p.) | E1 jeu synthétique de contrôle (tableau des runs + conclusion), E2 boîte noire générique (+ dure, + critère de rang), E3 tableau des vérifications du code | réécrit ; le récit chronologique disparaît |
| 8 | Discussion (2 p.) | ce qui est établi / non établi (**un seul tableau d'état**), autres jeux, cinq directions en une page | fusionne Partie VII |
| A–F | Annexes | A statistique complète ; B niveaux de validation et exemple niveau 0 ; C implémentation ; D schéma de décision et registre ; E expériences anciennes sur le vrai jeu (leçons) ; F figures | déplacements, pas de pertes |

Titres : sections numérotées et quelques sous-sections seulement quand elles dépassent deux pages ; plus de paragraphes titrés dans le corps ; table des matières sur deux niveaux, lisible comme un argument.

## 4. Règles d'écriture

1. Ordre : énoncé, preuve (courte), **un commentaire de trois lignes au plus**.
2. Un exemple par section au maximum, seulement s'il change la compréhension.
3. Tout résultat est étiqueté **[connu, source]** ou **[nôtre]** dans son titre ou sa première ligne.
4. Une notation, une définition, un endroit (tableau de notations au §1) ; rappel en une ligne à l'usage lointain.
5. Pas de commentaire méta dans le corps (« not run », « à confirmer », « planned ») : tout cela va dans le tableau d'état du §8.
6. Les expériences : protocole en quatre lignes, tableau ou figure, **une** conclusion chiffrée, **une** limite. Légendes autonomes (déjà fait).
7. Les chiffres vivent dans les tableaux, pas dans la prose.
8. Longueur cible du corps : 35 pages, contre 60 aujourd'hui.

## 5. Ce que je propose de couper ou déplacer (à valider)

- **Déplacer en annexe** : historique des campagnes sur le vrai jeu (aujourd'hui « Earlier experiments »), niveaux de validation (garder une phrase et le tableau), implémentation, score de l'Allemagne en détail, statistique non utilisée dans les théorèmes (Wilson, CUSUM, Spearman, équivalence).
- **Rétrograder en remarque** : arbre à faisceau, « Place of the tree », « Alternatives considered », « Order of priority ».
- **Supprimer** : les introductions de parties (remplacées par la première phrase de chaque section), les exemples qui répètent un tableau, les paragraphes « Why these design choices ».
- **Garder dans le corps** : 8 figures au plus (schéma de la méthode, convergence générique, jeu synthétique, certificat contre regret, balayage de ψ_civ, adversaires, écart de rang, remplissage).

## 6. Exécution

Travail dans un nouveau fichier `docs/paper_v2.tex` (l'ancien reste la source de référence et compile toujours), reprise des énoncés et des preuves en les resserrant, puis suppression de l'ancien une fois le nouveau complet.

| Lot | Contenu | Estimation (mon temps) |
|---|---|---|
| R1 | squelette, tableau de notations, introduction avec les trois résultats | 1 h |
| R2 | §1–§2 (cadre, transfert, théorème de rang, échantillon fini) | 1,5 h |
| R3 | §3–§4 (ajustement, recherche) | 1,5 h |
| R4 | §5–§6 (boucle, garantie locale, adversaires) | 1,5 h |
| R5 | §7 (expériences resserrées, y compris le run corrigé de l'écart type) et §8 | 1,5 h |
| R6 | annexes, références croisées, relecture, 2 compilations, audit d'ordre | 1 h |

Total environ 8 h de travail, sans CPU lourd : compatible avec les runs en cours.

## 7. Décisions qui sont les tiennes

1. Accepter de passer les expériences anciennes sur le vrai jeu et les niveaux de validation en annexe (le corps ne parle que de la méthode et de ses preuves).
2. Accepter que le **théorème de rang soit le résultat vedette** (annoncé dans l'introduction), avec le certificat à échantillon fini et la garantie locale, au lieu d'une présentation à parts égales de tout.
3. Accepter la cible de 35 pages dans le corps.

## 8. État au 9 déc. (lots R1 à R6 faits)

`docs/paper_outline.tex` (ex paper_v2) (54 pages : corps 26 p., annexes A à F) est généré par `tools/build_v2.py` + `tools/v2_sections.py` à partir des énoncés de `paper_outline.tex` (repris tels quels) et d'un texte de liaison neuf. Corps : 1 Introduction (3 résultats A à D, tableau standard/ajouté), 2 Cadre et notations, 3 Du simulateur au jeu (théorème de rang, certificat à échantillon fini), 4 Ajuster le simulateur, 5 Chercher dans Athena, 6 Les deux boucles et leur garantie (dont garantie locale κ), 7 Adversaires, 8 Expériences, 9 Discussion (tableau d'état, autres jeux, cinq directions). Annexes : A statistique, B score de l'Allemagne et validation, C implémentation, D définitions et exemples, E campagnes anciennes, F figures. L'ancien papier reste la référence jusqu'à validation. À faire : relecture du fond (redites sur le critère pénalisé, §4), figures clés dans le corps, run corrigé (sd 0,0043) dans le tableau des runs.

**Remplacement fait (9 déc.)** : la v2 est maintenant `docs/paper_outline.tex` (source à éditer directement). Ancien papier : `docs/archive/paper_outline_v1.tex`. Générateur et sections : `tools/archive/` (historique, ne plus utiliser).
