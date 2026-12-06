# Lot 0 : le socle

## Livré
- `hoi/` : un monde commun à tous les pays (états, pays, factions, guerres, tension), construit en exécutant les
  fichiers d'histoire avec un interpréteur général de script.
- `INPUTS.md` : ce qu'un joueur allemand peut commander, et où le jeu écrit ce qui l'autorise.
- `INTERPRETEUR.md` : ce qui est interprété ou non, nom par nom.
- Journal d'actions : date, pays, domaine, action, détail, cause, origine.

## Critères d'acceptation
| Critère | Résultat |
|---|---|
| Totaux égaux aux fichiers | états, population, emplacements et trois types d'usines égaux pour **tous les pays** à un lecteur indépendant (`tests/test_lot0.py`) |
| Toute condition ou effet non interprété est listé | oui, dans `INTERPRETEUR.md` : environ 98 % des usages de conditions sont interprétés ; pour les effets, 67 % interprétés, 24 % d'affichage seul, le reste attribué à un lot ou listé |

Les parts ci-dessus datent du 5 décembre 2026 ; `INTERPRETEUR.md` fait foi.

## Trouvé en chemin
- L'ancien lecteur (`gamedata.py`) ignorait les `IF` en majuscules : le Congo belge restait belge. Corrigé.
- Les interdictions diplomatiques sont en partie dans `common/ideologies` (qui peut justifier, garantir, envoyer des
  volontaires) et dans `common/factions/rules` (adhésion, guerre, appel). Relevées dans `INPUTS.md` ; les règles
  de faction **ne sont pas encore appliquées** par le simulateur.

## Pas vérifié
- Aucune comparaison avec le jeu lancé. « Interprété » veut dire traduit, d'après la documentation livrée avec le
  jeu et les fichiers.
- Les 572 décisions listées pour l'Allemagne ne sont filtrées que par `allowed`.
