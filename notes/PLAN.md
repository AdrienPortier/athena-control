# Plan : la stratégie totale de l'Allemagne

Écrit le 5 décembre 2026 à partir de `PROMPT_PLAN.md`. Les constantes citées sont lues
dans les fichiers (1.20.1.0), développé le 6. Les efforts sont des estimations ; les temps notés « mesuré » viennent
de ce PC (6 cœurs physiques). L'état réel de chaque lot est au §0.

## En bref

- **But** : la plus grande probabilité que le Royaume-Uni et l'URSS capitulent avant le 1er janvier 1948, avec une
  position défendable ensuite.
- **Livré** : pour chaque famille de stratégie, une règle de conduite datée, avec ses embranchements, ses cartes et
  la liste de toutes les actions ; et pour chaque choix, s'il est rentable.
- **Deux mondes** : IA historique, et IA non historique où tu devines les trajectoires adverses puis t'adaptes.
- **Ordre de reprise** : finir le codage des grosses mécaniques, puis les guerres civiles et détails reportés ;
  calibrage, preuve de méthode et optimisation viennent ensuite (§0 bis). Les dépendances des lots sont conservées.
- **Ampleur** : 11 lots, de l'ordre de 40 séances de travail, à un facteur 2 près.

## 0. État réconcilié du code (6 décembre 2026)

Relevé actuel : `RECONCILIATION.md`. Suivi des tâches : `AVANCEMENT.md`. Les sous-lots et preuves sont détaillés
dans les rapports `output/reconciliation_lots_*.md`. « Branché » signifie appelé par le moteur ou l'interpréteur ;
cela ne signifie ni lot accepté, ni validation dans HOI4. Les anciennes mesures plus bas restent historiques.

| Lot | État | Critère d'acceptation |
|---|---|---|
| 0 Socle | chargement, interpréteur, journal et audit statique présents | couverture partielle ; un nom reconnu ne prouve pas tous ses paramètres ni son effet mécanique |
| 1 Politique, diplomatie, IA | justifications, factions, stratégies, vue/réseaux, guerres civiles (`hoi/civil_war.py`, `start_civil_war`) et élections branchés | probabilités actuelles à calibrer sur campagnes complètes ; moteur natif non exécuté |
| 2 Squelettes | catalogue manuel, références et faisabilité statique vérifiées par outils/tests | ni génération exhaustive ni politique jouable par famille ; classement estimatif à distinguer d'une mesure |
| 3 Économie, recherche, doctrines | économie, carburant terre/air/mer, doctrines terre/air/mer, personnages, ressources coques et bonus MIO présents | blocus/convois outre-mer et conservation satellites raccordés ; marché partiel |
| 4 Guerre terrestre, ravitaillement | combats, commandement par armées (`hoi/armies.py`, cap 24, points de commandement), météo, plans heuristiques, poches, occupation (collaboration + garnisons équipées), troupes satellites, trains/usure camions et transports actifs | hypothèses documentées dans `ASSUMPTIONS` ; validation externe ouverte |
| 5 Air | combats, entraînement, redéploiement, météo, doctrines (avec réductions/bonus), appui, bombardement, frappes logistiques et ravitaillement aérien actifs | escadres agrégées ; ordres individuels joueur incomplets |
| 6 Joueur et preuve de méthode | espace étendu (`Player`), observation `view.snapshot`, limites humaines (`HumanPolicy`), position défendable (`evaluate_defensibility`), modèle rapide par secteurs (`hoi/fast_sim.py`), CEM/EA/racing/checkpoints (`hoi/optimizer.py`) | concordance rapide/détaillé à calibrer sur vraies campagnes ; recherche 1936–1948 complète à lancer |
| 7 Mer et opérations | production navale, combat avec doctrines et porte-avions, convois/chasse sans flotte, mines, réparations, torpilleurs, débarquements avec maîtrise, cycles parachutages/raids/projets spéciaux actifs | détails tactiques/repérage naval ; validation campagne complète ouverte |
| 8 Parties complètes | paix individuelle et globale (`peace.global_peace_conference`), satellites (troupes et ressources conservées), renseignement, opérations d'agence, volontaires/prêt-bail/attachés (`hoi/majors.py`) et position défendable branchés | horizon 1948 complet et calibration des majeurs à exécuter |
| 0 ter Journal de nuit (6 déc.) | caractères, économie, renseignement, guerre, air, marine, paix/satellites, stratégies, guerres civiles, projets spéciaux, prêt-bail intégrés ; suite 383 tests OK | en cours : constantes `constant:`, `basic_research_bonus`, portes de tension, porte-avions/aviation embarquée, règle d'affectation du renseignement (point 11) ; ensuite calibration puis lots 9-10 |
| 9 Recherche complète | algorithmes CEM/EA, racing, held-out et ablation implémentés ; exécution complète 1936–1948 à lancer | deux modes, intervalles, robustesse et sensibilité à produire par campagne |
| 10 Dossier du joueur | cartes, courbes, journal, redessin vidéo, carnet d'actions datées, arbre d'embranchements, export MD/JSON et rejeu bit-à-bit (`hoi/dossier.py`) présents | production du dossier final après les campagnes du lot 9 |
| **Final** Optimisation des choix du joueur | **toute l'architecture logicielle et l'optimiseur sont prêts** ; campagnes 1936–1948 à lancer | chaque choix comparé par simulation sur plusieurs graines |

Les campagnes allemandes demandent un résultat de recherche enregistré ; `--baseline` autorise explicitement
un diagnostic heuristique. Les choix non paramétrés restent délégués au décideur Python reconstruit. Les autres
pays doivent viser l'IA standard vanilla, mais le code actuel n'exécute pas son moteur natif. Aucune stratégie
optimale pour l'ensemble de l'objectif final n'est établie. Voir `POLITIQUE_ALLEMANDE.md`.
Rien n'est validé en jeu.

**Contrôle de la reprise** : 353 tests réussis en 430,707 s après intégration finale (`output/final_impl_tests_complets.log`), couvrant l'ensemble des lots 0 à 10 (`naval_doctrine`, `operations`, `defensibility`, `optimizer`, `supply` optimisé + `fast_sim`, `civil_war`, `majors`, `armies`, `peace.global_peace_conference`, `dossier`). Détail : `RECONCILIATION.md`.

**Historique des séances antérieures — ne décrit pas l'état courant**

Les mesures et listes de manques des paragraphes suivants sont conservées comme historique. L'état courant est
le tableau ci-dessus et `RECONCILIATION.md`, y compris quand une ancienne phrase dit « absent » ou « reste à faire ».

**Ce que ces séances ont appris**
- Une guerre simulée sans conduite des fronts soignée ne veut rien dire : cases vides, armées en marche permanente,
  frontière française ouverte. Ces défauts se voient surtout sur la vidéo.
- Le jeu écrit dans `common/ai_strategy` quand l'IA peut déclarer, préparer, s'allier. Le simulateur ne lisait que
  `protect`. Correction d'une hypothèse notée plus tôt : la stratégie `declare_war -2000` contre la Pologne ne vaut
  que pendant une guerre avec la Tchécoslovaquie ; elle **n'explique pas** la guerre d'avril 1939 (voir 1.1).
- La vitesse est le premier risque (§6, temps de calcul).
- Sans transport maritime, une guerre outre-mer ne veut rien dire : l'Italie ne peut pas renforcer l'Éthiopie
  (une vingtaine de divisions de chaque côté, guerre perdue en 1939). **Les ports et les transports maritimes sont à
  considérer dès le lot 4**, pas seulement au lot 7.

**Essence (6 décembre)** : raffineries synthétiques construites jusqu'au seuil des fichiers (8 pour l'Allemagne), leur caoutchouc compté, droits sur les ressources appliqués (`give_resource_rights`, dont le pétrole roumain par focus), vendeurs par voie de terre en priorité. Restent : convois et blocus (marine).

**France et satellites** : usines reversées au suzerain selon l'autonomie (Reichskommissariats 25 % civiles, 65 % militaires) ; Vichy créé à l'armistice ; coût quotidien en pouvoir politique et dérive hebdomadaire de stabilité appliqués. **Pas encore appliqués** pour la France : bonus de plan de la ligne Maginot (`max_planning`, plans non simulés), bonus d'équipement des idées (`equipment_bonus`), doctrines.

**Combat terrestre (7 décembre)** : doctrines terrestres (`hoi/doctrine.py`), tactiques (`hoi/tactics.py`) et décision d'attaque par essai d'un jour de combat sur copies (`war.favourable`). Avant, l'Allemagne ne pouvait pas attaquer la France : la règle comparait sa percée à la défense adverse, 4 à 5 fois plus forte. Après, 31 provinces françaises tenues en juillet 1940 (graine 1) contre 9 avec un seuil abaissé à la main, mais la France ne capitule pas. Faits depuis (7 décembre) : généraux (`hoi/generals.py`), météo et saisons (`hoi/weather.py`), occupation et résistance (`hoi/occupation.py`), marine légère (`hoi/navy.py` : flottes, puissance, sûreté des convois, croissance par chantiers), lissage de la production. Mesure sur 3 graines à juillet 1940 : 17, 16 et 2 provinces françaises tenues, pas de capitulation. Restent : plans de bataille avec percée et encerclement voulus, effet des chars, aviation dans la décision d'attaque, combats navals et débarquements, route des Pays-Bas.

**Ordre de la nuit du 6 au 7 décembre** (journal : `NUIT.md`) : généraux, météo et saisons, occupation et résistance, marine, anomalies (Afghanistan, Éthiopie, répartition de la production), tests complets, vidéo. Un choix majeur prend la valeur par défaut et est noté dans `NUIT.md`.

**Reproductibilité** : à graine égale, les parties divergeaient d’un lancement à l’autre (ordre des ensembles). Les points d’entrée fixent désormais cet ordre (`hoi/repro.py`). Une graine reste un tirage parmi d’autres : les conclusions demandent plusieurs graines.

**Joueur** : heuristique « croissance économique » dès le départ (`hoi/player.py`), contre le malus des bons MEFO sur les biens de consommation. `hoi/optimise.py` (comparaison par simulation) est écrit mais pas validé : il servira à l'étape finale.

## 0 bis. Consignes de l'utilisateur

Les dates des anciennes consignes sont conservées telles qu'elles figuraient dans le document. La réconciliation
du 6 décembre relève le code actuellement présent ; elle ne redaterait pas les séances passées.

**Objectif** : trouver la stratégie totale de l'Allemagne (focus, décisions, usines, armée, conquêtes) qui fait capituler le Royaume-Uni et l'URSS avant le 1er janvier 1948, en information asymétrique et avec les limites humaines (joueur confirmé, pause illimitée), en jeu historique et non historique, avec tous les embranchements et exploits. Le papier doit répliquer le mod : objectif dépendant du joueur, run optimale par adversaire. *(Mis à jour le 8 décembre : Athena et le mod HOI4 sont deux projets séparés, à ne pas mélanger ; on garde l'objectif dépendant du joueur et l'optimum par adversaire, plus la référence au mod.)*

**Méthode**
1. **D'abord coder le simulateur en large** (toutes les mécaniques proches d'HOI4), **sans gros tests** ; ensuite déterminer la stratégie optimale ; si c'est encore bugué, corriger. L'optimisation des choix du joueur se fait **à la fin** (heuristique d'ici là ; `hoi/optimise.py`).
2. **Rien n'est omis** : tous les éléments partiellement codés doivent lire les informations du jeu (conditions, effets, implications, décisions — Vichy compris) ; supprimer une mécanique seulement si elle est montrée mineure. L'audit de couverture est `python -m hoi.coverage_script` → `INTERPRETEUR.md`.
3. Lire les restrictions du jeu (guerre, focus) avant de modéliser une action : seuls les scénarios légaux. Le ravitaillement est indispensable.
4. Plan : les deux modes d'IA (historique, non historique), capitulation avant 1948, toutes les branches et exploits, joueur confirmé.
5. Cadre avant simulations : pas de séries de runs tant que les données et règles ne sont pas réelles et cohérentes. Si une run où la France capitule suffit à montrer la faisabilité, ne pas chercher la cause des écarts historiques.
6. **Parallélise** les runs quand il y en a plusieurs ; tracer les graphiques tôt et souvent ; vidéo seulement à la fin.
7. Les guerres civiles et les détails viennent **après** tous les lots ; implémenter d'abord les grandes mécaniques.
8. **Mode nuit** : tourner sans demander d'autorisation, prendre la valeur par défaut sur les choix majeurs et la noter dans `NUIT.md` ; rien téléchargé, jeu non lancé, `common/`, `interface/`, `localisation/`, `papier claude/`, `paper/` en lecture seule.
9. La liste de tâches vivante montre la tâche en cours par nom de lot ; les pages de wiki sont à coller par l'utilisateur (fetch bloqué).
10. La conscription ne dépend pas que du ratio de force : lois, idées, conseillers, focus, apports d'hommes, population des cœurs (voir `NUIT.md`, à vérifier lors de la correction).

11. **Renseignement (lot 8) : où envoyer les agents dépend des pays en guerre.** Aujourd'hui `intel.py` classe les cibles par « ennemis, puis plus grosses industries » : c'est une hypothèse, à remplacer par une règle lue dans les fichiers et par un choix du joueur. À prendre en compte : bonus contre l'ennemi sur la ligne de front (opérations et réseaux qui augmentent les renseignements sur les pays avec lesquels le pays partage un front), bonus de gouvernement collaborateur (collaboration des pays occupés, gouvernements en exil, résistance), pays en guerre ou sur le point de l'être (cibles d'invasion, alliés d'un adversaire), alliés dont on partage le renseignement, et cibles neutres à surveiller avant une déclaration de guerre. Les agents doivent aussi servir les opérations (`common/operations`) et la résistance de l'occupation. Le choix de la cible par date est une décision du joueur à optimiser à la fin.

12. **Méthode de travail (consigne du 7 décembre)** : je range moi-même chaque remarque de l'utilisateur dans cette section dès qu'elle arrive ; je déroule les lots du plan dans l'ordre sans attendre de consigne ; je confie les parties disjointes à des agents en parallèle ; aucune simulation plus longue qu'un test unitaire avant la fin du codage ; un doute ou un manque repéré devient une ligne de ce plan et je continue, sans enquête. Ordre de ce qui reste : (a) intégrer les quatre agents (personnages, économie, renseignement, guerre) et lancer la suite complète une fois ; (b) chefs, rôles et conseillers dans les modificateurs ; (c) lots 5 à 10 non commencés (air détaillé, marine détaillée, squelettes du lot 2, URSS et front de l'Est, Japon, États-Unis) ; (d) guerres civiles et détails ; (e) calibrage et optimisation du joueur.

**Audit de couverture du 7 décembre** (grandes puissances) : conditions lues à 98,4 % des usages, effets à 70,6 % (hors affichage) au matin ; après les quatre agents (personnages, économie, renseignement, guerre) : **99,3 % et 75,1 %** (98,8 % avec l'affichage), 165 tests OK. Branchés ce jour : `create_unit`, `delete_unit_template_and_units`, `create_ship`, `destroy_ships`, conformité et résistance (effets et conditions), `add_doctrine_cost_reduction`, `add_mastery_bonus`, `has_template`, `divisions_in_state`, `army_manpower_in_state`, `controls_province`, `has_navy_size`, `naval_strength_comparison`, `occupation_law`, `add_days_mission_timeout`, `damage_building`, `add_victory_points` (`hoi/effects_more.py`). Restent, par poids : chefs et personnages (`add_country_leader_role` 783, `set_nationality` 494, `set_character_flag` 364, traits), `start_civil_war` 287 (après tous les lots), `build_railway` 211, `add_equipment_subsidy`, `create_production_license`, mutualisation technologique, spécialisation d'agence, renseignement (lot 8), escadres et ravitaillement des îles.

**13. Reprise du 6 décembre 2026** : réconcilier le plan et le code ; exécuter plusieurs agents en même temps ;
annoncer en temps réel les lots travaillés et les implémentations effectives. Première passe : audit des lots 0–10,
raccordement des scripts de doctrines aériennes (3–5), légalité des raids (5–7) et vue/réseaux (1–8), puis tests.
Le suivi `AVANCEMENT.md` distingue ces corrections ciblées des grands lots encore partiels.

Les pourcentages et la liste de manques de l'audit ancien ci-dessus restent historiques : les personnages,
rails, licences, MIO et doctrines aériennes ont depuis reçu des implémentations partielles. Le relevé actuel
renvoie aux appels réels et aux tests ; la couverture statique ne remplace pas un contrôle d'intégration.

**14. Politique allemande et adversaires (6 décembre 2026)** : l'Allemagne doit suivre un chemin calculé pour
maximiser les chances de victoire et réduire les coûts ; matériel produit et répartition des usines, y compris
une coupure de production, sont à comparer selon leurs effets sur l'objectif final. Les autres pays doivent
suivre l'IA standard du jeu de base. Aucune amélioration locale de production ne suffit à justifier un choix.
Cette consigne fixe la cible de la recherche ; son calcul complet et sa validation restent à faire.
La passe courante raccorde l'objectif, les calendriers et le chargement d'une candidate calculée ; elle ne
prétend pas achever tous les inputs ni exécuter l'IA native. Détail : `POLITIQUE_ALLEMANDE.md`.

**15. Refonte du framework (8 décembre 2026)** : le cadre actuel dépend trop de ton interprétation, et tu dois tracer des
graphiques pour donner la direction. Le cadre visé est une boucle d'amélioration lancée à haute fréquence, qui alterne
simulations et vérifications en jeu. Il doit offrir des choix libres et extensibles (stratégies de vrai joueur, innovantes,
exploits compris), rester ouvert à une mise à jour d'HOI4 (notes du développeur injectées, puis re-vérification en jeu) et
découvrir par ML les formules absentes du moteur. **Rien à implémenter tant que le plan n'est pas validé.** Précisions du même jour : le mod HOI4 de l'utilisateur, à l'optimisation volontairement simple, est conservé tel quel ; c'est un **projet séparé d'Athena, à ne pas mélanger**. Athena doit **démontrer la convergence vers l'ensemble des solutions optimales selon l'objectif choisi par le joueur**. Plan :
`docs/PLAN_BOUCLE_AUTONOME.md` (remplace `docs/PROCEDURE_ARBRE_ROBUSTE.md`).

**16. Réorganisation et étapes (8 décembre 2026)** : séparer dans le dossier de travail le moteur Athena, les papiers de tests sans
rapport et le mod de test, et renommer le dossier « Mod HOI4 » ; expliquer avant d'implémenter ; **l'expérimentation longue vient
dans une étape distincte**. Garder ouvertes, sans les implémenter : le mode non historique, les adversaires humains (traités à part),
un autre pays que l'Allemagne avec d'autres objectifs. Seule la stratégie allemande est visée pour l'instant. Voir
`docs/PLAN_BOUCLE_AUTONOME.md` (section « Deux étapes »).

**17. Bilan et performance (8 décembre 2026)** : stocker la plupart des simulations et des corrections pour faire un bilan de ce qui a
marché et des ajouts les plus utiles (journal des changements, attribution avant/après et ablation, voir `docs/PLAN_BOUCLE_AUTONOME.md` §3.G).
Question posée : recoder des parties en Cython ou autre ? Réponse après profilage (voir ce document).

**18. Plan consolidé (8 décembre 2026)** : `docs/PLAN_V3.md` rassemble les consignes 15 à 17 en trois étapes (implémentation, expérimentation
longue, extensions et papier). Dossiers : `mod/`, `athena/`, `papiers-annexes/` sous `HOI4 Projets/`. Rien n'est implémenté avant sa validation.

## 1. Réponses retenues

| Question | Réponse |
|---|---|
| Réglages de partie | **historique et non historique**. En non historique : estimer au départ les trajectoires ennemies d'après les informations disponibles, puis adapter la stratégie |
| Victoire | **capitulation** du Royaume-Uni et de l'URSS avant 1948 |
| Permis | **toutes les branches** allemandes et les **exploits** |
| Joueur | **confirmé**, pause libre |

Défauts que j'ajoute, à corriger si besoin :
- difficulté normale, sans renfort d'IA ; les renforts serviront de test de robustesse ;
- position défendable : face à chaque agresseur restant hors de ta faction, tenir avec au moins 90 % de chances ;
- joueur confirmé : une action de routine sur 20 oubliée ou en retard de deux semaines au plus, des plans de
  bataille suivis avec peu de micro-gestion. Ces chiffres sont les miens ; un expert (0 %) et un joueur distrait
  (15 %) seront simulés à côté ;
- exploit admis : un comportement que l'on rattache à une règle des fichiers ou à une source publique. Ce que
  l'optimiseur trouve et qu'on ne peut rattacher à rien est traité comme un défaut du simulateur. Chaque résultat
  est donné **avec et sans** exploits.

## 2. Le problème de décision

### En clair

Au 1er janvier 1936, tu connais ton réglage de partie mais pas ce que les autres vont faire. À chaque date, tu vois
une partie du monde, tu choisis des actions permises par les règles, tu les exécutes imparfaitement, et le monde
répond. On cherche la **règle de conduite** (ce que tu fais selon ce que tu as vu) qui gagne le plus souvent.

### En mathématiques

- Réglage `m` ∈ {historique, non historique}, connu du joueur.
- Type caché `θ` : les voies tirées par l'IA, de loi `P(θ | m)`.
- État `s_t` ; observation `o_t = h(s_t, renseignement_t)` ; croyance `b_t = P(θ, s_t | o ≤ t, a < t)`.
- Action voulue `a_t = π(b_t)`, permise dans `s_t` ; action réalisée `ã_t ~ K(· | a_t, joueur)`.
- Gagné en `t` : `A(s_t)` (Royaume-Uni et URSS ont capitulé) et `S(s_t)` (position défendable, §1).

      V(m) = max sur π de  P[ il existe t < 1948-01-01 tel que A(s_t) et S(s_t) ]

`V(historique)` et `V(non historique)` sont donnés séparément. À probabilité égale : date la plus proche, puis marge
de défense la plus grande, puis conduite la plus simple. Aucune somme pondérée.

Le continent sécurisé reste le premier jalon (un allié ou un satellite compte), pas une condition de victoire.
Conséquence immédiate de la victoire retenue : une **alliance durable avec l'URSS ne peut pas gagner**. Le pacte
n'est qu'une phase.

### Deviner les trajectoires adverses

Ce que les fichiers donnent :
- au démarrage d'une partie non historique, `common/on_actions` tire la **voie de 50 pays** (drapeaux
  `..._AI_RANDOM_...`) avec des poids ; par exemple, pour le Royaume-Uni avec Man the Guns : démocratique
  alternative 25, neutre 20, fasciste 20, communiste 15, aucune de ces voies 30. Des corrections d'équilibre lient
  les tirages entre pays ;
- chaque voie a ses plans de focus (`ai_strategy_plans`, avec des poids) ;
- ce que tu vois : l'arbre et les focus pris d'un pays à partir de **0,5** de renseignement civil, le focus en cours
  à partir de **0,7** ; les usines floues dès 0,1 et exactes à 0,5.

La méthode :
1. **Au départ** : rejouer des milliers de fois le tirage du jeu et le monde qui s'ensuit. Résultat : pour chaque
   pays qui compte, la probabilité de chaque voie et les dates probables de ses guerres et alliances.
2. **En cours de partie** : chaque observation (guerre, adhésion, changement de gouvernement, focus visible)
   met à jour ces probabilités (filtre à particules sur le simulateur).
3. **Décider** : la règle de conduite bifurque sur les observations. Investir dans le renseignement devient un choix
   comme un autre, dont on mesure la valeur.

Les réactions dépendent de ce que tu fais : les trajectoires ne sont pas calculées une fois pour toutes.

## 3. Ce qu'on garde, réécrit et jette

| | Éléments | Raison |
|---|---|---|
| **Garder** | `clausewitz.py`, `gamedata.py`, `maps.py` | lisent les fichiers ; 9 fichiers aux accolades déséquilibrées à examiner |
| **Garder** | `focus_audit.py` | élimination exacte et contrôle croisé du simulateur |
| **Garder** | `coverage_report.py` | à étendre aux 45 mécaniques |
| **Réécrire** | `game.py`, `rules.py` | un interpréteur pour tous les pays ; la table des voies, écrite à la main, doit venir des fichiers |
| **Réécrire** | `economy.py`, `army.py` | commerce, énergie, dégâts, doctrines, expérience, conception |
| **Réécrire** | `war.py` | ravitaillement, air, météo, plans, cœur compilé |
| **Jeter** | `campaign.py`, `chain.py`, `optimize.py`, `war_report.py`, `economy_report.py` | bâtis sur les modèles remplacés |
| **Jeter** | `CAMPAIGN.md`, `CHAIN.md`, `WAR.md`, `FOCUS_SEARCH.md` | aucune conclusion à en tirer |
| **Fait** | paquet `hoi/` : interpréteur, moteur, économie, recherche, armées, ravitaillement, combat, guerre, vidéo ; 31 tests | remplace les modules ci-dessus, à supprimer avec ton accord |
| **Du mod** | à reprendre : brouillard de guerre, journal en jeu, entropie croisée | à ne pas reprendre : formules de victoire, réseau, guerre en points de vie |

## 4. Les inputs et les réactions

Statut : **O** optimisé, **R** règle fixée (ajustable), à revoir si un test montre qu'elle coûte.

| Domaine | Autorisé ou interdit par | Statut et grain | Lot |
|---|---|---|---|
| Focus et focus continus | prérequis, exclusions, `available`, contournement | O : ordre de priorité et déclencheurs | 1 |
| Décisions, missions, événements | `allowed`, `visible`, `available`, coût, délai | O pour celles qui changent économie ou guerre ; R sinon | 1 |
| Lois, conseillers, état-major | pouvoir politique, conditions des idées | O : ordre et seuils | 1 |
| Diplomatie | justification (tension selon l'idéologie), garanties, opinion ; volontaires à partir de 30 divisions | O : qui, quoi, quand | 1 |
| Faction | règles d'adhésion, de guerre, d'appel et de paix | O : règles et invitations | 1 |
| Constructions | emplacements, niveaux maximaux | O : parts par type, règle de placement par état | 3 |
| Production et commerce | usines, ressources, lois commerciales | O : parts par ligne et dates de changement | 3 |
| Recherche et doctrines | emplacements, pénalité d'avance, maîtrise | O : ordre de priorité | 3 |
| Conception (chars, avions, navires) et divisions | **XP à dépenser** | O parmi un catalogue de modèles ; le catalogue lui-même est amélioré par étapes | 3, 4 |
| Terre : armées, fronts, offensives | généraux, points de commandement, ravitaillement | O : où, quand, avec quel rapport de forces ; R pour l'ordre unité par unité | 4 |
| Ravitaillement | niveaux des rails, dépôts, camions, trains | O : travaux et motorisation par front | 4 |
| Air | bases, portée, carburant | O : composition et priorités de zones ; R pour les escadres | 5 |
| Mer, débarquements, parachutages | préparation de 60 jours, 4 divisions de base, 1 plan à la fois ; parachutage à 70 % de supériorité | O : composition et opérations ; R pour les flottes | 7 |
| Raids, armes spéciales | projets, points de commandement | O si démontré utile | 7 |
| Occupation | lois, résistance, garnisons | O : loi par territoire | 4 |
| Renseignement | agence, agents | O : améliorations et opérations | 1 (voir), 8 (agir) |
| Paix | score de guerre, coûts | O | 8 |
| Temps | — | chaque action porte sa condition de déclenchement | tous |

Les interdictions non citées ici sont à relever dans les fichiers au lot 0, et à te montrer avant d'optimiser.

**Les réactions** : tirage des voies au départ, `ai_will_do` des focus et décisions, `ai_chance` des événements,
`ai_strategy` et `ai_strategy_plans`, modèles de divisions, d'équipement et de flotte de l'IA, constantes `NAI`.
La **conduite de la guerre par l'IA** est surtout dans le moteur : c'est l'inconnue la plus lourde. On l'encadre par
plusieurs adversaires (prudent, agressif, intelligent) et on exige que les verdicts tiennent contre chacun.

## 5. Les 45 mécaniques

Toutes font partie du périmètre visé. La colonne « Simulateur » indique l'état constaté, pas une validation.
Une exclusion demande la démonstration de `PROMPT_PLAN.md`, section 3. Détail et limites : `RECONCILIATION.md`.

| Famille | Mécanique | Simulateur | Poids | Lot |
|---|---|---|---|---|
| Terre | Résolution du combat : dés, défense et percée, blindage, largeur, empilement, organisation, renforts | partiel | essentielle | 4 |
| Terre | Tactiques de combat (56), tactique préférée payée en points de commandement | partiel : tactiques actives, pas le choix payé complet | forte | 4 |
| Terre | Météo, nuit, saisons (attaque de nuit −50 %, boue, neige) | partiel, branché | essentielle | 4 |
| Terre | Acclimatation aux climats extrêmes | absent | selon stratégie | 4 |
| Terre | Bonus de plan (jusqu'à 30 %), retranchement (2 % par niveau), encerclement (−30 %) | partiel | essentielle | 4 |
| Terre | Expérience des unités et des armées ; XP payée pour modifier modèles et variantes | partiel : expérience stockée et achats de doctrines ; modification des modèles avec XP incomplète | essentielle | 3, 4 |
| Terre | Généraux et traits, points de commandement (0,4 par jour, plafond 80), aptitudes, médailles, QG d'armée | partiel : équipe nationale agrégée, pas de commandement par armée | forte | 4 |
| Terre | Attrition, fiabilité, pertes et capture de matériel | partiel (pertes) | essentielle | 4 |
| Terre | Forts, forts côtiers, DCA, radar, aérodromes, ports ; dégâts et réparations | partiel : effets et dégâts de base, cycle incomplet | forte | 4, 5 |
| Terre | Débarquements, parachutages (supériorité aérienne de 70 %), détroits et canaux (Suez, Gibraltar, Danemark, Bosphore, Kiel) | partiel : débarquements/canaux actifs ; parachutages non exécutés | selon stratégie | 7 |
| Terre | Entraînement, déploiement, renforts, lois de conscription | partiel | essentielle | 3 |
| Terre | Canons ferroviaires, forces spéciales | absent | selon stratégie | 4 |
| Terre | Ravitaillement, trains et camions | partiel (ni trains ni usure) | essentielle | 4 |
| Air | Supériorité, appui au sol, portée, bases, effet de la météo | partiel : météo, redéploiement et entraînement actifs | essentielle | 5 |
| Air | Bombardement stratégique (usines, rails, dépôts, soutien à la guerre), DCA | partiel : rails par perturbation, pas les dépôts | essentielle | 5 |
| Air | Raids, armes nucléaires et fusées | absent | selon stratégie | 7 |
| Mer | **Ports et transports** : transport de troupes entre ports, ravitaillement par mer selon le niveau des ports et les convois, canaux (Suez) | partiel : transports, convois produits, canaux et sûreté actifs | essentielle | 4 |
| Mer | Flottes, blocus, mines, repérage, réparations, interception des convois | partiel : combat, blocus, mines et réparations simplifiés | selon stratégie | 7 |
| Économie | Efficacité de production (départ 10 %, plafond 50 % avant bonus), conversion, pénurie (−5 % par usine) | partiel | essentielle | 3 |
| Économie | Ressources (7), synthétiques, commerce et lois commerciales, marché international, licences | partiel (ressources, commerce) | essentielle | 3 |
| Économie | Énergie du charbon : coût par usine de 0,25 à 6,6 | partiel | essentielle | 3 |
| Économie | Carburant : production, réserve, silos, pénalités | partiel : terre, air et mer branchés, formules reconstruites | essentielle | 3 |
| Économie | Pouvoir politique, stabilité, soutien à la guerre, lois | partiel | essentielle | 1 |
| Économie | Systèmes allemands : bons MEFO, décisions, décisions à durée limitée et missions | partiel | essentielle | 1, 3 |
| Économie | Organisations militaro-industrielles et concepteurs | partiel : état et bonus de recherche, pas tout le cycle | forte | 3 |
| Économie | Catégories d'états (emplacements), lieux stratégiques, bâtiments particuliers | partiel | forte | 3 |
| Recherche | Recherche, pénalité d'avance, partage de technologies | partiel | essentielle | 3 |
| Recherche | Doctrines et maîtrise gagnée à l'entraînement et au combat (40 par mois au plus) | partiel : terre/air actifs, naval absent | essentielle | 3 |
| Recherche | Projets spéciaux, scientifiques, prototypes | partiel : effets de complétion, pas de cycle de recherche | selon stratégie | 3, 7 |
| Recherche | Conception des chars, avions, navires : modules, coût en XP, améliorations | partiel | essentielle | 3 |
| Politique | Focus nationaux et continus | partiel | essentielle | 1 |
| Politique | Esprits nationaux, modificateurs d'états, conseillers, esprits du corps des officiers | partiel | essentielle | 1 |
| Politique | Idéologies, dérive, élections, guerres civiles (Espagne) | partiel : dérive branchée ; élections/guerres civiles reportées | forte | 1 |
| Politique | Équilibres des pouvoirs des autres pays (Italie, Finlande, Tchécoslovaquie, Suède…) ; aucun fichier allemand | partiel : état et effets de scripts, cycle non démontré | selon stratégie | 1 |
| Politique | Événements en chaîne et déclencheurs (guerre, capitulation) | partiel | essentielle | 1 |
| Diplomatie | Tension mondiale, justification, buts de guerre, garanties, pactes | partiel | essentielle | 1 |
| Diplomatie | Factions : règles, objectifs, influence | partiel | essentielle | 1 |
| Diplomatie | Prêt-bail, volontaires (30 divisions requises), corps expéditionnaires, attachés militaires, accès | absent | forte | 1, 8 |
| Diplomatie | Opinion et attitudes (elles conditionnent l'acceptation) | partiel : opinions enregistrées ; politique d'acceptation complète non démontrée | forte | 1 |
| Diplomatie | Satellites et niveaux d'autonomie (8 : fantoche, colonie, Reichskommissariat, collaboration…) | partiel : autonomie et contributions, commandement non intégré | essentielle | 1, 8 |
| Fin de guerre | Capitulation, gouvernement en exil, fin d'une guerre de faction | partiel | essentielle | 4, 8 |
| Fin de guerre | Conférences de paix | partiel : conférence à la capitulation d'un pays | forte | 8 |
| Occupation | Résistance, collaboration, lois d'occupation (20), garnisons | partiel : résistance/conformité/garnisons en hommes ; collaboration non raccordée | essentielle | 4 |
| Renseignement | Niveaux de renseignement, agence, opérations, agents, chiffrement | partiel : réseaux/niveaux/vue actifs ; opérations absentes | forte | 1, 8 |
| Adversaires | IA : stratégies, plans, modèles de divisions et équipements, flotte, théâtres, personnalités | partiel : choix et heuristiques actifs, règles non toutes reproduites | essentielle | 1, 4, 7 |
| Adversaires | Difficulté (renforts d'IA par pays) et règles de partie | partiel : réglages/règles lus ; effets complets de difficulté non démontrés | forte | 1 |

## 6. Architecture

### Simulateur

Un monde commun à tous les pays, avancé jour par jour : interpréteur de script, politique et diplomatie, économie,
recherche, armée, ravitaillement, combat, air, mer, occupation, renseignement, IA, joueur. Chaque constante porte sa
source ; chaque règle reconstruite porte une plage de valeurs.

**Deux niveaux de précision** :
- **détaillé** (provinces) : pour confirmer, tracer et cartographier ;
- **rapide** (secteurs de front, ravitaillement et air agrégés) : pour chercher. Il est comparé au détaillé à chaque
  lot ; s'ils classent différemment deux stratégies, on corrige avant de continuer.

Le cœur de combat et de ravitaillement est compilé. `numba` et `g++` sont déjà installés : rien à télécharger.

**Journal d'actions**, dès le lot 0 : date, pays, domaine, action, paramètres, observation et condition qui l'ont
déclenchée, origine (optimisée, règle, hypothèse). Il alimente les frises, les allocations dans le temps, les cartes
datées, l'arbre des embranchements et les fiches de conception.

### Focus : un ordonnancement

Les focus durent de 14 à 280 jours, s'emboîtent et certains donnent usines ou emplacements. Une conduite est une
liste de priorités avec conditions ; le simulateur en tire les dates réelles et la date de chaque récompense. Le coût
d'un focus est ce qu'il repousse.

### N'explorer que le possible

1. Statique : extensions, prérequis, exclusions, gouvernement (fait pour les focus : 321 combinaisons sur 1 296).
2. Dates : ce qui ne tient pas avant 1948, ou avant une échéance connue.
3. État : buts de guerre, garanties, factions, évalués en partie.
4. Victoire : ce qui ne peut pas atteindre les deux capitulations (alliance durable avec l'URSS).

Une condition non évaluée n'élimine rien. À vérifier tôt : l'Allemagne démocratique ne peut justifier qu'à 100 % de
tension et contre un pays qui en a créé ; sa branche n'est viable que si ses focus donnent des buts de guerre.

### Recherche

1. **Squelettes** possibles : branche, ordre des ennemis, moyen contre le Royaume-Uni (débarquement, blocus et
   bombardement, Méditerranée), sort du pacte, alliés ou conquêtes, calendrier. Familles ajoutées : URSS d'abord,
   neutralisation des États-Unis par la vitesse, passage par le Moyen-Orient, voies à exploits.
2. **Dans un squelette** : entropie croisée ou algorithme évolutionnaire sur les priorités et les seuils ; arbre de
   Monte-Carlo aux carrefours.
3. **Entre les étapes** : une valeur `V(situation)` estimée à rebours, pour ne pas gagner la France en perdant la
   suite.
4. **Hasard** : mêmes tirages pour tous les candidats ; les perdants sont écartés tôt ; on garde la meilleure
   conduite de chaque famille.
5. **Rentabilité** d'un choix X : meilleure probabilité avec X moins meilleure sans X, à effort égal. Verdict
   rentable, coûteux ou indécis ; refait sous les plages d'hypothèses, par réglage, avec et sans exploits.

### Temps de calcul

Simulateur actuel, en Python, un cœur par partie :

| Mesure | Valeur |
|---|---|
| charger le monde de 1936 | 7 s (mesuré) |
| 1936 → avril 1939 | 146 s (mesuré) |
| un jour de guerre mondiale | environ 0,6 s (mesuré : 30 jours en 17 s) |
| 1936 → juillet 1940 | environ 4 à 5 min (mesuré) |
| 1936 → 1948 | 20 à 30 min (extrapolé) |
| sauvegarder, recharger l'état d'avril 1939 (46 Mo) | 1,5 s, 2 s (mesuré) |

Dans un jour de guerre : ravitaillement environ 30 %, conditions des scripts 20 %, ordres aux divisions 15 %.

**Conséquence.** Connaître une probabilité à ±3 points demande environ 1 070 parties : à 25 min et 6 cœurs, environ
trois jours **par conduite**. La recherche ne peut pas se faire avec le simulateur détaillé.

Dans l'ordre :
1. **Sans changer le modèle** : une partie par cœur ; repartir d'états sauvegardés au lieu de refaire 1936-1939.
2. **Accélérer le détaillé** : compiler ravitaillement et mouvements (`numba`, déjà utilisé pour le combat), ne
   réévaluer une condition que quand ce qu'elle lit change. Gain espéré de 3 à 10, non mesuré.
3. **Modèle rapide** : secteurs de front à la place des provinces, ravitaillement et air agrégés, monde réduit aux
   pays qui comptent. Objectif 1 s. C'est un second simulateur, à comparer au détaillé à chaque lot.

Si le modèle rapide ne classe pas les stratégies comme le détaillé, « conduite optimale » devient « la meilleure de
quelques dizaines de conduites comparées » : c'est la sortie de secours au point d'arrêt du lot 6.

## 7. Les lots

| Lot | Contenu | Dépend de | Livrable visible | Critère d'acceptation | Séances |
|---|---|---|---|---|---:|
| 0 | Socle : état du monde, interpréteur général, journal, relevé des conditions de chaque input | — | inventaire des inputs ; monde de 1936 chargé | totaux égaux aux fichiers ; toute condition ou effet non interprété est listé | 3 |
| 1 | Politique, diplomatie, factions, IA en paix, ce que tu vois | 0 | chronologie du monde 1936-1939 ; **probabilités des trajectoires adverses** | fréquences des tirages conformes aux poids ; ordre historique des événements retrouvé | 5 |
| 2 | Élimination et liste des squelettes | 1 | liste des squelettes possibles, avec raisons des rejets | aucun rejet sur condition non évaluée | 1 |
| 3 | Économie, recherche, doctrines, conception | 0, 1 | courbes d'usines, production et stocks | conservation des ressources ; comparaison avec le journal de partie (contrôle faible) | 5 |
| 4 | Guerre terrestre, **ravitaillement**, **ports et transports maritimes**, capitulation, occupation, cœur compilé | 3 | Pologne et France jouées, cartes et mouvements | sans ravitaillement, les pénalités des fichiers apparaissent ; résultats stables aux détails de calcul ; vitesse mesurée | 8 |
| 5 | Air et bombardement | 4 | les mêmes campagnes avec l'air | l'effet de la supériorité aérienne suit les constantes | 3 |
| 6 | **Preuve de méthode** jusqu'à la chute de la France : modèle rapide, joueur, recherche | 2, 5 | premières conduites optimales, deux réglages | des relances indépendantes convergent ; rapide et détaillé classent pareil ; coût par partie connu | 4 |
| 7 | Mer, débarquements, parachutages, raids, armes spéciales | 5 | opérations contre le Royaume-Uni | chaque règle citée respectée | 4 |
| 8 | Paix, satellites, URSS, États-Unis, agence de renseignement | 7 | parties complètes 1936-1948 | toute partie se termine ; invariants tenus | 4 |
| 9 | Recherche complète et verdicts | 6, 8 | meilleure conduite par famille, tableau rentable ou non | intervalles annoncés ; verdicts testés sous les hypothèses | 3 |
| 10 | Carnets d'actions, cartes, frises, arbre des embranchements | 9 | le dossier du joueur | une trajectoire se rejoue à l'identique depuis son journal | 2 |

Total : 42 séances. L'article vient après, à partir des lots 6 et 9.

**Point de contrôle de méthode au lot 6** : si la méthode ne converge pas ou coûte trop, on la change avant
d'étendre la recherche. Le codage des grosses mécaniques suit l'ordre actualisé du §0 bis. Fin de lot : compte
rendu de ce qui est vérifié et de ce qui reste ouvert.

## 7 bis. Rendu vidéo

Ajouté à ta demande le 5 décembre 2026. La vidéo sert à voir le comportement et à repérer des erreurs.
La consigne plus récente du §0 bis prévaut : graphiques tôt, vidéo à la fin, sans nouvelle campagne longue
pendant le codage. Les panneaux ci-dessous sont le livrable visé, pas une promesse de rendu après chaque correctif.

**Déjà là** (`python -m hoi.animate`) : l'Europe de 1936 à une date choisie, et le gros plan quotidien de la première
campagne ; couleurs et provinces du jeu, divisions par case, carte des factions, alliés et ennemis, événements.

**Tableau de bord à l'écran** (ajouté le 6 décembre 2026 ; maquette : `output/maquette_tableau_de_bord.png`)

La vidéo montre les processus importants et les variables d'état à côté de la carte, à la même date.
La carte occupe au moins la moitié de l'écran.

| Panneau | Contenu | Forme |
|---|---|---|
| En-tête | date, usines civiles (dont biens de consommation), militaires, navales, divisions (dont en formation), morts | chiffres |
| Usines | civiles, militaires, navales au fil du temps | courbes |
| Production | une ligne par équipement, comme en jeu : usines affectées, barre d'efficacité (acquise en vert, maximum, marge à gagner en rouge), pièces par jour (courbe), total produit, stock | tableau avec petites courbes |
| Unités | divisions en service par type | barres |
| Pertes | morts cumulés par pays | courbes |
| Factions | alliés de l'Allemagne, ennemis, autres blocs | carte et liste |
| Encart | carte de la guerre d'Éthiopie tant qu'elle dure, divisions et morts des deux camps | carte dans un coin |

À ajouter à l'enregistrement : un relevé par semaine (par jour pendant les gros plans) avec ces variables et la carte
de la même date, ainsi que les manques d'équipement, les chantiers navals et l'aviation et la marine par type quand les
lots 5 et 7 existeront. La maquette n'a qu'un relevé mensuel et une seule carte.

**Ce que chaque lot ajoute**

| Lot | Dans la vidéo |
|---|---|
| 1 | frise des focus et des événements, tension, changements de faction ; ce que tu vois de l'adversaire |
| 3 | courbes animées : usines, production, stocks, ressources manquantes, recherche et doctrines |
| 4 | gros plan de chaque campagne, couche du ravitaillement, batailles, encerclements, occupation |
| 5 | zones aériennes, supériorité, bombardements |
| 7 | flottes, convois, débarquements, parachutages |
| 6 et 9 | deux conduites côte à côte, aux mêmes dates |
| 10 | la conduite retenue, avec **tes actions affichées à leur date** (le carnet d'actions en images) |

**Règles**
- Tout ce qui est affiché vient du journal et de l'état de la partie ; la vidéo ne reconstitue rien.
- Cible : sauvegarde périodique pour redessiner ou reprendre sans tout recalculer. Actuellement, les relevés
  restent en mémoire puis sont écrits à la fin ; les images sont rendues en mémoire, sans PNG intermédiaires.
- On ne filme que les conduites retenues, pas les milliers d'essais de la recherche.
- Chaque vidéo dit ce qui n'est pas validé en jeu.

**Critère d'acceptation** : une trajectoire rejouée depuis son journal donne la même vidéo.

## 7 ter. Détail des lots

**Ordre de travail depuis le 6 décembre (ton choix) : les grosses mécaniques d'abord, les détails ensuite.**
Ports et transports (4.2), carburant (3.7), air (Lot 5), météo et saisons (4.4), doctrines (3.4), occupation et
résistance (4.8), marine (Lot 7). Les écarts du Lot 1 attendent ; les guerres civiles passent en dernier.

Chaque ensemble de changements reçoit des contrôles ciblés puis une intégration. Les hypothèses et points
non vérifiés sont consignés. Vidéos et campagnes attendent la fin du codage sauf demande explicite ; les lots
travaillés sont annoncés en temps réel. Le relevé courant est dans `RECONCILIATION.md`.

### Lot 1 — le monde politique qui réagit (à finir)

| Étape | Contenu | Terminé quand |
|---|---|---|
| 1.1 | Rapport d'écart : pour chaque grande puissance, focus pris contre `ai_national_focuses` du plan actif | chaque écart a une cause nommée |
| 1.2 | Stratégies de l'IA : `declare_war`, `conquer`, `antagonize`, `prepare_for_war`, `alliance`, `befriend`, `dont_join_wars_with` (leur sens chiffré est une hypothèse) | chaque type est lu ou listé comme ignoré |
| 1.3 | Justification de buts de guerre : coût du type, 0,2 pouvoir politique par jour, 10 jours au moins, tension | aucune guerre sans but légal |
| 1.4 | Factions : entrée, appel, guerre (`common/factions`) ; contrôle de la faction menée par l'Afghanistan | chaque entrée cite sa règle |
| 1.5 | Guerres civiles, élections : **reportées après le Lot 10** (secondaire) | voir « En dernier » |
| 1.6 | Ce que tu vois : niveaux de renseignement, focus visibles | les réactions du joueur ne lisent que cela |
| 1.7 | Trajectoires : environ 1 000 mondes jusqu'à fin 1939 par réglage (environ 3 min chacun, 8 h sur 6 cœurs) | probabilité et date de chaque guerre et alliance, avec intervalle |

#### 1.1 Rapport d'écart : premier relevé fait (`ECARTS_FOCUS.md`, `python -m hoi.gap`)
Une seule partie, jusqu'au 1er juillet 1940. Les mois sont les commentaires des plans, pas des règles du jeu.

| Constat | Mesure | Cause |
|---|---|---|
| Pologne attaquée le 16/04/1939 | chaîne allemande en avance : Revendications 11/38, pacte 12/38 (fichier : 08/39), Dantzig 03/39 | **établie en partie** : le but de guerre arrive en mars et le simulateur déclare dès 30 jours et plus d'usines que la cible. Pourquoi le jeu attend août : **non établi** |
| Pas de pacte d'Acier, Italie dans l'Axe en 04/1940 | 7 focus italiens jamais pris, chaîne bloquée dès `ITA_triumph_in_africa_bba` | probable : guerre d'Éthiopie perdue (paix blanche 04/1939). **Lien à vérifier** |
| Guerre d'Éthiopie perdue | une vingtaine de divisions de chaque côté | probable : pas de transport maritime (lot 4). **Non testé** |
| Royaume-Uni | 13 focus datés à ±2 mois, 10 en retard de 3 à 4 mois | à examiner |
| France | son plan ne porte aucune date lisible | comparaison impossible par ce moyen |

Reste à faire : une cause nommée pour chaque écart, et le même relevé sur plusieurs graines.

#### 1.2 Stratégies de l'IA
Le relevé des types dans `common/ai_strategy` donne : alliance 129, befriend 86, antagonize 74, protect 60,
prepare_for_war 35, declare_war 31, conquer 27, dont_join_wars_with 24.

| Type | Traitement prévu | Source du sens | Étape |
|---|---|---|---|
| `protect` | garantie à partir de 100 | hypothèse | fait |
| `declare_war` | somme négative : pas de déclaration ; 500 ou plus : déclaration sans supériorité | commentaire d'un fichier (500) ; hypothèse (négatif) | 1.2 |
| `conquer`, `avoid_starting_wars` | s'additionnent ; pèsent sur le choix de la cible | documentation du dossier | 1.2 |
| `antagonize` | pousse à justifier un but de guerre | défines `GENERATE_WARGOAL_*` | 1.3 |
| `alliance`, `befriend`, `dont_join_wars_with` | entrée en faction, appel à la guerre | hypothèse (`befriend` encore ignoré) | fait en partie (1.4) |
| `prepare_for_war` | troupes à la frontière avant la guerre | hypothèse | 4 |

Fait le 6 décembre : `declare_war`, `conquer` et `avoid_starting_wars` dans `engine.py`, avec tests. Cela ne change
pas à soi seul la date de la guerre de Pologne. Les autres types restent à faire en 1.3, 1.4 et au lot 4.

#### 1.3 Justification des buts de guerre
Aujourd'hui, les buts de guerre viennent des seuls focus, décisions et événements, et la guerre est déclarée 30 jours
après si le pays a plus d'usines que sa cible (hypothèse sans source).

1. **Justifier** : `BASE_GENERATE_WARGOAL_DAILY_PP` 0,2 par jour ; coût du type dans `common/wargoals` ;
   `MIN_WARGOAL_JUSTIFY_COST` 2, soit au moins 10 jours ; −50 % à 100 % de tension, −75 % contre une grande puissance
   en guerre, ×1,5 par pays déjà visé ou en guerre.
2. **Conditions** : le bloc `allowed` de chaque type (tension, idéologie) et les règles de faction.
3. **Choix de l'IA** : `antagonize`, `GENERATE_WARGOAL_THREAT_BASELINE` 1 et `GENERATE_WARGOAL_ANTAGONIZE_SCALE` 0,35.
4. **Quand déclarer** : remplacer le délai de 30 jours. La règle du jeu est dans le moteur : hypothèse à plage de
   valeurs (rapport de forces au front, préparation), jamais réglée pour obtenir septembre 1939.

**Vérifié dans les fichiers** (6 décembre 2026) :
- durée(tension) = durée de base × (1 − 0,5 × tension), la réduction étant linéaire (`WARGOAL_WORLD_TENSION_REDUCTION`) ;
- −75 % contre une grande puissance en guerre ; ×1,5 par pays déjà visé ou en guerre ; jamais moins de 10 jours ;
- modificateurs `justify_war_goal_time`, `justify_war_goal_when_in_major_war_time`, `enemy_justify_war_goal_time`.

**Durée de base** (retour du joueur, 6 décembre : 200 à 250 jours, selon l'idéologie et le but) : lue comme
`generate_base_cost` + `generate_per_state_cost` par état, en jours (200 + 50 = 250 pour prendre un état). Cela
concorde avec ton souvenir mais n'est **pas vérifié** en jeu. Implémenté dans `hoi/justify.py`, avec tests.
Restent : le choix de l'IA (`antagonize`), la tension liée à la production, le délai avant déclaration.

Fait : chaque déclaration journalise le type du but et les stratégies lues.

Terminé quand : aucune guerre sans but légal ; chaque déclaration journalise son but, son coût et la stratégie lue.

#### 1.4 Factions
Fichiers : `common/factions/templates` et `common/factions/rules` (entrée, appel à la guerre, déclaration, exclusion,
changement de chef, paix) ; défines `CALL_ALLY_*`, `JOIN_ALLY_*`, `DIPLOMATIC_ACTION_PROPOSE_SCORE`.

Fait le 6 décembre (`hoi/factions.py`, avec tests) :

| Règle | Source | Statut |
|---|---|---|
| Chaque faction porte les règles de son modèle (Axe : pas de communistes ; Alliés : pas de fascistes ni de guerre offensive) | `default_rules` des modèles | lu |
| Entrée par demande ou invitation soumise aux `joining_rules` ; un effet de script les ignore | documentation du dossier | lu |
| Déclaration soumise aux `war_declaration_rules` | idem | lu |
| Guerre offensive : les membres ne suivent plus d'office, ils sont appelés ou le demandent | désirs des défines + stratégies | seuil lu, combinaison **supposée** |
| L'Italie reste dehors avant le 9 juin 1940 tant que la France tient | stratégie `ITA_dont_join_ww2_too_early` | lu (stratégie `reversed`, lecture **supposée** d'après l'usage) |
| Invitation par l'IA seulement si les deux pays ont une stratégie `alliance` suffisante | stratégies | **supposé** |

**Faction menée par l'Afghanistan : conforme aux fichiers.** Elle vient du focus `AFG_unify_the_islamic_world`
(poids 10, exclusif avec la main tendue à Tokyo, de même poids). Les pays invités reçoivent l'événement
`generic.5` et tirent leur réponse selon ses `ai_chance` (accepter 100, refuser 45 avant modificateurs).

Défauts trouvés et corrigés en chemin : les stratégies ajoutées par un événement gardaient la cible « ROOT » ;
`surrender_progress` ne s'évaluait pas en guerre (il vaut maintenant la part du chemin jusqu'à la capitulation,
**supposé**), ce qui désactivait des stratégies entières.

Première partie de contrôle : trois défauts vus et corrigés.
- Un pays devenu satellite en cours de partie gardait son ancienne faction (le Mengjiang restait dans le front
  chinois qu'il combattait) : il la quitte et rejoint celle de son suzerain (**supposé**).
- Le même appel revenait chaque semaine : on n'appelle plus un pays contre lequel on est en guerre.
- Le Royaume-Uni et la France suivaient l'Afghanistan contre la Perse : une démocratie ne suit plus une guerre
  de conquête (**supposé**).

Seconde partie de contrôle (juillet 1940, graine 1) : plus d'appel répété ; le Mengjiang quitte le front
chinois en devenant satellite. Défaut restant vu et corrigé : après une paix, un satellite rappelait son suzerain.
Chaque entrée et chaque appel du journal citent désormais leur motif ; une seule partie observée.

Reste : exclusion et changement de chef, objectifs de faction ; Italie dans l'Axe après le pacte d'Acier
(dépend de 1.1) ; la part « guerre perdue » du désir d'appel.

Terminé quand : chaque entrée et chaque appel citent leur règle.

#### 1.5 Guerres civiles et élections : reportées en dernier
Secondaire (ton choix du 6 décembre) : voir « En dernier » après le Lot 10.

#### 1.6 Ce que tu vois de l'adversaire : fait le 6 décembre (`hoi/view.py`, avec tests)
**Correction** : les focus adverses ne sont pas toujours visibles. D'après les défines `NIntel` : focus achevés à
partir de 50 % de renseignement civil, focus en cours à partir de 70 % ; usines en fourchette de 10 à 50 %,
divisions de 5 à 70 %, stocks à partir de 30 %.

- La vue est une copie en données simples, sans lien vers le monde : une réaction ne peut lire qu'elle.
- Publics sans renseignement (**supposé**) : tension, guerres, factions, garanties, pactes, gouvernements, partis.
- Seul le décryptage des modificateurs donne du renseignement ; réseaux d'espionnage (lot 8), radars et
  reconnaissance (lot 5) manquent : le joueur voit aujourd'hui moins qu'en jeu.

#### 1.7 Probabilités des trajectoires adverses
1. Environ 1 000 mondes jusqu'à fin 1939 par réglage (IA historique, IA non historique), sur 6 cœurs.
2. Pour chaque guerre, alliance et voie politique : probabilité, date médiane, intervalle.
3. Liste des signes précoces qui distinguent les voies (ce que le joueur peut observer à temps).

Outil prêt (`python -m hoi.trajectories 1000 1940-01-01 historical`), essayé sur 4 mondes jusqu'à l'été 1936.
**La grande série n'est pas lancée** : les dates ne valent rien tant que les écarts de 1.1 (Pologne en avance,
chaîne italienne bloquée) ne sont pas expliqués, et elle coûte environ 8 h.

Terminé quand : les fréquences des tirages sont conformes aux poids et l'ordre historique est retrouvé à ±2 mois en
réglage historique ; les écarts restants sont nommés.

**Contrôle des dates** : les plans de l'IA portent des mois en commentaire (par exemple `ITA_pact_of_steel #May 39`).
Cible : Anschluss, Sudètes, fin de la Tchécoslovaquie, pacte d'Acier, Pologne, offensive à l'ouest, entrée de
l'Italie, chacun à ±2 mois. Un écart se corrige par une règle des fichiers, **jamais en forçant une date**.

### Lot 2 — les stratégies possibles
But : dresser la liste de tout ce que l'Allemagne peut raisonnablement tenter, avant de chercher le meilleur.

| Partie | Contenu | Terminé quand |
|---|---|---|
| 2.1 Arbre des choix | branche politique allemande (focus, `common/national_focus`) × ordre des ennemis × moyen contre le Royaume-Uni × sort du pacte avec l'URSS × alliés | chaque nœud cite ses focus et décisions |
| 2.2 Moyens d'entrer en guerre | focus de l'arbre, justification (lot 1), événement, appel de faction | chaque guerre d'un squelette a un moyen légal daté |
| 2.3 Élimination | rejet d'une branche seulement sur une condition **lue et évaluée** des fichiers, ou une impossibilité matérielle démontrée | aucun rejet sur condition non évaluée |
| 2.4 Exploits | un comportement rattaché à une règle des fichiers ou à une source publique | chaque exploit cite sa règle, sinon il est écarté |
| 2.5 Ordre d'examen | classement des squelettes par intérêt estimé et coût de calcul | liste validée avec toi |

**Pologne, deux squelettes** (retour du joueur) : en historique, passer par Dantzig dans l'arbre ; pour précipiter,
justifier tôt (environ 250 jours à tension nulle, moins quand la tension monte), au prix de pouvoir politique et de
tension qui réveille les démocraties.

Livrable : un schéma de l'arbre et un tableau « possible, impossible, non évalué ».

### Lot 3 — économie, recherche, doctrines (à finir)
Déjà là : construction, commerce, énergie, production, recherche, armées.

| Partie | Contenu | Fichiers | Terminé quand |
|---|---|---|---|
| 3.1 Anomalies vues sur la vidéo | biens de consommation qui absorbent toutes les usines civiles (pénalité MEFO, décisions non prises) ; plus aucune formation après fin 1939 ; seuls des chars légers ; extraction non recherchée | `decisions/GER.txt` | chaque anomalie a sa cause établie et un test |
| 3.2 Lignes de production | efficacité **par emplacement d'usine** et non par ligne, rétention au changement de variante ou de modèle, perte des emplacements inutilisés | `NProduction` | un changement de ligne coûte ce que disent les constantes |
| 3.3 Répartition des usines | remplacer la règle provisoire (parts égales sans manque) par une règle qui tient compte de la rétention et des besoins à venir | — | pas de bascule mensuelle sans motif |
| 3.4 Doctrines | grandes doctrines, sous-doctrines, maîtrise gagnée à l'entraînement et au combat | `common/doctrines` | une doctrine choisie change les caractéristiques des divisions |
| 3.5 Personnes et organisations | conseillers, état-major, esprits du corps des officiers, organisations militaro-industrielles | `characters`, `ideas`, `military_industrial_organization` | coûts et effets lus des fichiers |
| 3.6 Conception | expérience, modules, variantes, changement de modèle de division | `units/equipment` | coût en expérience respecté |
| 3.7 Ressources et carburant | raffineries, synthétiques, réserve et pénalités de carburant, convois du commerce | `resources`, `NProduction` | sans carburant, les pénalités des fichiers apparaissent |
| 3.7 état réconcilié | carburant terre/air/mer branché (`hoi/fuel.py`) : réserve, silos, raffineries, consommation et pénalités. Reste : commerce maritime sous contrainte de convois/blocus et détails des formules | — | tests internes, pas validation en jeu |
| 3.8 Construction | infrastructure, rails, dépôts, forts, emplacements par catégorie d'état | `buildings`, `state_category` | chaque bâtiment constructible a coût et effet |

Contrôle : conservation (en place), journal de partie présent sur le PC, sensibilité aux hypothèses.

### Lot 4 — la guerre terrestre (à finir)
Déjà là : combat, ravitaillement, fronts, capitulation. Rien n'est stable ni vérifié.

| Partie | Contenu | Fichiers | Terminé quand |
|---|---|---|---|
| 4.1 Conduite des fronts | les quatre règles demandées ci-dessous | — | tests des quatre règles |
| 4.2 Ports et transports maritimes | transport de divisions entre ports, ravitaillement outre-mer, canaux, renforts de l'IA | `NNavy`, `NSupply`, `map` | l'Italie renforce l'Afrique de l'Est |
| 4.2 état (6 décembre) | **fait** (`hoi/sea.py`) : routes, canaux et détroits, transport avec durée et convois, ravitaillement outre-mer, renforts. Reste : production de convois (lot 7), renforts chez un allié. L'Italie ne gagne pas l'Éthiopie malgré 95 % de ravitaillement : cause ailleurs, à traiter avec les détails | — | tests `test_sea.py` |
| 4.3 Ravitaillement complet | trains, camions, usure des rails et des dépôts, attrition, fiabilité, capture de matériel | `NSupply`, `buildings` | sans ravitaillement, les pénalités des fichiers apparaissent |
| 4.4 Combat | tactiques, météo et saisons, terrain, rivières, retranchement, préparation, encerclement | `combat_tactics.txt`, `weather.txt`, `NMilitary` | chaque pénalité cite sa constante |
| 4.5 Commandement | généraux, traits, points de commandement, armées et groupes d'armées | `unit_leader` | les bonus s'appliquent aux bonnes divisions |
| 4.6 Plans de bataille | axes, percées, encerclements voulus, débarrasser les poches | — | une percée blindée est possible et lisible |
| 4.7 Fortifications | forts terrestres et côtiers, DCA, dégâts et réparations | `buildings` | la ligne Maginot pèse comme ses valeurs |
| 4.8 Occupation | résistance, collaboration, lois d'occupation, garnisons, capitulation et gouvernements en exil | `occupation_laws`, `resistance_activity` | une occupation coûte des garnisons |
| 4.9 Vitesse | compiler le ravitaillement et les déplacements, sauvegarder des états intermédiaires | — | temps par partie mesuré avant et après |

**Règles de conduite des fronts demandées**, à tenir par des tests :
- au moins une division par case du front avant d'en doubler une ; au plus 5 % de cases vides hors percée ;
- aucune frontière oubliée : ennemis, ennemis attendus et garants ;
- pas de division garée au hasard à l'intérieur ; réserves juste derrière le front ;
- pas de mouvement incessant : une division en place y reste.

Aujourd'hui : environ une case vide sur six pendant la campagne de Pologne.

**Ports et transports maritimes** (demandé le 6 décembre 2026) :
- transport de divisions d'un port ami à un autre, avec sa durée et les convois qu'il mobilise ;
- ravitaillement outre-mer limité par le niveau des ports et le nombre de convois ;
- accès aux canaux et détroits (Suez, Gibraltar) selon qui les tient ;
- l'IA envoie des renforts sur ses théâtres lointains ;
- les constantes sont lues dans les fichiers, les formules absentes sont des hypothèses listées.

Contrôle : coupée de ses ports, une armée outre-mer perd son ravitaillement ; mêmes résultats à pas de temps plus
fin ; trois conduites adverses (prudente, agressive, intelligente). On ne règle pas le modèle pour retrouver
1939-1940. Les combats navals et l'interception des convois sont au lot 7.

### Lot 5 — la guerre aérienne et le bombardement
**État réconcilié au 6 décembre** (`hoi/air.py`, `hoi/air_doctrine.py`) : régions stratégiques, bases/capacité,
portée, supériorité et effet au sol, appui, pertes, DCA, carburant, bombardement/réparation/soutien à la guerre,
priorités IA, entraînement, redéploiement, météo, frappes logistiques et doctrines aériennes sont branchés.
Les torpilleurs ont un appel hebdomadaire dans le moteur. Restent : livraison du ravitaillement aérien au réseau,
groupes embarqués, escadres individuelles, ordres complets du joueur et cycle des opérations (lot 7).
Le raccord des effets/conditions scripts aux doctrines air est corrigé dans cette passe ; réductions de coût et
bonus temporaires de maîtrise demandent encore leur propre raccord. Détection, tirs, pertes, perturbation, escorte et DCA d'État suivent la page « Air combat » du wiki que tu as collée
(version 1.15). Écart relevé : le wiki met 0,01 dans la formule des pertes ; les fichiers ont un
`AIR_COMBAT_FINAL_DAMAGE_SCALE` = 0,015 dont le commentaire parle d'autre chose. J'ai gardé 0,01, à vérifier en jeu.
Appui au sol, DCA des divisions et places par bataille (largeur, terrain) suivent la page « Air missions ». L'effet de
la supériorité sur le sol reste une hypothèse : aucune des deux pages ne le donne.
Pages collées aussi : concepteur d'avions et technologies (les chiffres sont déjà lus dans les fichiers du jeu), et
doctrines aériennes (système 1.17 : grande doctrine, sous-doctrines, maîtrise), à reprendre au lot des doctrines (3.4).
Elles sont dans tes Téléchargements.

| Partie | Contenu | Fichiers | Terminé quand |
|---|---|---|---|
| 5.1 Escadres et bases | bases aériennes et capacité, portée, carburant, entraînement, pertes | `units`, `buildings`, `NAir` | un avion hors de portée ne sert pas |
| 5.2 Supériorité | zones, détection, combats, effet de la supériorité sur le sol | `NAir`, `map/strategicregions` | l'effet suit les constantes |
| 5.3 Appui | appui rapproché, frappes sur le ravitaillement et les rails, logistique aérienne | `NAir` | l'appui change l'issue d'une bataille test |
| 5.4 Bombardement stratégique | usines, rails, dépôts, soutien à la guerre ; DCA et radar | `NAir`, `buildings` | dégâts et réparations visibles dans la production |
| 5.5 Choix de l'IA | priorités de zones et compositions | `ai_strategy` (`strategic_air_importance`) | l'IA engage ses avions |

Contrôle : sans avions, les résultats du lot 4 sont inchangés ; les campagnes du lot 4 sont rejouées avec l'air.

### Lot 6 — le joueur et la première recherche (preuve de méthode)
État après la consigne allemande : `hoi.optimise` compare l'événement ENG/SOV avant 1948, profils et calendriers
sur graines communes, avec coûts secondaires et limites exportées. Les sorties chargent une candidate calculée
ou un diagnostic `--baseline` explicite. Le contrôle intégral des inputs, l'information strictement limitée et la
position défendable ne sont pas achevés ; aucun optimum global n'est annoncé (`POLITIQUE_ALLEMANDE.md`).

| Partie | Contenu | Terminé quand |
|---|---|---|
| 6.1 Le joueur | il remplace l'IA allemande : focus, décisions, lois, constructions, lignes de production, recherche, divisions, répartition entre les fronts, dates d'attaque | chaque action du §4 est décidable et journalisée |
| 6.2 Limites humaines | joueur confirmé, pause illimitée, retards et oublis du §1 ; information limitée à la vue du lot 1 | le joueur n'agit jamais sur une information cachée |
| 6.3 Conduites paramétrées | un squelette plus des réglages et des règles de réaction | une conduite tient dans un fichier et se rejoue à l'identique |
| 6.4 Modèle rapide | version simplifiée par secteurs pour trier les conduites | rapide et détaillé classent pareil sur un échantillon |
| 6.5 Recherche | tirage large, puis amélioration des meilleures, en parallèle sur 6 cœurs | des relances indépendantes convergent |
| 6.6 Premier résultat | meilleures conduites jusqu'à la chute de la France, dans les deux réglages | intervalles annoncés |

**Point d'arrêt** : si la méthode ne converge pas ou coûte trop, on en change avant de construire la suite (au pire,
« la meilleure de quelques dizaines de conduites écrites à la main »).

### Lot 7 — la guerre navale, les débarquements et les armes spéciales
Dépend des ports et transports du lot 4 et de l'air du lot 5.

| Partie | Contenu | Fichiers | Terminé quand |
|---|---|---|---|
| 7.1 Chantiers et flottes | production navale (les chantiers existent déjà), conception des navires, composition des flottes | `units/equipment`, `NProduction` | les chantiers produisent des navires |
| 7.2 Combat naval | repérage, combats, porte-avions, réparations, supériorité par zone | `NNavy`, `ai_navy` | une zone a un maître calculé |
| 7.3 Guerre des convois | interception, escortes, sous-marins, mines, blocus | `NNavy` | un blocus réduit commerce et ravitaillement |
| 7.4 Débarquements | préparation, divisions maximales, supériorité requise, ports capturés | `NNavy` | débarquer en Grande-Bretagne exige ce que disent les constantes |
| 7.5 Parachutages et raids | supériorité aérienne de 70 %, raids terrestres, aériens, navals | `raids` | conditions lues des fichiers |
| 7.6 Projets spéciaux | scientifiques, prototypes, fusées et nucléaire | `special_projects` | un projet coûte et rapporte ce que dit son fichier |

Contrôle : opérations contre le Royaume-Uni ; chaque règle citée respectée.

### Lot 8 — les parties complètes jusqu'en 1948
| Partie | Contenu | Fichiers | Terminé quand |
|---|---|---|---|
| 8.1 Fin de guerre | conférences de paix, partage, gouvernements en exil | `peace_conference` | chaque guerre se termine proprement |
| 8.2 Satellites | niveaux d'autonomie, contributions en usines, troupes et ressources | `autonomous_states` | un satellite rapporte ce que dit son niveau |
| 8.3 Union soviétique et États-Unis | leurs systèmes propres (purges, mobilisation, neutralité, prêt-bail) | `national_focus`, `decisions` | leurs entrées en guerre sont possibles et datées |
| 8.4 Renseignement | agence, opérations, agents, chiffrement | `intelligence_agencies`, `operations` | le renseignement modifie la vue du joueur |
| 8.5 Parties longues | 1936 à 1948, victoire = Royaume-Uni et URSS capitulent avant le 1er janvier 1948 | — | toute partie se termine ; invariants tenus ; temps mesuré |

### Lot 9 — la recherche complète et les verdicts
| Partie | Contenu | Terminé quand |
|---|---|---|
| 9.1 Recherche par famille | pour chaque squelette retenu, les meilleures conduites sur parties complètes | budget de calcul annoncé et tenu |
| 9.2 Robustesse | mêmes conduites contre plusieurs adversaires (IA historique, non historique, trajectoires du lot 1) et plusieurs graines | probabilité de victoire avec intervalle |
| 9.3 Sensibilité aux hypothèses | rejouer sous les plages des règles reconstruites | un verdict qui change est marqué « indécis » |
| 9.4 Verdicts | tableau « rentable ou non » par stratégie, et pourquoi | chaque verdict cite ses mesures |

### Lot 10 — le dossier du joueur
| Partie | Contenu | Terminé quand |
|---|---|---|
| 10.1 Carnet d'actions | les actions de la conduite retenue, à leur date, avec leur condition de déclenchement | un joueur peut le suivre sans le simulateur |
| 10.2 Réactions | « si tu observes ceci, fais cela », limité à ce que le joueur peut voir | chaque embranchement a son signe observable |
| 10.3 Images | cartes, frises, arbre des embranchements, vidéo avec tes actions affichées | tout vient du journal |
| 10.4 Rejeu | une trajectoire rejouée depuis son journal donne le même résultat | test de rejeu |

L'article vient après, à partir des lots 6 et 9.

### En dernier — guerres civiles et élections (après tous les lots)
Ancienne étape 1.5, reportée à ta demande du 6 décembre : secondaire. Tant qu'elle manque, la guerre d'Espagne et
les branches allemandes d'opposition à Hitler (guerre civile) ne sont pas jouables.

1. Guerre civile : un effet des fichiers scinde un pays en deux camps (états, divisions, industrie) ; l'Espagne de
   1936 est le premier cas, la Pologne ou la France peuvent suivre selon les voies.
2. Élections et dérive idéologique : popularité des partis, changement de gouvernement, lois qui s'ouvrent.
3. Volontaires et aide (30 divisions requises) : lus ici pour la politique, joués au combat au lot 4.

**Relevé du 6 décembre : pourquoi la guerre d'Espagne n'a pas lieu.** Chaîne du jeu avec La Resistance :
élection (`on_new_term_election`) → événement `lar_spain.1` → mission à compte à rebours → événement
`lar_spain.2`, qui partage le pays entre les alias `SPA` et `SPD`. Il manque au simulateur :
1. les élections (`on_new_term_election` n'est jamais déclenché) ;
2. les alias de pays (`common/country_tag_aliases`) ;
3. le partage d'un pays en deux camps (états, industrie, stocks, divisions), qui sert aussi à `start_civil_war`,
   donc aux branches allemandes d'opposition à Hitler.

Ordre prévu : 3, puis 1, puis 2.

Terminé quand : la guerre d'Espagne éclate et se termine ; la Légion Condor devient possible.

### Option : un joueur minimal plus tôt
Après le lot 2, laisser choisir seulement les focus, la bascule civile vers militaire, les modèles produits et la date
d'attaque, sans air ni mer, jusqu'à la Pologne. On obtient tôt une première comparaison de stratégies, fragile
(doctrines et air absents). Coût : environ 2 séances.

## 7 quater. Valider sans lancer le jeu

| Moyen | Ce que ça contrôle | Force |
|---|---|---|
| tests de conservation et de cohérence | rien ne se crée ni ne disparaît | forte, mais interne |
| mois écrits dans les plans de l'IA | l'enchaînement politique | moyenne |
| journal de partie présent sur le PC | usines, coûts, durées | faible à moyenne |
| tes sauvegardes (outil tiers à télécharger, avec ton accord) | l'état du monde à des dates données | forte, si le décodage marche |
| sensibilité aux hypothèses | quels verdicts tiennent | indispensable |

## 8. Risques et limites

- **Aucune validation en jeu** tant que tu ne le lances pas. « Optimal » voudra dire optimal dans le simulateur.
- **Moteur reconstruit** : combat, ravitaillement, efficacité, fin de guerre. Les verdicts qui changent avec ces
  hypothèses seront marqués indécis.
- **IA en guerre** : l'optimiseur exploitera l'adversaire qu'on lui donne ; d'où plusieurs adversaires.
- **Exploits** : un trou du simulateur ressemble à un exploit. La règle du §1 en écarte, sans garantie.
- **Sauvegardes** : tes 78 parties pourraient servir de contrôle si on sait les décoder. Il faudrait un outil tiers
  (rakaly, `hoi4save`), compatibilité non vérifiée : je demanderai avant de télécharger.
- **Ampleur** : 40 séances est un ordre de grandeur. Les lots 1 et 4 sont les plus incertains.
- **Pas d'optimum prouvé**, ni de décision de chaque ordre unité par unité.

## Questions encore ouvertes

L'ordre est fixé par les consignes du §0 bis. Le joueur minimal existe déjà dans `hoi/player.py` ; cela ne
remplit pas les critères d'un joueur complet du lot 6.

1. Télécharger un outil pour lire les sauvegardes (rakaly ou `hoi4save`) si ce contrôle devient utile ; aucun téléchargement dans cette passe.
2. Les paramètres proposés par défaut au §1 (90 %, taux d'oubli, définition d'un exploit) restent des choix de modèle ; ne pas les présenter comme des règles du jeu.
