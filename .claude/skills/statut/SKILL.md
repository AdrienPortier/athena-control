---
name: statut
description: Faire le point sur le projet Athena - où on en est (plan, runs en cours, derniers commits, état du papier) et les 3 à 5 prochaines choses à faire, puis attendre « ok » avant de commencer. À utiliser quand l'utilisateur dit /statut, « statut », « on en est où », « fais le point ».
---

# Statut du projet

But : en une réponse courte, dire à l'auteur où on en est et ce qui vient, sans rien lancer. Il répond « ok » (ou choisit) et alors seulement on commence.

## 1. Rassembler (lecture seule, rien ne se lance)
- `docs/PLAN.md` : le lot en cours, ses cases cochées `[x]`, en cours `[~]` et à faire `[ ]`.
- `git log --oneline -8` et `git status --short` : ce qui a été poussé, ce qui ne l'est pas encore.
- Runs en cours : les tâches de fond de la session, les processus `python` (PowerShell `Get-Process python`, avec heure de départ) et les journaux récents de `output/` (`ls -t output/*/*.log | head`). Pour un run en cours, lire sa dernière ligne de progression et estimer l'heure de fin.
- HOI4 : un `hoi4.exe` tourne-t-il ? (il doit tourner seul, de préférence la nuit).
- Papier : `python tools/paper_check.py` (nombre de pages, d'expériences, erreurs). S'il échoue, dire pourquoi en une ligne.

## 2. Répondre, en français, court
1. **Où on en est** : 4 à 6 puces. Ce qui est fini depuis le dernier point, ce qui tourne (avec heure de fin estimée), ce qui n'est pas poussé, ce qui bloque.
2. **Prochaines choses à faire** : 3 à 5 étapes numérotées, dans l'ordre où on les ferait, chacune en une ligne avec son coût (minutes, heures, une nuit de HOI4). La première est celle qu'on commencerait sur « ok ». Signaler celles qui demandent une décision de l'auteur.
3. Finir par une seule question : « Je commence par la 1 ? » (avec `wrap_up` et deux boutons : « Ok, vas-y » et « Autre chose »).

Rester factuel : un nombre cité vient d'un fichier ou d'une commande lue à l'étape 1 ; ce qui n'a pas été vérifié est dit comme tel.

## 3. Sur « ok »
Commencer l'étape 1 de la liste (et enchaîner les suivantes en autonomie, selon les règles habituelles : `update_plan`, `paper_check` avant commit, commit et push sans ligne d'attribution, PDF envoyé, HOI4 seul et la nuit). Si l'auteur nomme une autre étape, commencer par celle-là.
