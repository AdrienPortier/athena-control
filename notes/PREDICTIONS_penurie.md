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

---

# Tour 2 : la pénalité s'accumule le long de la file

Écrit le 16/12/2026 après la partie d'observation n° 1 et avant la partie n° 2. Les trois formules P1 à P3 sont rejetées
(compatibles avec 20 chaînes sur 30). Données exploratoires : parties d'étape 0 et n° 1.

Les usines d'un pays sont prises dans l'ordre : chaînes par `priority`, puis usines de la chaîne ; dans une chaîne, les
unités reçues servent les premières usines. L'usine j subit p_j = 0,05 · D_j et la chaîne produit
base · (1 + M) · Σ e_j(D−1) · max(0, 1 − p_j). Code : `tools/queue_penalty.py`.

| | D_j |
|---|---|
| C-max | plus grand des manques cumulés (file entière, usine comprise) parmi les ressources qui manquent à l'usine |
| C-som | somme de ces manques cumulés |
| L-moy (témoin, déjà rejetée) | manque moyen par usine de la seule chaîne |

Sur les données exploratoires : C-max et C-som 47/47, L-moy 33/47.

Ce que la partie n° 2 peut réfuter : une chaîne en manque, sans organisation industrielle, dont `speed` sort de
l'intervalle de C-max ou de C-som. C-max et C-som diffèrent pour une usine qui manque de deux ressources.
Non couvert : le facteur `production_lack_of_resource_penalty_factor` non nul (aucun cas observé), les chaînes avec
organisation (bonus de sortie inconnu), un plafond de la pénalité au-delà de ce qui est observé.

## Relecture (16/12/2026, pendant la partie n° 2, avant lecture de ses données)

- Publié (wiki Production, d'après des résumés de recherche, page à relire) : −5 % par unité manquante, usine par
  usine dans la chaîne, ressource la plus pénalisante, plafond −100 %. C'est C-max **à l'intérieur d'une chaîne** ;
  son exemple à 11 usines exclut C-som. Le report d'une chaîne à la suivante n'y figure pas.
- Concurrente à ajouter : **R** = la formule publiée remise à zéro à chaque chaîne (44/47 sur les données exploratoires ;
  seules 3 chaînes la départagent de C-max : SWI 66, BUL 77, YEM 214).
- Statut visé au mieux : précision d'une règle publiée (le report entre chaînes), pas un mécanisme nouveau.
- Ordre : `priority`, l'ordre des identifiants et l'ordre du fichier coïncident sur ces données.

## Résultat de la partie n° 2 (1937 à fin 1939, 58 chaînes neuves) et formule à confirmer

C-max 52/58, C-som 51/58, R 37/58, L-moy 24/58. Le report entre chaînes (C contre R) est confirmé hors échantillon.

Ajustement **tiré des données de la partie n° 2**, à confirmer : **C-moy** = mêmes pénalités par usine que C-max, mais la
chaîne subit leur moyenne simple (non pondérée par l'efficacité) : speed = base · (1 + M) · Σ e_j · (1 − moyenne p_j).
Sur les trois parties : C-moy 102/105, R-moy 84/105. Les 3 écarts restants sont de 0,03 à 0,04 % (chaînes d'une usine),
de l'ordre de la précision du `modifier@`. La partie suivante (grand enregistrement) juge C-moy contre C-max.

## Formule C-moy + f, écrite avant le laboratoire (16/12/2026, après le grand enregistrement)

speed = base · (1 + M) · Σ_j e_j(D−1) · (1 − q), avec q = moyenne sur les n usines de min(1, 0,05 · D_j · (1 + f)),
D_j le plus grand manque cumulé le long de la file (C-max), f = `production_lack_of_resource_penalty_factor`.
Domaine : chaînes sans organisation industrielle, matériel inchangé depuis la veille, pays sans manque d'électricité.

Sur les quatre parties d'observation : 250/268 chaînes dans l'intervalle ; 13 des 18 écarts sont sous 0,06 % (précision du
`modifier@`), 5 sont réels (dont 1 de 6,7 %, pays dynamique). Le terme (1 + f) et la mise à l'écart de l'électricité ont
été ajoutés **d'après ces données** : ils ne sont pas confirmés.

Certificat prévu : chaînes aléatoires injectées dans un mod (nombre d'usines et matériel tirés au sort, graine 1),
jugées sur les deux premiers jours ; aucune retouche de la formule après lecture. Avec m chaînes neuves toutes
compatibles, proportion d'échecs ≤ ln(1/0,05)/m au niveau 95 %.

### Laboratoire 1 (graine 1), puis ce qui est figé avant le laboratoire 2

394 observations de chaînes en manque : C-moy + f 374, C-max 303, C-som 164, R 104. 19 des 20 échecs sont des `speed`
plus basses que l'intervalle d'environ 0,01 % (multiplicateur implicite 1,15988 à 1,15999 pour 1,16) : troncatures en
virgule fixe. La tolérance d'arrondi est portée à 5·10⁻⁵ · (1 + n), **après lecture de ces données**. Formule et
tolérance sont figées ici ; le laboratoire 2 (graine 2) les juge sans retouche.

## Formule C-res, écrite avant le laboratoire 3 (16/12/2026)

La relecture a montré que C-moy ratait une chaîne (LIT 295, laboratoire 2) : deux ressources manquantes. C-res :
pour chaque ressource r, q_r = moyenne sur les n usines de min(1 ; 0,05 · cumul_r(j) · (1 + f)), le terme étant nul si
l'usine j ne manque pas de r ; la chaîne subit q = max_r q_r. (La règle publiée prend le max par usine, puis la moyenne.)
speed = base · (1 + M) · Σ e_j(D−1) · (1 − q). **Tirée de l'échec** : elle passe les laboratoires 1 et 2 (394/394 et
373/373) mais ils ne la confirment pas. Code : variante `C-res` de `tools/queue_penalty.py`.

Laboratoire 3 (graine 3, chaînes tirées au sort et facteur f donné au hasard à un pays sur deux) : certifiée seulement si
aucune chaîne jugée ne sort de son intervalle (tolérance inchangée).

### Résultat du laboratoire 3

C-res 330/380 : le facteur f était appliqué après le plafond. **C-res2** (facteur avant le plafond, choisie après lecture) :
377/380, 2 chaînes inexpliquées (HUN 435, ROM 450). C-moy 374/380. Aucune n'est certifiée ; `C-res2` reste sans échec
sur les laboratoires 1 et 2.

## Les exceptions du laboratoire 3 expliquées, puis ce qui est figé avant le laboratoire 4 (16/12/2026)

1. Erreur de lecture : les chaînes sans champ `speed` (production nulle) étaient retirées de la file, alors qu'elles
   consomment leur part de ressources. Corrigé (`tools/step0.read_save`).
2. La chaîne restante (ROM 450) fabrique un matériel sous licence (`origin="CZE"`), qui a son propre malus de production,
   non journalisé. **Le domaine exclut désormais le matériel sous licence** (il reste compté dans la file).

Figé avant le laboratoire 4 (graine 4) : formule `C-res2`, tolérance inchangée, domaine = sans organisation
industrielle, sans licence, matériel inchangé depuis la veille, pays sans manque d'électricité. **Certifiée seulement si
aucune chaîne jugée ne sort de son intervalle.**

### Laboratoire 4, puis ce qui est figé avant le laboratoire 5

Laboratoire 4 : 7 chaînes en échec sur 356, dont 5 dues au juge (il prenait le multiplicateur des chaînes sans manque à la
place du `modifier@` que la formule désigne ; le `modifier@` les explique à 10⁻⁴ près). Juge corrigé (M = `modifier@`),
**après lecture** : 0 échec aux laboratoires 1 à 3, 2 sur 356 au laboratoire 4 (ITA 475 et 477, inexpliquées).

Figé avant le laboratoire 5 (graine 5) : formule `C-res2`, juge, tolérance et domaine actuels. Résultat à rapporter tel
quel : nombre de chaînes hors règle et borne binomiale supérieure à 95 %.

## Répartition des ressources entre les chaînes (écrit avant de regarder, 16/12/2026)

Hypothèse G : les ressources d'un pays sont servies dans l'ordre de priorité des chaînes (le premier arrivé est servi) :
dès qu'une chaîne manque d'une ressource r (`need` > 0), aucune chaîne suivante n'en reçoit (`amount` = 0 pour r).
Concurrente : partage proportionnel entre les chaînes. Données : toutes les sauvegardes datées (chaînes navales et
militaires, ordre `priority`). G est réfutée par une seule inversion.
