# Incident : plantage de HOI4 pendant des audits automatiques (8 décembre 2026)

**Faits**
- 18:55 audit A0 complet (1936→1937), fenêtre normale : réussi, fidélité 1,00.
- 18:56 test de lancement fenêtre réduite (`SW_SHOWMINNOACTIVE`), jusqu'au 1936-02-01 : réussi.
- 18:58 première des 3 répétitions enchaînées (même mode) : **plantage au chargement** (`EXCEPTION_ACCESS_VIOLATION`, `C0000005`, 18:58:23), avant `1936.01.01`.
- Pile : `hoi4.exe` puis `steam_api64.dll` (`Steam_RunCallbacks`, `SteamAPI_RunCallbacks`) : le plantage se produit dans le traitement des rappels Steam. Voir `docs/incident_20261208_exception.txt`. HOI4 1.20.1.0 (0fd1), Windows 11, Ryzen 5 3600, 24 Go.
- Arguments enregistrés dans `meta.yml` : `--debug --hands_off --nolauncher --nosound --start_speed=""` (le `=4` n'apparaît pas ; origine non établie).

**Ce qui n'est PAS la cause** : les avertissements de `error.log` (entités graphiques, sons, DLC) ; ils existent aussi dans les lancements réussis.

**Hypothèses (non prouvées)**
1. Lancement réduit : changement que j'avais ajouté juste avant (annulé).
2. Relance moins d'une minute après la fin de l'instance précédente : Steam n'a pas fini de libérer la précédente.
3. `supported_version` modifié dans nos mods (annulé, peu probable).

**Mesures** : verrou `output/NO_GAME_LAUNCH`, `tools/game_guard.py` (une instance, pas de relance après plantage, restauration de `dlc_load.json`), mods Athena retirés de `Documents`, modifications de lancement annulées. **Aucun nouveau lancement sans accord explicite.** Pour trancher entre les hypothèses il faudrait des lancements de test ; ils sont suspendus.

**Levée (12 décembre 2026)** : l'utilisateur autorise à nouveau les lancements par les outils, à condition que le jeu s'ouvre **silencieusement**. `tools/run_hoi4_telemetry.py` coupe le son, cache chaque fenêtre du jeu dès qu'elle apparaît, rend le premier plan à la fenêtre qui l'avait, retire le mod de télémétrie de `Documents` après le run, et termine par un rapport d'une ligne (`SILENT: …`). Les garde-fous de `tools/game_guard.py` restent : une instance, 10 min entre deux lancements, pas de relance après un plantage, pas de nouvelle tentative automatique.
