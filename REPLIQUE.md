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

## Une partie de contrôle (tirage 1, réglage d'origine)
| Événement | Athena |
|---|---|
| Chute de l'Éthiopie | 20/01/1937 |
| Guerre en Europe | 03/09/1939 |
| Chute de la Pologne | 29/09/1939 |
| Chute des Pays-Bas, de la Belgique | 04/12 et 16/12/1939 (trop tôt) |
| Chute de la France | pas avant 1941 (été 1940 dans le jeu) |

## Écarts connus
- La France ne tombe pas ; l'offensive allemande part trop tôt et coûte trop cher.
- L'Italie n'entre en guerre qu'en décembre 1940.
- Le Japon n'avance presque pas en Chine.
- L'industrie allemande et l'armée britannique sont trop petites en 1939-1941 ; l'armée américaine est trop grande.
- L'IA ne dépense pas ses points de commandement.
- Non modélisé : combat naval navire par navire, trains, et les modificateurs listés dans `AUDIT_MECANIQUES.md`.

Tant que la France tient dans presque toutes les parties, les stratégies françaises ne peuvent pas être comparées sur ce moteur.

## Calage
`python tools/night_calibration.py output/night_20261216 6 8` joue des parties de 1936 à 1941 en faisant varier onze paramètres et écrit `bilan.md`.

### Résultat du 16 au 17/12/2026 (195 parties, aucune erreur)
Sur 8 tirages neufs, l'écart passe de 0,197 (origine) à 0,177 (meilleur réglage), soit −0,021 ± 0,006 à tirages égaux. Deux parties du jeu diffèrent de 0,034. Le gain vient des pertes, du nombre de divisions et des réserves d'hommes ; l'industrie et les territoires ne s'améliorent pas.

La France tombe avant 1941 dans 5 parties sur 8 avec les réglages d'origine (médiane 26/09/1940) et dans 2 sur 8 avec le meilleur réglage. Ce réglage n'est donc pas adopté : un score global meilleur y cache une campagne de France moins fidèle. Le calage de ces onze paramètres ne suffit pas, l'écart restant vient de règles manquantes ou fausses.
