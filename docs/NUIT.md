# Nuit du 11 au 12/12/2026 : journal des choix

L'auteur dort. Je suis le lot G de `PLAN.md`. Chaque choix fait sans lui est noté ici, avec sa raison, pour qu'il puisse le défaire le matin.

## Choix
- Relecture : $\mathcal L_0$ était utilisé dans la Prop. « Convergence in dimension » avant d'être défini (il ne l'était qu'au Thm. « Properties of growth », plus loin) ; défini dans l'énoncé.
- Introduction : le point C, la table des garanties et la table des travaux liés mentionnent maintenant la découverte de dimensions (grammaire, score, Prop. dimconv) et la Prop. « No region is ignored forever ».
- Partie VII : ligne « exploits » ajoutée à la table de ce qui est établi (prouvé, non testé) ; la limite « le test dit qu'il manque quelque chose, pas quoi » corrigée : la grammaire nomme ce qu'elle peut engendrer, le reste doit être écrit à la main.

## À décider au matin : énoncés peut-être inutiles (rien n'a été coupé)
Critère : un énoncé que ni une expérience, ni la méthode, ni un autre énoncé n'utilisent, ou qui tient en une phrase. Pour chacun, ma proposition ; aucune n'est appliquée sans ton accord.

| Énoncé | Où il sert | Proposition |
|---|---|---|
| Thm. « Selection from estimates » (thm:both) | seulement la table de l'introduction | le fusionner dans le Thm. « Simulation inequality » comme point (ii) : c'est la même ligne de preuve avec $+2t$ |
| Cor. « Bound at every iteration at once » (cor:finite) | seulement l'introduction | en faire une phrase après le Thm. de convergence (borne de l'union sur $k$) |
| Prop. « Freeing constants » (prop:nest) | motive le test hors échantillon | la garder en phrase (« un espace plus grand n'ajuste jamais moins bien ») : sa preuve tient en une ligne |
| Prop. « Certificate from duels only » (prop:duelcert) | seulement l'introduction ; aucune expérience n'utilise des duels | la garder si HOI4 doit se juger par duels (adversaires humains), sinon la passer en direction |
| Prop. « Identifiability » + « Penalization » (prop:ident, prop:pen) | seulement la section des constantes | les fusionner en un seul énoncé à deux points |
| Prop. « Statistical meaning of a funnel » + « Properties of the tree » | seulement la partie IV ; aucune expérience ne compare entonnoir et arbre | les garder (la partie IV en a besoin) mais un seul énoncé par méthode, plus court |
| Prop. « Transfer over opponent behaviours » + « Guarantee against an unmodelled player » | seulement l'introduction ; aucune expérience | les garder : c'est le cœur du « joueur confirmé » pour le mod, mais signaler en partie VII qu'elles ne sont pas testées |

Effet si tout est accepté : 25 résultats → 20 environ, sans perdre de contenu (fusions), et `paper_check` (règle des 15 %) l'accepte sans refonte.
- Exp. 1 : la phrase sur ψ7 libéré (20/20, itération 5) et le leurre jamais libéré, qui était dans l'ancienne exp. 4, passe dans l'exp. 1, d'où viennent ces nombres ; la Fig. des espaces emboîtés reste justifiée.
- Exp. 4 : le run de découverte s'est terminé à 02h39 (60 min). Résultat écrit tel quel face à la prédiction écrite avant : juste sur la forme (6 → 9,5 constantes puis arrêt, leurres admis, erreur entre les deux planchers), fausse sur le détail (score : vrai mécanisme dans le top 3 à 40 % des étapes seulement ; raids jamais trouvés ; adaptation plus souvent que prévu). Ancienne figure `ref_extension.png` retirée du texte (le fichier reste).
- Figure (a) de l'exp. 4 : l'axe coupait les runs qui montaient à 13 constantes ; titre « grows, then stops » remplacé par « Number of constants » (la médiane monte encore à l'itération 18, le titre affirmait trop).
- Expériences numérotées « 19.0.3 » : la macro `\exper` utilisait `\subsubsection` sous une section sans sous-section ; passée en `\subsection` (19.3).
- Bibliographie : 43 entrées, toutes citées, aucune clé manquante. Ajoutées hier soir : tikhonov1977, lovell1963.
