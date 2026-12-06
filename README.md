# HOI4 Headless Simulator (`hoi4-sim`)

Simulateur autonome (headless) de campagne *Hearts of Iron IV* (1936+) en Python, lisant dynamiquement les fichiers d’une installation locale du jeu (`HOI4_DIR`), accompagné d’une couche d’apprentissage de fonction de valeur ($V_\phi(\mathbf{x}_t, t) \approx E[Z \mid \mathbf{x}_t, t]$) et d’outils d’analyse/rendu.

> **Note** : Ce dépôt ne contient aucun fichier propriétaire de Paradox Interactive. Les cartes, définitions, focus, technologies et événements sont lus localement depuis votre installation HOI4. Aucune validation directe dans l’exécutable du jeu n’est revendiquée ; voir [ARCHITECTURE.md](ARCHITECTURE.md) et [CADRE.md](CADRE.md).

---

## Installation rapide

```bash
# Python 3.11+
pip install -e ".[dev]"

# Indiquer le chemin de votre installation locale Hearts of Iron IV
# (PowerShell)
$env:HOI4_DIR = "E:\SteamLibrary\steamapps\common\Hearts of Iron IV"
# (bash/zsh)
export HOI4_DIR="/path/to/Hearts of Iron IV"
```

## Commandes principales

| Commande (depuis la racine du dépôt) | Effet |
| :--- | :--- |
| `pytest` | Lance la suite de tests unitaires et d’intégration |
| `python -m hoi.value_learner --brief --workers 8` | Apprentissage bref de $V_\phi(\mathbf{x}_t, t)$ + raffinement guidé anti-Goodhart (`output/value_learning_brief.json`) |
| `python -m hoi.optimise --mode historical --seeds 1 2 3` | Recherche de stratégie complète sur l’objectif 1948 (`output/optimisation_historical.json`) |
| `python -m hoi.dashboard 1941-01-01 1` | Simule une partie et génère la vidéo animée + tableau de bord (`output/tableau_1.mp4`) |
| `python -m hoi.plots 1940-07-01 1` | Génère courbes économiques/militaires et cartes d’état (`output/suivi_*.png`) |

## Structure du dépôt

```text
.
├── ARCHITECTURE.md      # Formalisation technique du moteur et de l'apprentissage de valeur
├── CADRE.md             # Périmètre implémenté, hypothèses et limites
├── MECANIQUES.md        # Détail des mécaniques reconstruites
├── METHODE.md           # Méthodologie de recherche et d'évaluation
├── pyproject.toml       # Dépendances et configuration Python / pytest
├── clausewitz.py        # Parseur de scripts Paradox/Clausewitz
├── gamedata.py          # Chargeur des données locales depuis HOI4_DIR
├── hoi/                 # Moteur de simulation complet (économie, guerre, air, mer, intel, IA, joueur)
│   ├── engine.py        # Boucle jour / semaine / mois
│   ├── world.py         # État du monde et des pays
│   ├── war.py           # Fronts, ordres, garde côtière, débarquements, capitulations
│   ├── combat.py        # Résolution des combats terrestres
│   ├── supply.py        # Réseau ferroviaire, ports, camions et ravitaillement
│   ├── air.py / navy.py # Guerre aérienne, convois, blocus, porte-avions
│   ├── intel.py / occupation.py / operations.py # Agence, conformité, collaboration
│   ├── industry.py / forces.py / research.py / focus.py
│   ├── player.py        # Espace de décisions paramétrique (stratégie allemande)
│   ├── value_learner.py # Extracteur d'état x_t et apprentissage de V_phi(x_t, t)
│   └── optimise.py / dashboard.py / opti_visuals.py
└── tests/               # Tests unitaires et d'intégration
```

## Documentation complémentaire

- [ARCHITECTURE.md](ARCHITECTURE.md) — diagramme du moteur, cadence, leviers de décision et formalisation de $V_\phi$.
- [CADRE.md](CADRE.md) & [RECONCILIATION.md](RECONCILIATION.md) — état des mécaniques, hypothèses et écarts connus.
- [MECANIQUES.md](MECANIQUES.md) & [METHODE.md](METHODE.md) — détail des règles et de la méthode.
