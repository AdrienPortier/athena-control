---
name: statut
description: Faire le point sur le projet Athena - où on en est (plan, runs en cours, derniers commits, état du papier) et les 3 à 5 prochaines choses à faire, puis attendre « ok » (une étape) ou « grosse fournée » (plusieurs étapes enchaînées, avec un compte rendu à relire) avant de commencer. À utiliser quand l'utilisateur dit /statut, « statut », « on en est où », « fais le point ».
---

# Statut du projet

But : en une réponse courte, dire à l'auteur où on en est et ce qui vient, sans rien lancer. Il répond « ok » (ou choisit) et alors seulement on commence.

## 1. Rassembler (lecture seule, rien ne se lance)
- `docs/PROCHAINE_SESSION.md` s'il existe : le résumé laissé à la fin de la dernière session (choix en attente, implémentation future).
- `docs/PLAN.md` : le lot en cours, ses cases cochées `[x]`, en cours `[~]` et à faire `[ ]`.
- `git log --oneline -8` et `git status --short` : ce qui a été poussé, ce qui ne l'est pas encore.
- Runs en cours : les tâches de fond de la session, les processus `python` (PowerShell `Get-Process python`, avec heure de départ) et les journaux récents de `output/` (`ls -t output/*/*.log | head`). Pour un run en cours, lire sa dernière ligne de progression et estimer l'heure de fin.
- HOI4 : un `hoi4.exe` tourne-t-il ? (il doit tourner seul, de préférence la nuit).
- Papier : `python tools/paper_check.py` (nombre de pages, d'expériences, erreurs). S'il échoue, dire pourquoi en une ligne.

## 2. Répondre, en français, court
1. **Où on en est** : 4 à 6 puces. Ce qui est fini depuis le dernier point, ce qui tourne (avec heure de fin estimée), ce qui n'est pas poussé, ce qui bloque.
2. **Prochaines choses à faire** : 3 à 5 étapes numérotées, dans l'ordre où on les ferait, chacune en une ligne avec son coût (minutes, heures, une nuit de HOI4). La première est celle qu'on commencerait sur « ok ». Signaler celles qui demandent une décision de l'auteur.
3. **Grosse fournée proposée** : une ligne qui dit quelles étapes de la liste la fournée enchaînerait (en général toutes, plus ce qui en découle), sa durée totale estimée et l'heure de fin, et ce que l'auteur trouvera en revenant.
4. Finir par une seule question : « Je commence par la 1, ou je lance la grosse fournée ? » (avec `wrap_up` et deux boutons : « Ok, la 1 » et « Grosse fournée » ; pour autre chose, l'auteur répond librement).

Rester factuel : un nombre cité vient d'un fichier ou d'une commande lue à l'étape 1 ; ce qui n'a pas été vérifié est dit comme tel.

## 3. Sur « ok » (une étape)
Commencer l'étape 1 de la liste (et enchaîner les suivantes en autonomie, selon les règles habituelles : `update_plan`, `paper_check` avant commit, commit et push sans ligne d'attribution, PDF envoyé, HOI4 seul et la nuit). Si l'auteur nomme une autre étape, commencer par celle-là.

## 4. Sur « grosse fournée » (plusieurs étapes, en autonomie)
Une fournée n'est pas un lot : c'est une session de travail longue et cohérente, faite pour que l'auteur revienne avec des choses à lire, à voir et à trancher.
- **Choisir un ensemble cohérent** : les étapes de la liste qui vont ensemble (un même fil, par exemple « comparer les méthodes puis fixer celle de la boucle puis la passer sur le moteur répliqué »), dans l'ordre où l'une nourrit l'autre. Ne pas mélanger des fils sans lien. Les runs longs se lancent tôt, en arrière-plan, et les étapes d'écriture se font pendant qu'ils tournent. HOI4 seulement s'il peut tourner seul (la nuit), jamais en même temps qu'un autre run.
- **Avancer sans demander** : ne s'arrêter que pour un choix majeur que le plan ne tranche pas ; sinon décider, et noter la décision et sa raison.
- **Commit et push à chaque étape finie** (sans ligne d'attribution, `paper_check` à 0 erreur), pour que l'état soit toujours propre si la fournée s'interrompt.
- **Compte rendu à la fin**, dans `docs/fournees/AAAA-MM-JJ_HHhMM.md` (créer le dossier au besoin) et dans le message final :
  1. *Ce qui a été fait*, étape par étape, avec les commits ;
  2. *Ce qu'il faut regarder* : les figures (envoyées avec `SendUserFile` au fil de l'eau, et la liste ici), les pages du PDF qui ont changé, les nombres nouveaux ;
  3. *Ce qui a surpris* : les prédictions fausses, les échecs, ce qui a été abandonné et pourquoi ;
  4. *Les décisions prises* en autonomie, et *celles qui attendent l'auteur* ;
  5. *La suite proposée*.
- Envoyer le PDF à la fin. Cocher le plan (`docs/PLAN.md`) au fur et à mesure.
