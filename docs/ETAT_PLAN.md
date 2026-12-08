# État du plan (document vivant, à mettre à jour à chaque lot)

Plan de référence : `PLAN_V5_METHODOLOGIE.md`. Journal : `PLAN_V3.md` §17. Règles : `PROMPT_RIGUEUR.md`.

**Reprise après interruption** : lire ce tableau → premier lot « en cours » ou « à faire » dont les entrées sont prêtes → lancer sa commande de reprise.

Dernière mise à jour : 2026-12-08

| Lot | Contenu | Statut | Résultat clé / démontré | Prochaine action |
|---|---|---|---|---|
| M0.2 | Niveau 0 : état initial 1936 des 7 puissances, Athena contre télémétrie du jeu | en cours | Athena et jeu chargés pour GER/USA/JAP ; comparaison des 7 pays à écrire (tools/level0_check.py) | écrire le script, produire le tableau d'écarts |
| M1.1 | Niveau 1 : paix 1936→1939 | à faire | usines civiles 51/49–50 OK ; militaires 28/30 = 6,7 % (échec) | part militaire de l'IA ; ravitaillement, stocks, techs |
| M0.3 | Compilation construction/lois dans athena_pilot | à faire | A0 : 6/6 actions exécutées (hors construction) | compiler l'ordre de construction |
| M0.1 | σ_HOI4 : 3 répétitions | à faire (jeu, accord requis) | bruit estimé sur 2 anciennes parties : 2 % usines civiles à 1 an, 30 % États en 1942 | 3 lancements espacés ≥ 10 min |
| M1.2 | Niveau 2 : combat et logistique isolés | à faire | combat reproductible depuis le correctif RNG | Pologne 1939 : durée, pertes |
| M1.3 | T2 : calibration de ψ | à faire | industry_speed_scale sans effet sur le biais civil | fit sur 2–3 trajectoires, 1 hors ajustement |
| M1.4 | T3 : paires métamorphiques | à faire | — | commerce limité→libre, plan quadriennal→croissance |
| M1.5 | T4 : σ̂_ψ et CVaR | à faire | — | estimer σ̂_ψ |
| M1.6 | Niveau 3 : enveloppe P10–P90 | à faire | 1 graine : France 1940-02-11 contre 1940-06 dans le jeu | 10 graines d'Athena contre 3–5 parties réelles |
| M2.k | Boucle externe (k ≥ 1) | à faire | — | après la sortie de l'itération 0 |

## Verrous et règles actives
- Jeu : une instance, ≥ 10 min entre lancements, fenêtre normale, aucune relance après plantage ; `output/NO_GAME_LAUNCH` absent (levé par l'utilisateur).
- Tests : `python -m pytest -q` ; suivi des exécutions : `python tools/status.py`.
