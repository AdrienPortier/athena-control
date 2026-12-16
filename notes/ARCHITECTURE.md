# Architecture du moteur **Athena** (`athena-control`)

Ce document formalise l’organisation du moteur de simulation **Athena**, sa boucle d’exécution et la couche d’apprentissage de fonction de valeur ($V_\phi$), dans une perspective de reproductibilité scientifique. Aucun fichier propriétaire tiers n’est embarqué dans le dépôt : les données sont lues dynamiquement depuis `HOI4_DIR`.

## 1. Vue d’ensemble des couches

```mermaid
flowchart TD
    GD["Données locales HOI4 (HOI4_DIR)<br/>clausewitz.py, gamedata.py, hoi/content.py"] --> ST["État initial 1936<br/>hoi/world.py, hoi/setup.py"]
    ST --> ENG["Boucle temporelle<br/>hoi/engine.py (jour / semaine / mois)"]

    subgraph SUB["Sous-systèmes du moteur (hoi/)"]
        ECO["Économie & Industrie<br/>industry.py, research.py, fuel.py"]
        WAR["Guerre terrestre & Logistique<br/>war.py, combat.py, supply.py, geography.py"]
        AIR["Air & Mer<br/>air.py, navy.py, sea.py, carriers.py"]
        INT["Renseignement & Occupation<br/>intel.py, operations.py, occupation.py"]
        POL["Politique, Focus & Scripts<br/>focus.py, factions.py, justify.py, script.py, triggers.py, effects.py"]
    end

    ENG --> ECO
    ENG --> WAR
    ENG --> AIR
    ENG --> INT
    ENG --> POL

    POL_P["Politiques & Agent<br/>hoi/ai.py, hoi/player.py, hoi/view.py"] --> ENG
    ENG --> OPT["Apprentissage & Optimisation<br/>hoi/value_learner.py, hoi/optimise.py, hoi/dashboard.py"]
```

## 2. Cadence d’exécution (`hoi/engine.py`)

À chaque appel de `Engine.day()` :

1. **Quotidien** :
   - Avance de la date, expirations d’idées/modificateurs, points de commandement (`armies.py`), progression des justifications (`justify.py`).
   - Par pays existant : politique, focus (`focus.py`), décisions en cours, construction et production (`industry.py`), recrutement (`forces.py`), recherche (`research.py`).
   - Théâtre militaire (`war.py`) : mouvements, ordres de front/côtes, combats (`combat.py`), ravitaillement (`supply.py`), aviation (`air.py`), capitulations et paix (`peace.py`).
2. **Hebdomadaire** (`toordinal % 7 == 0`) :
   - Application des directives joueur (`apply_intel`, loi d’occupation, garde côtière/frontières, ordres aériens).
   - Occupation (`occupation.py`), guerre navale et convois (`navy.py`), renseignement (`intel.py`), opérations spéciales et gouvernements collaborateurs (`operations.py`), sujets, prêt-bail, équilibre économique (`_economy`).
3. **Mensuel** (`day == 1`) :
   - Invitations de factions, élections/guerres civiles, réallocation des usines militaires (`choose_production`).

## 3. Contrôles du joueur (`hoi/player.py`)

Une stratégie allemande $\boldsymbol{\theta}$ paramètre les leviers suivants (tout levier laissé à `None` suit la politique IA reconstruite des fichiers du jeu) :

| Domaine | Paramètres disponibles |
| :--- | :--- |
| **Focus & économie** | `economy` (`"growth"` / `"ai"`), `growth_after`, `focus_priorities`, `civ_until`, `refineries`, `silos`, `dockyards_build` |
| **Production & matériel** | `production_weights` (par archétype : chasseurs, CAS, bombardiers navals, bombardiers moyens, chars moyens/légers, infanterie, artillerie, support, motorisé), `production_schedule`, `upgrade_panzer_to_medium` (bascule Panzer III dès `basic_medium_tank_chassis`) |
| **Recherche, lois & armée** | `research_priorities`, `law_priorities`, `advisors`, `training_cap_factor`, `armor_training_weight` |
| **Renseignement & occupation** | `create_agency`, `intel_priorities`, `occupation_law` |
| **Défense territoriale** | `coastal_garrison_share` (garde des ports/VP côtiers contre les débarquements), `neutral_threat_floor` (plancher de garde sur frontières neutres dangereuses) |
| **Diplomatie & timing** | `ussr_date`, `reactive_rules`, `early_justify_target`, `early_justify_date`, `manual_justifications` |

## 4. Formalisation de l’apprentissage de valeur (`hoi/value_learner.py`)

Plutôt que d’imposer des poids intermédiaires ad hoc (source de *reward hacking*), la seule cible supervisée est l’issue terminale réelle $Z \in [0, 1]$ d’une simulation complète ($Z = 1$ sur victoire jointe `ENG` + `SOV`, $Z = 0$ sur défaite allemande).

À chaque mois $t$, l’extracteur `extract_state_features(w, theatre, "GER")` construit un vecteur d’état $\mathbf{x}_t \in \mathbb{R}^{51}$ (économie, industrie, logistique, air, mer, collaboration/occupation, garde côtière, progression VP). On estime ensuite :

$$
V_\phi(\mathbf{x}_t, t) \approx E[Z \mid \mathbf{x}_t, t]
$$

par un ensemble bootstrap validé en croisée **groupée par partie** (`GroupKFold`), fournissant à la fois la valeur moyenne $\hat{V}(\mathbf{x}_t, t)$ et son incertitude épistémique $\hat{\sigma}(\mathbf{x}_t, t)$ pour guider l’exploration (UCB) avec réinjection anti-Goodhart des meilleurs candidats validés jusqu’à l’horizon complet.

## 5. Hypothèses et propriété intellectuelle

- Les règles reconstruites qui ne figurent pas explicitement dans les fichiers texte du jeu sont documentées dans la constante `ASSUMPTIONS` de chaque module (`war.py`, `navy.py`, `intel.py`, `occupation.py`, etc.) et récapitulées dans `CADRE.md` / `MECANIQUES.md`.
- Ce dépôt ne contient **aucun fichier du jeu Hearts of Iron IV** : une installation locale valide de HOI4 est requise via la variable d’environnement `HOI4_DIR`.
