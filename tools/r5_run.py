"""Lot H2 de PLAN_V8 : jeu planté. Athena avec un ψ* caché joue le jeu ; Athena avec ψ̂_k est le simulateur ; boucle du pilote G1.

Usage : PYTHONHASHSEED=0 python tools/h2_run.py nu0|nupos [--iters 4] [--end 1937-07-01]
Aucun lancement de HOI4. Objectif du jeu planté : hoi.planted.industrial_score (voir son commentaire).
Sorties : output/h2/<cas>/{journal.json, truth.json, cache.json}.
"""
import hashlib
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("PYTHONHASHSEED", "0")
import numpy as np
from multiprocessing import Pool

from hoi import candidates, planted, schema as S, slot_space as SS
from hoi.funnel import Pass, search as funnel
from hoi.loop_driver import Config, Loop
from hoi.objective_ger import ObjectiveGer
from hoi.progress import Progress
from hoi.psi_update import affine_ridge
from hoi.seed_roles import SeedBook

ACTIVE = ["industry.speed_civ", "industry.speed_mil"]
STAR = {"nu0": {"industry.speed_civ": 1.25, "industry.speed_mil": 1.15},
        "nupos": {"industry.speed_civ": 1.25, "industry.speed_mil": 1.15, "industry.efficiency_gain": 1.6}}   # le 3e secret n'est pas dans l'ensemble actif
LO, HI, TRUST = 0.8, 1.5, 0.3
SD = float(sys.argv[sys.argv.index('--sd') + 1]) if '--sd' in sys.argv else 0.15                                          # écart-type d'une partie (estimation ; mesuré plus tard par le lot Z2)
N_AUDIT_GAMES = int(sys.argv[sys.argv.index('--games') + 1]) if '--games' in sys.argv else 3


class Games:
    """Parties en parallèle avec cache disque (clé : politique, graine, facteurs, date de fin)."""

    def __init__(self, pool, end, path, prog):
        self.pool, self.end, self.path, self.prog = pool, end, path, prog
        self.cache = json.load(open(path, encoding="utf-8")) if os.path.exists(path) else {}
        self.n_games = 0

    def key(self, strat, seed, factors):
        return hashlib.sha1(json.dumps([strat, seed, factors, self.end], sort_keys=True, default=str).encode()).hexdigest()

    def run(self, jobs):
        """jobs : liste de (dictionnaire de stratégie, graine, facteurs) -> liste de z_pl."""
        keys = [self.key(*j) for j in jobs]
        todo = {}
        for k, j in zip(keys, jobs):
            if k not in self.cache and k not in todo:
                todo[k] = j
        if todo:
            self.prog.stage(self.prog.stage_name or "parties", total=len(todo), unit="parties")
            args = [(j[0], j[1], self.end, j[2]) for j in todo.values()]
            for k, r in zip(todo, self.pool.imap(planted.episode, args, chunksize=1)):
                self.cache[k] = r["z_pl"]
                self.n_games += 1
                self.prog.step(note=f"{self.n_games} parties jouées")
            json.dump(self.cache, open(self.path, "w", encoding="utf-8"))
        return [self.cache[k] for k in keys]


def main():
    case = sys.argv[1]
    iters = int(sys.argv[sys.argv.index("--iters") + 1]) if "--iters" in sys.argv else 4
    end = sys.argv[sys.argv.index("--end") + 1] if "--end" in sys.argv else "1937-07-01"
    EXCITE = "--excite" in sys.argv
    out = os.path.join("output", "h2", case + "_ridge" + ("_excite" if EXCITE else "") + ("_ja" + sys.argv[sys.argv.index("--ja-seeds") + 1] if "--ja-seeds" in sys.argv else "") + ("_sd" + sys.argv[sys.argv.index("--sd") + 1] if "--sd" in sys.argv else ""))
    os.makedirs(out, exist_ok=True)
    star = STAR[case]
    t0 = time.time()
    with Progress(f"h2r_{case}", f"R5 jeu planté, critère pénalisé ({case})") as prog, Pool(12) as pool:
        G = Games(pool, end, os.path.join(out, "cache.json"), prog)
        book = SeedBook(path=os.path.join(out, "seeds.json"), master=20261209)
        obj = ObjectiveGer(deadline=end)
        strat = lambda pol: S.strategy_from_slots(pol)
        fac = lambda psi: {k: float(v) for k, v in psi.items()}
        pol_of = lambda u: S._decode(u)

        def evaluate_many_for(psi):
            return lambda jobs: G.run([(strat(pol_of(u)), s, fac(psi)) for u, s, lvl in jobs])

        def search(psi, k):
            rng = np.random.default_rng(5000 + k)
            cands = list(candidates.lhs(12, S.N_COORDS, rng))
            res = funnel(None, cands, [Pass(0, 1, 4), Pass(1, 2, 2)], book, obj, n_test=2, evaluate_many=evaluate_many_for(psi))
            top = [pol_of(cands[i]) for i in res.history[-1]["kept"]]
            return top, top[0]

        JA_SEEDS = int(sys.argv[sys.argv.index('--ja-seeds') + 1]) if '--ja-seeds' in sys.argv else 1

        def j_a_many(pols, psi):
            """J_A moyenné sur JA_SEEDS graines communes (H4 : J_A supposé connu exactement ; l'erreur d'échantillonnage de J_A est celle d'une moyenne)."""
            flat = G.run([(strat(p), sd_, fac(psi)) for p in pols for sd_ in range(1, JA_SEEDS + 1)])
            return [float(np.mean(flat[i * JA_SEEDS:(i + 1) * JA_SEEDS])) for i in range(len(pols))]

        def play_many(plays):
            flat = G.run([(strat(p), s, fac(star)) for p, seeds in plays for s in seeds])
            out_, i = [], 0
            for p, seeds in plays:
                out_.append(flat[i:i + len(seeds)])
                i += len(seeds)
            return out_

        def calibrate(audits, jh, psi):
            """Procédure du papier (psi_update) : modèle affine local, moindres carrés pénalisés, vérification par re-simulation."""
            lam = (SD ** 2 / N_AUDIT_GAMES) / 0.25                  # λ = s²/σ_π², σ_π = 0.5
            new, info = affine_ridge(audits, jh, psi, lambda pols, q: j_a_many(pols, q), ACTIVE, bounds=(LO, HI), h=0.15, rho=TRUST, lam=lam)
            return new

        pool_ex = []
        if EXCITE:
            # pré-sélection : 40 politiques, pente de J_A en ψ_civ (±0.15) ; on ne garde que les 20 de plus forte sensibilité civile
            r0 = np.random.default_rng(31337)
            cand = [SS.sample_pi0(r0) for _ in range(40)]
            up = j_a_many(cand, {"industry.speed_civ": 1.15, "industry.speed_mil": 1.0})
            dn = j_a_many(cand, {"industry.speed_civ": 0.85, "industry.speed_mil": 1.0})
            order = np.argsort(-np.abs(np.array(up) - np.array(dn)))
            pool_ex = [cand[i] for i in order[:20]]

        def explorers(k, rng):
            if EXCITE:
                return [pool_ex[i] for i in rng.permutation(len(pool_ex))[:12]]
            return [SS.sample_pi0(rng) for _ in range(12)]

        def interim(e):
            r = e["report"]
            line = dict(k=e["k"], psi_hat=e["psi"], star=star, psi_error={k_: e["psi"][k_] - star[k_] for k_ in ACTIVE if k_ in star}, discrepancy=r["discrepancy"],
                        nu_hat=r["nu_hat"], h_k=r["h_k"], delta_k=r["delta_k"], t_k=r["t_k"], tests=e["tests"], games=G.n_games, elapsed_s=time.time() - t0)
            with open(os.path.join(out, "interim.jsonl"), "a", encoding="utf-8") as f:
                f.write(json.dumps(line, default=float) + chr(10))
            prog.result(**{k_: v for k_, v in line.items() if k_ in ("k", "discrepancy", "psi_error")})

        loop = Loop(search, None, None, calibrate, explorers, obj, book, {k: 1.0 for k in ACTIVE},
                    Config(n_audit_games=N_AUDIT_GAMES, portfolio=4, max_iter=iters, n_stop_games=3, t_target=0.05, zeta=0.3),
                    play_many=play_many, j_a_many=j_a_many, planted_ok=lambda: True, on_iteration=lambda e: interim(e))
        prog.stage("Boucle G1", total=1, unit="exécution")
        res = loop.run(rng_seed=3)
        json.dump(dict(case=case, star=star, end=end, psi_hat=res["psi"], journal=res["journal"], games=G.n_games, elapsed_s=time.time() - t0,
                       jh=loop.jh), open(os.path.join(out, "journal.json"), "w", encoding="utf-8"), indent=1, default=float)

        # ---------- vérité : on ouvre le moteur caché
        rng = np.random.default_rng(99)
        fresh = [SS.sample_pi0(rng) for _ in range(10)]
        psi_hat, ones = res["psi"], {k: 1.0 for k in ACTIVE}
        jh_f = [float(np.mean(v)) for v in play_many([(p, [11, 12]) for p in fresh])]
        ja_hat = j_a_many(fresh, psi_hat)
        ja_one = j_a_many(fresh, ones)
        ref = [SS.sample_pi0(rng) for _ in range(30)] + loop.audits
        jh_ref = [float(np.mean(v)) for v in play_many([(p, [21, 22]) for p in ref])]
        theta_final = res["theta"]
        theta_first = loop.audits[0]
        jh_final = float(np.mean(play_many([(theta_final, [21, 22])])[0]))
        jh_first = float(np.mean(play_many([(theta_first, [21, 22])])[0]))
        truth = dict(case=case, star=star, psi_hat=psi_hat,
                     psi_error={k: psi_hat[k] - star[k] for k in ACTIVE},
                     unaudited=dict(jh=jh_f, ja_hat=ja_hat, ja_one=ja_one,
                                    mae_hat=float(np.mean(np.abs(np.array(ja_hat) - np.array(jh_f)))),
                                    mae_one=float(np.mean(np.abs(np.array(ja_one) - np.array(jh_f))))),
                     loss=dict(best_reference=max(jh_ref), final=jh_final, first_iteration=jh_first, loss_vs_best_reference=max(jh_ref) - jh_final,
                               n_reference=len(ref)), games=G.n_games, elapsed_s=time.time() - t0)
        json.dump(truth, open(os.path.join(out, "truth.json"), "w", encoding="utf-8"), indent=1, default=float)
        prog.result(psi_error=truth["psi_error"], mae_hat=truth["unaudited"]["mae_hat"], mae_one=truth["unaudited"]["mae_one"])
        print(json.dumps(truth, indent=1, default=float))


if __name__ == "__main__":
    main()
