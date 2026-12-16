# Ce qu'il reste à faire

Mis à jour le 10 déc. 2026. Le détail des lots J à M est dans `PLAN_V11.md`. HOI4 ne fait pas partie de ce plan.
Ordre : **R → J → K, avec L et M en parallèle de K**.

## Reconstruire les mécanismes cachés (plan approuvé le 16/12/2026)
Deux buts : Athena classe les stratégies comme le jeu, et une liste de formules cachées retrouvées, entre variables observables (`notes/REGISTRE_MECANISMES.md`). Un second agent relit chaque lot avant l'auteur. Chaque partie est annoncée avec sa durée et attend son accord.
- [x] 0. Voies d'observation : sauvegardes protégées (`tools/save_guard.py`), `modifier@`, sauvegardes datées par `tests/`, champ `speed` (`python tools/run_probe.py --step0`, moins de 10 min). Sans lecture de la production et de l'efficacité à dates rapprochées : arrêt et compte rendu. Fait le 16/12 : sauvegardes datées, `modifier@` et `speed` marchent ; `speed(D)` = base × Σ efficacités(D−1) × (1 + M), 64 chaînes sur 64 (compatible, non certifié).
Durée des parties (auteur, 16/12/2026) : une seule année ne suffit pas pour certains mécanismes (guerre, occupation, résistance, paix, organisations industrielles). Les observations vont jusqu'en 1942 quand le mécanisme le demande, avec des paires de jours réparties sur toute la durée.
Changement (auteur, 16/12/2026) : « pourquoi ne pas faire tout d'un coup en enregistrant beaucoup de variables ? » Un grand enregistrement unique (1936-1942, paires de jours réparties, environ 150 modificateurs journalisés : `python tools/run_probe.py --step0 --all 150 --pairs …`) ; chaque sauvegarde contient tout l'état. Les domaines s'analysent ensuite sur ces données sans relancer ; seule la certification demande des interventions, regroupées.
État au 16/12/2026 au soir : pilote pénurie mené jusqu'au laboratoire (règle `C-res2`, non certifiée : 2 chaînes inexpliquées sur 134 au laboratoire 3). Grand enregistrement 1936-1942 fait (`tools/daily.py`, `discover.py`, `save_build.py`) : construction et conformité suivent les règles publiées (vérifiées, à compléter avec les jetons `production_speed_<bâtiment>_factor`). Suite : expliquer les exceptions, laboratoire neuf, puis recherche, carburant, organisations industrielles.
- [ ] 1. Dictionnaire des variables, triage des mécanismes (fichiers / publié / inconnu), effet de chaque règle sur le classement (environ 8 h de calcul), écarts du niveau 0.
- [ ] 2. Laboratoire économique : cellules à industrie identique sans guerre, deux témoins, loi de tirage, m et α.
- [ ] 3. Pilote : un mécanisme économique inconnu et certifiable.
- [ ] 4. Série : trois mécanismes certifiés.
- [ ] 5. Chargeur sauvegarde → Athena (à chiffrer avant).
- [ ] 6. Choix de l'IA, puis campagnes et classement contre le jeu.
Le papier n'est pas refondu avant trois mécanismes certifiés ; d'ici là seule la section 6 est retouchée.

**Suspendus par ce plan** : les interrupteurs de combat et les relances des expériences Forge (sections ci-dessous).

## Reconstruire les formules dans le jeu (monde de laboratoire, 16/12/2026)
Chaque essai est annoncé à l'auteur, avec sa durée, avant d'être lancé.
- [ ] `python tools/run_probe.py --lab no_dice` : les deux cellules témoins donnent-elles les mêmes relevés ? (2 à 3 min, 7 au plus)
- [ ] Puis les interrupteurs un par un : `threshold`, `hit_law`, `vanilla` (tools/lab_mod.py), et les hypothèses comparées aux relevés.
- [ ] Cellules d'économie (industrie identique, sans guerre) pour la construction et la production.
- [ ] Écrire le moteur d'hypothèses : ensembles de prédiction, élimination, choix de la configuration suivante, régression symbolique, certificat. Le registre des résultats est `notes/REGISTRE_MECANISMES.md`.

## Suspendu : relancer les expériences pour de vrais résultats (demandé le 16/12/2026)
Les runs peuvent être longs. On veut savoir ce que la méthode atteint quand on lui laisse le budget.
- [ ] Découverte de règles (exp. 4) : plus d'itérations, d'audits et de parties par audit, plus de runs, jusqu'à voir si les quatre règles cachées sont toutes débloquées (aujourd'hui 2 runs sur 20 en trouvent trois, les raids jamais). Sinon, dire pourquoi (effet sous le bruit, imitation par une fausse règle) et à partir de quel budget.
- [ ] Croissance de la stratégie (exp. 5) : la règle de réaction n'est acceptée que dans 2 runs sur 20 ; la relancer avec un moteur dont les règles ont été découvertes.
- [ ] Les autres expériences (1, 2, 3, 6, 7) avec plus de runs et de plus grands budgets ; certificats à partir de beaucoup plus de parties par audit.
- [ ] Mettre à jour ensuite numbers.tex, les figures, le papier et le poster.
- [ ] Poster : pas assez complet (auteur, 16/12/2026). L'enrichir de figures en même temps que celles du papier sont regénérées (certificats, coût en parties, croissance de la stratégie, exploits par méthode…).

## R. Restructurer le papier en article mathématique avec expériences. Fait

Règle de rédaction pour tout le papier : **une notion n'est jamais utilisée avant d'avoir été introduite**. Chaque section et chaque notion importante s'ouvrent sur un court bloc fixe :
1. **Pourquoi** : le besoin, dit en une ou deux phrases.
2. **Origine** : l'article d'où vient l'idée, ce qu'il fait et comment. C'est une courte digression.
3. **Ce qu'on fait ici** : ce qu'on reprend, ce qu'on change.
4. **Ce qu'on attend** : le résultat attendu, et pourquoi.

Structure cible :

| § | Contenu | Changement par rapport à aujourd'hui |
|---|---|---|
| 1 | Introduction : le problème sur un exemple, l'approche en une figure, les résultats A–D, les travaux liés, le plan du papier | ajout d'un paragraphe « plan du papier » et d'un « comment lire les expériences » |
| 2 | Cadre : le jeu, les politiques, la valeur, le simulateur et ses paramètres, les audits, le gap to the optimum G\* | chaque définition est précédée de son « pourquoi » ; G\* est défini ici |
| 3 | Du simulateur au jeu : estimation, inégalité de simulation, écart de rang, certificats | bloc d'ouverture ; origine de chaque résultat (Kearns–Singh, Ho, Hoeffding, Thurstone) |
| 4 | Ajuster le simulateur : les trois critères, la croissance des paramètres | bloc d'ouverture ; origine (Kennedy–O'Hagan, identification) |
| 5 | Chercher dans le simulateur : entonnoir, arbre, dates aléatoires | bloc d'ouverture ; origine (multi-fidélité, rollouts) |
| 6 | Les deux boucles et leur garantie | bloc d'ouverture ; origine (space mapping, régions de confiance, bandits lipschitziens) |
| 7 | Adversaires | bloc d'ouverture ; origine (optimisation robuste) |
| 8 | Expériences : protocole, bancs, puis une sous-section par étape de la boucle | voir ci-dessous |
| 9 | Discussion : la table « établi / pas établi », les limites, les directions | inchangée sur le fond |

Expériences (§8) :
- **8.1 Comment les expériences sont rapportées.**
  - Chaque expérience est une sous-sous-section, numérotée et titrée, donc visible dans la table des matières.
  - Elle suit toujours les mêmes rubriques : *Question*, *Résultat théorique testé*, *Dispositif*, *Attente à la main*, *Référence*, *Résultat*, *Conclusion*.
  - Une table recense toutes les expériences : numéro, question, banc, figure, et un verdict (conforme ou contraire à l'attente).
- **8.2 Les bancs d'essai** : le petit jeu, le banc complet (lot J), la copie secrète du moteur, la boîte noire. Pour chacun : ce qu'il teste, et pourquoi il est construit ainsi.
- **8.3 Démonstration** : un run pas à pas, puis l'extension du domaine.
- **8.4 Calibration**, **8.5 Extension**, **8.6 Recherche**, **8.7 Adversaires**, **8.8 Bancs génériques**, **8.9 Vérification du code**.

Réalisé : le cadre est resté au §1.1 et les expériences sont au §7 (et non au §8). On compte 28 expériences numérotées, chacune une sous-sous-section au modèle, et une table au §7.1. Les sections 2 à 6 ont chacune un bloc d'ouverture, et chaque définition du §1.1 a son « pourquoi ». Les attentes des expériences lancées avant ce format sont marquées *reconstructed*. Dans la suite du plan, §8.x se lit §7.x.

Tâches :
- [x] Définir en LaTeX le modèle d'expérience (rubriques fixes) et la table des expériences.
- [x] Réécrire chaque expérience au modèle. Plus de pavés : une rubrique fait au plus un paragraphe.
- [x] Ajouter le paragraphe « plan du papier » et le §8.1.
- [x] Ajouter les blocs d'ouverture (pourquoi, origine, ce qu'on fait, ce qu'on attend) aux sections 3 à 7.
- [x] Vérifier qu'aucune notion ni aucun renvoi n'est utilisé avant d'être introduit (`tools/paper_order.py`).
- [x] Compiler, relire les pages, pousser.

Relecture appliquée ensuite (`docs/RELECTURE.md`) : nouvelle section « La méthode » (§4), cadre en section propre avec toute la boîte à outils statistique (§2), étape 4 énoncée telle que validée, notations dédoublées ($\chi$, $\mathcal J$, $\mathcal L$, $b$), plus aucune définition du corps en annexe. Les expériences sont désormais au §9.

## C. Version courte (12 pages). Remplacée par E : les cases non cochées ci-dessous sont caduques
Réalisé : papier réécrit en 7 sections. Le banc unique est le banc de référence (ex-lot J), avec 3 expériences (convergence, erreur, extension), 60 runs et 3 figures ; la section HOI4 est honnête sur ce qui reste.

Le papier sera posté sur LinkedIn comme projet personnel. Il doit se lire comme un vrai papier, en une vingtaine de pages. La structure cible et le budget de pages sont dans `SPEC_PAPIER.md`.
- [ ] Introduction réécrite autour de l'enjeu : une partie de HOI4 prend des heures. On reconstruit le jeu dans un simulateur rapide (Athena) en retrouvant la stratégie et les constantes du moteur à partir de quelques parties.
- [ ] Cadre et méthode ramenés à l'essentiel : la boucle en 4 étapes et une figure. La recherche dans Athena tient en un paragraphe.
- [ ] Garanties regroupées en une section : transfert ($2\delta$, par le rang), convergence jusqu'à $2\nu$ et vitesse, extension. Les preuves passent en annexe.
- [ ] Expériences sur **un seul banc**, le petit jeu à deux phases, en 4 à 5 pages :
  - [ ] comportement asymptotique : vitesse mesurée contre la théorie ;
  - [ ] analyse de l'erreur : $G^\star$ contre la borne ;
  - [ ] extension vue graphiquement, sur une coupe à une dimension : le jeu, Athena avant extension, Athena après.
- [ ] Une section « Application à HOI4 » : ce qui est reconstruit, le coût d'une partie, ce qui a été fait et ce qui reste.
- [ ] Coupé :
  - les adversaires ;
  - les autres bancs ;
  - les 28 expériences ;
  - la boîte à outils statistique ;
  - les détails de recherche.

  Tout cela reste disponible dans l'historique git (version longue : commit 4a4c38e).

## D. Retour de la double boucle et de la théorie. Fait
Demande de l'utilisateur : remettre la figure de la double boucle, montrer la croissance des deux domaines (moteur et stratégie), réintégrer les théorèmes retirés (certificats, arrêt, conditions).
- [x] Figure de la double boucle (TikZ) : boucle interne ψ, θ ; boucle externe de croissance ; arrêt.
- [x] Figure des espaces emboîtés Ψ_J et Π_j, instanciés sur le banc de référence.
- [x] Garanties : certificat sur les audits, précision après chaque ajustement, borne à tout k, convergence des constantes, critères d'arrêt S1–S4 et ce qui est certifié, croissance des stratégies (procédure et propriétés). Preuves en annexe.
- [x] Expérience « certificat » (boucle relancée pour enregistrer le certificat) et expérience « croissance des stratégies » (`tools/control_strategy.py`).

## E. Version moyenne en parties (≈ 35 pages). Fait
Demandes du 11/12/2026 : réintégrer ce que la version longue avait d'intéressant hors expériences, recentrer sur « une boîte blanche qui réplique une boîte noire testable », et revenir à la structure en parties de la version du 9/12 (table des matières), en restant concis.
- [x] Titre, résumé et introduction recentrés sur boîte blanche / boîte noire.
- [x] Sept parties : problème et objets (cadre, banc de référence comme cas fil rouge, objectif de l'Allemagne) ; outils (statistiques, alignement simulateur–jeu, niveaux de validation, existence) ; ce qu'on ajuste (constantes, choix de la stratégie) ; recherche (principe, entonnoir, arbre, choix) ; correction et garanties (double boucle, convergence, arrêt, croissance, adversaires, implémentation) ; expériences (5 sur le banc, HOI4) ; au-delà (établi, autres jeux, directions).
- [x] Expérience « certificat » : valide partout mais non informatif à 40 parties par audit (0,80 → 0,88) ; texte honnête.
- [x] Expérience « croissance des stratégies » avec gain minimal ε = 0,01 (sans lui, le leurre passait 14 fois sur 20).

## F. Découverte de dimensions du moteur
Demande du 11/12/2026 : le moteur part de n variables de base ; trouver une exploration qui ajoute « une dimension », itérativement, jusqu'à converger vers le nombre adéquat (l'itération suivante n'améliore plus le moteur).
- [x] Grammaire d'extensions neutres à 0 dans Athena (`hoi/control_game.py`, `GRAMMAR`, 43 extensions dont 4 vrais mécanismes) ; le jeu et l'ancien Athena sont inchangés.
- [x] Méthode (section « Discovering a dimension ») : score de Rao pour classer sans jouer, audits là où les candidats divergent (Box–Hill), test hors échantillon ; Prop. « What the score measures » et « Convergence in dimension », preuves en annexe.
- [x] Figure d'ensemble de la méthode reprise du schéma global de la version longue (fixé avant le run, deux familles, boucle, croissance, test d'arrêt, ce qui est certifié / pas).
- [x] Expérience 4 refaite en découverte (`tools/control_discover.py`, 20 runs + 20 sans découverte, 60 min) : le moteur passe de 6 à 9,5 constantes et s'arrête (70 % des runs), G* 0,311 → 0,117 ; bonus de mélange trouvé 13/20, délai 10, adaptation 8, raids 0 ; prédiction juste sur la forme, fausse sur le détail (écrit tel quel).

## G. Nuit du 11 au 12/12/2026 (autonomie, choix notés dans `docs/NUIT.md`)
- [x] Expérience 4 terminée (découverte) : figure, nombres, résultat comparé honnêtement à la prédiction écrite avant le run.
- [x] Relecture complète avec la grille de `RELECTURE.md` : notions avant usage, redites, accord théorie–expériences, surtout les sections nouvelles (croissance, stratégies originales, sources dans les titres).
- [x] Énoncés peut-être inutiles : liste argumentée pour le matin, **sans rien couper** (règle d'itération).
- [x] Bibliographie : chaque clé citée existe, chaque entrée est citée, références exactes.
- [x] Figures : chaque légende définit ses quantités et montre une référence (règle 4).
- [x] PLAN.md nettoyé (lot C périmé marqué comme remplacé par E), `paper_check` complet, commit, push, PDF.

## H. Viser HOI : comparer les méthodes, écrire comme un article, brancher le jeu (12/12/2026)
Consignes de l'auteur du 12/12, toutes prises en compte ici :
- les expériences sur le jeu de référence et sur la copie cachée du moteur servent à **comparer les méthodes du papier qui tourneront sur HOI** ; le jeu de banc n'est pas un but, l'oracle n'est qu'un étalon ;
- la double boucle **nomme la méthode** utilisée à chaque étape ;
- procédures en encadrés de pseudo-code ;
- **aucun style « IA »** (intertitres en ligne, tics) ; aucune notion avant sa définition ; outils classiques cités par un manuel ;
- des runs longs sont permis (hors test de lancement du jeu) ;
- HOI4 se lance **sans rien d'apparent** (bureau Windows caché).

### H0. Déjà fait le 12/12
- [x] Constantes mortes : registre 19 entrées, 6 actives, test « toute entrée est lue ».
- [x] Fusions d'énoncés (thm:both, cor:finite, prop:pen).
- [x] Citations par manuels (43 → 39 références).
- [x] Alarme définie avant usage.
- [x] Procédures en pseudo-code.
- [x] Lancement silencieux de HOI4 : bureau caché, sans `-debug`, test réussi (aucune fenêtre, télémétrie complète).
- [x] Première comparaison des recherches (`tools/control_search.py`) : entonnoir, arbre, mélange et recherche à plat plafonnent à 0,08 de l'optimum d'Athena, contre 0,01 pour l'oracle. La recherche limite le résultat.

### H1. Style (fait)
- [x] Partie I, introduction.
- [x] Parties II à VII, annexes, jeu de référence : les 30 `\paragraph{}` remplacés par des phrases de transition, une soixantaine de tics réécrits (résumé compris) ; les résultats à mi-1937 sont présentés comme horizon court.
- [x] Mise en page : plus de sauts de page forcés ni de demi-pages blanches, procédures dans leur cadre, schémas alignés (points sur les courbes).
- [x] Croissance du moteur : deux cas distincts, *libérer une constante écrite* (cas particulier) et *découvrir une dimension* (la méthode), tab:twocases.
- [x] Section 6.3 « What grows: the dimension, never the domain » ; stratégies flexibles (règles de réaction) ; tableau des tailles retiré (13/12).
- [x] Tout ce qui est propre à HOI4 regroupé dans sa section de la Partie VI (objectif, niveaux de validation, stratégies, constantes, coût) ; le jeu de référence s'appelle **Forge** (13/12).
- [x] `paper_check` refuse `\paragraph{` et les tics « this/which is why », « the price of/is », « at no cost », « in other words », « two lessons », « X is what Y ».

### H2. Méthodes de recherche : toutes comparées sur le moteur répliqué
Banc de la comparaison (consigne du 12/12) : **le moteur de jeu répliqué**, c'est-à-dire la copie cachée du moteur d'Athena qui joue la boîte noire. Le jeu de référence ne sert qu'aux essais rapides et à l'exploit (VI.6). Toutes les méthodes reçoivent le même budget en campagnes simulées et le même compteur de coût.

#### H2a. Méthodes du papier (Partie IV)
- [ ] Entonnoir multi-fidélité, avec entropie croisée itérée (raffinement local).
- [ ] Arbre évalué par rollouts, avec raffinement du chemin retenu (enfants tirés dans une région de confiance autour du parent, comme le dit la définition).
- [ ] Mélange des deux, avec duel final.
- [ ] Recherche à plat (témoin) ; oracle (étalon, hors concours).

#### H2b. Méthodes inspirées de l'apprentissage automatique (à part, nouvelles)
Ajoutées sur la question de l'auteur (12/12). Elles forment un groupe distinct, dans le code (`tools/search_ml.py`), dans les figures (couleur à part) et dans le papier (une sous-section à part de la Partie IV).
- [x] **CMA-ES** (code écrit, `tools/search_ml.py`, essai à une graine) sur les choix continus, les combinaisons discrètes traitées en bandit par demi-réductions successives (successive halving). Référence des boîtes noires bruitées en dimension 10–100.
- [x] **Arbre à fonction de valeur apprise** (code écrit, essai à une graine), à la manière d'AlphaZero : une régression (boosting d'arbres, scikit-learn) apprise sur les parties d'Athena prédit le score final depuis l'état à mi-partie, à la place de la fin par défaut.
- [x] **Optimisation bayésienne** (processus gaussien + amélioration espérée ; code écrit, essai à une graine) pour les petits budgets.

**Stratégies flexibles (remarque de l'auteur, 13/12)** : sur le moteur répliqué, l'espace comparé n'est pas un plan figé. Il contient les règles de réaction déjà présentes (conscription sur seuil, production en boucle fermée, assaut sur seuil) et l'opérateur *raffiner dans le temps* : u ∈ [0,1]^42 par phase (4 phases → 168 coordonnées, ce qui donne à l'arbre son sens). Le papier dit à chaque fois quel vecteur, de quelle taille, et si l'on étend la dimension ou le domaine (section 6.3 du papier, « What grows: the dimension, never the domain »). Les stratégies tirées au hasard capitulent presque toutes (3 sur 3 premières campagnes de la mesure, z = 0) : les méthodes partent d'un voisinage de la stratégie historique (Π₀), pas d'un tirage uniforme.

#### H2c. Comparaison et choix
- [x] Comparaison sur Forge (`tools/search_compare.py` + `tools/search_refined.py`, prédictions écrites avant) : 9 méthodes + étalon, budgets 3·10³–3·10⁶, 20 graines, Athena par défaut et calibré ; 50 min + 2 min. Exp. 1 du papier (`exp:search`, fig. `search_compare.png`, échelles log). Résultat : l'arbre gagne au budget de HOI (0,10 contre 0,14–0,23), l'optimisation bayésienne au grand budget (0,053) ; aucune méthode sous 0,05 (étalon 0,022) ; valeur apprise inutile (erreur 0,07–0,10) ; raffinements : gain faible. Prédiction fausse sauf sur G*.
- [~] Banc du moteur répliqué codé (`tools/h2_bench.py` : copie cachée à 6 facteurs secrets, entonnoir local, CMA-ES, optimisation bayésienne, arbre à 4 phases avec états sauvés ; lancement vérifié). Nuit du 13/12 : arbre puis optimisation bayésienne, 96 campagnes, graine 0. Échelle (graines, méthodes) à décider par l'auteur.
- [ ] Comparaison de toutes les méthodes (H2a + H2b) sur le moteur répliqué : budgets croissants, 20 graines, moteur par défaut et calibré ; G* contre l'optimum connu de la copie cachée. Prédiction écrite avant.
- [x] Méthode par défaut : l'arbre aux budgets du vrai jeu (quelques centaines de campagnes), l'optimisation bayésienne si le budget est cent fois plus grand ; le mélange pour un jeu non comparé. Écrit en « Choosing a search method » et ligne 3 de la double boucle. Le papier dit maintenant que les expériences de la boucle sur Forge cherchent avec l'étalon.

### H3. Partie VI refaite en comparaisons de méthodes (Forge)
Chaque expérience compare les variantes qu'offre le papier, à budget de jeux égal, et finit par « sur HOI, on utilise X ».
- [ ] VI.1 Recherche dans Athena : entonnoir, arbre, mélange, à plat ; l'oracle comme étalon (H2).
- [ ] VI.2 La boucle complète avec la recherche retenue, contre la boucle avec l'oracle : convergence et plancher. Reprend l'ancienne exp. 1.
- [ ] VI.3 Critères de calibration : pire cas, moindres carrés pénalisés, par rang ; G* et erreur selon les jeux joués.
- [ ] VI.4 Bornes et certificats : simulation contre rang, Hoeffding contre sous-gaussien ; lequel sert de règle d'arrêt. Fusion des anciennes exp. 2 et 3.
- [ ] VI.5 Croissance du moteur :
  - constante déjà écrite (registre, cas particulier) contre découverte par la grammaire (Procédure discover), présentées comme deux cas distincts (tab:twocases) ;
  - déclenchement par R contre par le plus grand score. Reprend l'exp. 4 et la piste de H4d.
- [ ] VI.6 Exploit caché dans la boîte noire : **quelle méthode le trouve le plus vite ?** (souhait de l'auteur). Méthodes comparées :
  - les méthodes de recherche (entonnoir, arbre, mélange) ;
  - les règles d'audit (valeur + distance, uniformes, mélange) ;
  - avec et sans le mécanisme dans Athena.

  Mesures : itération et nombre de jeux avant le premier audit dans l'exploit, puis avant que la stratégie choisie y soit ; comparaison à la borne de la Prop. reach. Le code de l'exploit est déjà dans `hoi/control_game.py` (`EXPLOIT`). Remplace le run « exploit » arrêté, qui cherchait avec l'oracle.
- [ ] VI.7 Croissance de la stratégie : classement par Γ_A contre ordre fixe, avec et sans ε. Reprend l'exp. 5.

### H4. Côté HOI
**Règle de lancement (12/12)** : HOI4 tourne **seul** sur la machine (aucun autre run, aucune suite de tests), de préférence **la nuit**, par `game_guard` sur le bureau caché.
- [ ] Sur la copie cachée du vrai moteur, refaire les comparaisons qui coûtent cher en vrai (la recherche est en H2c) :
  - critères de calibration ;
  - déclencheur de la découverte (R ou score) ;
  - exploit planté dans la copie cachée (une combinaison de choix rare qui paie beaucoup), et quelle méthode le trouve le plus vite.
- [ ] Mesurer la durée d'une campagne 1936 → 1945 dans HOI4, HOI4 seul, la nuit. `-start_speed=4` est déjà la vitesse maximale (l'échelle commence à 0 ; c'est la « vitesse 5 » du joueur). Mesures actuelles, souvent sous charge : ~9 min par année de jeu (83 mois en 60 min), soit ~1 h 20 pour 1936 → 1945 ; fixe le nombre d'audits par nuit et le « about an hour » du papier.
- [x] Durée d'une campagne 1936 → 1946 dans Athena (`tools/h2_timing.py`, `output/h2bench/timing.json`) : 38–47 min avec 12 en parallèle sur **6 cœurs physiques / 12 fils** (Ryzen 5 3600 ; ~16 campagnes/h, ~380/jour pour la machine ; une campagne seule va plus vite) ; 16–29 min si capitulation. 8 stratégies tirées au hasard sur 12 capitulent (1941–43), les 4 autres font 0,26–0,45. Budget réaliste sur HOI : quelques centaines de campagnes, soit ~10³–4·10³ périodes de Forge (1 période = 1/8 de campagne) → ajouter les budgets 10³ et 3·10³ à la comparaison sur Forge.
**Règle d'horizon (12/12)** : une partie arrêtée en 1937–1939 ne teste rien, puisque la guerre, qui fait l'essentiel du score, n'a pas commencé. Audits, bruit et calibration se font sur des **campagnes complètes, 1936 → fin** (1945 ou la date de l'objectif). Les parties courtes ne servent qu'à vérifier un lancement. Les résultats passés à horizon court (audits jusqu'à mi-1937 de H4d, niveau 0 à 1936) sont présentés comme tels dans le papier, sans conclusion sur la guerre.
- [ ] Mesurer le bruit d'une partie σ_H dans le vrai jeu sur des campagnes complètes : stratégie fixée, graines différentes, HOI4 seul, la nuit. Le nombre de parties par nuit dépend de la durée mesurée (ligne suivante), de l'ordre de 5 à 6 par nuit de 8 h. Il faut σ_H pour l'alarme et les certificats.
- [ ] Niveau 0 : réparer l'état initial (6 compteurs sur 42 au-dessus de 1 %).
- [ ] **Découverte d'une dimension sur HOI, sans liste écrite d'avance** (remarque de l'auteur, 12/12 : libérer des constantes gelées d'un registre de taille m ≥ n, c'est avoir tout spécifié d'avance). Le moteur part de ses n constantes ; les candidats sont **générés** par une grammaire : opérateur (multiplier, retarder, réagir) × sous-processus d'Athena (production, recherche, combat terrestre, aérien, naval, ravitaillement, occupation…) × variable d'état que les deux boîtes exposent (celles que HOI4 écrit dans ses journaux mensuels). Score T_g sans partie, audits discriminants, test sur audits non ajustés ; la grammaire grandit (𝒢_1 → 𝒢_2) si rien ne passe ; sinon, comparaison des trajectoires pour dire où écrire le code. Le registre ne reste qu'un cas particulier (Section « a constant already written » du papier). Code : `hoi/grammar.py` (générateur d'extensions neutres à 0 sur le moteur réel), réutilise `tools/control_search.py` pour le score.
- [ ] `tools/hoi_loop.py` : la double boucle sur HOI avec les méthodes retenues, audits par `run_hoi4_telemetry` (bureau caché, garde-fous). Essai à sec contre la copie cachée, puis une première itération réelle.
- [x] Rejeu en guerre instable dans la suite complète : cause trouvée. Onze caches de module étaient indexés par `id(objet)` ; un monde construit après la libération d'un autre pouvait reprendre son adresse et recevoir ses doctrines, son arsenal, ses tactiques… Remplacés par `hoi/identity_cache.py` (référence faible, entrée détruite avec l'objet), plus le cache des statistiques de division (`war.py`), où un gabarit modifié pouvait reprendre l'adresse de l'ancien. Test `tests/test_identity_cache.py`.

### H5. Papier
- [ ] Table des matières avant/après montrée à l'auteur, puis la Partie VI réécrite selon H3, et les Parties IV et V selon H2 et H4.
- [ ] Section HOI : ce qui a été comparé sur la copie cachée, σ_H mesuré, première itération réelle.
- [ ] Partie VII : table de ce qui est établi, mise à jour.

## Mis de côté
- J (banc complet) : finalement retenu comme banc unique du papier (voir C).
- K, L et M : abandonnés avec la version longue.

## Fait
- [x] Lot 0 : G\* est mesuré contre le vrai optimum et « regret » a disparu (`CORRECTION_GAP.md`).
- [x] Lots à lettres A à I.
