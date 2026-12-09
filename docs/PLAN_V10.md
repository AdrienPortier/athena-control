# PLAN V10 : structure complète, sans gros calcul HOI4, avec préparation de la vidéo

Écrit le 9 déc. 2026. Remplace les lots restants de PLAN_V9 et PLAN_VISUELS (la vidéo montée est abandonnée ; reste une vidéo de lecture du papier, voir §5).
Aucun lot ci-dessous ne lance le grand modèle HOI4. Rien n'est lancé tant que ce plan n'est pas validé.

## 0. Trois règles de travail

1. **Intuition d'abord.** Chaque lot commence par un exemple à la main (3 politiques, chiffres vérifiables) et une phrase : « si le résultat est X, ça soutient le papier ; si c'est Y, ça le met en doute ».
2. **Budget de calcul.** Un run ne dépasse pas 5 minutes sur la machine d'Adrien. Au-delà, accord explicite préalable. Les runs de 3 h comme le run 5 sont exclus.
3. **Chaque figure se lit seule** : axes, ce qui est bien, ce que la figure ne prouve pas, écrits dans la légende (déjà dans BILAN_FIGURES.md).
4. **Grandeurs redéfinies, toujours avec une référence** (remarque d'Adrien, 9 déc.). Chaque grandeur technique d'une légende est redéfinie en une phrase, même si elle l'a été dans le texte (par exemple : « regret = valeur de la meilleure politique du jeu moins valeur, dans le jeu, de la politique retournée »). Chaque courbe ou barre montre une **référence** : la valeur cible (0 = parfait), le plancher de bruit, ou la convergence attendue (pente théorique, borne du théorème, recherche directe dans le jeu). Une figure sans référence n'est pas publiée.
5. **Les bancs ne doivent pas converger trivialement** (remarque d'Adrien, 9 déc.). Les fonctions des bancs sont non linéaires et non quadratiques en θ et en ψ : rendements décroissants, effets de seuil, interactions, plusieurs optima locaux. Sinon une régression affine retrouve tout du premier coup et la figure ne prouve rien.

## 1. Nouvelle structure du papier (fil rouge en 8 sections)

Chaque section a une phrase-clé, un exemple minuscule et une figure. C'est aussi l'ordre de lecture de la vidéo.

| § | Section | Phrase-clé | Exemple / figure |
|---|---|---|---|
| 1 | Le problème | Je choisis dans un simulateur faux mais rapide ; combien je perds dans le vrai jeu ? | Exemple A, B, C (perte 0,10, δ_rang 0,05) ; image d'en-tête |
| 2 | Le théorème | Perte ≤ 2 δ_rang : seul le classement compte | Même exemple ; schéma « décaler les valeurs ne change rien » |
| 3 | Mesurer | Quelques parties du vrai jeu donnent un certificat calculable | Certificat à la main ; courbe « parties nécessaires » |
| 4 | Corriger | Trois critères de calibration (pire cas, pénalisé, substitut de rang) et leurs limites d'identifiabilité | Figure pire cas contre pénalisé |
| 5 | Chercher | Entonnoir et arbre à dates de coupe aléatoires | Scène de l'arbre (déjà faite) |
| 6 | La boucle | Alterner chercher, auditer, corriger ; garantie à l'arrêt | Scène de la boucle (déjà faite), GIF de calibration |
| 7 | Les preuves, par niveaux | Ce qui est testé à quel coût (§2 ci-dessous) | Tableau des niveaux, une figure par niveau |
| 8 | Limites | Ce qui n'est pas établi : Athena ressemble-t-il à HOI4 ? | Tableau d'état |

Les adversaires, les autres jeux et les compléments passent en fin de §6 ou en annexe. La section 7 remplace « Experiments » : elle est organisée par niveau de preuve et non par ordre chronologique des runs.

## 2. Échelle de preuves (niveaux, coût de calcul)

| Niveau | Jeu « vrai » | Coût d'une partie | Statut |
|---|---|---|---|
| 0 | Formule fermée (boîte noire générique) | millisecondes | fait ; borne correcte mais vide |
| 1 | Copie d'Athena aux constantes cachées | environ 14 s | fait (5 runs de 3 h) ; ne pas relancer. Limite : les constantes cachées sont deux facteurs d'échelle, donc le modèle affine local est presque exact et la calibration est peu mise à l'épreuve (voir L5) |
| 2 | **Mini-jeu de guerre écrit pour l'occasion** (voir L5) | millisecondes à secondes | à faire ; c'est le nouveau banc principal |
| 3 | Audits HOI4 déjà archivés (`output/pilot_audit`) | zéro (données existantes) | à inspecter (L7) |
| 4 | Petit audit réel dans HOI4 (8 politiques) | environ 35 min la partie | **reporté**, après accord et quand le calcul le permet |

## 3. Lots d'implémentation

Chaque lot : intuition (à la main), travail, coût, critère pour ou contre le papier.

**L1. Pourquoi la vitesse civile n'est-elle pas retrouvée ? (zéro calcul)**
- Intuition : le terme de pénalité est de l'ordre de 10⁻⁵ à 10⁻⁴ ; la sensibilité des scores à la vitesse civile est de l'ordre de 0,005 à 0,012 sur 0,13 d'écart, soit environ 0,04 à 0,09 par unité de ψ. À ces ordres de grandeur (à vérifier à la main), la pénalité ne peut pas expliquer une erreur de 0,085.
- Travail : relire les journaux du run 5 (rayon de confiance, objectif avant et après, nombre de rejets de la vérification). Hypothèse à tester : la règle « vérifier puis diviser ρ par 2 » bloque le pas quand J_A est bruité, ce qui arrête ψ_civ à 1,17 au lieu de 1,25.
- Pour le papier : si les journaux confirment, la correction est algorithmique (règle d'acceptation) et le papier doit retirer « penalty scale partly explains ». Contre : si les journaux montrent des pas pleins, le défaut est ailleurs.

**L2. Certificat informatif (calcul à la main, puis test de couverture court)**
- Intuition : la borne de Hoeffding utilise l'étendue 1 des scores et donne t ≈ 0,3 pour 50 parties ; avec un bruit mesuré de 0,0043, une hypothèse sous-gaussienne donne t de l'ordre de 0,005. L'écart est un facteur 50.
- Travail : énoncer l'hypothèse « scores sous-gaussiens de paramètre s mesuré », donner la nouvelle proposition, vérifier la couverture sur les scores déjà stockés des runs (pas de nouvelle simulation). Alternative sans hypothèse : bornes de Bernstein empiriques, dont le terme d'étendue reste grand pour n petit (à calculer à la main).
- Pour le papier : le certificat devient informatif aux budgets réels. Contre : si la couverture empirique est mauvaise, le garder tel quel et le dire.

**L3. Comparaisons appariées (calcul à la main, puis banc générique, secondes)**
- Intuition : pour ordonner deux politiques, seule la différence compte ; avec les mêmes graines elle a une variance bien plus petite que la somme des variances.
- Travail : borne sur l'inversion estimée avec différences appariées ; test sur le banc de niveau 0 (secondes).
- Pour : moins de parties par audit pour le même certificat. Contre : si le gain est nul parce que le bruit du vrai jeu est indépendant des graines, le papier doit dire que l'appariement n'existe pas dans le vrai jeu.

**L4. Corriger l'énoncé du critère de rang (déjà fait en partie)**
- Fait : description du substitut convexe (commit 9bc286a). Reste : test sur un exemple où le critère de valeur échoue et où le critère de rang réussit (décalage constant, trois politiques), pour montrer sa raison d'être. Coût : secondes.

**L5. Mini-jeu de guerre de niveau 2 (le nouveau banc, à la main puis code court)**
- Idée : deux phases comme dans HOI4. Phase 1 : répartir chaque période la production entre usines civiles et militaires (politique θ à 6–10 paramètres). Phase 2 : bataille de type Lanchester avec usure et bruit. Le « jeu » contient un mécanisme de plus que le « simulateur » (par exemple un coût de ravitaillement non linéaire) : c'est une erreur structurelle ν > 0 réelle.
- **Fonctions non triviales (règle 5)** : rendement décroissant de la production (x puis x^a avec a < 1), effet de seuil de ravitaillement (la force chute au-delà d'une distance), interaction entre périodes (investir tôt rapporte plus que tard), bruit qui dépend du niveau. Les constantes cachées ψ entrent de façon non linéaire (exposants, seuils), pas seulement comme facteurs d'échelle. Côté « copie d'Athena » : en plus des facteurs d'échelle, le moteur caché change la **forme** d'une fonction (par exemple la courbe d'efficacité des usines) ; le simulateur doit l'approcher par une courbe d'une autre famille, ce qui donne une erreur structurelle ν > 0 que la calibration ne peut pas annuler. Le banc générique difficile (`SyntheticHard`) est la base de départ.
- Intuition à la main : 3 politiques, calcul de la bataille sur papier avec et sans le mécanisme omis, montrer l'inversion de classement, δ_rang, perte.
- Travail : environ 150 lignes, une partie en moins d'une seconde. Tests du papier sur ce banc : certificat, critères de calibration, entonnoir contre arbre contre recherche à plat, dates de coupe aléatoires (fenêtre 0, 30, 90 jours), boucle de réparation quand ν > 0.
- Pour le papier : les résultats du niveau 0 se retrouvent sur une structure qui ressemble à HOI4 ; contre : si l'arbre ne bat pas la recherche à plat ici, le dire.

**L6. Extension du niveau 2 : adversaire**
- Même mini-jeu avec un adversaire à comportement incertain ; vérifier à moindre coût le compromis prix et bénéfice de la robustesse (figure déjà existante sur banc synthétique). Coût : secondes.

**L7. Audits HOI4 déjà archivés (zéro calcul)**
- Travail : inspecter `output/pilot_audit` et les audits antérieurs : y a-t-il plusieurs politiques jouées dans le jeu ET dans Athena, avec leurs scores ? Si oui, calculer δ_rang d'Athena sur HOI4 par la forme fermée (calcul instantané), après l'avoir vérifié sur l'exemple A, B, C.
- Pour le papier : première valeur de δ_rang sur du vrai HOI4, même grossière. Si les données ne contiennent pas de classements, l'écrire clairement et passer à L8.

**L8. Protocole du petit audit HOI4 (rédaction, zéro calcul)**
- Écrire à l'avance : 8 politiques, nombre de parties, ce que δ_rang observé signifierait (seuils fixés avant), durée estimée et coût en calcul, pour que la décision de le lancer plus tard soit informée. Aucun lancement.

**L9. Relecture mathématique des sections restantes**
- Faite : §3, §4, §6 (corrections : rang constant par morceaux, théorème d'arrêt, notation γ). Reste : §5 (recherche), §7 adversaires, annexes statistiques. Coût : lecture seule.

**L10. Directions plus expérimentales (à ne lancer qu'après L1 à L5)**
- Calibration par duels : n'utiliser que des comparaisons par paires dans le jeu (moins d'information par partie, estimateur plus robuste au bruit).
- Audit actif : choisir la prochaine politique à auditer là où la borne est la plus lâche (coût : secondes sur le mini-jeu).
- Mesure de la vitesse de convergence en fonction du nombre d'audits sur le mini-jeu (la courbe théorique B^(−1/(D+2)) n'a jamais été observée).

**L11. Légendes du papier selon la règle 4 (lecture et rédaction, zéro calcul)**
- Travail : pour chacune des 8 figures existantes (liste dans BILAN_FIGURES.md), redéfinir en une phrase chaque grandeur (regret, écart maximal, erreur de prédiction, certificat) et ajouter la référence visible : ligne de valeur cible, plancher de bruit ν, pente théorique, ou perte de la recherche directe. Les figures qui n'ont pas de référence calculable (comme l'erreur de prédiction du run 5) reçoivent le plancher de bruit mesuré (0,0043). Ce lot est court et peut passer avant L2.

## 4. Ce qui est reporté (grand modèle HOI4)

- Calibration complète sur le vrai jeu, recherche d'optimum sur 1936–1945, repasses longues : **tout reporté**.
- Conditions de déblocage : accord d'Adrien, machine disponible, résultat de L7 qui montre qu'un audit est utile, protocole L8 prêt.

## 5. Préparation de la vidéo de lecture du papier

Objectif : enregistrer la lecture du papier tel quel, avec commentaires. Pas de version spéciale du papier pour la vidéo (décision d'Adrien, 9 déc.) : on prépare seulement un enchaînement visuel.

- **Storyboard** `docs/STORYBOARD.md` : pour chaque section, la figure ou la scène à montrer, la phrase-clé à dire, l'exemple à la main, les chiffres à citer. Les trois scènes animées déjà produites (`docs/social/video/`) y sont placées : boucle (§6), arbre (§5), autres jeux (§8).
- **Illustrations manquantes à produire** : schéma « décaler ne change pas le classement » (§2), exemple A, B, C sous forme de diagramme (§1/§2), courbe « parties nécessaires » avant et après le certificat informatif (§3, dépend de L2), tableau des niveaux de preuve (§7).
- **Ordre de lecture et durée** : une section par segment de 3 à 4 minutes, environ 30 minutes au total.

## 6. Ordre proposé et cinq prochains lots

1. L1 (journaux du run 5, zéro calcul) ;
2. L7 (audits HOI4 déjà archivés, zéro calcul) ;
3. L2 (certificat informatif) ;
4. L5 (mini-jeu de niveau 2, avec exemple à la main d'abord) ;
5. L4 (exemple où le critère de rang gagne), puis restructuration du papier et storyboard. L11 (légendes avec références, zéro calcul) peut passer dès après L1.

Les lots L3, L6, L8, L9, L10 suivent selon les résultats. Après chaque lot, les cinq suivants sont rappelés.
