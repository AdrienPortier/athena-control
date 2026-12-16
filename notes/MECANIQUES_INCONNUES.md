# Mécaniques que le moteur suppose

Généré par `python tools/inconnues.py`. Ne pas modifier à la main.

Les fichiers du jeu donnent les données et une partie des constantes. Les formules sont dans le programme du jeu, que
le moteur ne lit pas : tout ce qui suit est supposé et peut être faux.

## Comment trouver la vraie règle
1. Isoler la mécanique dans le vrai jeu : un seul facteur change, le reste est fixé (console, sauvegarde de départ).
2. Relever l'entrée et la sortie à chaque pas, sur plusieurs répétitions si la règle tire au hasard.
3. Ajuster des formules candidates construites avec les constantes des fichiers, et garder la plus simple qui prédit
   des cas non utilisés pour l'ajustement.
4. Si aucune ne tient, un modèle appris (gradient boosting) sert à voir quelles variables comptent et à prédire en
   attendant. Il ne donne pas la formule et il extrapole mal hors des cas observés.

## Priorités
| Mécanique | Ce que les fichiers donnent | Ce qui manque | Mesure dans le jeu |
|---|---|---|---|
| Décisions de l'IA : nombre de divisions, ordre de construction, lois, recherche | poids `ai_will_do`, `ai_strategy`, constantes `NAI` | la façon dont le programme combine ces poids et à quelle fréquence | parties IA seule, une sauvegarde par mois : l'état avant et le choix fait ; plusieurs tirages |
| Déclenchement des guerres par l'IA | focus, `ai_strategy`, coût de justification | le délai et les conditions entre l'obtention du but de guerre et la déclaration | parties IA seule : date du but de guerre, date de la déclaration, armées des deux côtés |
| Combat terrestre : dégâts, pertes, percée, tactiques, plan | statistiques des unités, constantes `NMilitary`, fichiers de tactiques | l'ordre des calculs, les arrondis et les tirages | batailles provoquées à la console entre deux modèles connus, un seul facteur changé à la fois, relevé chaque jour |
| Ravitaillement et usure | constantes `NSupply`, rail, dépôts | la répartition du ravitaillement entre divisions et la perte qui en résulte | un nombre croissant de divisions sur une même province, organisation et pertes relevées chaque jour |
| Autonomie des sujets | niveaux, gains, constantes `NDiplomacy` | l'échelle (5 000 points, lue dans les sauvegardes) et les sources de gain non simulées | un sujet en paix puis en guerre, une source à la fois, sauvegarde chaque mois |
| Résistance et soumission | constantes `NResistance`, lois d'occupation | le calcul de la cible et la vitesse de convergence | une région occupée, une loi à la fois, relevé chaque semaine |
| Conférences de paix | coûts et types d'actions | le partage des points et les choix de l'IA | la même guerre rejouée plusieurs fois, sauvegarde avant et après la paix |
| Combat naval et aérien | statistiques des navires et avions, constantes `NNavy`, `NAir` | la détection, l'engagement et le ciblage | duels à effectifs fixés à la console, plusieurs répétitions |

## Toutes les hypothèses déclarées (245)
Une règle fausse que personne n'a déclarée comme hypothèse n'apparaît pas ici.

### `hoi/ai.py`
- IA, usines : la cible industrial_complex passe d'abord, un chantier sur deux va aux autres cibles (building_target), le reste suit un rapport militaires / civiles (paramètre ai.mil_per_civ, plus added_military_to_civilian_factory_ratio) et chantiers navals / militaires (ai.dock_per_mil)
- IA, armée : le nombre de divisions voulu vaut le besoin tiré des usines et des hommes (WANTED_UNITS_*) fois une menace : 3 pour une grande puissance (1,2 à 2,2 pour CHI, USA, JAP, ITA), 1,5 pour un petit pays en guerre, 1,2 si un voisin est en guerre, 0,35 sinon (paramètre ai.wanted_units)

### `hoi/ai_templates.py`
- IA, modèles : seule la division d'infanterie est redessinée, une fois tous les 33 mois en moyenne, vers la cible de common/ai_templates

### `hoi/air.py`
- air : les escadres sont redistribuées chaque jour entre les régions à partir du stock ; un avion qui change de région perd EFFICIENCY_REGION_CHANGE_PENALTY_FACTOR de son efficacité et la regagne chaque jour selon son rôle (NAir) ; la première affectation est gratuite ; pas d'as
- air : un avion couvre une région à la part de ses provinces à portée de la meilleure base du pays ; bases des pays amis non utilisées ; au-delà de la capacité (niveau × 200), seuls les avions logeables volent
- air : détection, tirs, pertes, perturbation, escorte et DCA d'État d'après la page « Air combat » du wiki (communautaire, version 1.15, non vérifiée en jeu) ; 3 sorties par jour dont une de nuit ; la part non perturbée d'une mission au sol vaut 1 − racine(perturbation / (10 × avions × défense × attaque × vitesse))
- air : effet au sol de la supériorité = −35 % (défense, percée) et −30 % (vitesse) × avance adverse × min(1, supériorité adverse / (pixels × 0,04)), réduit par la DCA des divisions
- air : appui au sol, DCA des divisions et places par bataille d'après la page « Air missions » du wiki ; attaques = attaque au sol × avions / 10, comme à terre, touchant à 40 % (la défense est ignorée) ; appui partagé entre les batailles dans l'ordre où elles sont jouées ; mission d'interception non utilisée
- air : bombardement des usines, chantiers et bases ; niveaux détruits = points × facteur du bâtiment / coût ; réparés par les usines civiles ; DCA −12 % par niveau ; soutien à la guerre selon NAir
- air : avion sans armement au dessin remplacé par l'armement standard de son rôle ; avions embarqués, transports et reconnaissance ne volent pas dans la guerre aérienne ; les torpilleurs frappent par naval_strikes
- air : entraînement : la part des avions qui ne vole pas gagne AIR_WING_XP_TRAINING_MISSION_GAIN_DAILY par jour jusqu'à AIR_WING_XP_TRAINING_MAX (moyenne de l'escadre, 0 au départ : aucune escadre 1936 n'a d'expérience dans les fichiers) ; le combat aérien et les missions au sol donnent AIR_WING_XP_AIR_VS_AIR_COMBAT_GAIN et AIR_WING_XP_GROUND_MISSION_COMPLETED_GAIN × FIELD_EXPERIENCE_FACTOR jusqu'à AIR_WING_XP_MAX ; un avion abattu retire AIR_WING_XP_LOSS_WHEN_KILLED de la somme, un avion neuf arrive à 0 ; l'expérience du pays gagne AIR_WING_COUNTRY_XP_FROM_TRAINING_FACTOR par escadre de AIR_WING_AVERAGE_SIZE avions à l'entraînement
- air : effet de l'expérience : les modificateurs air_wing_experience_malus_min (à 0) et _bonus_max (à AIR_WING_XP_MAX) des fichiers, linéaires, nuls à AIR_WING_XP_TRAINING_MAX (hypothèse : 300 = escadre formée)
- air : météo : air_mission_efficiency de la province centrale de la région (hors appui au sol, déjà compté à terre), air_detection sur la détection, air_accidents sur les accidents, air_bombing_targetting sur les bombes
- air : frappes logistiques : les bombardiers tactiques sans bataille à appuyer frappent le ravitaillement des ennemis de la région ; perturbation = puissance × DIRECT_DISRUPTION_DAMAGE_FACTOR / MAX_DISRUPTION_DAMAGE_TO_CONSIDER, guérie de 10 % par jour, plafonnée à TRUCK_MAX_FACTOR ; rails abîmés par les ressorts TRAIN/INFRA/RAILWAY des fichiers (niveaux, réparés de 0,02 par jour) ; les bombardiers lourds ajoutent STRATEGIC_BOMBING_RAILWAY_PRIORITY_SCALE de leurs points aux rails ; le ravitaillement du pays perd la perturbation et jusqu'à 50 % des rails abîmés
- air : ravitaillement aérien : capacité par jour = transports × AIR_SUPPLY_CONVERSION_SCALE (unités de ravitaillement), carburant des transports brûlé comme les autres missions
- air : torpilleurs (naval_strikes) : touches = avions × sorties × naval_strike_targetting × NAVAL_STRIKE_TARGETTING_TO_AMOUNT / 10 ; dégâts = touches × naval_strike_attack × NAVAL_STRIKE_DAMAGE_TO_STR répartis par points de coque (convois : 60, les coques de leurs fiches, sous-marins exclus) ; coques perdues = dégâts / points de coque ; convois coulés = dégâts / 60 × CONVOY_SINKING_SPILLOVER
- air : parachutages : supériorité aérienne de PARADROP_AIR_SUPERIORITY_RATIO (70 %) dans la région visée (ciel vide : rien ne s'y oppose), au moins MIN_PLANE_COUNT_PARADROP transports à portée, BASE_UNIT_WEIGHT_IN_TRANSPORT_PLANES transports par division ; raids de common/raids lus (conditions, équipements, facteurs de réussite linéaires entre start_weight et weight) ; les bataillons exigés sont comptés dans les modèles du pays
- air : doctrines aériennes de hoi/air_doctrine.py : blocs category_* en facteurs sur les statistiques, modificateurs simples ajoutés à ceux des idées ; army_bonus_air_superiority_factor de l'adversaire augmente la pression au sol

### `hoi/air_aces.py`
- aces : propriété du pays et du type d'avion (pas d'escadre nommée) ; tirage d'obtention deux fois par engagement d'une escadre (ACE_EARN_CHANCE_BASE + PLANES_MULT x avions, en %), décès à ACE_DEATH_CHANCE_BASE + PLANES_MULT x pertes ; bonus majoré par ACE_WING_SIZE / taille de l'escadre, plafonné à ACE_WING_SIZE_MAX_BONUS ; effets lus dans common/aces
- ordres aériens du joueur : posture des porte-avions, cibles autorisées des torpilleurs, escadres qui reçoivent les as

### `hoi/air_doctrine.py`
- doctrine aérienne : l'expérience de l'air (country.xp['air']) vient de l'entraînement et des missions des escadres (hoi/air.py) ; la maîtrise d'une piste gagne MAX_MONTHLY_MASTERY_GAIN × min(1, effectifs des avions de la piste × multiplicateur / BASE_MASTERY_GAIN_TARGET_MANPOWER), au dixième hors mission ; un avion compte pour 20 hommes (le `manpower` des fiches d'avions)
- doctrine aérienne : les blocs `category_*` sont des facteurs (1 + valeur) sur la statistique de l'avion de la catégorie ; les modificateurs simples sont additionnés avec ceux des idées et des technologies
- doctrine aérienne : même règle d'achat que la doctrine terrestre (grande doctrine, puis pistes dans l'ordre, sous-doctrine de plus fort ai_will_do payable), une fois par semaine

### `hoi/balance_of_power.py`
- équilibre des pouvoirs : l'aiguille bouge une fois par semaine de 7 x power_balance_daily + power_balance_weekly (modificateurs du pays et modificateurs ajoutés par script) ; une plage s'applique de sa borne basse incluse à sa borne haute exclue

### `hoi/carriers.py`
- porte-avions : capacité = carrier_size x CARRIER_SIZE_STAT_INCREMENT par coque ; avions cv_* embarqués au prorata de la capacité ; frappe navale des cv_*_naval_bomber (touches = avions x sorties x posture offensive x naval_strike_targetting x 0,03) hors plafond des avions externes ; NAVAL_STRIKE_CARRIER_MULTIPLIER non appliqué ; avions embarqués perdus avec chaque porte-avions coulé ; sous-marins porte-avions ignorés

### `hoi/civil_war.py`
- le rebelle prend un tag dynamique D01..D99 qui garde l'original_tag du pays (les scripts écrivent `SPD`, `SPR` : un jeton absent du monde est gardé comme cible en attente et relié au premier rebelle du pays)
- size = part des états hors capitale (arrondie, au moins un), des divisions, des stocks, des avions, des navires et des chaînes de production tirée du pays ; `states` désigne des états précis ; usines et ressources suivent les états (l'économie est recalculée depuis les états possédés)
- faction : le rebelle rejoint la faction du pays d'origine si son chef a l'idéologie du rebelle et pas celle du pays (le pays d'origine la quitte alors) ; sinon il naît sans faction, et la guerre civile n'entraîne pas la faction
- fin : un camp n'a plus d'état, ou a capitulé, ou la paix est signée ; le perdant dont il reste des états est annexé par le vainqueur ; l'état de la guerre est relu chaque mois (`civil_wars_monthly`)

### `hoi/combat.py`
- combat : une division touche d'abord la défense (attaquant visé : percée) de la cible ; DAMAGE_SPLIT_ON_FIRST_TARGET (35 %, plus la coordination) des attaques d'un camp vont à la première division ennemie engagée, le reste se répartit également entre les autres
- blindage non percé : dégâts reçus x 0,5 à 0,8 selon perçage / blindage ; blindage supérieur au perçage ennemi : dés d'organisation plus gros (6 faces)
- une division quitte le combat sous 5 % d'organisation ; les réserves entrent avec REINFORCE_CHANCE par heure
- nuit : 10 heures sur 24
- météo, généraux, tactiques, doctrines et aviation sont appliqués par la guerre terrestre aux tableaux de combat ; ce cœur horaire ne gère pas lui-même ces systèmes

### `hoi/doctrine.py`
- doctrine : l'expérience de l'armée vient de l'entraînement (0,4 par jour pour 20 divisions ou plus, proportionnel en dessous) et double quand le pays se bat ; le jeu la tire d'exercices et de combats que le simulateur ne détaille pas
- doctrine : la maîtrise d'une piste gagne MAX_MONTHLY_MASTERY_GAIN × min(1, effectifs des unités de la piste × multiplicateur / BASE_MASTERY_GAIN_TARGET_MANPOWER), au dixième hors combat (TRAINING_MASTERY_GAIN_FACTOR) ; chaque récompense demande DEFAULT_REWARD_MASTERY, dans l'ordre ; la jalon d'une piste vient quand ses cinq récompenses sont acquises
- doctrine : l'IA achète d'abord la grande doctrine, puis remplit les pistes dans l'ordre de la doctrine avec la sous-doctrine de plus fort ai_will_do qu'elle peut payer ; le joueur suit la même règle (optimisation des choix en fin de projet)
- doctrine : seuls les effets lus par le simulateur agissent (statistiques de bataillon, vitesse, planification, récupération, tactiques) ; les autres sont comptés dans Effects.ignored

### `hoi/effects_characters.py`
- personnages : un personnage est une portée ; ses rôles (chef de pays, chef d'unité, conseiller) sont lus dans common/characters (bloc `instance` : le premier dont `allowed` n'est pas faux) et modifiés par les scripts ; un personnage créé par un script (create_*) porte son nom en clair ; every_character parcourt les personnages recrutés vivants du pays
- chefs de pays : chaque parti (groupe d'idéologie) a un chef, celui promu par un script, sinon le premier personnage recruté pouvant le diriger ; le chef au pouvoir est celui du parti du gouvernement et country.leader le suit ; un rôle dont `expire` est passé n'est plus utilisable ; retirer ou tuer le chef fait passer le parti au suivant ; is_country_leader vaut pour le chef de n'importe quel parti, has_country_leader aussi sauf ruling_only = yes
- traits de chefs : has_trait lit les traits de tous les rôles du personnage ; add_trait va aux rôles d'unité, à défaut au rôle de chef actif, à défaut au conseiller (ou à celui du `slot` donné) ; seuls les traits de chef au pouvoir et de conseillers embauchés donnent leurs modificateurs numériques (country_leader/*.txt) au pays ; les effets propres aux traits d'unité ne sont lus que par leurs niveaux (as generals.py)
- chefs d'unité : niveaux de 1 à 9 ; add_skill_level et add_attack/... les relèvent ; gain_xp s'accumule sans monter de niveau ; promote_leader d'un chef sans rôle de parti fait d'un général de corps un maréchal ; demote_leader l'inverse ; retire et remove_unit_leader_role retirent le rôle d'unité ; l'état-major lu par la guerre (generals.team) vient des personnages dès qu'un script a touché au pays
- conseillers : un conseiller embauché est l'idée portant son idea_token dans country.ideas (as le jeu) ; activate_advisor n'a ni coût ni test de place, hire_advisor (pour le joueur) teste recrutement, `allowed`, `available`, place (1 par emplacement, 3 pour high_command) et coût en pouvoir politique ; is_army_chief, is_political_advisor... valent pour qui a le rôle dans l'emplacement, embauché ou non
- set_nationality : le personnage quitte l'état-major de son pays pour celui du nouveau, sans rien promouvoir ; les drapeaux de personnage valent `days` jours s'il est donné ; add_timed_unit_leader_trait expire à date
- non lus : operative (agents), scientist, add_ace, ledger/portraits, les blocs visible/available des rôles de chef ; `owner = { }` depuis un personnage n'est pas résolu

### `hoi/effects_civil_war.py`
- add_civil_war_target : désigne l'autre camp de la guerre civile du pays courant ; si aucune guerre civile n'est enregistrée et que la cible existe, la paire est enregistrée (la guerre elle-même vient de declare_war_on)
- has_civil_war : vrai tant qu'une guerre civile enregistrée est en cours pour le pays (origine ou rebelle) ; civil_war_involved_tag = TAG : l'adversaire est ce tag ou a ce original_tag ; is_in_civil_war : alias de has_civil_war (absent des fichiers du jeu, ajouté par prudence)

### `hoi/effects_economy.py`
- subventions (add_equipment_subsidy) et banque de CIC (add_cic) : enregistrées sur le pays ; le simulateur n'achète pas d'équipement à l'étranger, donc elles ne livrent rien (aucune création d'équipement)
- licence de production : le receveur peut construire le modèle donné (variante nommée du donneur, sinon sa variante la plus récente de l'archétype, sinon le meilleur modèle de ses techs) quand il n'a pas mieux ; cost_factor est noté et non appliqué (le paiement se fait en CIC, non simulé)
- accès au marché : l'effet est réciproque ; has_market_access_with vaut vrai pour un accès donné, une même faction ou une relation suzerain-sujet ; le commerce du simulateur ne dépend pas de cet accès
- bonus d'équipement : tous appliqués tout de suite (instant ignoré), en facteur sur la statistique de l'archétype ou du modèle nommé ; seules les statistiques de combat de arsenal.STATS et build_cost_ic comptent ; les lignes de production existantes gardent leur coût
- set_equipment_fraction : multiplie le stock (terre, air) ; la perte ou le gain du stock est inscrit dans script_gain pour garder la conservation des équipements ; les divisions gardent ce qu'elles tiennent
- partage technologique : un pays membre (groupe de common/technology_sharing, condition `available` vraie) reçoit à l'ouverture d'une recherche research_sharing_per_country_bonus (+ modify_tech_sharing_bonus et modificateurs du pays) par autre membre qui a déjà la technologie, dans les catégories du groupe, plafonné à MAX_TECH_SHARING_BONUS ; le meilleur groupe seul compte ; les groupes `is_faction_sharing` ne sont pas déduits de la faction
- percées : le progrès de chaque spécialisation s'additionne (constante `sp_breakthrough_progress.*` lue dans common/script_constants) et chaque unité entière donne un point ; le simulateur ne simule pas les projets, les points ne servent qu'aux conditions et sont notés
- projets spéciaux : complete_special_project marque le projet, lance ses country_effects, et ajoute une pseudo technologie `sp:<projet>` qui active enable_equipments (modules et sous-unités ignorés) ; la recherche des projets n'est pas simulée ; add_project_progress / add_special_project_progress : aucune occurrence dans les fichiers, non branchés
- organisations militaro-industrielles : enregistrées sur le pays au premier effet reçu (taille 0, fonds 0) ; les fonds montent la taille quand ils dépassent FUNDS_FOR_SIZE_UP + FUNDS_FOR_SIZE_UP_LEVEL_FACTOR x taille^FUNDS_FOR_SIZE_UP_LEVEL_POW (forme supposée) ; complete_mio_trait ajoute une taille ; une organisation enregistrée donne à la recherche de ses catégories DESIGN_TEAM_RESEARCH_BONUS + son bonus de recherche (trait initial, traits terminés, add_mio_research_bonus) à l'ouverture d'une recherche ; le reste (politiques, tâches, fabricants) n'est pas simulé ; every_military_industrial_organization ne parcourt que les organisations enregistrées
- rails : un effet build_railway modifie une copie de la géographie propre au monde (`local_geography`), jamais la carte partagée ; le chemin suit `path`, sinon le plus court entre provinces (ou entre les nœuds des états) en préférant les voies existantes ; le niveau monte de `level` par lien, au plus 5 ; la guerre doit lire local_geography(w) pour que les rails comptent (Theatre.geo est remplacé s'il existe)
- conditions : political_power_growth reprend la formule de Engine._politics ; stockpile_ratio = stock / besoins des divisions et de l'entraînement ; has_resources_in_collection ne connaît que les opérateurs faction_members et country_and_all_subjects ; has_doctrine connaît les doctrines terrestres et aériennes (marine non simulée) ; has_mastery_level = nombre de récompenses atteintes (`=` lu comme ≥) ; can_construct_building = place dans l'état et bâtiment débloqué, sans le coût ; has_design_based_on = la variante ou le modèle de l'archétype est constructible

### `hoi/effects_intel.py`
- agence : create_intelligence_agency la fonde sur-le-champ (le jeu demande 30 jours et 5 usines, non débités) ; le premier agent se recrute 30 jours après (AGENCY_OPERATIVE_RECRUITMENT_TIME), les suivants à chaque libre place ; places = 1 + 1 par 5 améliorations (plafond MAX_OPERATIVE_SLOT_FROM_AGENCY_UPGRADES) + new_operative_slot_bonus
- améliorations : lues dans intelligence_agency_upgrades.txt ; niveaux accordés sans coût ni délai par upgrade_intelligence_agency / has_done_agency_upgrade ; l'IA fonde son agence puis l'améliore au rythme de NOperatives (5 usines civiles, 30 jours), le poids ai_will_do d'abord
- réseaux : un agent en mission « bâtir un réseau » ajoute OPERATIVE_BASE_INTEL_NETWORK_GAIN (0,4) par jour, les suivants sur la même cible comptent 0,5^k ; la force vise 90 - 10 × contre-espionnage de la cible + 15 par agent, retombe à -1,75/jour sans agent ; couverture nationale = force/100 (le jeu la calcule par état, ici un seul chiffre par cible)
- cibles : sans ordre explicite (`assign`), `plan` classe les missions comme le jeu (scorer operative_mission_build_intel_network_scorer : base 100 pour ennemis, ennemis des alliés, voisins et majeures, 0 si capitulé, +100 si la cible a un casus belli contre nous, +200 si guerre ou casus belli/justification de notre côté ; stratégie GER_operation_strats : gouvernement collaborateur 1200 et réseau 1000 sur un pays occupé) ; ASSUMÉ : +150 de front pour un ennemi voisin, +800 de réseau sur un pays que l'on occupe, contre-espionnage chez soi 1,5 × (100 + armées/10, au plus 50), extirpation de la résistance 10 × résistance moyenne des états occupés ; chaque agent suivant sur le même objet compte 0,5^k ; poids du joueur ensuite
- détection : un agent en réseau sur une cible dont la couverture ≥ 0,02 et la force ≥ 10 risque, par heure, (couverture + 0,1 × force + 3 × couverture) × (1 + 2 × défense de la cible) × 0,01 / 1000 (défines INTEL_NETWORK_*_TO_DETECTION_CHANCE_FACTOR, DETECTION_GLOBAL_FACTOR ; la lecture « par heure » et la forme du multiplicateur de défense sont ASSUMÉES) ; tirage déterministe (hachage agent, semaine) ; détecté : 60 % capturé (mort après OPERATIVE_CAPTURE_DURATION_IN_DAYS = 270 jours sans libération), 40 % caché 7 à 120 jours (MIN/MAX_DAYS_FORCED_INTO_HIDING) ; la répartition 60/40 est ASSUMÉE
- expérience : gain quotidien des défines (réseau 1, contre-espionnage 0,112, extirpation 0,068) ; grade = 1 + xp/100 (au plus 5, seuil ASSUMÉ), +10 % de gain de réseau par grade au-dessus de 1
- contre-espionnage : un agent en mission « counter » chez lui apporte OPERATIVE_BASE_INTEL_AGENCY_DEFENSE (1,0, empilement 0,5) à la défense ; extirpation : efficacité 1,0 par agent (empilement 0,5) retire autant de points de résistance par semaine aux états occupés (ASSUMÉ) ; opération « gouvernement collaborateur » lancée seule quand le réseau sur l'occupé ≥ 50 et deux agents sont libres ; le sauvetage d'agents n'est pas lancé seul
- niveau de renseignement (0 à 1) = réseau (maximum par genre × min(1, 2 × couverture), plafonné à 30/30/40/30, × (1 + améliorations de département)) + décryptage (cypher, jusqu'à 0,6) + réserve d'événements (add_intel, décroît de 0,985 par jour, plafonnée à 0,4) + niveau issu du chiffrement des modificateurs (hoi/view.intel), borné à 1 ; la marine suppose une base navale couverte ; radars, reconnaissance, combats et agents capturés manquent
- estimate : l'erreur est la demi-largeur de hoi/view (maximale au seuil bas du renseignement, nulle au seuil haut) tirée uniformément et fixée par (observateur, cible, semaine) ; sous le seuil bas la valeur est inconnue (None)
- exil : become_exiled_in place le pays chez l'hôte avec sa légitimité ; la légitimité ne dérive pas ; aucune règle de gouvernement en exil n'est simulée au-delà des conditions et de l'état
- collaboration : valeur 0-1 par cible, bornée, qui ne bouge que par add_collaboration (la résistance ne la lit pas encore)
- add_intel : les points du script (sur 100) alimentent la réserve d'événements ; add_decryption ajoute le ratio au cypher de la cible ; network_strength_add ajoute des points de force (borné 0-100)
- scripts : agents et personnages sont distincts ; every_operative, random_operative et any_operative_leader parcourent les agents du pays courant non morts (captifs compris) ; is_operative vaut oui dans un agent seulement
- capture_operative (captured_by) met l'agent en captivité chez le geôlier sans effet sur son renseignement ; free_operative le libère ; free_random_operative libère un (ou tous avec all = yes) agent du pays courant capturé par captured_by ; turn_operative passe l'agent au pays turned_by (il ne travaille plus pour son pays) ; harm_operative_leader ajoute des points de blessure (sur 100), la mort à 100
- has_operative et num_of_operatives comptent les agents non morts du pays ; create_operative_leader ignore bypass_recruitment, portrait et traits sauf la nationalité et le nom
- has_legitimacy et legitimacy lisent la légitimité de l'exil du pays courant (0-100, 0 hors exil) ; is_government_in_exile : le pays a un hôte

### `hoi/effects_more.py`
- create_unit : la division naît dans la province de points de victoire (sinon la première province de terre) de l'état courant ou de la capitale, avec start_equipment_factor (1 par défaut) de son équipement sans toucher au stock ; force_equipment_variants et les chefs ne sont pas lus
- create_ship : un navire est ajouté à la flotte du pays (coque lue dans type, sinon dans la variante) ; destroy_ships retire le nombre demandé de coques du type (ou de la définition), à défaut les plus petites
- compliance, résistance : lues et écrites sur l'enregistrement d'occupation de l'état ; sans occupation, l'effet ne fait rien ; add_resistance_target s'ajoute à l'objectif de résistance jusqu'à la fin de l'occupation
- add_doctrine_cost_reduction : réduit le prochain achat de doctrine terrestre (catégorie land ou non précisée) d'autant, par usage ; add_mastery_bonus : multiplie le gain de maîtrise de la piste nommée pendant `days` jours (piste terrestre seulement, les autres sont ignorées)
- has_navy_size et naval_strength_comparison comptent toutes les coques (ou la puissance de surface) sans distinguer les types ; divisions_in_state compte les divisions dans les provinces de l'état

### `hoi/effects_projects.py`
- scientifiques : add_scientist_xp, add_scientist_level, add_scientist_trait, injure_scientist_for_days, has_scientist_level (level, specialization), is_active_scientist, is_main_scientist, has_scientist_trait ; any/every/random_scientist parcourent les scientifiques recrutés du pays ; sans `specialization`, le niveau lu est le plus haut
- projets : add_project_progress_ratio (ratio x PROTOTYPE_PHASE_MAX_PROGRESS points, négatif = recul), add_project_progress (points), set_project_flag / clr_project_flag / has_project_flag agissent sur le projet courant (rien hors d'un projet), raid_reduce_project_progress_ratio sur le projet de l'installation de l'état ; les constantes `constant:sp_progress.*` sont lues dans common/script_constants
- bombes : add_nuclear_bombs / add_nukes ajoutent au stock du pays ; launch_nuke (state ou province, use_nuke, nuke_type) : voir projects.launch_nuke ; generate_scientist_character : skills, traits (portraits ignorés)

### `hoi/effects_rest.py`
- transfer_ship : une coque du type demandé (la plus moderne du pays), sans nom ; transfer_navy : toute la flotte
- transfer_units_fraction : la part `army_ratio` des divisions, `navy_ratio` des navires, `air_ratio` des avions et `stockpile_ratio` du stock passe à la cible ; `size` sert de valeur par défaut
- delete_unit : les divisions du modèle et de l'état demandés ; disband = yes rend le matériel et les hommes, sinon ils sont perdus
- set_truce : aucune déclaration de guerre entre les deux pays avant l'échéance ; send_embargo : plus de commerce entre les deux pays
- add_autonomy_score : points sur une échelle de 5 000, positifs vers la liberté ; add_autonomy_ratio : part d'un niveau (1 000 points)
- distance_to : distance entre centres d'états, KM_PER_PIXEL km par pixel de la carte (équateur 40 075 km pour 5632 pixels)
- add_units_to_division_template : bataillons ajoutés au modèle, les divisions existantes se recomplètent

### `hoi/factions.py`
- factions : les règles d'entrée valent pour les demandes et invitations, pas pour les effets des scripts (focus, événements), qui les ignorent comme le dit la documentation du dossier
- appel à la guerre : entre membres d'une même faction, revu chaque semaine ; désir = bases des défines `CALL_ALLY_*` + stratégies, appel à partir de `DIPLOMATIC_ACTION_PROPOSE_SCORE` ; la part « guerre perdue » des défines n'est pas calculée
- l'allié appelé accepte, sauf stratégie `dont_join_wars_with` ou acceptation négative ; un membre peut aussi demander de lui-même à entrer, avec les défines `JOIN_ALLY_*`
- une démocratie ne suit pas la guerre offensive d'un allié, sauf contre un pays qui a lui-même créé de la tension
- la paix d'un pays vaut pour ses satellites ; on n'est pas rappelé contre un pays avec qui on a fait la paix, ni contre un pays capitulé
- un pays qui devient satellite quitte sa faction et entre dans celle de son suzerain
- satellites : le niveau d'autonomie interdit de déclarer la guerre (`can_not_declare_war`) ; un satellite qui peut refuser l'appel (`can_decline_call_to_war`) ne suit que les guerres défensives de son suzerain (hoi/subjects.py)
- une IA n'invite dans sa faction que si les deux pays ont une stratégie `alliance` d'au moins ce même seuil et que les règles d'entrée l'acceptent ; elle ne crée pas de faction ainsi

### `hoi/forces.py`
- un matériel de n'importe quel modèle remplit le besoin de son archétype ; les statistiques sont celles du meilleur modèle connu ou du dernier plan non obsolète
- l'entraînement d'une division dure le temps du bataillon le plus long, et prend son équipement au départ
- l'IA ne lance une division que si le stock couvre la moitié de son besoin, au plus une division en entraînement par 3 usines militaires (au moins 2), en suivant les proportions de modèles de 1936
- force terrestre d'un pays = somme des attaques, défense et percée de ses divisions, au prorata de leur équipement (sert aux conditions de rapport de force)

### `hoi/fuel.py`
- carburant : un bataillon brûle par heure la `fuel_consumption` de chaque type d'équipement dont il a besoin (sans la multiplier par la quantité), fois ARMY_FUEL_COST_MULT ; en marche et au combat, les deux s'additionnent ; rien à l'arrêt, en mer ou en transport stratégique ; l'entraînement n'en brûle pas encore
- le carburant est une réserve nationale : pas de débit par le ravitaillement ; faute de réserve, la part non servie réduit la vitesse (OUT_OF_FUEL_SPEED_MULT) et la part d'attaque et de défense venant d'unités à moteur (OUT_OF_FUEL_EQUIPMENT_MULT)
- sous la moitié de la réserve (seuil lu), un pays importe en plus le pétrole qui couvre sa consommation du jour, avec les usines civiles qui restent après les autres ressources
- la marine ne consomme pas encore

### `hoi/generals.py`
- généraux : le jeu confie chaque armée à un chef choisi par le joueur ou l'IA ; le simulateur prend la moyenne des meilleurs chefs recrutés (un par 12 divisions, les places sans chef comptent pour 0 niveau), chefs et maréchaux confondus, comme un seul état-major du pays
- généraux : seuls les niveaux comptent (offensive +2,5 %, défensive +2,5 %, planification +5 % de vitesse et +2 % de plafond, logistique −2,5 % de consommation par niveau) ; les effets propres aux traits ne sont pas lus, seuls les niveaux qu'ils ajoutent le sont ; pas d'expérience ni de promotion des chefs en cours de partie

### `hoi/industry.py`
- extraction = quantité de l'état x (1 + INFRASTRUCTURE_RESOURCE_BONUS x niveau d'infrastructure) x (1 + bonus d'extraction) ; la part `min_export` de la loi de commerce n'est pas disponible
- commerce : achats par lots de 8 unités (1 usine civile au vendeur), les plus grandes industries d'abord ; vendeurs joignables par la terre (sans traverser un ennemi) avant les vendeurs d'outre-mer, puis les mieux pourvus ; ni convois, ni blocus, ni embargos, ni relations commerciales
- raffineries : le caoutchouc des bâtiments ne reçoit pas le bonus d'infrastructure
- énergie : consommation par usine = min(ENERGY_COST_CAP, BASE_ENERGY_COST + ENERGY_SCALING_COST_BY_FACTORY_COUNT x usines) ; les usines sans énergie travaillent à la vitesse non alimentée
- construction : vitesse x (1 + 0,2 par niveau d'infrastructure)
- efficacité : gain quotidien = 0,001 x (plafond² / efficacité actuelle) ; changer de modèle en garde 70 %
- ressource manquante : -5 % par unité et par usine de la ligne, -90 % au plus
- satellites : la part `cic_to_overlord_factor` / `mic_to_overlord_factor` de leur niveau d'autonomie, arrondie à l'usine inférieure, passe au suzerain
- les rendements d'occupation sont appliqués aux usines et ressources ; les modificateurs des personnages passent par modifiers.total ; le cycle complet des organisations industrielles n'est pas simulé
- l'IA construit des usines civiles jusqu'au 1er juillet 1937, des militaires ensuite ou en guerre, dans l'état à la meilleure infrastructure ; raffineries et silos jusqu'au seuil `building_target` des fichiers, avant les usines ; ni infrastructure ni autres bâtiments
- l'IA répartit ses usines militaires chaque mois selon le coût des équipements manquants plus une réserve de nouvelles divisions ; la part de l'aviation reste celle de 1936

### `hoi/justify.py`
- justification : durée de base en jours = generate_base_cost + generate_per_state_cost par état visé (200 à 250 jours pour prendre un état, ce qui concorde avec le souvenir du joueur ; non vérifié en jeu)
- justification : durée × (1 − 0,5 × tension), × 0,25 contre une grande puissance en guerre, × 1,5 par autre pays déjà visé ou en guerre, × (1 + modificateurs de durée), 10 jours au moins
- justification : 0,2 pouvoir politique par jour, qui ne bloque pas l'avancement à zéro ; tension du type de but ajoutée à la fin (la part liée à la production n'est pas simulée)

### `hoi/lendlease.py`
- convois : une livraison par mer immobilise ceil(coût de transport x quantité x CONVOY_LENDLEASE_RANGE_FACTOR / 20) convois de l'expéditeur jusqu'à l'arrivée ; par terre, aucun convoi (le jeu ne donne pas la formule exacte)
- délai : 10 jours par terre, 25 jours par mer ; à l'arrivée par mer, la part `navy.safety` de la cargaison arrive, le reste et la même part des convois sont perdus
- ressources : un accord de ressources livre chaque mois la quantité offerte par l'expéditeur (eco["offered"]) ; `resource_flow` la donne aux importations du receveur pendant 30 jours, `resource_outflow` la retire de l'offre
- porte : `specials.tension_gate(expéditeur, "lend_lease")` ; un pays capitulé ne livre ni ne reçoit, ni deux pays en guerre
- non branché : gain de score de guerre des défines WAR_SCORE_LEND_LEASE_*, expérience de terrain du matériel prêté, priorité de convoi RESOURCE_LENDLEASE_PRIORITY, exigences d'acceptation du receveur

### `hoi/logistics.py`
- dépôts et voies ferrées : l'IA en guerre ravitaille la province où la demande non servie est la plus forte ; elle relève les rails du dépôt voisin s'il en existe un à moins de HUB_SPACING provinces, sinon elle construit un dépôt et la voie qui le relie au réseau ; un seul de ces chantiers à la fois par pays, la voie d'abord (CONSTRUCTION_PRIO_RAILWAY)

### `hoi/lot1.py`
- stratégie `declare_war` de l'IA : somme négative = pas de déclaration contre cette cible ; 500 ou plus = déclaration même sans supériorité (commentaire d'un fichier du jeu) ; il faut toujours un but de guerre
- `conquer` plus `avoid_starting_wars` : somme négative = pas de déclaration ; sinon les buts de guerre sont examinés du plus voulu au moins voulu
- stratégies de l'IA lues : `protect`, `declare_war`, `conquer`, `avoid_starting_wars`, `alliance`, `dont_join_wars_with`, `diplo_action_*` pour l'appel et l'entrée en guerre ; ignorées pour l'instant : `antagonize`, `prepare_for_war`, `befriend` et les autres
- l'IA ne justifie pas elle-même de but de guerre : ils viennent des focus, décisions et événements
- l'IA tire focus, options, décisions et lois proportionnellement à leurs poids
- un focus ne coûte pas de pouvoir politique ; une condition `available` non évaluable le bloque
- pouvoir politique : 2 par jour, plus les modificateurs des idées et modificateurs dynamiques
- décisions de l'IA revues toutes les deux semaines (grandes puissances) ou tous les deux mois (autres), trois à la fois au plus ; une décision de poids nul pour l'IA n'est pas examinée
- les décisions à cible ne visent que les cibles listées, les pays existants ou les états du pays
- les événements spontanés sont tirés une fois par mois, p = 1 - 0,5^(30 / délai) ; sans délai écrit, 1 jour
- l'IA déclare la guerre 30 jours après avoir un but de guerre si elle a plus d'usines que la cible, sauf contre un allié, un satellite ou un partenaire de pacte
- l'IA ne justifie pas elle-même de but de guerre
- une grande puissance garantit les pays dont la somme des stratégies `protect` atteint 100
- élections, guerres civiles et conseillers ne sont pas simulés
- un pays créé en cours de partie (`create_dynamic_country`, Vichy) reprend la politique, les idées, les technologies et les modèles de l'original, sans armée ni stock
- l'IA ne revient jamais à une loi de mobilisation plus faible
- renseignement : la base chiffrement/décryptage (15 × (1 + décryptage) / (1 + chiffrement), nulle sans décryptage) est complétée par les réseaux, améliorations, événements et décryptages de hoi/intel.py ; radars, reconnaissance et combats comme sources de renseignement restent absents
- publics sans renseignement : tension, guerres, factions, garanties, pactes, satellites, gouvernements, popularité des partis, capitulations, buts de guerre visant l'observateur
- fourchettes (usines, divisions, stocks) : demi-largeur proportionnelle, maximale au seuil bas et nulle au seuil haut
- durée = research_cost x BASE_TECH_COST jours, divisée par 1 + bonus de vitesse ; avance sur l'année : durée x (1 + BASE_YEAR_AHEAD_PENALTY_FACTOR x années d'avance), recalculée chaque jour
- l'IA tire sa recherche proportionnellement à ai_will_do, divisé par 2 pour une année d'avance
- doctrines terrestres et aériennes traitées dans leurs modules ; doctrine navale et cycle complet des projets spéciaux absents
- débarquements : un pays en guerre dont les convois sont sûrs à LANDING_SAFETY ou plus envoie chaque semaine jusqu'à LANDINGS divisions disponibles sur des côtes ennemies sans défenseur (points de victoire d'abord, puis proximité) ; la division prend la province à l'arrivée si elle est restée vide
- débarquement sur une côte défendue : un plan par pays (NAVAL_INVASION_PLAN_CAP), prêt après NAVAL_INVASION_PREPARE_DAYS, au plus BASE_NAVAL_INVASION_DIVISION_CAP divisions, seulement si la flotte de surface amie pèse au moins la moitié du total avec celle des ennemis et si l'essai d'un jour de combat (mêmes formules) est favorable ; le jour de l'arrivée le combat d'un jour applique AMPHIBIOUS_LANDING_PENALTY, la modification `amphibious` du bataillon, le coefficient d'attaque et de défense AMPHIBIOUS_INVADE_* pris à mi-chemin entre ses bornes basse et haute (le jeu l'interpole selon l'avancement de l'invasion, non simulé), les forts côtiers comme des forts terrestres ; le bonus de plan est celui accumulé pendant la préparation (NAVAL_INVASION_PLANNING_BONUS_GAIN, plafonné à PLANNING_MAX) ; l'attaque réussit si plus aucun défenseur n'est dans la province à la fin du jour, sinon les divisions rentrent au port d'embarquement (pas de combat de plusieurs jours, pas de soutien naval ni de bombardement côtier)
- plans de bataille : la province visée à chaque jour est classée par rapport de force x (1 + OBJECTIVE_WEIGHT x valeur), valeur = attrait des points de victoire (distance en provinces jusqu'au plus proche, borné à OBJECTIVE_DEPTH, poids du point de victoire) + poche coupée (provinces ennemies privées de leur capitale si la cible tombe, bornées à CUT_LOOKAHEAD) ; la division la plus rapide en carburant exploite une province vide
- encerclement : un ensemble de provinces tenues par un camp, sans accès à sa capitale ni à un port, d'au plus POCKET_MAX provinces et touchant l'ennemi, est une poche : ses divisions subissent ENCIRCLED_PENALTY et ne reçoivent que le ravitaillement que le réseau leur donne (aucun hors capitale)
- chars : bonus et malus de terrain de chaque bataillon (`attack`, `defence`, `movement` par terrain, `river`, `amphibious` des fichiers d'unités) moyennés sur les bataillons de ligne de la division ; la vitesse du fleuve (RIVER_CROSSING_SPEED_PENALTY) s'applique à toutes les marches ; la largeur : au plus deux fois la largeur de la province en divisions engagées, le reste reste libre (surlargeur de combat.day)
- déploiement : chaque division reçoit un poste à une frontière terrestre, en paix comme en guerre ; menace d'un voisin : ennemi ou attendu 1 ; garant d'un de mes voisins et ses alliés 0,7 ; autre idéologie 0,35 ; même idéologie ou pacte 0,1 (en guerre, les voisins hors guerre comptent cinq fois moins) ; répartition au prorata de menace x (1 + divisions de l'ennemi à côté)
- attaque : une province est attaquée si un jour de ce combat, joué sur des copies avec les mêmes formules, casse la défense ou lui coûte au moins une fois (l'agresseur) ou 1,9 fois (les autres) l'organisation que perd l'attaque ; pas d'essai sous 15 % de la puissance de la défense
- une division sur chaque province de frontière avant d'en mettre une deuxième ; la dernière d'une province au contact de l'ennemi ne la quitte pas pour un autre poste
- une case vide face à l'ennemi prend aussitôt une division d'une case voisine qui en a au moins deux
- après un combat, deux divisions au plus avancent dans la province prise, et la dernière d'une province encore au contact de l'ennemi n'en part pas
- au plus 6 divisions par province de frontière et 3 par province en réserve derrière elle ; aucune dans une zone démilitarisée ; les divisions sans chemin terrestre vers une frontière restent où elles sont
- avant une guerre, le pays qui a un but de guerre, sa cible et ceux qui la défendraient (garants, alliés) déploient leurs divisions aux frontières correspondantes
- mouvement : vitesse du bataillon le plus lent, divisée par le coût du terrain ; loin du front, redéploiement stratégique à la vitesse ferroviaire
- après un combat gagné, la province n'est prise qu'une fois la distance parcourue (au tiers de la vitesse pendant le combat)
- récupération : default_morale x 24 d'organisation par jour ; effectifs repris à 5 % par jour hors combat
- ravitaillement insuffisant : pénalités des fichiers au prorata du manque, après 3 jours ; sous 35 % de ravitaillement, perte quotidienne de 1 % de force au plus
- préparation (bonus de plan) : +2 % par jour au front sans combattre pour l'agresseur, 30 % au plus
- capitulation : points de victoire tenus par l'ennemi au-delà de BASE_SURRENDER_LIMIT et des modificateurs ; tout le territoire passe au vainqueur ; la paix suit quand un camp n'a plus personne
- pas de renforts envoyés chez un allié outre-mer sans front propre
- aviation dans la décision d'attaque : l'essai d'un jour compte l'appui aérien disponible (sans le consommer) et la supériorité locale (pression de `air.pressure`) comme le combat réel
- mer : un détroit ou un canal est fermé à qui est en guerre avec le détenteur d'une de ses provinces requises ; les blocages posés par script et l'interception des convois ne sont pas encore simulés
- transport : durée = distance en mer / NAVAL_TRANSFER_BASE_SPEED (lu comme des km/h) ; une division occupe un convoi par unité de `weight` de ses bataillons, au moins un, pendant le trajet
- ravitaillement outre-mer : demande x SUPPLY_CONVOY_FACTOR convois, sans effet de la distance ; faute de convois ou de route, la part qui passe par la mer est réduite d'autant
- renforts : en guerre, un pays envoie chaque semaine sur chaque théâtre outre-mer jusqu'à 4 divisions sans poste au front, tant qu'il y a moins de divisions que de cases de front ou que de divisions ennemies en face
- la production de convois par les chantiers est simulée par navy.py (ligne « convoy » du chantier) ; les régions stratégiques maritimes (map/strategicregions) servent de zones de combat naval, deux régions sont voisines quand deux de leurs provinces maritimes se touchent (détroits et canaux sans condition de passage)
- un dépôt reçoit au plus RAILWAY_BASE_FLOW + RAILWAY_FLOW_PER_LEVEL x le plus faible niveau de rail qui le relie à une capitale de la coalition ; un port : NAVAL_BASE_FLOW + NAVAL_FLOW_PER_LEVEL x niveau
- à partir d'un dépôt le flux perd, à la k-ième province, (pénalité de départ + pénalité ajoutée x (k-1)) x l'atténuation logistique de la distance x (1 + terrain + rivière) x (1 - 0,3 x infrastructure / 5)
- une province dont la portée (meilleur flux d'un seul dépôt) vaut au moins 1 est entièrement ravitaillée (commentaire des fichiers), tant que la demande de toutes les provinces du dépôt ne dépasse pas sa capacité ; sinon au prorata. Apport local en plus : SUPPLY_BASE_MULT x (INFRA_TO_SUPPLY x infrastructure) et les points de victoire, et la population : AVAILABLE_MANPOWER_STATE_SUPPLY (NON_CORE_MANPOWER_STATE_SUPPLY de ce chiffre en territoire occupé) par million d'habitants (unité ASSUMED, paramètre supply.population)
- portée d'un dépôt : NODE_INITIAL_SUPPLY_FLOW + NODE_FLOW_BONUS_PER_RAIL_LEVEL x niveau du rail, fois (1 + supply_node_range)
- tous les dépôts utiles sont motorisés tant qu'il reste des camions (60 par dépôt) ; les trains ne manquent pas ; les camions ne s'usent pas
- les ports alliés sont reliés par mer (convois : voir la section mer) ; pas de blocus ni de ravitaillement aérien

### `hoi/morale.py`
- moral : pertes de la semaine rapportées à WAR_SUPPORT_FROM_CASUALTIES (2,5 %) de la population nationale, fois HEROES_BEING_KILLED_WAR_SUPPORT_PENALTY_SCALE ; le fichier ne donne pas la formule, d'où le paramètre politics.casualties_morale
- moral : convois coulés dans la semaine rapportés aux convois possédés, fois CONVOYS_BEING_RAIDED_WAR_SUPPORT_PENALTY_SCALE ; weekly_casualties_war_support et weekly_convoys_war_support s'ajoutent à la variation de la semaine

### `hoi/national.py`
- bonus nationaux : les facteurs de même nature s'additionnent entre eux (idées, technologies, conseillers), puis multiplient la statistique, séparément du terrain et de la préparation
- bonus nationaux : army_attack_factor porte sur l'attaque souple et dure, army_defence_factor sur la défense, army_breakthrough_factor et breakthrough_factor sur la percée ; les variantes *_core_* valent sur ses propres états
- bataillons : army_<type>_attack_factor porte sur les bataillons de la catégorie GROUPS ci-dessous
- compagnies de soutien : leurs bonus de terrain s'ajoutent en entier à la moyenne des bataillons de ligne ; `battalion_mult` avec `add = yes` ajoute des points à chaque bataillon visé, sinon c'est un facteur
- expérience : niveau = nombre de seuils UNIT_EXP_LEVELS atteints ; attaque et défense x (1 + EXPERIENCE_COMBAT_FACTOR x (niveau - ARMY_EXP_BASE_LEVEL)), soit -25 % à +75 % ; les recrues diluent l'expérience au prorata des hommes remplacés
- expérience : en paix, une part TRAINING_SHARE des divisions complètes s'entraîne jusqu'au niveau TRAINING_MAX_LEVEL ; l'usure de matériel de l'exercice suit la règle d'attrition
- attrition : part de matériel perdue par jour = attrition x 24 x ATTRITION_EQUIPMENT_LOSS_CHANCE x (1 - fiabilité, au moins 5 %), x ATTRITION_WHILE_MOVING_FACTOR en marche ; attrition = terrain, météo (acclimatation exclue) et modificateurs nationaux
- reconnaissance et initiative : elles ajoutent RECON_SKILL_IMPACT et INITIATIVE_SKILL niveaux de chef par point dans le choix des tactiques ; l'initiative augmente aussi la chance d'entrée des réserves
- hôpital : `casualty_trickleback` rend cette part des hommes perdus ; `experience_loss_factor` réduit la dilution

### `hoi/naval_doctrine.py`
- doctrine navale : l'expérience navale (country.xp['navy']) vient de hoi/navy.py ; la maîtrise d'une piste gagne MAX_MONTHLY_MASTERY_GAIN × min(1, effectifs des navires de la piste × multiplicateur / BASE_MASTERY_GAIN_TARGET_MANPOWER), au dixième hors combat naval ou guerre de course (TRAINING_MASTERY_GAIN_FACTOR)
- doctrine navale : les récompenses et jalons suivent NDoctrines ; les blocs `modifier` internes sont ajoutés aux modificateurs simples du pays ; seuls les modificateurs lus par hoi/navy.py agissent en mer
- doctrine navale : même règle d'achat hebdomadaire que la doctrine aérienne (grande doctrine, puis pistes dans l'ordre, sous-doctrine de plus fort ai_will_do payable avec country.xp['navy'])

### `hoi/navy.py`
- marine : la puissance d'une flotte est la somme des naval_dominance_factor de ses coques (sous-marins à part, ils ne comptent que comme chasseurs de convois) ; les porte-avions reçoivent un bonus de puissance de surface jusqu'à +50 % proportionnel aux avions embarqués (cv_*) dans country.air plafonnés à 50 appareils par coque (repérage, torpilles et portées non simulés)
- marine : un convoi n'est sûr que dans la mesure où la flotte de surface amie tient tête à celle des ennemis en guerre ; les sous-marins ennemis ajoutent un taux de perte hebdomadaire proportionnel à leur nombre, borné, réduit par les escorteurs (coques légères, croiseurs pour moitié) selon escorteurs / (escorteurs + 2 x sous-marins)
- chantiers : les lignes d'avant-guerre de l'historique (country.dock_lines) sont fusionnées par type de coque à la première semaine ; chaque mois l'IA répartit les chantiers entre types selon la composition optimale des taskforces de common/ai_navy (nombre de navires x coût), limitée aux types que les technologies permettent
- chantiers : production = chantiers x BASE_FACTORY_SPEED_NAV x efficacité par jour ; efficacité de départ 10 %, plafond BASE_FACTORY_MAX_EFFICIENCY_FACTOR, qui monte de 5 % de l'écart par semaine (le jeu a une courbe propre) ; un changement de modèle dans un même type garde 90 % de l'efficacité, un nouveau type repart à 10 % ; pas de rationnement de production sur les coques (hull_resources expose la demande en ressources de country.dock_lines)
- conception : la coque produite est la plus forte (naval_dominance_factor) des coques ship_hull_<type>[_n] dont une technologie du pays permet la production, ou d'une variante du pays (country.variants) ; modules par défaut sinon, coût de arsenal.design ; une coque ne se rééquipe pas après coup
- convois : les chantiers consacrent à la ligne « convoy » jusqu'à 15 % (30 % en guerre) de leur capacité tant que le stock est sous 100 + 8 par chantier (hypothèse : le jeu vise une quantité liée aux routes commerciales)
- combat naval : la zone de rencontre de deux pays en guerre est la région stratégique médiane du plus court chemin entre leurs zones d'attache (région des bases navales les plus fortes) ; chaque semaine 60 % de la flotte de surface y est engagée, répartie entre ses adversaires ; pertes = 6 % x 2 x part adverse, moitié coulée, moitié en réparation ; en dessous de 25 % de la force adverse la flotte rompt (pertes de moitié)
- maîtrise d'une zone : le camp dont la force engagée vaut 1,5 fois celle de tous les ennemis présents, ou seul présent ; un pays dont l'ennemi maîtrise la zone de rencontre voit 40 % de son commerce maritime verrouillé (blocus de surface)
- guerre des convois : la moitié des sous-marins chasse les convois de chaque ennemi ; convois coulés = stock x interception x CONVOY_SINKING_SPILLOVER ; les sous-marins perdent 0,4 % + 3 % x couverture d'escorte ; mines : 0,01 % de la flotte légère ennemie par semaine, balayées de 10 % + 0,4 % par escorteur, perte de commerce min(10 %, moitié de la densité)
- ports et réparations : les navires endommagés quittent la flotte active et reviennent chaque semaine à raison de min(50 %, 10 % + 1 % par niveau de base navale tenue) ; sans base navale, pas de réparation
- expérience navale : 0,25 point par semaine pour un pays avec une flotte (+3 x pertes engagées) dans country.xp['navy'] ; l'équipage (0 à 1) monte de 0,2 % par semaine à la paix (plafond 0,4) et de 1 % + 4 % par perte engagée au combat ; il majore la force engagée de 25 % au plus ; la doctrine navale vient de hoi/naval_doctrine.py

### `hoi/occupation.py`
- occupation : deux cas, avec les mêmes règles : l'état est tenu par un pays en guerre avec son propriétaire (ou celui-ci a capitulé), ou bien son propriétaire n'y a pas de revendication nationale (colonie, territoire annexé) ; mise à jour hebdomadaire (taux de jour x 7)
- occupation : part des usines = 1 + non_core_controller.local_factories (-0,75) + compliance_effect (0,65 x obéissance) + loi + seuils ; de même pour les ressources (-0,65 ; 0,65). Vérifié au 1er janvier 1936 : 33 usines civiles pour FRA, 30 pour ENG, comme dans la partie enregistrée, avec INITIAL_HISTORY_COMPLIANCE = 70
- occupation : hommes recrutables d'un état non national = population x (0,02 + 0,18 x obéissance + non_core_manpower) x (taux de la loi + recruitable_population) x (1 + facteurs)
- occupation : les modificateurs de résistance des lois et des pays sont des points (une loi à -0,35 retire 35 points à l'objectif)
- occupation : garnison = SUPPRESSION_NEEDED_BY_RESISTANCE_POINT x résistance (bornée entre 10 et 50) x loi, en points de répression ; MEN_PER_SUPPRESSION hommes par point (un bataillon de cavalerie : 1000 hommes pour 2 points) ; une garnison pleine freine la croissance de la résistance de 80 %
- occupation : le sabotage immobilise la part SABOTAGE x (résistance / 100) des usines et ressources ; le jeu abîme des bâtiments au hasard ; la résistance >= 75 % ralentit l'occupant de moitié
- occupation : loi de départ « military_governor_occupation » en territoire ennemi, « foreign_civilian_oversight » dans ses propres états non nationaux ; l'IA du jeu choisit par ai_will_do, non lu ici

### `hoi/peace.py`
- valeur d'un État = 10 + 2 x points de victoire + 4 x usines (civiles, militaires, chantiers) ; le jeu ne donne pas la formule, seuls les rapports comptent car la réserve de points est PEACE_SCORE_SCALE_FACTOR x la valeur totale du perdant
- points de guerre : chaque vainqueur reçoit la part de la valeur des États qu'il tient (points de victoire tenus au moment de la capitulation, le titulaire de la capitale compte CAPITAL_CAPITULATE_BONUS_SCORE_MUL fois) ; un satellite vainqueur transmet à son suzerain la part `peace_score_ratio_transferred_to_overlord` de son niveau et gagne de la liberté (WAR_SCORE_AUTONOMY_FACTOR) ; un vainqueur sous PEACE_SCORE_RESET_LOW_SCORE_THRESHOLD donne tout aux autres (sauf si aucun n'atteint PEACE_SCORE_RESET_LOW_SCORE_MINIMUM_FOR_RECEIVER) ; la part transmise au chef de faction n'est pas lue (règle de partie), ni l'influence de faction
- coût d'une action = valeur x base (prise d'États 1, marionnette BASE_PEACE_PUPPET_FACTOR %, libération BASE_PEACE_LIBERATE_FACTOR %, changement de gouvernement BASE_PEACE_FORCE_GOVERNMENT_COST) x les multiplicateurs du fichier générique dont le déclencheur est traduit en Python (cœur, revendication, occupation avec conformité, idéologie du négociateur, cœur d'un allié majeur, guerre défensive, État appartenant à un autre) ; les fichiers par pays (ENG_peace...), les modificateurs de faction et les modificateurs d'événements ne sont pas lus
- enchères : cinq tours (PEACE_SCORE_DISTRIBUTION), à chaque tour chaque vainqueur reçoit sa part, puis mise à tour de rôle sur l'unité la plus prioritaire qu'il peut payer (cœur, tenu, revendiqué, voisin ; le vainqueur principal prend aussi le reste) ; une enchère disputée est gagnée par le plus de points restants puis le plus d'usines, et le prix du perdant est remboursé (PEACE_CONTEST_REFUND_FACTOR) ; un joueur contre une IA gagne avec la probabilité 1 - PEACE_BID_FOLD_AGAINST_PLAYER_CHANCE ; le coût qui augmente avec les tours sans enchère rivale n'est pas simulé ; l'influence (distance) n'est pas simulée
- libération : un État qui n'est pas un cœur du perdant mais d'un pays qui n'existe plus, que le preneur ne tient pas en cœur, est libéré quand la libération coûte moins que la prise (démocraties surtout) ; le pays libéré garde son gouvernement par défaut ; `is_unlikely_country_tag` n'est pas dans les fichiers : le coût `dormant_national_identity` s'applique aux pays sans capitale
- ce que personne n'a pris reste au perdant ; le vainqueur qui peut le payer et a la règle `can_puppet` en fait une marionnette (niveau par `use_for_peace_conference_weight`) ; sinon il peut y imposer son gouvernement ; le reste des points achète la démilitarisation (+ PEACE_COST_FACTOR_STACK_DEMILITARIZED_ZONE) des États tenus ; démilitarisation, droits sur les ressources, réparations et démantèlement de l'industrie ne durent que PEACE_TIMED_EFFECT_LENGTH_* jours ; seule la démilitarisation est jouée
- le perdant qui garde des États reprend le contrôle de ses États et redevient actif (capitulated = False) ; celui qui n'en garde aucun disparaît : son gouvernement s'exile chez un allié encore actif, légitimité = GIE_CAPITULATION_LEGITIMACY_WARSCORE_FACTOR x (part d'usines du perdant dans la guerre, en %) + GIE_CAPITULATION_LEGITIMACY_WARLENGTH_FACTOR x semaines de guerre, au plus GIE_MAX_LEGITIMACY

### `hoi/projects.py`
- projet : un projet démarre sur une installation libre (bâtiment `<spécialisation>_facility` d'un état possédé et contrôlé, un projet par installation) avec un scientifique libre de niveau >= 1 dans la spécialisation ; `breakthrough_cost` est payé en points de percée au démarrage ; `special_project_parent` : tous les parents terminés ; `allowed` / `available` (FROM = le pays) : seul `non` bloque, `inconnu` laisse passer ; `visible` et les restrictions de DLC des récompenses ne sont pas lues
- avancement : une itération dure prototype_time / vitesse jours ; vitesse = 1 + modificateur de niveau du scientifique principal (SCIENTIST_SKILL_LEVEL_SPEED_MODIFIER) + modificateurs de ses traits (special_project_speed_factor, sp_tag_*_speed_factor, specialization_*_speed_factor) + modificateurs du pays (mêmes noms, plus `<projet>_speed_factor` et les country_modifiers des bâtiments de réacteur) ; multipliée par le ravitaillement (NEEDED_SUPPLY_FOR_FULL_SPEED_PROJECT, plancher MINIMUM_PROJECT_SPEED_FACTOR_FROM_SUPPLY) et par la pénurie de ressources (plancher MINIMUM_..._RESOURCE_SHORTAGE) ; scientifique blessé : facteur SCIENTIST_INJURED_FACTOR ; les scientifiques de soutien étrangers (AMOUNT_OF_SUPPORTIVE_SCIENTISTS) ne sont pas simulés
- itération : progrès tiré uniformément dans [min, max] de `complexity` (DEFAULT_COMPLEXITY = 100 sans elle), plafond PROTOTYPE_PHASE_MAX_PROGRESS = 100 ; avant le gain, une récompense est tirée parmi les récompenses génériques et uniques dont le seuil (min <= progrès < max) contient le progrès, qui ne sont pas fire_only_once déjà tirées, dont `allowed` est vrai et dont le poids est > 0, avec un poids `empty_reward_weight` (défaut DEFAULT_EMPTY_REWARD_WEIGHT) pour aucune ; force_reward_if_available prime ; l'option jouée est celle choisie par le joueur (`choose`), sinon `default = yes`, sinon la première
- sorties : country_effects (ROOT = FROM = le pays ; FROM = { add_project_progress_ratio } vise le projet), scientist_effects (portée = scientifique principal, var:scientist), facility_state_effects (portée = état de l'installation) et equipment_bonus (bonus d'équipement du pays) sont exécutés ; unit_bonus, enable_equipment_modules et enable_subunits sont notés dans w.sp['modules'] sans effet ; l'achèvement lance complete_special_project (équipements activés, pseudo-technologie `sp:<projet>`, country_effects) puis les scientist_effects, donne DEFAULT_PROJECT_COMPLETION_SCIENTIST_EXPERIENCE_GAIN d'expérience au scientifique principal et libère l'installation
- recherche de base : une installation libre avec un scientifique libre de niveau >= 1 fait de la recherche de base : (BREAKTHROUGH_DAILY_TECHNOLOGY_GAIN + BREAKTHROUGH_DAILY_SCIENTIST_SKILL_GAIN x niveau + rocket_site x BREAKTHROUGH_DAILY_ROCKET_SITE_GAIN (air) ou réacteurs x BREAKTHROUGH_DAILY_NUCLEAR_REACTOR_GAIN (nucléaire)) / 10000 points de percée par jour et SCIENTIST_BASIC_RESEARCH_DAILY_XP_GAIN d'expérience ; le bonus technologique (BASIC_RESEARCH_TECHNOLOGY_BONUS_FACTOR) est fourni par `basic_research_bonus` sans être lu par research.py
- scientifiques : la vitesse vaut SCIENTIST_SKILL_LEVEL_SPEED_MODIFIER[niveau] (niveau 0 : -100 %) ; l'expérience d'une spécialisation monte d'un niveau quand elle atteint SCIENTIST_SKILL_LEVEL_THRESHOLDS[niveau] (le surplus est conservé) ; scientist_xp_gain_factor des traits multiplie les gains ; un scientifique recruté par script (recruit_character, generate_scientist_character) est libre ; recruter (`recruit_scientist`) coûte RECRUIT_SCIENTIST_COST selon le nombre de scientifiques libres, donne un niveau 1 et un trait avec la probabilité RECRUIT_SCIENTIST_ONE_TRAIT_CHANCE (les autres niveaux initiaux ne sont pas dans les fichiers)
- installation perdue : si l'état n'est plus possédé et contrôlé par le pays, le projet est suspendu ; la capture (PROJECT_LOSS_FACTOR_ON_CAPTURE, PROJECT_CAPTURE_GAIN_RATIO...) n'est pas simulée ; le raid raid_reduce_project_progress_ratio retire ratio x 100 points
- bonus de modèle (add_design_template_bonus) : enregistré par pays avec ses utilisations et son cost_factor ; `use_design_bonus` le consomme, la conception du simulateur ne l'appelle pas encore
- bombes : stock par pays (add_nuclear_bombs, add_nukes) ; production quotidienne = nuclear_production x (1 + nuclear_production_factor + réacteurs) / NUCLEAR_BOMB_PRODUCTION_SCALE (idem thermonucléaire) ; launch_nuke consomme une bombe seulement avec use_nuke = yes ; dégâts lus dans les defines : force des divisions de l'état réduite d'une part tirée dans [NUCLEAR_BOMB_MIN_DAMAGE_PERCENT, MAX] (thermonucléaire : THERMONUCLEAR_...), soutien de guerre du contrôleur réduit de NUCLEAR_BOMB_DROP_WAR_SUPPORT_EFFECT_MAX_INFRA x infrastructure/5 x min(1, points de victoire / ..._MAX_VP) ; bâtiments, population et retombées ne sont décrits par aucun fichier (les retombées fallout_atomic viennent des raids) : non modélisés ; drapeau global first_nuke_dropped et variable global.nukecountry fixés par on_nuke_drop
- fusées : la capacité de lancement d'un pays vaut ROCKETSITE_CAPACITY_MULT x niveaux de rocket_site intacts ; une salve consomme des guided_missile_equipment_* du stock (min(stock, capacité, demande)) ; dégâts = missiles x air_bombing x AIR_WING_BOMB_DAMAGE_FACTOR répartis comme les bombes stratégiques de air.py (usines, chantiers, bases, défense aérienne), la perte de production alimentant bombing_week (soutien de guerre) ; la portée (air_range) et l'interception ne sont pas simulées

### `hoi/specials.py`
- tension requise : base de l'idéologie + idées et décisions (modifiers.total), jamais négative ; l'action est permise si `tension mondiale / 100` la dépasse ou l'égale. Le jeu n'en dit pas plus que le nom du modificateur
- les décisions des États-Unis (mandat d'intervention, grèves d'intervention) sont jouées par l'interpréteur générique ; `usa_status` ne fait que lire leurs conditions
- purges soviétiques : scripts NSB exécutés par l'interpréteur (variable SOV_paranoia, seuils 25 et 75 de l'état initial) ; `ussr_status` lit seulement le niveau
- Barbarossa : la mission GER_barbarossa_mission exige Moscou, Leningrad, Kiev et Stalingrad (États 219, 195, 202, 217) tenus par l'Allemagne, un allié ou la Finlande de cooperation_with_germany

### `hoi/subjects.py`
- liberté : un score de 0 à 1 par satellite (`Country.freedom`, None = milieu du niveau, comme dans les sauvegardes) ; le niveau occupe la plage [`min_freedom_level`, plancher du niveau supérieur de l'échelle] ; l'échelle est celle du jeu de base (intégré 0,2, marionnette 0,4, colonie 0,6, dominion 0,8) ; un niveau propre à un DLC (Reichskommissariat...) monte vers le premier niveau de l'échelle au plancher plus haut ; indépendance à 1,0
- gain de liberté par jour (en points, sur une échelle de 5 000 relevée dans les sauvegardes) = (`autonomy_gain` du niveau et du pays) x (1 + `autonomy_gain_global_factor` du niveau et du pays + `subjects_autonomy_gain` du suzerain) + RESOURCE_SENT_AUTONOMY_DAILY_FACTOR x ressources envoyées, seulement quand le suzerain est en guerre (les sauvegardes ne bougent pas en paix) ; sans autre source, la liberté ne bouge pas ; ni prêt-bail, ni attachés, ni construction par le suzerain
- montée de niveau : quand la liberté atteint le plancher du niveau supérieur et que `ai_subject_wants_higher` (facteur + modificateurs dont le déclencheur tient) est positif ; sinon la liberté reste plafonnée à ce plancher ; le suzerain ne baisse jamais le niveau tout seul (`ai_overlord_wants_lower` non lu) ; la baisse est une action du joueur (`change_level`, coût AUTONOMY_LEVEL_CHANGE_PP_COST_BASE, délai AUTONOMY_LEVEL_CHANGE_SANCTUARY)
- ressources : le suzerain reçoit `extra_trade_to_overlord_factor` (au plus 1) x la production brute des États du satellite, déduite de la production extraite du satellite avant partage ; `overlord_trade_cost_factor` (réduction du prix d'achat) n'est pas simulé puisque ces ressources arrivent déjà sans achat
- main-d'œuvre : le suzerain dispose de `autonomy_manpower_share` x la main-d'œuvre recrutable du satellite ; troupes : les divisions d'un satellite dont le niveau a `units_deployed_to_overlord` sont commandées par le suzerain (`troops`) ; les autres restent sous le satellite
- appel à la guerre : un satellite dont le niveau a `can_decline_call_to_war` ne suit que si son suzerain est attaqué (même règle que la démocratie dans `factions.refuses`) ; `can_not_declare_war` interdit toute déclaration
- quand le suzerain capitule, la liberté de chaque satellite augmente de AUTONOMY_FREEDOM_FROM_CAPITULATE

### `hoi/tactics.py`
- tactiques : la valeur attendue des deux tirages remplace le tirage (12 h entre deux changements) ; une tactique contrée perd ses bonus ; les tactiques qui changent de phase (assaut, corps à corps, ponts, retraite tactique) ne sont pas jouées ; les traits des généraux comptent pour absents et la compétence vaut 2 sans général
- tactiques : « attaquant » modifie les dégâts de l'attaquant, « défenseur » ceux du défenseur, quelle que soit la tactique qui les porte

### `hoi/weather.py`
- météo : une phénomène par région stratégique tiré selon les poids de la période du mois, pour une durée tirée dans l'intervalle du fichier (plus souvent la plus courte) ; la pluie devient de la neige sous 1 °C de la période et la neige de la pluie au-dessus ; température : marche aléatoire de ±2 °C par jour bornée à la période
- météo : la boue vient de l'eau au sol (gain par pluie, séchage selon la température, gel sous −1 °C), seuil de 5 ; terrain et infrastructure déplacent le seuil comme les fichiers le disent ; la neige au sol gagne 1 par jour de neige, 5 de blizzard, fond de 0,1 % à 90 % par jour entre 0 et 12 °C ; moyen de 20 à 40, haut au-delà
- météo : l'attrition d'hiver, de chaleur et de boue multiplie la perte quotidienne par manque de ravitaillement ; les effets aériens (efficacité des missions) s'appliquent à l'appui au sol ; détection, accidents, marine et porte-avions ne sont pas lus
