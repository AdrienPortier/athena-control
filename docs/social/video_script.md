# Script de la vidéo de présentation (≈ 7 min, anglais)

Convention : **[visuel]** entre crochets, texte parlé en dessous. Les visuels existants sont indiqués par leur fichier. Rythme visé : 130 mots par minute, soit environ 900 mots.

## 0:00 – Le problème (40 s)
**[carrousel p.2 : le jeu à gauche, Athena à droite]**
Imagine a strategy game that is closed source. You cannot read its code, a single game takes about an hour, and all you can see of a game is a score. You want a good strategy for it. The natural move is to build a fast copy of the game, search for strategies in the copy, and carry the best one back. That copy, which I call Athena, is rebuilt from the game's own script files and plays a game in seconds. But it is not the game. So how much do we lose by trusting it?

## 0:40 – La boucle (60 s)
**[docs/figures/hero_two_loops.png, les flèches apparaissent une à une]**
The method has two loops. In the first, we search a large number of policies in Athena. In the second, we pick a few of them and play them in the real game. That gives us scores, and we use those scores to adjust a handful of engine constants so that Athena agrees better with the game. Then we search again. The question is not only whether this works, but what we can guarantee about the policy we end up with.

## 1:40 – L'idée centrale (80 s)
**[carrousel p.4, puis docs/figures/hero_calibration.gif]**
The classical answer says: if Athena is within delta of the game everywhere, the policy chosen in Athena loses at most two delta. That is correct, but it asks too much. Look at this picture. Athena is off by a constant everywhere, so delta is large, and yet it picks exactly the same best policy as the game. What matters is not the value but the ranking. So we define a new discrepancy, delta rank: how far Athena is from the game up to any increasing change of scale. It is half the largest ranking inversion, it never exceeds delta, and the same bound holds: the loss is at most two delta rank. On this example, with a few rounds of audits, the value discrepancy goes from 0.32 to 0.013, the rank discrepancy from 0.17 to 0.001, and the policy Athena prefers becomes the best one.

## 3:00 – Comment chercher (60 s)
**[animation d'arbre : branches qui partent d'états sauvegardés, dates de coupe qui bougent]**
To find candidate policies we use two methods. A funnel evaluates many policies cheaply and few of them carefully. A tree saves the state of the simulator at checkpoints and branches from there, scoring each node by what it leads to at the end of the game. A variant we propose, not yet measured on the engine, is to cut the tree at random dates, since the date of a decision is itself a parameter. In both cases the value we report is always re-estimated on fresh random seeds, so the search can miss the best policy but it cannot flatter the result.

## 4:00 – Tests contre une vérité connue (90 s)
**[docs/figures/r5_runs.png, puis docs/figures/generic_convergence.png]**
We cannot test this on the real game, because we do not know its best policy. So we test it against games whose truth we know. First, a copy of Athena in which a few constants are secretly changed. The method sees only scores, as it would with the real game. After sixteen audited policies it predicts policies it has never seen three to six times better than the uncorrected simulator. Second, a closed-form black box in which we can compute everything exactly. Calibration brings the regret to about one thousandth, and the advantage over searching directly in the game grows with the dimension.

## 5:30 – Garantie et limites (60 s)
**[docs/figures/certificate.png]**
Now the honest part. We can compute a certificate, a number that bounds the loss with probability ninety-five percent. It was correct in every run, but at the budgets we could afford it is larger than one, which is useless since scores lie between zero and one. A useful certificate needs hundreds of games per audit. And the guarantee covers only the policies close to the audited ones, which is why a human, who changes a few decisions and not fifty, is exactly the case where it can be made to work. Finally, we have not yet audited the real game. These results are about the method, not about whether Athena is the game.

## 6:30 – Ouverture (60 s)
**[tableau « autres jeux » du papier]**
The structure we need is not specific to this game: readable rules, an authoritative but slow evaluator, a score, and a policy that can be written down. Other grand-strategy games, operational wargames, and professional campaign models have it. Next steps: spending the audits on the ranking, adaptive opponents, and the value of information. The paper and the code are on GitHub. Thank you.

---

## Production

- Voix off (C1) : enregistrer section par section ; je synchronise les visuels sur les durées réelles.
- Visuels à fabriquer pour la vidéo (hors fichiers existants) : animation de l'arbre à dates de coupe aléatoires, apparition progressive des flèches de la boucle, zoom sur le tableau « autres jeux ». Estimation : 3 h.
- Sous-titres : fichier .srt généré depuis ce script.
