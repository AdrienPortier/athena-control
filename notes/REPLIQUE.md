# Fidélité du moteur au jeu : état au 16/12/2026

Référence : deux parties du jeu entièrement jouées par l'IA (`output/hoi4_telemetry_1936_1943_run1.log` et `run2.log`). Elles diffèrent entre elles d'environ 1 à 7 % selon le relevé. On ne corrige que ce qui sort nettement de cet écart.

## Ajouté ou refait en décembre 2026
- Ravitaillement : portée des dépôts selon le rail, apport de la population, besoin en camions, dépôts et voies ferrées construits par l'IA (`hoi/logistics.py`).
- Hors ravitaillement : perte de matériel et d'organisation, plus de fonte directe des divisions.
- Occupation, résistance, garnisons, sabotage (`hoi/occupation.py`) ; moral et soutien à la guerre (`hoi/morale.py`) ; bonus nationaux (`hoi/national.py`) ; équilibre des pouvoirs (`hoi/balance_of_power.py`).
- Tension mondiale à l'échelle de l'industrie de l'acteur.
- IA : proportion d'usines, nombre de divisions voulu, priorité de renfort au front, ordres de front (`front_control`) et interdictions de débarquement (`invade`) lus dans `common/ai_strategy`, montée de la conscription quand les réserves passent sous 55 % de l'armée.

## Défauts de l'interpréteur corrigés
- Une condition comparant un nombre NumPy renvoyait un faux que `check` tenait pour vrai. Dès qu'un pays avait des pertes, ses conditions sur le soutien à la guerre passaient toutes. L'Italie démobilisait ainsi dès octobre 1936, juste après l'Éthiopie.
- Un `else` placé après un `if` intérieur était rattaché au `if` extérieur, et une chaîne `if / else` dans un `OR` était lue sans son `else`. La conscription élargie était refusée à tous les pays.

## Ajouté le 16/12/2026 après comparaison avec les sauvegardes
- Référence supplémentaire : des sauvegardes du vrai jeu (`tools/save_truth.py`, `tools/compare_truth.py`), jouées avec une partie des DLC seulement (`HOI4_WITHOUT_DLC=recorded`).
- IA : conseillers, lois, armées voulues, refonte de la division d'infanterie, choix des recherches, décisions urgentes, délai avant déclaration de guerre.
- Déclencheurs automatiques branchés : élections (la guerre d'Espagne éclate), fin de guerre civile, libération et soumission, volontaires, conférence de paix, changement de contrôle d'une région. Beaucoup restent à brancher, dont les scripts mensuels par pays.
- Puissances majeures, variables lues par les scripts, alias de pays, échelle d'autonomie des sujets.

## Quatre parties de contrôle (tirages 1 à 4, 1936 à janvier 1941)
| Événement | Athena | Jeu |
|---|---|---|
| Guerre en Europe | 06/08/1939 (4 sur 4) | 01/09/1939 |
| Chute de la Pologne | du 27/08 au 02/09/1939 | après le 25/09/1939 (encore debout ce jour-là) |
| Chute des Pays-Bas et de la Belgique | mars 1940 | mai 1940 |
| Chute de la France | 1 partie sur 4, en décembre 1940 | été 1940 |

L'écart aux parties du jeu vaut 0,181 à 0,196 (0,194 à 0,202 avant ces corrections) ; deux parties du jeu diffèrent de 0,034.

## Écarts connus
- La guerre commence trop tôt, la Pologne tombe trop vite et la France tient dans trois parties sur quatre.
- En février 1938, la tension mondiale est trois fois trop haute (27 contre 9) et la République espagnole a déjà perdu.
- L'armée française et l'armée britannique sont trop petites en 1938.
- Non modélisé : combat naval navire par navire, trains, et les modificateurs listés dans `AUDIT_MECANIQUES.md`.
- Les règles supposées, et comment les mesurer dans le jeu, sont dans `MECANIQUES_INCONNUES.md`.

Tant que la France tient dans la plupart des parties, les stratégies françaises ne peuvent pas être comparées sur ce moteur.

## Mesures dans le jeu (bac à sable)
`python tools/sandbox_mod.py` fabrique dans `sandbox_mod/` un mod séparé : Brésil et Uruguay reçoivent les mêmes divisions, se battent, et l'organisation et la force de chaque division sont écrites dans `game.log` à chaque heure (`tools/probe_read.py` en fait un CSV). `--no-dice` retire les tirages de dés et d'esquive. **Pas encore essayé dans le jeu.** À vérifier au premier essai : la console lance bien l'événement, les divisions apparaissent à la frontière, elles attaquent sans ordre, les relevés ne sont pas tous égaux.

## Calage
`python tools/night_calibration.py output/night_20261216 6 8` joue des parties de 1936 à 1941 en faisant varier onze paramètres et écrit `bilan.md`.

### Résultat du 16 au 17/12/2026 (195 parties, aucune erreur)
Sur 8 tirages neufs, l'écart passe de 0,197 (origine) à 0,177 (meilleur réglage), soit −0,021 ± 0,006 à tirages égaux. Deux parties du jeu diffèrent de 0,034. Le gain vient des pertes, du nombre de divisions et des réserves d'hommes ; l'industrie et les territoires ne s'améliorent pas.

La France tombe avant 1941 dans 5 parties sur 8 avec les réglages d'origine (médiane 26/09/1940) et dans 2 sur 8 avec le meilleur réglage. Ce réglage n'est donc pas adopté : un score global meilleur y cache une campagne de France moins fidèle. Le calage de ces onze paramètres ne suffit pas, l'écart restant vient de règles manquantes ou fausses.
