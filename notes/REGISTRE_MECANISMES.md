# Registre des mécanismes cachés

Le but du projet : une liste de mécanismes de *Hearts of Iron IV* que les fichiers ne donnent pas, retrouvés à partir de parties. La méthode et ses garanties sont dans le papier (section « Reconstructing a formula from controlled battles »).

## Les trois listes

- **Redécouverts** (vide au 16/12/2026) : ni dans les fichiers ni dans la documentation publique, départagés d'une concurrente, certifiés sur des configurations tirées après coup.
- **Vérifiés** (vide) : publiés par la communauté, confirmés ici ; ils servent de contrôle.
- **Corrigés** (vide) : publiés, contredits par les données.

Pour chaque mécanisme dit inconnu : les sources consultées et la date.

## Statuts

| Statut | Ce qu'il faut |
|---|---|
| ouvert | les formules candidates ne sont pas encore écrites |
| candidats écrits | hypothèses et loi de tirage μ enregistrées dans le dépôt **avant** la partie |
| seule survivante | toutes les autres candidates sont rejetées par les relevés |
| certifié | m configurations tirées au hasard après coup, aucun rejet ; p_f ≤ ln(1/α)/m |
| indéterminé | plusieurs candidates qu'aucune configuration ne sépare : on donne la famille, pas une formule |

Un mécanisme n'entre dans la liste qu'au statut « certifié », avec : formule, domaine testé, μ, m, α, erreur de lecture η, version du jeu.

## Contrôles à passer avant tout résultat

- [ ] Deux cellules identiques, sans dés : relevés égaux.
- [ ] Une constante changée par nous (coefficient de dégâts) est retrouvée à partir des relevés.
- [ ] Une hypothèse fausse connue est rejetée.

## Compatibles avec les observations (parties IA, non certifiés)

Réserve sur la relation `speed` sans pénurie : 5 chaînes italiennes sans manque sortent de base · (1 + M) · Σe au
laboratoire 5 (jusqu'à +2,5 %, relecteur) ; cause inconnue.

| Relation | Données | Déjà publié |
|---|---|---|
| speed(D) = base × Σ e(D−1) × (1 + M) : la production du jour utilise l'efficacité de la veille | étape 0, 1.20.2.1 ; 64 chaînes sans organisation ni pénurie, dont 13 dont l'efficacité change ; `produced` avance de `speed` chaque jour (189 chaînes sur 189 en février) | la formule oui, l'ordre de mise à jour non trouvé ; détail d'ordonnancement, ne compte pas parmi les mécanismes visés |

## Précision d'une règle publiée, certifiée en laboratoire : la pénurie le long de la file (16/12/2026, jeu 1.20.2.1)

speed = base · (1 + M) · Σ_j e_j(D−1) · (1 − q), avec q = max sur les ressources r de la moyenne, sur les n usines de la
chaîne, de min(1 ; 0,05 · cumul_r(j) · (1 + f)) — terme nul si l'usine j ne manque pas de r ; cumul_r(j) = manque de r
additionné chaîne après chaîne, dans l'ordre de priorité, jusqu'à l'usine j. M et f sont les `modifier@` du jour.
Variante `C-res2` de `tools/queue_penalty.py`.

- Publié : selon le wiki communautaire (page Production, lue seulement par des résumés de recherche ; la page bloque la
  lecture automatique le 16/12/2026 : **à relire**), −5 % par unité manquante, usine par usine, moyenne sur la chaîne.
  Non trouvé dans la documentation consultée : le report d'une chaîne à la suivante et l'ordre « moyenne par ressource,
  puis maximum ». Ce n'est donc ni un mécanisme « redécouvert » ni un mécanisme nouveau.
- Loi de tirage μ : au premier jour, chaque pays qui commence avec une production militaire reçoit 1 à 4 chaînes (matériel
  parmi six, 1 à 8 usines demandées, efficacité 20 à 90 %), les usines correspondantes et du charbon ; un pays sur deux
  reçoit un facteur f parmi −0,5, −0,25, +0,25 (`tools/lab_lines.py`, graine 5). Sauvegardes de janvier-février 1936.
- Lecture η : `speed` à 5·10⁻⁵ · (1 + n) près ; `modifier@` écrit à 10⁻³.
- Certificat : laboratoire 5, formule, juge, tolérance et domaine figés avant : 1102/1102 observations, 325 chaînes
  distinctes dans 69 pays, aucun échec. Les chaînes d'un pays partagent une file : p_f ≤ ln(20)/69 = 4,3 % à 95 %
  (0,9 % si les chaînes étaient indépendantes, ce qu'elles ne sont pas).
- Concurrentes, chaînes en échec sur 325 : sans report 284 ; report pondéré par l'efficacité 67 ; somme des ressources
  157 ; maximum par usine puis moyenne 2 seulement (BOL 181, LAT 264) : cet ordre est faiblement départagé. Ordre par
  identifiant : 164 (relecteur) ; priorité et ordre du fichier coïncident dans toutes les files : confondus.
- Lu : le manque de chaque chaîne (champ `need`). Répartition (hypothèse G, écrite avant de regarder, `tools/allocation.py`) :
  les chaînes sont servies dans l'ordre de priorité, 0 inversion sur 907 cas départageants (laboratoire 5 et partie longue) ;
  observation sur des données existantes, pas un certificat.
- Athena : `hoi/industry.lack_penalty` applique la règle depuis le 16/12/2026 (l'ancienne formule, moyenne par chaîne, était
  la concurrente rejetée L-moy) ; les runs archivés du papier précèdent ce changement.
- Hors du laboratoire : 6 chaînes sur 95 hors règle sur la partie 1936-1942 (inexpliquées), 2 sur 356 au laboratoire 4
  (ITA). Le certificat ne vaut que pour le support de μ.
- Domaine : sans organisation industrielle, sans licence, matériel et nombre d'usines inchangés depuis la veille, pays sans
  manque d'électricité ; chaînes navales peu testées.
- Histoire : forme, juge et domaine ont été retouchés après lecture des laboratoires 2 à 4 (détail dans
  `PREDICTIONS_penurie.md`) ; seul le laboratoire 5 compte.

## Combat (suspendu : le pilote est économique)

Les valeurs de départ sont celles d'Athena ; ce sont des hypothèses, pas des résultats.

| Mécanisme | Donné par les fichiers | Caché | Statut |
|---|---|---|---|
| combinaison des modificateurs d'attaque | la valeur de chaque modificateur | somme ou produit, et dans quel ordre | ouvert |
| arrondi de la valeur d'attaque | les statistiques | aucun, inférieur ou au plus proche | ouvert |
| effet de la défense et de la percée | les chances d'esquive (90 % / 60 %) | forme du seuil | ouvert |
| loi du nombre de touches | les chances d'esquive | binomiale, Poisson ou autre | ouvert |
| dés de dégâts | tailles 4 (organisation) et 2 (force) | un dé par touche ou par heure | ouvert |
| répartition entre plusieurs cibles | 35 % sur la première | choix de la première, arrondis | ouvert |
| largeur de combat et pénalités d'empilement | les constantes | qui entre au combat, et quand | ouvert |
| terrain et rivière | les pourcentages | où ils s'appliquent dans le calcul | ouvert |
| expérience des unités | les paliers | effet exact sur l'attaque et la défense | ouvert |
| récupération d'organisation | default_morale | effet du ravitaillement et des modificateurs | ouvert (une première lecture : environ +0,008 par heure, une partie, non confirmée) |

L'économie (production, efficacité, construction) vient d'abord ; son inventaire est fait à l'étape 1 de `docs/PLAN.md`. Les autres hypothèses du moteur sont dans `MECANIQUES_INCONNUES.md`.
