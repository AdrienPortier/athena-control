# Plan : visuels et vidéo du papier

## 0. Principes communs

- **Un message par support.** Message central : *on optimise dans un simulateur rapide et imparfait d'un jeu lent et fermé ; la perte est au plus 2 δ_rang, et on la mesure avec quelques parties jouées dans le jeu.*
- **Phrase de 15 secondes** (réutilisée partout) : « Comment choisir une stratégie dans un simulateur imparfait, et prouver combien on y perd ? On corrige le simulateur avec quelques parties jouées dans le vrai jeu, et seul le classement des politiques compte. »
- **Honnêteté.** Les résultats montrés sont ceux du papier : le simulateur corrigé prédit 3 à 6 fois mieux les politiques non jouées ; le certificat est correct mais vide aux budgets actuels ; rien n'est dit sur la ressemblance d'Athena au vrai jeu (pas d'audit dans le vrai jeu pour l'instant).
- **Aucune image du jeu.** Pas de capture ni de séquence de HOI4 (droits, et on ne lance pas le jeu). Tout vient d'Athena, de schémas et de courbes. Les replays d'Athena (`run_1943_video.py`, `hoi/dashboard.py`) peuvent servir de plans d'illustration, étiquetés « simulateur ».
- **Charte** : trois couleurs de la figure d'en-tête (bleu = Athena, rouge = jeu, vert = calibration), fond blanc, police sans empattement, un seul chiffre par plan.

## 1. Support A : illustration GitHub (fait en partie)

| Élément | Contenu | État |
|---|---|---|
| Image d'en-tête (PNG) | les deux boucles, la garantie, un résultat (`docs/figures/hero_two_loops.png`, générée par `tools/hero_figure.py`) | **fait** |
| README refait | résumé, figure, trois résultats, tableau de résultats, organisation du dépôt, reproduction, limites, citation | **fait** (voir `README.md`) |
| GIF animé (5 s, boucle, 900 px, 342 Ko, `docs/figures/hero_calibration.gif`, `tools/hero_gif.py`, **fait** : vraies valeurs du banc générique D=3) | 4 plans : (1) le jeu est lent, Athena est rapide ; (2) la boucle tourne : des points (politiques) se classent dans Athena ; (3) 3 audits dans le jeu corrigent le classement ; (4) l'écart de classement δ_rang tombe, le chiffre « perte ≤ 2 δ_rang » apparaît | à faire (R1) |
| Réduction du papier | `docs/paper_outline.pdf` lié depuis le README ; une page « résumé » de 1 page (PDF) | à faire (R2) |

Fabrication du GIF : `matplotlib.animation` ou Manim, données du banc générique (`output/generic/results.json`) pour que l'animation montre de vraies courbes ; export GIF avec palette optimisée (ffmpeg `palettegen`).

## 2. Support B : post LinkedIn

- **Format recommandé : un carrousel PDF de 7 pages** (carré 1080 × 1080), plus un court texte. Les carrousels se lisent sans son, se relisent et rendent bien les schémas ; une vidéo de 30 à 45 s en carré, sous-titrée, en dérive.
- **Texte du post** (≈ 900 caractères, anglais) : accroche (« Optimizing in a simulator is easy. Knowing how much you lose by doing so is the hard part. »), le problème en deux phrases, le résultat (perte ≤ 2 δ_rang, seul le classement compte), une limite honnête (le certificat est vide à ces budgets), lien GitHub, appel à retour.
- **Carrousel** :
  1. Titre et accroche.
  2. Le problème : jeu lent et fermé, simulateur rapide et imparfait.
  3. La boucle (figure d'en-tête simplifiée).
  4. L'idée clé : seul le classement compte (deux courbes décalées d'une constante donnent la même décision).
  5. Le résultat théorique : perte ≤ 2 δ_rang ≤ 2 δ.
  6. Test sur un jeu dont on connaît la vérité : erreur sur politiques non jouées divisée par 3 à 6 (figure `r5_runs`).
  7. Ce qui reste (certificat vide, vrai jeu non audité) et lien.
- Ton : sobre. Éviter les superlatifs ; ne pas laisser croire que le résultat porte sur le vrai jeu.

## 3. Support C : vidéo de présentation (6 à 8 minutes)

Deux options de réalisation, à choisir :

- **C1 : voix off sur animations** (recommandé pour commencer). Je prépare les animations et un script ; tu enregistres la voix. Rendu propre, répétable, pas besoin d'être à l'écran.
- **C2 : face caméra + diapositives.** Plus personnel ; demande un support de présentation (diapositives générées depuis les figures du papier).

**Plan de la vidéo (C1)**

| Minutes | Séquence | Visuel |
|---|---|---|
| 0:00 à 0:40 | Le problème : un jeu lent, fermé ; on veut une bonne stratégie | schéma jeu / simulateur |
| 0:40 à 1:40 | Le simulateur Athena et ce qu'on peut observer du jeu | figure d'en-tête, animation de la boucle |
| 1:40 à 3:00 | Idée centrale : perte ≤ 2 δ (connu), puis ≤ 2 δ_rang (nôtre) ; exemple d'une erreur constante qui ne coûte rien | deux courbes qui glissent, ordre inchangé |
| 3:00 à 4:00 | Comment on cherche : entonnoir, arbre à rollouts, dates de coupe aléatoires | animation d'arbre |
| 4:00 à 5:30 | Tests contre une vérité connue : jeu synthétique de contrôle, boîte noire générique | figures `r5_runs`, `generic_convergence` |
| 5:30 à 6:30 | Garantie et limites : le certificat est vide aujourd'hui, pourquoi, et la garantie locale (κ décisions) | figure `certificate` |
| 6:30 à 7:30 | Ouverture : autres jeux, adversaires, limites humaines | tableau de la discussion |

Production : script en anglais (publication) puis, si voulu, une version française ; sous-titres incrustés ; durée visée 7 min ; export 1080p.

## 4. Ordre de travail et estimations (mon temps)

| Lot | Contenu | Estimation |
|---|---|---|
| V1 | image d'en-tête + README (fait) | fait |
| V2 | GIF d'en-tête (animation à partir des vraies valeurs) | fait |
| V3 | page de résumé d'une page (PDF) : `docs/resume_1page.pdf` | fait |
| V4 | carrousel LinkedIn (7 pages) + texte du post | fait (`docs/social/`, `tools/carousel.py`) |
| V5 | script de la vidéo (fait : `docs/social/video_script.md`) ; animations faites : `docs/social/video/scene_loop.mp4` (14 s) et `scene_tree.mp4` (16 s), `tools/video_scenes.py` ; `scene_games.mp4` (12 s, tableau « autres jeux ») fait ; reste le montage avec la voix | fait |
| V6 | montage final (si C1 : après ta voix off) | 1 h à 2 h |

Aucun calcul lourd ; le run en cours (écart type mesuré) peut finir pendant ce temps ; ses chiffres entreront dans le support B et C dès qu'ils sont dans le papier.

## 5. Décisions qui sont les tiennes

1. **Langue** : anglais seul (public international, cohérent avec le papier), ou anglais plus une version française pour la vidéo.
2. **Vidéo** : voix off sur animations (C1) ou face caméra (C2).
3. **Ce qu'on montre du jeu** : rien du jeu lui-même (proposé), ou aussi des replays d'Athena étiquetés « simulateur ».
4. **LinkedIn** : carrousel (proposé) ou vidéo courte.


## Décision du 9 déc. : vidéo abandonnée
V5 (animations restantes) et V6 (montage voix) sont abandonnés à la demande d'Adrien (trop compliqué). Les trois scènes déjà produites restent dans docs/social/video/ sans suite. Les visuels conservés : image d'en-tête, GIF, carrousel, résumé d'une page. Le travail se concentre sur le papier.
