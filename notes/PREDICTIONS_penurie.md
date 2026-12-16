# Pénurie de ressources : formules écrites avant la partie d'observation n° 1

Écrit le 16/12/2026, avant la partie. Données qui ont servi à écrire ces formules (exploratoires, elles ne valident rien) :
les quatre sauvegardes de la partie d'étape 0 (`output/game_saves/20261216-162402`, version 1.20.2.1), relevé
`output/probe/step1_shortage.txt`.

Notations, pour une chaîne au jour D : n usines, u unités manquantes (somme des `need`), f le total lu par
`modifier@production_lack_of_resource_penalty_factor`, g le gain (`production_factory_efficiency_gain_factor`),
p la pénalité.

## Sortie (déjà vue, à confirmer hors échantillon)
speed(D) = base × Σ e(D−1) × (1 + M) × (1 − p)

## Pénalité p : trois formules concurrentes
| | formule | ce qu'il faudrait pour la Suisse (u = 2, n = 1, p = 0,40) |
|---|---|---|
| P1 | p = 0,05 · (u / n) · (1 + f) | f = 3 |
| P2 | p = (0,05 + f) · (u / n) | f = 0,15 |
| P3 | p = 0,05 · (u / n) + f | f = 0,30 |

La Bulgarie (u = 2, n = 1, p = 0,30) demande f = 2, 0,10 ou 0,20 ; l'Éthiopie (u = 4, n = 2, p = 0,15) f = 0,5, 0,025 ou 0,05.
Aucune formule n'a de plafond ; un plafond, s'il apparaît, sera une nouvelle hypothèse.

## Gain d'efficacité d'une usine sous le plafond c
| | formule |
|---|---|
| G1 | e(D) − e(D−1) = 0,001 · c² / e(D−1) · (1 + g − p) |
| G2 | e(D) − e(D−1) = 0,001 · c² / e(D−1) · (1 + g) · (1 − p) |

Vu une fois en faveur de G1 (AFG : g = −0,5, p = 0,10, rapport 0,40 au lieu de 0,45).

## Critère
Une formule est rejetée si une chaîne sans organisation industrielle sort de l'intervalle permis par les décimales
écrites (M et g à 0,001 près, speed à 0,00001 près). La partie : des paires de jours consécutifs réparties sur 1936.
