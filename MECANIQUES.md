# Mécaniques du jeu : ce qui manque

Annexe de `PROMPT_PLAN.md`, relevée sur l'installation (1.20.1.0). En gras : ce que la directive ne nommait pas.

**Contrôle** : les 94 dossiers et fichiers de `common/` et les 29 blocs de constantes de
`00_defines.lua` sont tous rattachés à une ligne ci-dessous ou à la liste « sans règle propre ».
Ce contrôle porte sur les dossiers, pas sur chaque règle qu'ils contiennent.

45 mécaniques : 31 absentes du simulateur, 14 partielles, aucune validée en jeu.

« Poids » est mon jugement avant tout calcul : il fixe l'ordre de travail et n'autorise aucune exclusion.

## Terre

| Mécanique | Sources | Simulateur | Directive avant | Poids |
|---|---|---|---|---|
| Résolution du combat : dés, défense et percée, blindage, largeur, empilement, organisation, renforts | `NMilitary, units, terrain` | partiel | nommée | essentielle |
| **Tactiques de combat** (56), tactique préférée payée en points de commandement | `combat_tactics.txt` | absent | absente | forte |
| Météo, nuit, saisons (attaque de nuit −50 %, boue, neige) | `weather.txt, map/strategicregions` | absent | nommée | essentielle |
| **Acclimatation** aux climats extrêmes | `acclimatation.txt` | absent | absente | selon stratégie |
| **Bonus de plan** (jusqu'à 30 %), **retranchement** (2 % par niveau), **encerclement** (−30 %) | `NMilitary` | partiel (retranchement) | plans seuls | essentielle |
| **Expérience** des unités et des armées ; **XP payée pour modifier modèles et variantes** | `NMilitary, NProduction` | absent | absente | essentielle |
| Généraux et traits, **points de commandement** (0,4 par jour, plafond 80), aptitudes, médailles, **QG d'armée** | `unit_leader, abilities, unit_medals, aces, units/hq_support.txt` | absent | généraux seuls | forte |
| Attrition, **fiabilité, pertes et capture de matériel** | `NMilitary, equipment` | absent | attrition | essentielle |
| Forts, forts côtiers, DCA, radar, aérodromes, ports ; **dégâts et réparations** | `buildings, NBuildings` | absent | forts | forte |
| Débarquements, parachutages (supériorité aérienne de 70 %), **détroits et canaux** (Suez, Gibraltar, Danemark, Bosphore, Kiel) | `NNavy, map/adjacency_rules.txt` | absent | sans les détroits | selon stratégie |
| Entraînement, déploiement, renforts, **lois de conscription** | `NDeployment, ideas` | partiel | nommée | essentielle |
| **Canons ferroviaires**, forces spéciales | `NRailwayGun, units` | absent | absente | selon stratégie |
| Ravitaillement, trains et camions | `NSupply, map` | absent | nommée | essentielle |

## Air

| Mécanique | Sources | Simulateur | Directive avant | Poids |
|---|---|---|---|---|
| Supériorité, appui au sol, portée, bases, effet de la météo | `NAir` | absent | nommée | essentielle |
| **Bombardement stratégique** (usines, rails, dépôts, soutien à la guerre), DCA | `NAir, buildings` | absent | absente | essentielle |
| Raids, **armes nucléaires et fusées** | `raids, special_projects, NRaids` | absent | raids seuls | selon stratégie |

## Mer

| Mécanique | Sources | Simulateur | Directive avant | Poids |
|---|---|---|---|---|
| Flottes, convois, blocus, mines, repérage, réparations | `NNavy, ai_navy` | absent | nommée | selon stratégie |

## Économie

| Mécanique | Sources | Simulateur | Directive avant | Poids |
|---|---|---|---|---|
| Efficacité de production (départ 10 %, plafond 50 % avant bonus), conversion, pénurie (−5 % par usine) | `NProduction` | partiel | lignes seules | essentielle |
| Ressources (7), synthétiques, commerce et **lois commerciales**, marché international, **licences** | `resources, NTrade, NMarket` | absent | sans les lois ni licences | essentielle |
| Énergie du charbon : coût par usine de 0,25 à 6,6 | `resources, NProduction` | absent | nommée | essentielle |
| Carburant : production, réserve, silos, pénalités | `NMilitary, buildings` | absent | nommée | essentielle |
| Pouvoir politique, stabilité, soutien à la guerre, lois | `NCountry, NPolitics, ideas` | partiel | stabilité absente | essentielle |
| Systèmes allemands : bons MEFO, décisions, décisions à durée limitée et missions | `decisions, timed_activities` | partiel | nommée | essentielle |
| Organisations militaro-industrielles et concepteurs | `military_industrial_organization` | absent | nommée | forte |
| Catégories d'états (emplacements), **lieux stratégiques**, bâtiments particuliers | `state_category, strategic_locations` | partiel | absente | forte |

## Recherche

| Mécanique | Sources | Simulateur | Directive avant | Poids |
|---|---|---|---|---|
| Recherche, pénalité d'avance, **partage de technologies** | `technologies, technology_sharing` | absent | sans le partage | essentielle |
| Doctrines et **maîtrise** gagnée à l'entraînement et au combat (40 par mois au plus) | `doctrines, NDoctrines` | absent | sans la maîtrise | essentielle |
| Projets spéciaux, scientifiques, prototypes | `special_projects, scientist_traits` | absent | nommée | selon stratégie |
| Conception des chars, avions, navires : modules, coût en XP, améliorations | `units/equipment` | partiel | nommée | essentielle |

## Politique

| Mécanique | Sources | Simulateur | Directive avant | Poids |
|---|---|---|---|---|
| Focus nationaux et continus | `national_focus, continuous_focus` | partiel | nommée | essentielle |
| Esprits nationaux, modificateurs d'états, conseillers, **esprits du corps des officiers** | `ideas, characters, modifiers, dynamic_modifiers` | partiel | sans les officiers | essentielle |
| **Idéologies, dérive, élections**, guerres civiles (Espagne) | `ideologies, NCountry` | absent | guerre d'Espagne seule | forte |
| Équilibres des pouvoirs des **autres** pays (Italie, Finlande, Tchécoslovaquie, Suède…) ; aucun fichier allemand | `bop` | absent | à tort comme choix allemand | selon stratégie |
| Événements en chaîne et déclencheurs (guerre, capitulation) | `events, on_actions` | partiel | nommée | essentielle |

## Diplomatie

| Mécanique | Sources | Simulateur | Directive avant | Poids |
|---|---|---|---|---|
| Tension mondiale, justification, buts de guerre, garanties, pactes | `NDiplomacy, wargoals` | partiel | nommée | essentielle |
| Factions : règles, objectifs, influence | `factions, NFactions` | partiel | nommée | essentielle |
| Prêt-bail, volontaires (30 divisions requises), **corps expéditionnaires, attachés militaires**, accès | `NDiplomacy` | absent | sans expéditionnaires ni attachés | forte |
| **Opinion et attitudes** (elles conditionnent l'acceptation) | `opinion_modifiers, ai_attitudes.txt` | absent | absente | forte |
| **Satellites et niveaux d'autonomie** (8 : fantoche, colonie, Reichskommissariat, collaboration…) | `autonomous_states` | absent | absente | essentielle |

## Fin de guerre

| Mécanique | Sources | Simulateur | Directive avant | Poids |
|---|---|---|---|---|
| Capitulation, **gouvernement en exil**, fin d'une guerre de faction | `NDiplomacy, NCountry` | partiel | nommée | essentielle |
| Conférences de paix | `peace_conference` | absent | nommée | forte |

## Occupation

| Mécanique | Sources | Simulateur | Directive avant | Poids |
|---|---|---|---|---|
| Résistance, collaboration, lois d'occupation (20), garnisons | `resistance_*, occupation_laws` | absent | nommée | essentielle |

## Renseignement

| Mécanique | Sources | Simulateur | Directive avant | Poids |
|---|---|---|---|---|
| Niveaux de renseignement, agence, opérations, agents, chiffrement | `NIntel, operations` | absent | nommée | forte |

## Adversaires

| Mécanique | Sources | Simulateur | Directive avant | Poids |
|---|---|---|---|---|
| IA : stratégies, **plans, modèles de divisions et équipements**, flotte, théâtres, personnalités | `ai_*, NAI, script/*.lua` | absent | stratégies seules | essentielle |
| Difficulté (renforts d'IA par pays) et règles de partie | `difficulty_settings, game_rules` | absent | nommée | forte |

## Sans règle propre

Noms, interface ou rouages lus à travers les autres contenus : `achievements.txt`, `alerts.txt`, `bookmarks`, `collections`, `countries`, `country_tag_aliases`, `country_tags`, `defines`, `focus_inlay_windows`, `frontend`, `graphicalculturetype.txt`, `idea_tags`, `map_modes`, `modifier_definitions`, `msgrdk_achievements.json`, `mtth`, `names`, `profile_backgrounds`, `profile_pictures`, `region_colors.txt`, `ribbons`, `script_constants`, `script_enums.txt`, `scripted_effects`, `scripted_guis`, `scripted_localisation`, `scripted_triggers`, `synchronized_dynamic_tokens`.

Les effets et conditions scriptés (`scripted_effects`, `scripted_triggers`) portent des règles : ils sont à
interpréter là où un focus, une décision ou un événement les appelle. `documentation/` les décrit.
