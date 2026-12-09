# Bilan des figures du papier : ce qu'elles montrent, ce qu'elles ne montrent pas

Écrit le 9 déc. 2026 à partir des légendes du papier (`paper_outline.tex`), sans lancer aucune simulation.
Question posée à chaque figure : sur quoi porte-t-elle (jeu inventé ou HOI4), et que prouve-t-elle pour l'idée centrale ?

**Idée centrale du papier.** On cherche la stratégie dans un simulateur rapide (Athena), faux. Perte de la stratégie choisie ≤ 2 × δ_rang, où δ_rang est le désordre de classement entre Athena et le jeu. On mesure ce désordre avec quelques parties du vrai jeu, on corrige les constantes d'Athena, on recommence.

**Exemple à la main.** Valeurs jeu A, B, C = 0,70 ; 0,60 ; 0,30. Valeurs Athena = 0,50 ; 0,55 ; 0,10. Athena choisit B, perte 0,10. δ_rang = 0,05. Borne 2 × 0,05 = 0,10, atteinte.

| Figure | Porte sur | Montre | Ne montre pas |
|---|---|---|---|
| `fig:calib` (erreur d'Athena sur HOI4, campagnes antérieures) | HOI4 réel | L'erreur d'Athena sur l'Allemagne est 0,305 en temps de paix (plancher de bruit 0,258) et 0,70–0,74 sur la campagne 1936–1942. | Rien sur la méthode du papier : ce sont des mesures d'avant. Athena reste loin du vrai jeu sur une campagne complète. |
| `fig:generic` (convergence sur boîte noire en formule) | Jeu inventé | Sans erreur de modèle (ν = 0), l'erreur de prédiction tombe et le regret est proche de celui d'une recherche directe dans la boîte noire. | Que ça marche sur HOI4. La boîte noire est une formule dont Athena est une copie déformée. |
| `fig:cert` (borne garantie contre perte observée) | Jeu inventé | La borne n'est jamais violée. | La borne vaut 1,5–1,7 pour une étendue de scores de 1 : elle est vide à ces budgets. La perte réelle est de 0 à 0,03. |
| `fig:r2a` (pire cas contre pénalisé) | Jeu inventé | Le critère pénalisé prédit mieux (environ ×2) et a un regret égal ou meilleur. | Rien sur HOI4. |
| `fig:r2b` (plus de données, meilleur simulateur ?) | Jeu inventé | L'erreur plafonne après environ 1 500 parties, à 1,5–1,8 fois ν. | Le taux théorique en B^(−1/(D+2)) n'est pas observé. |
| `fig:r5` (cinq calibrations sur le « jeu de contrôle ») | Copie d'Athena avec deux constantes cachées | La prédiction sur 10 politiques jamais jouées s'améliore d'un facteur 3 à 5,7. | Les constantes ne sont pas retrouvées : la vitesse civile reste à 0,085–0,13 de la vérité avec la pénalité, 0,010 sans. |
| `fig:identif` (la vitesse civile est-elle détectable ?) | Même jeu de contrôle | La vitesse civile fait varier le score de 0,005 à 0,012, soit 4 à 9 fois le bruit : le signal existe. | Pourquoi l'estimation échoue malgré ce signal. |
| `fig:advfig` (adversaire incertain) | Jeu inventé | Une politique robuste perd 0,10 face à l'adversaire historique et gagne 0,22 dans la plage modélisée. | Aucune garantie hors de la plage modélisée. |

## Verdict sur le fond

1. **Correct** : le théorème de la perte, vérifié sur l'exemple ci-dessus et sur les bancs (la borne n'est jamais violée).
2. **Pertinence pour HOI4 non établie** : aucune figure ne montre qu'Athena, une fois calibré, choisit de meilleures stratégies que sans calibration *dans le vrai jeu*. Seule `fig:calib` porte sur HOI4, et elle est antérieure à la méthode.
3. **Garantie vide en pratique** : à 50 parties par audit, la borne dépasse l'étendue des scores.
4. **Le problème actuel** : sur le jeu de contrôle, la prédiction s'améliore mais les constantes ne sont pas retrouvées. On ne sait pas si c'est un défaut d'identifiabilité (direction civ/mil mal conditionnée) ou de pénalité. L'explication « pénalité trop forte » est seulement partiellement confirmée.

## Ce qui trancherait la pertinence (à décider avec Adrien, rien lancé)

- Un audit réel dans HOI4 : quelques politiques jouées dans le jeu, mesure de δ_rang, comparaison avec les classements d'Athena. C'est la seule chose qui répond à « est-ce pertinent ? ». Elle exige l'accord d'Adrien pour lancer le jeu.
- Sans lancer le jeu : réutiliser les audits déjà archivés pour calculer δ_rang d'Athena sur HOI4 (calcul court, à vérifier d'abord à la main sur un exemple).
