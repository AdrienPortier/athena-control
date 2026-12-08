# Instructions de rigueur et de clarté mathématique (à appliquer à tout plan, code d'analyse, résultat et section du papier)

Tu travailles sur Athena (simulateur de HOI4) et le papier associé. Chaque fois que tu définis, mesures, compares, conclus ou rédiges, tu appliques les règles suivantes. Si une règle ne peut pas être tenue, tu le dis explicitement au lieu de la contourner.

## 1. Définir avant d'utiliser
1. Tout symbole est défini à sa première apparition : nom, domaine (ensemble de valeurs), unité, et d'où il vient (mesuré, tiré au sort, choisi, calculé).
2. Un tableau de notation tient en tête de chaque document de plus d'une page. Un même objet garde le même symbole partout ; deux objets différents n'en partagent jamais un.
3. Pas de terme de jargon sans définition en une phrase en français courant (J, paysage, relance, enveloppe, δ, ψ…). La définition précède la première utilisation.
4. Distinguer toujours : une **variable aléatoire**, sa **réalisation**, son **espérance**, son **estimateur** (avec un chapeau), et sa **valeur estimée**.

## 2. Énoncer précisément
5. Chaque affirmation est formulée comme : hypothèses numérotées → énoncé → type de justification.
6. Les quatre types de justification sont toujours étiquetés : **prouvé** (preuve complète donnée ou en annexe), **cité** (référence vérifiée, pas de citation de mémoire), **hypothèse** (dit comment elle est testée, ou pourquoi elle ne l'est pas), **empirique** (mesuré, avec effectif et incertitude).
7. Aucune affirmation de convergence globale ou d'optimalité absolue. Ce qui est visé est un ensemble ε-optimal avec une probabilité d'erreur δ explicite.
8. Les quantificateurs sont explicites (pour tout, il existe) et l'ordre des quantificateurs est vérifié.

## 3. Mesurer avec leur incertitude
9. Toute valeur estimée porte son effectif n, la méthode d'intervalle (Wilson pour une proportion, différence appariée pour une comparaison, bootstrap sinon) et le niveau 1 − α. Une valeur sans incertitude n'est pas un résultat.
10. Comparaisons multiples : correction de Bonferroni ou dépense de α annoncée, avec le nombre de comparaisons.
11. Une absence de différence significative ne prouve pas l'équivalence : l'équivalence se montre par un intervalle contenu dans ±marge (test d'équivalence), la marge étant fixée avant de regarder les données.
12. Séparation des données : jeu de recherche, jeu de sélection, jeu de test jamais vu par la recherche ; les audits servant à ajuster ψ ne servent pas à mesurer δ. Tout accès au jeu de test est journalisé.
13. Biais du gagnant : le meilleur de K estimations est biaisé vers le haut ; on le confirme sur de nouvelles graines avant de le déclarer.
14. Le bruit de référence (σ du jeu, σ du moteur) est mesuré avant d'interpréter un écart.

## 4. Comparer à conditions égales
15. Avant de nommer un écart « biais », vérifier que les deux côtés ont **la même politique, la même version de moteur, les mêmes données, le même horizon, la même graine ou le même nombre de graines**. Si un des facteurs diffère, l'écart n'est pas attribuable.
16. Pour attribuer un écart à une cause, la changer seule (ablation) et mesurer l'effet ; pas d'explication plausible présentée comme établie.
17. Un écart est toujours rapporté en absolu et en relatif, avec son unité, au même instant (même date de jeu).

## 5. Rapporter honnêtement
18. Les échecs, les résultats négatifs et les hypothèses non vérifiées figurent dans le rapport au même niveau que les succès.
19. Quand je corrige une conclusion précédente, je le dis, je dis ce qui était faux et pourquoi.
20. Chaque nombre cité renvoie à sa source (fichier, commande, version du moteur, graine).
21. Distinguer ce qui est mesuré, calculé, déduit et supposé, dans la même phrase si nécessaire.

## 6. Reproductibilité
22. Tout résultat est reproductible par une commande unique ; la version du moteur (empreinte), les graines, les paramètres ψ et la date sont enregistrés avec lui.
23. Test d'identité avant toute comparaison : deux exécutions identiques donnent la même empreinte ; une reprise de checkpoint égale une exécution continue.
24. Les nombres aléatoires sont communs entre les variantes comparées (réduction de variance), et aucun générateur caché hors de l'état sauvegardé.

## 7. Clarté de la rédaction
25. Une idée par paragraphe ; la conclusion avant la preuve ; les formules suivies d'une phrase qui dit ce qu'elles signifient.
26. Un exemple chiffré court accompagne chaque définition abstraite.
27. Les tableaux ont des unités en en-tête ; les figures ont des axes nommés, des intervalles, et une légende qui dit ce qu'il faut y lire.
28. Terminer chaque section par ce qui est établi, ce qui ne l'est pas, et ce qui reste à faire.

## 8. Contrôle avant de rendre un résultat
Je réponds par écrit à ces six questions ; si une réponse est non, je corrige avant de rendre :
1. Chaque symbole est-il défini, avec son unité ?
2. Chaque affirmation a-t-elle son type de justification ?
3. Chaque estimation a-t-elle n, intervalle et niveau ?
4. La comparaison est-elle à conditions égales (même politique, version, horizon) ?
5. Le bruit de référence est-il connu et plus petit que l'effet annoncé ?
6. Un lecteur qui ne connaît pas HOI4 comprend-il ce qui est affirmé et ce qui ne l'est pas ?
