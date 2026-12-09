"""R3 : expansion de l'ensemble actif J du registre (Procédure « Model expansion ») sur boîte noire.
Registre de 7 paramètres : ψ1..ψ3 (actifs au départ, comme le banc générique), ψ4 (réellement actif : échelle de l'amplitude, vrai 0.8, absent du modèle de départ),
ψ5..ψ7 (inertes). Étapes : calibrer J0, classer R\J0 par Morris, calibrer J' = J0 + meilleur candidat, accepter si l'écart RMS sur des audits NON utilisés
pour l'ajustement baisse de plus de σ_H = sd/sqrt(n). On compte acceptations correctes (ψ4) et fausses alarmes (inerte)."""
import json, sys, numpy as np
sys.path.insert(0, ".")
from hoi.synthetic_game import Synthetic
from hoi.psi_update import affine_ridge
KEYS7 = ["p1", "p2", "p3", "p4", "p5", "p6", "p7"]
STAR = dict(p1=1.5, p2=0.6, p3=1.8, p4=0.8, p5=1.0, p6=1.0, p7=1.0)
class G(Synthetic):
    def j_family(self, u, psi):
        return psi[3] * super().j_family(u, psi[:3]) if len(psi) > 3 else super().j_family(u, psi)
    def ja7(self, p, psi):
        return float(self.j_family(self.vec(p), [psi[k] for k in KEYS7]))
def run(rep, D=6, n=50, N=16, sd=0.15, null=False):
    g = G(D=D, nu=0.0, seed=rep, star=(1.5, 0.6, 1.8))
    g.star7 = [(1.0 if (null and k == 'p4') else STAR[k]) for k in KEYS7]
    rng = np.random.default_rng(rep)
    def audits(m):
        pols = [g.pol(rng.uniform(size=D)) for _ in range(m)]
        jh = [float(np.mean(np.clip(g.jh_u(g.vec(p)) * 0 + g.j_family(g.vec(p), g.star7) + sd * rng.normal(size=n), 0, 1))) for p in pols]
        return pols, np.array(jh)
    fit_p, fit_h = audits(N); val_p, val_h = audits(N)
    ja_many = lambda ps, psi: [g.ja7(p, psi) for p in ps]
    base = {k: 1.0 for k in KEYS7}
    lam = (sd ** 2 / n) / 0.25
    def calibrate(keys):
        psi = dict(base)
        for _ in range(3):
            sub = {k: psi[k] for k in keys}
            new, _ = affine_ridge(fit_p, fit_h, sub, lambda ps, q: ja_many(ps, {**psi, **q}), keys, bounds=(0.4, 2.2), lam=lam, rho=0.5)
            psi.update(new)
        return psi
    rms = lambda psi, P, H: float(np.sqrt(np.mean((np.array(ja_many(P, psi)) - H) ** 2)))
    J0 = KEYS7[:3]; psi0 = calibrate(J0)
    # Morris sur la perte d'ajustement, pour chaque candidat j ∈ R \ J0
    loss = lambda psi: float(np.mean((np.array(ja_many(fit_p, psi)) - fit_h) ** 2))
    mu = {}
    for k in KEYS7[3:]:
        eff = []
        for _ in range(6):
            x = {kk: float(np.clip(psi0[kk] * rng.uniform(0.8, 1.25), 0.4, 2.2)) for kk in KEYS7}
            y = dict(x); y[k] = x[k] + 0.3
            eff.append(abs(loss(y) - loss(x)) / 0.3)
        mu[k] = float(np.mean(eff))
    best = max(mu, key=mu.get)
    psi1 = calibrate(J0 + [best])
    sigma_H = sd / np.sqrt(n)
    before, after = rms(psi0, val_p, val_h), rms(psi1, val_p, val_h)
    return dict(rep=rep, best=best, mu=mu, rms_before=before, rms_after=after, accepted=bool(before - after > sigma_H), sigma_H=sigma_H)
if __name__ == "__main__":
    null = "--null" in sys.argv
    res = [run(r, null=null) for r in range(200 if null else 60)]
    json.dump(res, open("output/growth_bench" + ("_null" if null else "") + ".json", "w"), indent=1)
    a = np.array([r["accepted"] for r in res]); b = np.array([r["best"] == "p4" for r in res])
    print(dict(n=len(res), morris_picks_active=float(b.mean()), accepted=float(a.mean()), accepted_when_active=float(a[b].mean()) if b.any() else None,
               false_alarm_when_inert=float(a[~b].mean()) if (~b).any() else None, rms_before=float(np.mean([r['rms_before'] for r in res])), rms_after=float(np.mean([r['rms_after'] for r in res])),
               mu_p4=float(np.mean([r['mu']['p4'] for r in res])), mu_inert=float(np.mean([r['mu'][k] for r in res for k in ('p5','p6','p7')]))))
