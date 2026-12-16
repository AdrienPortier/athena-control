# Registre des mécanismes cachés

Le but du projet : une liste de mécanismes de *Hearts of Iron IV* que les fichiers ne donnent pas, retrouvés à partir de parties. La méthode et ses garanties sont dans le papier (section « Reconstructing a formula from controlled battles »).

## Les trois listes

- **Redécouverts** (un au 16/12/2026, comme précision d'une règle publiée : la pénurie le long de la file) : ni dans les fichiers ni dans la documentation publique, départagés d'une concurrente, certifiés sur des configurations tirées après coup.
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

| Relation | Données | Déjà publié |
|---|---|---|
| speed(D) = base × Σ e(D−1) × (1 + M) : la production du jour utilise l'efficacité de la veille | étape 0, 1.20.2.1 ; 64 chaînes sans organisation ni pénurie, dont 13 dont l'efficacité change ; `produced` avance de `speed` chaque jour (189 chaînes sur 189 en février) | la formule oui, l'ordre de mise à jour non trouvé ; détail d'ordonnancement, ne compte pas parmi les mécanismes visés |

## Certifié (précision d'une règle publiée) : la pénurie le long de la file de production (16/12/2026, jeu 1.20.2.1)

speed = base · (1 + M) · Σ_j e_j(D−1) · (1 − q), avec q = max sur les ressources r de la moyenne, sur les n usines de la
chaîne, de min(1 ; 0,05 · cumul_r(j) · (1 + f)) — terme nul si l'usine j ne manque pas de r ; cumul_r(j) = manque de r
additionné chaîne après chaîne, dans l'ordre de priorité, jusqu'à l'usine j. M et f sont les `modifier@` du jour.
Variante `C-res2` de `tools/queue_penalty.py`.

- Publié (wiki Production, résumés de recherche à relire) : −5 % par unité manquante, usine par usine, moyenne sur la
  chaîne, ressource la plus pénalisante. Non trouvé : le report d'une chaîne à la suivante, et l'ordre mesuré (moyenne
  par ressource, puis maximum).
- Certificat : laboratoire 5 (graine 5 ; formule, juge, tolérance et domaine figés avant) : 1102/1102 observations,
  325 chaînes distinctes dans 69 pays, **aucun échec**. Proportion de chaînes hors règle ≤ ln(20)/325 = 0,9 % à 95 %
  (chaînes d'un même pays liées par la file : par pays, ≤ 4,3 %).
- Concurrentes rejetées au même laboratoire (chaînes en échec sur 325) : sans report 284 ; report pondéré par
  l'efficacité 67 ; somme des ressources 157 ; maximum par usine puis moyenne 2.
- Autres données (même règle) : aucun échec aux laboratoires 1 à 3 et aux parties d'observation n° 1 et 2 ; 2 chaînes
  sur 356 au laboratoire 4 (ITA, inexpliquées) ; 6 sur 95 sur la partie longue 1936-1942 (inexpliquées, probablement des
  bonus propres à un matériel).
- Domaine : sans organisation industrielle, sans licence, matériel inchangé depuis la veille, pays sans manque
  d'électricité ; chaînes navales peu testées.
- Histoire : forme, juge et domaine ont été retouchés après lecture des laboratoires 2 à 4 (détail dans
  `PREDICTIONS_penurie.md`) ; seul le laboratoire 5 compte pour le certificat.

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
