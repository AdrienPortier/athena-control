"""Expérience 13 : adversaire de comportement incertain sur le petit jeu ; critère moyen contre critère robuste ; Prop. opp et human."""
import itertools, json
import numpy as np
STAR = (1.8, 2.0, 1.8); PSIH = (1.7, 2.1, 1.9)
def traj(u, psi):
    a, d = 0.6 * psi[0], 0.2 * psi[1]; F, S, St = 1.0, 0.0, []
    for m in u:
        S = (1 - d) * S + (m * F) ** a; F *= 1 + 0.5 * (1 - m); St.append(S)
    return St
def J(u, beh, psi):
    St = traj(u, psi); E = 2.0 * psi[2]; S5 = St[-1]
    if beh == "build-up": E *= 1.25
    v = 0.9 * S5 ** 2 / (S5 ** 2 + E ** 2)
    if beh == "raid": v *= St[2] ** 2 / (St[2] ** 2 + 1.2 ** 2)
    if beh == "human": v *= St[1] ** 2 / (St[1] ** 2 + 0.8 ** 2)
    return v
B = ["passive", "raid", "build-up"]
U = [np.array(u) for u in itertools.product([0, .25, .5, .75, 1], repeat=5)]
H = np.array([[J(u, b, STAR) for b in B] for u in U]); A = np.array([[J(u, b, PSIH) for b in B] for u in U])
hh = np.array([J(u, "human", STAR) for u in U])
delta = float(np.abs(H - A).max())
iu_mu, iu_rob = int(np.argmax(H.mean(1))), int(np.argmax(H.min(1)))
ia_mu, ia_rob = int(np.argmax(A.mean(1))), int(np.argmax(A.min(1)))
epsB = float(min(np.max(np.abs(hh - H[:, j])) for j in range(3)))
out = dict(delta=delta, epsB=epsB,
           game=dict(mu=dict(u=U[iu_mu].tolist(), vals=H[iu_mu].tolist(), human=float(hh[iu_mu])), rob=dict(u=U[iu_rob].tolist(), vals=H[iu_rob].tolist(), human=float(hh[iu_rob]))),
           athena=dict(mu=dict(u=U[ia_mu].tolist(), vals=H[ia_mu].tolist(), human=float(hh[ia_mu])), rob=dict(u=U[ia_rob].tolist(), vals=H[ia_rob].tolist(), human=float(hh[ia_rob]))),
           sup_mu=float(H.mean(1).max()), sup_rob=float(H.min(1).max()), sup_human=float(hh.max()))
json.dump(out, open("output/mini/adv.json", "w"), indent=1)
print(json.dumps(out, indent=1))
print("price of robustness (mean):", H[iu_mu].mean() - H[iu_rob].mean(), " gain in worst case:", H[iu_rob].min() - H[iu_mu].min())
print("Prop opp: J_H^rob(theta_A_rob) =", H[ia_rob].min(), ">= sup -2 delta =", H.min(1).max() - 2 * delta)
print("Prop human: J_H(theta, beta_h) >= J^rob(theta) - epsB for all theta:", bool(np.all(hh >= H.min(1) - epsB - 1e-12)), " slack min", float((hh - (H.min(1) - epsB)).min()))
print("human vs robust bound for Athena rob policy:", hh[ia_rob], ">=", H.min(1).max() - 2 * delta - epsB)
