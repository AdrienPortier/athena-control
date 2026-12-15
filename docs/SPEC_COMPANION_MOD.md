# Spécification — Interface joueur finale (`athena_companion`, Lot 5)

> **Statut** : spécification figée ; à implémenter **en dernière phase**, une fois les résultats concluants obtenus sur Athena/HOI4.
> **Séparation stricte** : ce projet vit dans `E:\HOI4 Projets\athena_companion\` et ne modifie **jamais** le mod existant `E:\HOI4 Projets\mod\` (*Industrial Switch & Production Optimizer*).

## 1. Objectif utilisateur
Permettre au joueur d'expérimenter concrètement en partie HOI4 les stratégies trouvées par Athena :
1. Le joueur saisit son objectif **en langage naturel** (au lancement ou en cours de partie, par ex. *« battre la France vite puis sécuriser l'URSS sans perdre trop de manpower, tout en gardant une aviation forte »*).
2. L'outil compagnon traduit cette phrase en un objectif $\omega$ (`hoi/objective.py`) et reclasse **instantanément** l'archive QD pré-calculée sur les faits `y` (sans relancer de simulation).
3. En temps quasi réel (à quelques jours de jeu près), le compagnon affiche la **stratégie globale retenue** (top 3 styles du front de Pareto) et les **prochains choix concrets à faire** (prochain focus, bascule de production/lois, timing de justification/guerre) adaptés à l'état courant de la partie.

## 2. Architecture technique (légère et non intrusive)

```
[HOI4 + mod léger lecture seule] --(journal 1x/semaine via on_weekly_GER)--> [compagnon local Python/Web]
                                                                                    |
                                                     [Archive QD pré-calculée] <----+----> [Ollama local (NL -> ω)]
                                                                                    |
                                                                      [Overlay / fenêtre secondaire]
                                                                      (stratégie globale + prochains choix)
```

### Composants
1. **Second mod HOI4 minimal (`athena_companion_mod`)** :
   - Uniquement un script `on_weekly` en **lecture seule** qui écrit dans `game.log` (avec préfixe `ATHENACOMP:`) un résumé compact de l'état courant : date, tension mondiale, usines civ/mil, manpower, focus en cours/terminés, guerres et capitulations majeures.
   - Zéro modification de l'équilibrage ni du gameplay (compatible Ironman hors succès, sans conflit avec `mod/`).
2. **Backend compagnon (`athena_companion/server.py`)** :
   - Suit `game.log` en continu (latence < 1 s après chaque tick hebdomadaire HOI4).
   - Charge `output/night_evolution/qd_archive.json`.
   - Traduit l'objectif en langage naturel via Ollama local (`qwen2.5-coder:7b`) vers un objet `hoi.objective.Omega` + pondérations de style, puis appelle `QDArchive.rerank_for_omega(omega)`.
   - Évalue les `ReactiveRule` (`hoi/grammar.py`) de la stratégie sélectionnée sur l'état courant lu dans `game.log` pour afficher les actions déclenchées cette semaine.
3. **Interface utilisateur (page locale `http://127.0.0.1:8765`)** :
   - Champ texte : *« Ton objectif actuel »* (modifiable à tout moment en cours de partie).
   - Panneau 1 : **3 styles recommandés** (rapide / économe en pertes / exploit) avec score estimé et compromis.
   - Panneau 2 : **Feuille de route & alertes à 7 jours** (focus suivant, changement de loi, bascule d'usines, alerte de règle réactive déclenchée).
