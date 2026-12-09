# NH1 — état du drapeau `historical` dans Athena (lecture du code, 9 déc. 2026)

`Settings.historical` (hoi/world.py:185) est lu à **deux endroits seulement** du moteur :
1. `hoi/ai.py:127` (`choose_focus`) : en mode historique, les focus d'une IA (pays ≠ joueur) sont filtrés par la condition `historical_ai` du focus ; en mode non historique ce filtre est ignoré et l'IA choisit par poids.
2. `hoi/triggers.py:106` : déclencheur `is_historical_focus_on`, lu par les scripts du jeu.
Tous les autres usages (optimise, tree_search, policy, planted, value_learner, dossier, lot1…) ne font que **transmettre ou étiqueter** le mode (chemin de fichier `historical`/`non_historical`, garde-fou de cohérence dans `policy.py:76`).

Conséquences pour le papier (§ non-historique) :
- « non historique » dans Athena = « focus de l'IA non filtrés » ; les plans stratégiques de l'IA (`ai_strategy`), les événements scriptés et les déclarations de guerre ne lisent pas le drapeau : ils se comportent comme dans le jeu (ce qui est le comportement voulu du jeu, vérifié seulement par lecture).
- Non vérifié : l'écart entre ce mode et le mode non historique du jeu sur les décisions diplomatiques ; à mesurer au niveau 3 de validation (NH2, nécessite le jeu).
- Les plans variables de l'adversaire (R4 du papier) ne sont pas encore branchés : il faut un adversaire paramétré par β (agressivité, cibles) dans `ai.py`, lot A du plan.
