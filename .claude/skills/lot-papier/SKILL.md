---
name: lot-papier
description: Faire le prochain lot du papier Athena (docs/PLAN.md) de bout en bout - lire les règles et la spec, faire le lot, vérifier, relire, compiler, envoyer le PDF, pousser. À utiliser quand l'utilisateur dit /lot-papier, "fais le lot suivant", "continue le papier", ou nomme un lot du plan.
---

# Faire un lot du papier

L'utilisateur ne doit pas avoir à re-préciser les règles ni à redemander un plan. Tout est dans le dépôt.

## 1. Lire avant d'écrire
- `docs/CLAUDE.md` : les règles d'écriture, les notations réservées, le vocabulaire imposé.
- `docs/SPEC_PAPIER.md` : la thèse, les résultats, la structure, et le fichier de chaque section.
- `docs/PLAN.md` : prendre le **premier lot non coché**, ou celui que l'utilisateur a nommé dans `$ARGUMENTS`.
- `docs/RELECTURE.md` : la grille de relecture.

Ne lire que les fichiers `docs/sections/NN_*.tex` que le lot touche.

## 2. Montrer le lot
Afficher la liste des tâches du lot (`update_plan`), une étape par case du lot. Ne pas demander de plan à l'utilisateur : le lot **est** le plan. Ne s'arrêter pour une question que devant un choix majeur, que la spec ne tranche pas.

## 3. Faire le lot
- Les runs longs se lancent en arrière-plan avec une estimation de la durée ; les graphes s'envoient dès qu'ils existent.
- Chaque nombre cité vient d'un run dans `output/`. S'il peut être lu dans un JSON, il passe par `tools/paper_numbers.py` et une macro `\numXxx`.
- Chaque nouvelle expérience suit le format de `docs/CLAUDE.md` et a sa ligne dans `tab:explist`. Son attente s'écrit **avant** de lancer le run.
- Si la structure ou une notation change, mettre d'abord à jour `SPEC_PAPIER.md`.
- On itère sur la base existante, on ne refait pas le papier (`docs/CLAUDE.md`, « On itère ») : une refonte (table des matières changée, sections ou énoncés retirés) se propose d'abord à l'utilisateur, avec la table des matières avant et après.

## 4. Vérifier
```
python tools/paper_check.py
```
Il faut zéro erreur ; les avertissements se lisent un par un. Puis rendre 2 ou 3 pages touchées en PNG (`pdftoppm -r 70 -png -f N -l N docs/paper_outline.pdf <scratchpad>/pg`) et les regarder.

## 5. Relire
Relire ce que le lot a changé avec la grille de `RELECTURE.md` :
- structure ;
- notions introduites avant usage ;
- notations ;
- redites ;
- accord entre la théorie et les expériences.

Corriger ce qui est trouvé. Noter dans `RELECTURE.md` ce qui reste ouvert.

## 6. Clore
- Cocher le lot dans `PLAN.md`, en une ligne qui dit ce qui a été fait.
- Commit et push **sans** ligne Co-Authored-By ni Generated-with. Le hook `.githooks/pre-commit` relance les vérifications rapides.
- Envoyer le PDF (`SendUserFile`).
- Récapituler : ce qui a changé, ce qui n'a pas été vérifié, et le prochain lot.
