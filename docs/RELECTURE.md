# Rapport de relecture : paper_outline.tex (version b0981af)

Relu comme un rapporteur de revue de mathématiques appliquées : sections 1 à 6, annexe A, structure des sections 7 et 8.

## Jugement d'ensemble

Le fond est là : un résultat principal clair (le transfert par le rang, Théorème `thm:rank`), des certificats calculables, un théorème de convergence honnête sur ses limites, et des expériences sérieuses. **La forme empêche de le voir.** Le lecteur ne trouve nulle part l'algorithme en une page. Il rencontre les pièces (calibration, recherche) avant de savoir à quoi elles servent. Il doit aller en annexe pour lire des définitions dont le texte principal a besoin. Et il bute sur des symboles qui veulent dire deux choses.

## Problèmes majeurs

**M1. La méthode n'est jamais énoncée d'un bloc, avant ses pièces.**
- §3 (calibration) et §4 (recherche) viennent avant la §5, qui dit enfin ce qu'est la boucle.
- La Procédure `proc:loops` numérote ses étapes « optimisation (B3), audit (B2), réparation (B1) » : elle parle de *deux* boucles mais en nomme trois.
- La figure de la boucle et toutes les expériences numérotent autrement : 1 recherche, 2 audit, 3 calibration, 4 extension.
- Le vocabulaire (audit, itération, budget) n'est défini qu'au milieu de la §5, alors que la §3 s'en sert.

→ Une section « La méthode » courte, juste après le transfert : l'algorithme en quatre étapes, la figure, le vocabulaire. Les sections suivantes reprennent les étapes dans l'ordre.

**M2. Des définitions du texte principal sont en annexe.**
- CVaR (utilisé dès la définition de la valeur).
- Équivalence / TOST (critères d'arrêt C2–C3, stagnation).
- Différences appariées, Bonferroni, intervalle de Wilson.
- Résidu (procédures `proc:loops` et `proc:expand`), sensibilité et identifiabilité (critère pénalisé).
- Valeur robuste $P_\psi$ (étape de réparation).

Il y a pire : *résidu* est défini deux fois, différemment. En §3 c'est l'écart de score d'un audit ; en annexe, c'est un écart de variables d'état.

→ Tout ce que les énoncés du corps utilisent passe dans le corps : l'outillage statistique dans le cadre, l'identifiabilité dans la calibration. Une seule définition du résidu dans le corps (celle des scores) ; celle des variables d'état devient un détail d'implémentation. $P_\psi$ sort de la boucle, car aucune expérience ne s'en sert. L'annexe ne garde que ce que le corps n'utilise pas.

**M3. La théorie décrit une méthode plus ancienne que celle que valident les expériences.**
- La Procédure `proc:expand` (étape 4) classe les candidats par Morris.
- Les expériences 13 à 16 montrent que Morris échoue, que le nommage par erreur hors échantillon marche, et que le déclencheur doit être calculé sur un ajustement aux moindres carrés.
- Le lecteur de la §3 apprend donc une procédure que la §7 abandonne.

→ Énoncer l'étape 4 telle qu'elle est validée : un déclencheur (test du chi-deux sur les résidus d'un ajustement aux moindres carrés, à deux itérations consécutives), puis un nommage (erreur hors échantillon de chaque candidat libéré à tour de rôle), puis une acceptation. Morris reste un pré-filtre facultatif quand les candidats sont nombreux.

**M4. Notations en collision.**

| Symbole | Sens 1 | Sens 2 | Correction |
|---|---|---|---|
| $\nu$ | erreur de modèle (H1) | nœud de l'arbre ; nouveauté d'une politique | nœud → $\chi$, nouveauté → $\mathrm{nov}$ |
| $J$ | valeur | ensemble actif du registre ($\Psi_J$, $\lvert J\rvert$) | ensemble actif → $\mathcal J$ |
| $B$ | budget en parties | largeur du faisceau | faisceau → $b$ |
| $L$ | perte de calibration | constantes de Lipschitz $L_{\mathrm H}$, $L_{\mathrm A}$ | perte → $\mathcal L$ |
| $\Delta$ | $J_{\mathrm H}-J_{\mathrm A}$ | pas de Morris ; perturbation de l'arbre ; différence de l'équivalence | renommés |
| $J^{\mathrm{rob}}$ / $J_{\mathrm{rob}}$ | valeur robuste à l'adversaire | valeur robuste aux paramètres | la seconde disparaît avec $P_\psi$ |

**M5. Redites et ordre de l'introduction.**
- Deux paragraphes « plan », dont l'un décrit encore l'ancien format des expériences.
- Trois passes sur la littérature : le paragraphe des travaux liés, la table « Relation to the literature », puis les blocs d'ouverture.
- La table qui résume toutes les garanties est cachée à la fin de la §5, alors que c'est la carte du papier.

→ Un seul plan, à jour. La table des garanties remonte dans l'introduction, à côté des résultats A–C. Le paragraphe des travaux liés reste le panorama ; les blocs d'ouverture ne gardent que l'origine *précise* de chaque outil, sans re-citer tout le panorama.

**M6. La « boîte à outils statistique » est éclatée.**
- Hoeffding, borne d'union et sélection sont en §2.1.
- Différences appariées, Bonferroni, Wilson et équivalence sont en annexe A.

→ Les regrouper dans une sous-section « Estimer des valeurs à partir de parties » du cadre, une fois pour toutes.

## Problèmes mineurs
- Le cas test récurrent (le jeu de contrôle synthétique) est présenté dans le cadre puis jamais suivi : c'est un banc d'essai, il va avec les bancs (§ Expériences).
- Le paragraphe « Observation » duplique la définition `def:pomdp` de l'annexe : on garde une seule version, dans le corps.
- Le Théorème `thm:both` (sélection à partir d'estimations) est placé après les certificats, alors qu'il prolonge l'inégalité de simulation : il se place juste après elle.

## Structure proposée

| § | Contenu | D'où vient le contenu |
|---|---|---|
| 1 | Introduction : problème, approche, résultats A–C, table des garanties, travaux liés, plan | §1 actuelle, plus la table de fin de §5 |
| 2 | Cadre : objectif, politique, valeur (avec CVaR), simulateur, registre, audits, résidus, bruit, G\*, ensemble ε-bon ; **estimer des valeurs** (Hoeffding, union, sélection, malédiction du vainqueur, appariement, Bonferroni, Wilson, équivalence) | §1.1, §2.1, §3.2 (audits), annexe A |
| 3 | Du simulateur au jeu : inégalité de simulation, sélection à partir d'estimations, écart de rang, certificats | §2.2–2.3 |
| 4 | **La méthode** : l'algorithme en 4 étapes, la figure, le vocabulaire, la règle d'audit | §5 actuelle (début) |
| 5 | Étape 1 : chercher dans Athena | §4 |
| 6 | Étapes 3 et 4 : ajuster et étendre le simulateur (critères, identifiabilité, calcul, extension validée, croissance de l'espace des stratégies) | §3, plus l'identifiabilité de l'annexe D |
| 7 | Ce que la boucle garantit : arrêt, convergence, précision à chaque itération, certificat, vitesse, garantie locale | §5 actuelle (suite) |
| 8 | Adversaires | §6 |
| 9 | Expériences | §7 |
| 10 | Discussion | §8 |
| Annexes | compléments statistiques non utilisés par le corps, score de l'Allemagne et niveaux de validation, implémentation, exemples, campagnes antérieures, figures | inchangé, allégé |

## Ce qui ne change pas
Les énoncés et leurs preuves, les nombres, les figures, les expériences.
