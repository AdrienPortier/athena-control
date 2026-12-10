# Ce qu'il reste à faire

Mis à jour le 10 déc. 2026. Le détail des lots J à M est dans `PLAN_V11.md`. HOI4 ne fait pas partie de ce plan.
Ordre : **R → J → K, avec L et M en parallèle de K**.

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

## J. Banc complet, à faire maintenant
- [ ] Coder le jeu de contrôle complet et son Athena (`hoi/control_game.py`) : 8 périodes, répartition continue, 3 choix discrets avec prérequis, règle de réaction, délai, saturation, adversaire, bruit non gaussien.
- [ ] Calculer son optimum vrai.
- [ ] Vérifier les 6 critères (`tools/control_check.py`) : optimum intérieur ; hasard à G\* ≥ 0,05 ; coins et coordonnées à G\* ≥ 0,03 ; Athena imparfaite pour tout ψ ; candidat utile −30 %, leurre −10 % au plus ; moins de 100 µs par partie.
- [ ] Le présenter au §8.2 : une figure et un paragraphe au modèle.

## K. Expériences sur le banc complet, après J
- [ ] Ajouter deux comparateurs à budget égal : CMA-ES et une optimisation bayésienne simple.
- [ ] Rejouer six expériences au modèle du §8.1 :
  - [ ] convergence ;
  - [ ] trois critères de calibration ;
  - [ ] étape 4 automatique ;
  - [ ] boucle contre recherche directe ;
  - [ ] couverture du certificat sur 1000 runs ;
  - [ ] adversaire incertain.
- [ ] Le banc complet porte les résultats. Le petit jeu reste au §8.3 comme démonstration, et ses expériences secondaires (découpage, placement, duels, appariement) passent en annexe.

## L. Théorie, en parallèle de K
- [ ] Comparer le Théorème 5.6 à la règle « garder le meilleur audité », et dire quand le simulateur apporte quelque chose.
- [ ] Comparer la Prop. 2.12 au certificat direct.
- [ ] Prop. 2.15 : utiliser un σ estimé, et corriger l'étiquette de la figure.
- [ ] Remplacer « certificate correct » par ce qui est vraiment montré.
- [ ] Citer la régression isotone pour la forme close de δ_rank.

## M. Statistiques, en parallèle de K
- [ ] Ajouter un intervalle de Wilson sur chaque proportion citée.
- [ ] Faire au moins 20 runs par comparaison citée, et 5 runs par variante sur la copie secrète du moteur.
- [ ] Choisir les variantes de l'étape 4 sur des graines de mise au point, puis les rapporter sur des graines neuves.

## Fait
- [x] Lot 0 : G\* est mesuré contre le vrai optimum et « regret » a disparu (`CORRECTION_GAP.md`).
- [x] Lots à lettres A à I.
