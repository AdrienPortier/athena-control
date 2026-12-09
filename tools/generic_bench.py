"""Banc générique reproductible : la méthode complète (Loop + calibration du papier) sur le jeu synthétique, avec statistiques sur des répétitions.

    PYTHONHASHSEED=0 python tools/generic_bench.py [--reps 20] [--iters 6] [--games 30] [--dims 3 6 12] [--nus 0 0.05]
Écrit output/generic/results.json ; un journal lisible par ligne est imprimé à chaque (D, ν, répétition).
Comparaison à budget égal de parties dans le jeu :  « méthode », « sans calibration » (optimum de Athena en ψ = 1), « direct » (recherche aléatoire dans le jeu).
"""
import argparse, json, os, sys, time
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from hoi.synthetic_game import Synthetic, SyntheticHard, KEYS
from hoi.psi_update import affine_minimax, affine_ridge
from hoi.loop_driver import Config, Loop
from hoi.objective_ger import ObjectiveGer
from hoi.seed_roles import SeedBook


def run_one(D, nu, rep, iters, games, portfolio=6, crit="minimax", sigma_prior=0.5, sd=0.15, hard=False, game=None):
    if game == "mini":
        from hoi.mini_war import MiniWar
        g = MiniWar(D=D, nu=nu, seed=rep)
    else:
        g = (SyntheticHard if hard else Synthetic)(D=D, nu=nu, seed=rep)
    star = dict(zip(KEYS, g.star))
    rng_test = np.random.default_rng(777 + rep)
    test = rng_test.uniform(size=(1500, D))
    jh_test = g.jh_u(test)
    jh_opt = g.true_optimum()
    book = SeedBook(master=rep + 1)
    ja = lambda p, psi: g.ja(p, psi)
    ja_many = lambda ps, psi: [g.ja(p, psi) for p in ps]

    def search(psi, k):
        vec_psi = [psi[x] for x in KEYS]
        v, u = g.optimum(lambda z: g.j_family(z, vec_psi), starts=6, rng_seed=100 * rep + k)
        top = g.pol(u)
        return [top], top

    def calibrate(audits, jh, psi):
        if crit == "rank":
            from hoi.psi_update import affine_rank
            new, info = affine_rank(audits, jh, psi, ja_many, KEYS, bounds=(0.4, 2.2))
            return new
        if crit == "ridge":
            lam = (sd ** 2 / games) / sigma_prior ** 2          # λ = s²/σ_π² (Déf. « Penalized calibration »), s² = variance d'une moyenne de `games` parties
            new, info = affine_ridge(audits, jh, psi, ja_many, KEYS, bounds=(0.4, 2.2), lam=lam)
        else:
            new, info = affine_minimax(audits, jh, psi, ja_many, KEYS, bounds=(0.4, 2.2))
        return new

    def explorers(k, rng):
        return [g.pol(rng.uniform(size=D)) for _ in range(25)]

    cfg = Config(n_audit_games=games, portfolio=portfolio, max_iter=iters, t_target=0.0, n_stop_games=10)
    lp = Loop(search, ja, g.play, calibrate, explorers, ObjectiveGer(), book, {k: 1.0 for k in KEYS}, cfg, slots=g.slots, planted_ok=lambda: False)
    out, rows = lp.run(rep), []
    for e in lp.journal:
        ps = np.array([e["psi"][k] for k in KEYS])
        pa = [dict(zip(KEYS, ps))] * len(test)
        ja_test = np.array([g.j_family(u, ps) for u in test])
        rows.append(dict(k=e["k"], games=(e["k"] + 1) * portfolio * games, psi_err=float(np.max(np.abs(ps - np.array(g.star)))),
                         sup_disc=float(np.max(np.abs(jh_test - ja_test))), drank_test=float(_drank(jh_test[:400], ja_test[:400])), mean_disc=float(np.mean(np.abs(jh_test - ja_test))),
                         audited=e["report"]["discrepancy"], delta_k=e["report"]["delta_k"], t_k=e["report"]["t_k"],
                         regret=float(jh_opt - g.jh(lp_theta(lp, e, g)))))
    B = rows[-1]["games"]
    # baseline 1 : optimum d'Athena sans calibration
    _, u1 = g.optimum(lambda z: g.j_family(z, [1.0, 1.0, 1.0]), starts=6, rng_seed=5)
    reg_nocal = float(jh_opt - g.jh_u(u1))
    # baseline 2 : recherche directe dans le jeu, même budget (B parties réparties sur B/games candidats)
    r = np.random.default_rng(555 + rep)
    n_c = max(2, B // games)
    cands = r.uniform(size=(n_c, D))
    est = [np.mean(g.play(g.pol(u), r.integers(0, 2**31, games))) for u in cands]
    reg_direct = float(jh_opt - g.jh_u(cands[int(np.argmax(est))]))
    # certificats sur l'ensemble fini des audits (Prop. certfinite) : classement par Athena, pas de terme de couverture
    from hoi.psi_update import rank_discrepancy
    jh_hat = np.array(lp.jh, float); psi_f = lp.journal[-1]["psi"]; ja_f = np.array(ja_many(lp.audits, psi_f), float)
    N = len(lp.audits); jh_true_aud = np.array([g.jh(a_) for a_ in lp.audits]); gam = 0.05
    drk = rank_discrepancy(jh_hat, ja_f); t_h = rows[-1]["t_k"]
    rs_ = np.random.default_rng(31 + rep); sd_est = float(np.mean([np.std(g.play(lp.audits[i], rs_.integers(0, 2**31, 20)), ddof=1) for i in range(min(3, N))]))
    t_sg = sd_est * float(np.sqrt(2 * np.log(2 * N / gam) / games))
    pick = int(np.argmax(ja_f)); loss_c = float(jh_true_aud.max() - jh_true_aud[pick])
    extra = dict(N=N, drk=float(drk), t_h=float(t_h), t_sg=t_sg, sd=sd_est, cert_global=2 * rows[-1]["delta_k"], cert_rank_h=2 * (drk + t_h), cert_rank_sg=2 * (drk + t_sg),
                 loss_C=loss_c, ok_h=bool(np.all(np.abs(jh_hat - jh_true_aud) < t_h)), ok_sg=bool(np.all(np.abs(jh_hat - jh_true_aud) < t_sg)),
                 max_err=float(np.max(np.abs(jh_hat - jh_true_aud))))
    return dict(D=D, nu=nu, rep=rep, rows=rows, regret_nocal=reg_nocal, regret_direct=reg_direct, B=B, extra=extra)


def _drank(jh, ja):
    from hoi.psi_update import rank_discrepancy
    return rank_discrepancy(jh, ja)


def _job(args):
    return run_one(*args)


def lp_theta(lp, e, g):
    """politique retenue à l'itération e['k'] : la première de son portefeuille (θ̂_k), enregistrée dans lp.audits."""
    k = e["k"]
    return lp.audits[k * lp.cfg.portfolio]


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--reps", type=int, default=20); ap.add_argument("--iters", type=int, default=8)
    ap.add_argument("--games", type=int, default=50); ap.add_argument("--dims", type=int, nargs="+", default=[3, 6, 12])
    ap.add_argument("--nus", type=float, nargs="+", default=[0.0, 0.05]); ap.add_argument("--out", default="output/generic/results.json"); ap.add_argument("--crit", default="minimax"); ap.add_argument("--procs", type=int, default=1); ap.add_argument("--hard", action="store_true"); ap.add_argument("--game", default=None); ap.add_argument("--sd", type=float, default=0.15)
    a = ap.parse_args()
    os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)
    res, t0 = [], time.time()
    jobs = [(D, nu, rep, a.iters, a.games, 6, a.crit, 0.5, a.sd, a.hard, a.game) for D in a.dims for nu in a.nus for rep in range(a.reps)]
    from multiprocessing import Pool
    with Pool(a.procs) as pool:
        for r in pool.starmap(run_one, jobs, chunksize=1) if False else pool.imap(_job, jobs):
            res.append(r)
            last = r["rows"][-1]
            print(f"D={r['D']} nu={r['nu']} rep={r['rep']} crit={a.crit} psi_err={last['psi_err']:.3f} sup_disc={last['sup_disc']:.3f} regret={last['regret']:.3f} "
                  f"(sans calib {r['regret_nocal']:.3f}, direct {r['regret_direct']:.3f})  {time.time()-t0:.0f}s", flush=True)
            json.dump(res, open(a.out, "w"))
