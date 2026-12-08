# Revue de fin d'étape 1 (Athena, PLAN_V3)

Objectif : te laisser décider ce qui bloque la suite. Tout ce qui est « fait » est testé ; rien n'a été lancé en jeu.

## Ce qui existe
- Boucle emboîtée (recherche interne, espaces emboîtés, calibration externe) avec protocole anti-surapprentissage (jeux de graines disjoints, promotion appariée, registre de consultations du jeu de test).
- Objectif ω (pays, buts, échéance, survie) et score lisse pour l'optimiseur ; le classement final reste sur J.
- Choix déclarés, politiques à règles, recherche de structure de règles, extraction de règles depuis des parties.
- Compilateur `athena_pilot` (aucun lancement), audits A0/A1/A2 définis, suivi d'exécutions (moteur, jeu, tests).

## Mesures honnêtes
- Banc à optimum connu : la boucle atteint le pic dans 5 paysages sur 6 (≈ 5 800 évaluations) ; un CEM seul 1 sur 3 ; 8 relances 5 sur 6 pour ≈ 30 000 évaluations.
- Critère d'accord entre relances : désormais strict (équivalence prouvée). Il refuse de conclure avec 200 graines ; il en faut ≈ 1 000 (marge 0,05) ou ≈ 250 (marge 0,10).
- Sur le moteur réel, la boucle n'a produit aucune promotion (test de plomberie seulement).

## Défauts du moteur trouvés et corrigés pendant l'étape
1. Cache des sujets non invalidé : main-d'œuvre et ressources des satellites à 0.
2. Combat non reproductible : le générateur aléatoire de numba n'était pas sauvegardé. **Tout résultat de guerre antérieur est à rejouer.**
3. Ravitaillement aérien mis en cache gratuitement (sans carburant) au lieu d'être recalculé chaque jour.

## Encore ouvert
- Camions absents de la signature du cache de ravitaillement (résultat terrestre légèrement périmé).
- Aucune calibration réelle Athena↔jeu : δ (écart moteur/jeu) est inconnu tant qu'aucun audit en jeu n'a eu lieu.
- Fidélité de `athena_pilot` non mesurée en jeu.

## Décisions qui te reviennent (rien ne démarre sans elles)
1. **Valider les 6 décisions par défaut du §10** (dont : retirer l'arbre continu et l'ancien score — il est déprécié, pas supprimé).
2. **Autoriser par écrit le lancement automatique de HOI4** pour les audits (§15), avec : nombre d'instances en parallèle autorisé sur ton poste, plages horaires permises.
3. **Choisir la marge d'équivalence** de la convergence : 0,05 (≈ 1 000 graines par politique comparée) ou 0,10 (≈ 250).
