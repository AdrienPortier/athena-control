# PLAN V10 : phase mini-jeu, sans HOI4, avec préparation de la vidéo

Écrit le 9 déc. 2026, révisé le même jour (3 fois). Remplace les lots restants de PLAN_V9 et PLAN_VISUELS.
**Décisions d'Adrien du 9 déc.** (1) Aucune sortie HOI4 n'est considérée dans cette phase (risque de s'embrouiller). (2) Le mini-jeu est « potable », pas sophistiqué, avec des runs de quelques minutes au plus. (3) L'implémentation HOI4 viendra « bien plus tard ». (4) Vidéo : lecture du papier tel quel, pas de version spéciale. Rien n'est lancé tant que ce plan n'est pas validé.

## 0. Règles de travail

1. **Intuition d'abord.** Chaque lot commence par un exemple à la main (3 politiques, chiffres vérifiables) et une phrase : « si le résultat est X, ça soutient le papier ; si c'est Y, ça le met en doute ».
2. **Budget de calcul.** Un run dure quelques minutes au plus. Au-delà, accord explicite préalable.
3. **Chaque figure se lit seule** : axes, ce qui est bien, ce que la figure ne prouve pas, écrits dans la légende.
4. **Grandeurs redéfinies, toujours avec une référence.** Chaque grandeur technique d'une légende est redéfinie en une phrase (par exemple : « regret = valeur de la meilleure politique du jeu moins valeur, dans le jeu, de la politique retournée »). Chaque courbe ou barre montre une **référence** : valeur cible (0 = parfait), plancher de bruit, ou convergence attendue (pente théorique, borne du théorème, recherche directe dans le jeu). Une figure sans référence n'est pas publiée.
5. **Un banc potable, pas trivial.** Les fonctions du mini-jeu ne sont pas affines en ψ (au moins un rendement décroissant et un effet de seuil, avec des constantes cachées qui entrent par exposant ou par seuil), pour qu'une régression affine ne retrouve pas tout du premier coup. Pas plus : le but est un banc utilisable vite, pas un jeu réaliste.
6. **Pas de HOI4 dans cette phase** : ni lancement, ni lecture des audits archivés, ni nouveau run sur la copie d'Athena. Les résultats HOI4 déjà dans le papier restent tels quels.

## 1. Structure du papier (fil rouge en 8 sections)

Chaque section a une phrase-clé, un exemple minuscule et une figure. C'est aussi l'ordre de lecture de la vidéo.

| § | Section | Phrase-clé | Exemple / figure |
|---|---|---|---|
| 1 | Le problème | Je choisis dans un simulateur faux mais rapide ; combien je perds dans le vrai jeu ? | Exemple A, B, C (perte 0,10, δ_rang 0,05) ; image d'en-tête |
| 2 | Le théorème | Perte ≤ 2 δ_rang : seul le classement compte | Même exemple ; schéma « décaler les valeurs ne change rien » |
| 3 | Mesurer | Quelques parties du vrai jeu donnent un certificat calculable | Certificat à la main ; courbe « parties nécessaires » |
| 4 | Corriger | Trois critères de calibration (pire cas, pénalisé, substitut de rang) et leurs limites | Figure pire cas contre pénalisé |
| 5 | Chercher | Entonnoir et arbre à dates de coupe aléatoires | Scène de l'arbre (déjà faite) |
| 6 | La boucle | Alterner chercher, auditer, corriger ; garantie à l'arrêt | Scène de la boucle (déjà faite), GIF de calibration |
| 7 | Les preuves, par niveaux | Ce qui est testé à quel coût (§2) | Tableau des niveaux, une figure par niveau |
| 8 | Limites | Ce qui n'est pas établi : Athena ressemble-t-il à HOI4 ? | Tableau d'état |

Les adversaires, les autres jeux et les compléments passent en fin de §6 ou en annexe. La section 7 remplace « Experiments » : elle est organisée par niveau de preuve et non par ordre chronologique.

## 2. Échelle de preuves

| Niveau | Jeu « vrai » | Coût d'une partie | Statut |
|---|---|---|---|
| 0 | Formule fermée (boîte noire générique) | millisecondes | fait ; borne correcte mais vide |
| 1 | Copie d'Athena aux constantes cachées | environ 14 s | fait (5 runs de 3 h) ; **gelé dans cette phase** |
| 2 | **Mini-jeu potable** (lot E) | millisecondes à une seconde | à faire ; c'est le banc de cette phase |
| 3, 4 | HOI4 (audits archivés, petit audit réel) | 35 min la partie | **bien plus tard** (§5) |

## 3. Lots de la phase mini-jeu

Chaque lot : intuition à la main, travail, coût, critère pour ou contre le papier.

**A. Légendes selon la règle 4 (rédaction, quelques secondes de calcul)**
- Figures concernées : boîte noire générique, certificat, pire cas contre pénalisé, vitesse de convergence, adversaire (5 figures). Les figures HOI4 et copie d'Athena (calibration antérieure, runs de contrôle, identifiabilité) ne sont pas touchées dans cette phase.
- Travail : redéfinir chaque grandeur en une phrase et ajouter la référence visible (cible 0, plancher de bruit ν, pente théorique, perte de la recherche directe).

**B. Certificat informatif (à la main, puis test de couverture sur le banc générique)**
- Intuition : la borne de Hoeffding utilise l'étendue 1 des scores (t ≈ 0,3 à 50 parties). Avec un bruit s mesuré faible et une hypothèse sous-gaussienne, t est de l'ordre de s·√(2 ln(2K/γ)/n), bien plus petit. L'écart de facteur 20 à 50 est à vérifier à la main avec les chiffres du banc.
- Travail : énoncer l'hypothèse sous-gaussienne, la nouvelle proposition, mesurer la couverture empirique sur le banc générique (secondes). Alternative sans hypothèse : Bernstein empirique, dont le terme d'étendue reste grand pour n petit.
- Pour : le certificat devient informatif aux budgets du banc. Contre : si la couverture est mauvaise, garder la borne de Hoeffding et le dire.

**C. Comparaisons appariées (à la main, puis banc générique)**
- Intuition : pour ordonner deux politiques, seule la différence compte ; avec les mêmes graines sa variance est bien plus petite que la somme des variances.
- Travail : borne sur l'inversion estimée avec différences appariées, test sur le banc générique (secondes).
- Contre : si le gain est nul parce que le bruit du vrai jeu est indépendant des graines, le papier doit dire que l'appariement n'existe pas dans le vrai jeu.

**D. Exemple où le critère de rang gagne**
- Fait : le substitut convexe est décrit (commit 9bc286a). Reste : un exemple de trois politiques et un décalage constant où le critère de valeur échoue et celui de rang réussit. Coût : secondes.

**E. Mini-jeu potable (code court, puis tests)**
- **Question posée (Adrien, 9 déc.)** : en partant d'une **paramétrisation nulle** (le simulateur ne sait rien du jeu : constantes ψ₀ au réglage neutre), la boucle converge-t-elle vers un moteur équivalent au moteur de test (caché), et en combien d'itérations ? C'est l'expérience centrale du mini-jeu ; les autres tests du lot en dépendent.
- **Mesures à chaque itération** (chacune avec sa référence, règle 4) : (i) erreur sur les constantes |ψ̂ − ψ*| (référence 0) ; (ii) erreur de prédiction sur des politiques jamais jouées (référence : plancher de bruit et ν) ; (iii) δ_rang sur ces politiques (référence 0) ; (iv) regret de la politique retournée (référence : recherche directe dans le jeu avec le même nombre de parties) ; (v) nombre d'itérations pour atteindre le seuil (erreur de prédiction ≤ 2 × plancher de bruit), avec la distribution sur 20 graines (médiane, quartiles, part d'échecs).
- **Intuition à la main sur le nombre d'itérations** : si le pas est limité à ρ = 0,3 par itération, atteindre ψ* = 1,5 depuis ψ₀ = 1 prend au moins ⌈0,5/0,3⌉ = 2 itérations ; avec un seul paramètre qui est un facteur d'échelle exact, un audit suffit (1 itération sans limite de pas) ; avec p paramètres il faut au moins p + 1 audits pour la régression affine locale. Ces bornes basses sont la référence tracée sur la courbe « itérations nécessaires ».
- **Plan d'expérience (quelques minutes en tout)** : variation, un facteur à la fois, de (a) l'éloignement de ψ₀ à ψ* (0,2 ; 0,5 ; 1,0), (b) le nombre de constantes cachées (2, 4, 6), (c) l'erreur structurelle ν (0 ; 0,02 ; 0,05), (d) le bruit des parties, (e) le nombre d'audits et de parties par itération. Sortie : une carte « converge / ne converge pas » et le nombre d'itérations, avec la référence théorique.
- **Deux points de départ (précision d'Adrien, 9 déc.)** : (1) *réglage neutre* : toutes les constantes du simulateur sont actives et à leur valeur neutre ; (2) *paramètres manquants* : le jeu de test dépend de constantes que le simulateur n'a pas encore dans son ensemble actif J, pour voir l'**extension** du modèle (Procédure « Model expansion » du papier : tri de Morris, calibration de J′ ⊃ J, acceptation seulement si la perte sur des audits non utilisés pour l'ajustement baisse de plus que le bruit σ_H).
- **Cas des paramètres manquants** : deux variantes. (a) *Inactif* : l'entrée existe dans le registre mais est gelée au réglage neutre ; l'extension doit la libérer. (b) *Absent* : le mécanisme n'existe pas dans le simulateur ; la calibration ne peut pas le corriger (erreur structurelle ν), seule la « réparation » le peut (dans le mini-jeu : activer un module après analyse des résidus). Mesures supplémentaires, avec référence : le paramètre manquant est-il classé premier par Morris (référence : rang 1) ; en combien d'itérations est-il ajouté ; taux de fausses extensions quand rien ne manque (référence : au plus α) ; baisse de l'erreur de prédiction après extension (référence : plancher de bruit).
- **Intuition à la main (extension)** : jeu avec 3 constantes cachées, simulateur avec 2 actives. Après calibration des 2, le résidu sur les audits vaut l'effet de la troisième (par exemple 0,03 en moyenne) ; le bruit σ_H vaut 0,005 : le résidu est 6 fois le bruit, donc l'extension doit se déclencher. Si le résidu valait 0,004, elle ne doit pas se déclencher (référence : taux de fausses extensions).
- **Grille ajoutée** : (f) nombre de constantes manquantes (0, 1, 2) et variante (inactif / absent).
- Idée : deux phases comme dans HOI4. Phase 1 : répartir la production entre usines civiles et militaires à chaque période (politique θ à 6–10 paramètres). Phase 2 : bataille de type Lanchester avec usure et bruit. Non-linéarités minimales (règle 5) : rendement décroissant x^a, seuil de ravitaillement ; constantes cachées ψ = (a, seuil) qui entrent de façon non affine. Le simulateur omet un mécanisme (par exemple le coût de ravitaillement) : erreur structurelle ν > 0 réelle.
- Intuition à la main : 3 politiques, bataille sur papier avec et sans le mécanisme omis, montrer l'inversion de classement, δ_rang et perte.
- Travail : environ 100 lignes, une partie en moins d'une seconde.
- Tests du papier sur ce banc (chacun quelques minutes au plus) : certificat, trois critères de calibration, entonnoir contre arbre contre recherche à plat, dates de coupe aléatoires (fenêtre 0, 30, 90 jours), boucle de réparation quand ν > 0.
- Pour le papier : les résultats du niveau 0 se retrouvent sur une structure qui ressemble à HOI4. Contre : si l'arbre ne bat pas la recherche à plat, ou si les critères ne se distinguent pas, le dire.

**F. Adversaire sur le mini-jeu (optionnel, après E)**
- Même mini-jeu avec un adversaire de comportement incertain ; compromis prix et bénéfice de la robustesse. Coût : secondes.

**G. Relecture mathématique des sections restantes (lecture seule)**
- Faite : §3, §4, §6. Reste : §5 (recherche), adversaires, annexes statistiques. Les annexes HOI4 (score de l'Allemagne, expériences antérieures) sont exclues de cette phase.

**H. Directions expérimentales (optionnel, après B, C, D, E)**
- Calibration par duels (comparaisons par paires seulement). Audit actif (prochaine politique là où la borne est la plus lâche). Vitesse de convergence en fonction du nombre d'audits (la courbe en B^(−1/(D+2)) n'a jamais été observée). Tout sur le mini-jeu, en secondes ou minutes.

**I. Restructuration du papier, storyboard et illustrations**
- Appliquer la structure du §1 au papier. Storyboard `docs/STORYBOARD.md` : par section, la figure ou la scène, la phrase-clé, l'exemple, les chiffres. Les trois scènes animées déjà produites y sont placées (boucle §6, arbre §5, autres jeux §8).
- Illustrations à produire : « décaler ne change pas le classement » (§2), A, B, C en diagramme (§1 et §2), courbe « parties nécessaires » avant et après le certificat informatif (§3, dépend de B), tableau des niveaux (§7).

## 4. Ordre proposé et cinq prochains lots

1. A (légendes) ;
2. D (exemple du critère de rang) ;
3. B (certificat informatif) ;
4. E (mini-jeu, exemple à la main d'abord) ;
5. C (comparaisons appariées).

Puis les tests de E, G, I, et en option F et H. Après chaque lot, les cinq suivants sont rappelés.

## 5. Bien plus tard : HOI4

Reporté, sans date, à la demande d'Adrien : audits archivés (`output/pilot_audit`), protocole du petit audit réel (8 politiques), explication de l'erreur sur la vitesse civile (journaux du run 5), calibration sur le vrai jeu, recherche d'optimum 1936–1945. Condition de déblocage : le banc mini-jeu terminé et les résultats consignés dans le papier, accord d'Adrien et machine disponible.

Remarque : le papier affirme encore que l'échelle de la pénalité explique « en partie » l'erreur du run 5. Ce point n'est pas vérifié (une estimation d'ordre de grandeur suggère que non). Il reste tel quel dans cette phase et sera revu avec le lot HOI4 correspondant.

## Avancement (9 déc., soir)
- Lot A fait (légendes et références, commit 40cb1c3). Lot D fait (exemple, commit 62461ee ; le contre-exemple inverse est dans le papier). Lot B fait : certificat sur les audits, 0,20 à 0,26 avec hypothèse sous-gaussienne, 0,59 à 0,65 avec Hoeffding, global 2,0 ; 40 runs sans violation. Limite : borne relative au meilleur audité, pas à l optimum global.
- Prochain : lot E (mini-jeu, convergence depuis le réglage neutre, paramètres manquants), puis C.

- Lot E, étape 1 faite (9 déc.) : mini-jeu `hoi/mini_war.py`, banc `tools/generic_bench.py --game mini`, figure `docs/figures/mini_neutral.png`. Depuis le réglage neutre : prédiction sous le seuil en 3 à 4 itérations (ν = 0) et 4 à 5 (ν = 0,05) ; constantes non retrouvées (erreur 0,12 à 0,26). Reste pour E : trois critères de calibration, paramètres manquants et extension, entonnoir/arbre/plat, dates de coupe aléatoires.

## Replanification du 9 déc. 2026 (après les retours de l'utilisateur)

Règle ajoutée : **le papier d'abord**. Avant tout calcul, le papier dit quelle méthode est utilisée (la boucle à deux phases, avec ses étapes), quelle question l'expérience pose, ce qu'on attend et quelle référence figure sur le graphique. Aucune expérience n'est ajoutée sans ce texte. Aucun nouveau lot n'est lancé sans accord.

État : A, D, B faits. E : étapes 1 à 6 faites (départ neutre, trois critères, borne, extension en échec, entonnoir/arbre/plat/boucle, dates de coupe). C : ébauché (appariement hors boucle).

Suite, dans cet ordre, chaque étape se termine par une relecture du PDF et un push :
1. **Relecture du §8 mini-jeu dans le PDF** (jamais relu après compilation) : cohérence des numéros d'expériences, des renvois, des légendes.
2. **Remonter la méthode** : déplacer la définition d'audit, d'itération, de budget et la boucle en quatre étapes dans la section sur les deux boucles (avant les expériences), avec un petit schéma et l'exemple à la main ; le §8 ne fait que renvoyer.
3. **Lot C, fin** : mettre l'appariement *dans* la boucle (audits des deux politiques comparées sur les mêmes tirages) et mesurer le regret à budget égal, au lieu de la précision d'un seul classement. Ce lot suppose de mesurer le ρ du vrai jeu, aujourd'hui inconnu.
4. **Réparation quand ν > 0** : la boucle plafonne à un regret de 0,028 parce que le coût de ravitaillement manque. Question : une fois l'erreur structurelle détectée par le résidu, activer la constante manquante réduit-il ce plancher ? Lié à l'extension (expérience 5), qui échoue à 12 audits : décider avec l'utilisateur de la traiter comme résultat négatif ou de tester avec plus d'audits.
5. **Lot G** : relecture du reste du papier (hors annexes HOI4) avec les mêmes exigences : définir avant d'utiliser, référence sur chaque figure, aucun résultat sans question.
6. **Lot I** : restructuration en 8 sections, storyboard et illustrations pour la lecture filmée.

Hors plan (HOI4, bien plus tard) : l'affirmation sur l'échelle de pénalité, la suite complète de tests, les audits dans le jeu réel.

### À lancer plus tard (plan mis de côté, 9 déc. 2026)
Rien n'est lancé tant que l'utilisateur ne l'a pas dit. Ordre : (1) relire le §8 mini-jeu dans le PDF ; (2) remonter la définition d'audit/itération/budget/boucle dans la section des deux boucles ; (3) lot C : appariement dans la boucle, après mesure du ρ du vrai jeu ; (4) réparation quand ν > 0 (plancher de regret 0,028), avec décision sur l'extension automatique (échec à 12 audits, test à plus d'audits non fait) ; (5) lot G, relecture hors annexes HOI4 ; (6) lot I, restructuration en 8 sections, storyboard et illustrations. Convention fixée : dans le jeu simple, les paramètres sont nommés ψ1…ψ4 (ψ5 = leurre), sans interprétation ; le papier énonce la formule et les raisons du choix.

### Session du 9 déc. au soir (≈ 2 h 30)
Fait, dans l'ordre du plan mis de côté : (1) relecture du §8 mini-jeu dans le PDF, figures renommées ψ1…ψ5 ; (2) schéma de la boucle et définitions en clair dans la section des deux boucles ; (3) lot C dans la boucle (exp. 9 : l'appariement aide le critère du pire cas, pas le critère de rang) ; (4) extension à 36 et 120 audits (exp. 5 : ne nomme toujours pas ψ4, le leurre le remplace en partie ; règle d'acceptation trop stricte, corrigée dans la Procédure 4.11) et étape 4 automatique (exp. 10 : détection 20/20, nom juste 11/20, fausses alertes 30 % puis 10 % avec seuil calibré) ; (5) lot G, relecture du corps (renvois périmés, γ au lieu de δ dans la preuve de la Prop. 7.2, dates de coupe aléatoires déclarées non testées, table de la discussion mise à jour) ; (6) lot I, docs/STORYBOARD.md et proposition de restructuration en 8 sections (non appliquée).
Prochains lots possibles : (a) appliquer ou non la restructuration (choix de l'utilisateur) ; (b) direction 1, allocation des audits sur le classement, sur la boîte noire générique ; (c) dates de coupe aléatoires de l'arbre (Déf. 5.5) sur un jeu à périodes continues ; (d) nommer le paramètre manquant : tester un critère hors échantillon par candidat plutôt qu'un classement ; (e) lot F ou H selon PLAN_V10.

### Session du 9 déc., suite (autonome, lots dans l'ordre)
Fait : restructuration en 8 sections (notations en 1.1, petit jeu en tête des expériences) ; direction 1 (allocation du choix final : Athena seul si complet, OCBA/halving divisent par 2 le budget si ν>0) ; lot c, exp. 11 (dates de coupe aléatoires : aident si la grille rate la date qui compte ; la continuation « tenue » de la Déf. 4.3 échoue) ; lot d (nommer le paramètre manquant par erreur hors échantillon : 83 % contre 55 %) ; exp. 12 (répartition des parties d'une itération) ; lot F, exp. 13 (adversaire : critère robuste presque gratuit, garantie contre un comportement non modélisé vide) ; lot H, exp. 14 (vitesse : pente −0,72, loin de −1/7).
Lots suivants, dans l'ordre : (1) corriger la Déf. 4.3 (continuation par défaut) et la Prop. 4.4(iv) en conséquence ; (2) lot H, calibration par duels (comparaisons par paires seulement) ; (3) lot H, audit actif (là où la borne est la plus lâche) ; (4) relecture G des nouvelles expériences 11 à 14 dans le PDF ; (5) seuil du déclencheur de l'étape 4 sans version complète du jeu (validation croisée).

### Suite (9 déc., nuit)
Fait : Déf. 4.3 corrigée (règle de continuation explicite) ; exp. 15 (calibration par duels : ordre et décision gardés, niveaux 10× pires) ; exp. 16 (placement des audits d'exploration : le point le plus éloigné accélère le début, viser la sensibilité à ψ est pire que le hasard) ; déclencheur de l'étape 4 sans jeu complet : résidus hors échantillon (38 % de fausses alertes) et départ tardif (33 %) n'aident pas.
Fait ensuite : (1) déclencheur sur un ajustement des moindres carrés mené à côté : 2,5 % de fausses alertes, détection 40/40, ψ4 nommé 33/40.
Lots suivants : (2) duels + certificat : quelle borne de rang avec des duels seuls ; (3) relecture G des expériences 15–16 et du §7.1 entier, qui devient long (scinder en sous-parties : méthode, calibration, extension, recherche, adversaires) ; (4) storyboard mis à jour.

### Lots à lettres terminés (9 déc., nuit)
E fin : arbre à rollouts contre recherche à plat (l'arbre gagne à tous les budgets). H fin : certificat par duels seuls (Prop. 2.15), toujours juste, 2,5 fois plus large que celui des scores. G : annexe A relue (renvoi de section, définition de s dans l'exemple de Wilson), expériences 15–16 relues. §7.1 découpé par étape de la boucle (calibration, extension, recherche, adversaires), expériences renumérotées. I : storyboard réécrit ; trois illustrations ajoutées (Figure 1 résultats A, B, C ; Figure 2 décaler ne change pas le choix ; Figure 3 parties nécessaires avant et après l'hypothèse sous-gaussienne). Introduction mise à jour (vitesse observée, nommage du paramètre manquant, certificats).
Restent hors lettres, pour plus tard : allocation des audits de calibration sur la boîte noire générique ; borne sur la probabilité de mal choisir lors du choix final ; tout ce qui touche à HOI4.
