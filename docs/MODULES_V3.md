# Carte des modules ajoutés (étape 1)

Tout est testé (`pytest tests/test_<module>.py`). Aucun module ne lance HOI4, sauf `tools/run_pilot_audit.py` avec `--confirm-launch`.

| Module | Rôle en une phrase | Lit / écrit |
|---|---|---|
| `hoi/progress.py` + `tools/status.py`, `tools/progress_dashboard.py` | Suivi en direct : type d'exécution, étape, barre fondée sur le temps, temps restant | écrit `state/progress/*.json` |
| `hoi/replay_identity.py` | Version du moteur (outillage exclu) et clé de cache par contenu | — |
| `hoi/evaluation.py` | Trois jeux de graines disjoints, intervalle de Wilson, comparaison appariée, promotion démontrée | — |
| `hoi/racing.py` | Élimination successive, ensemble quasi-optimal, CEM, banc d'optima plantés | — |
| `hoi/loop.py` | La boucle améliorante (proposer, évaluer, promouvoir, archiver, réagir à la stagnation) | `experiment_db`, `progress` |
| `hoi/convergence.py` | Critères : plateau, accord entre relances, recoupement des niches | — |
| `hoi/choices.py` | Registre des choix : fiches, légalité, interrupteurs, espaces de recherche | `player.DEFAULT` |
| `hoi/rules.py`, `hoi/rule_search.py`, `hoi/behavior.py` | Politiques à règles (JSON), recherche de leur structure, extraction de règles depuis des parties | `view.snapshot` |
| `hoi/objective.py` | Objectif ω (pays, buts, échéance, survie, départages) | résultats de partie |
| `hoi/adversary.py` | Interface des adversaires (natif, passif) : portes ouvertes | moteur |
| `hoi/athena_problem.py` | Branche la boucle sur le moteur Athena | `choices`, `optimise.run` |
| `hoi/pilot.py`, `tools/run_pilot_audit.py` | Compile une stratégie en paquet HOI4 et mesure la fidélité d'exécution | documentation du jeu |
| `hoi/patchdiff.py` | Mises à jour du jeu : instantané, différence, modules touchés | fichiers du jeu |
| `hoi/formula_fit.py` | Formules inconnues : régression parcimonieuse avec refus de conclure | — |
| `hoi/attribution.py` | Qu'est-ce qui a apporté le plus : ablation et Shapley approché | `choices` |
| `hoi/experiment_db.py` | Base SQLite, journal des changements, rapport `docs/BILAN.md` | `state/athena.db` |
| `tools/equivalence_suite.py` | Empreintes d'état pour valider toute optimisation du moteur | `cache/equivalence` |

**Ce qui n'existe pas encore :** aucune partie HOI4 réelle n'a été jouée par ces outils ; le score de la boucle sur le moteur n'est qu'un score de plomberie ; la preuve de convergence n'est faite que sur des problèmes d'essai.
