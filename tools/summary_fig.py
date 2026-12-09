import json, numpy as np
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
fig, ax = plt.subplots(2, 2, figsize=(12, 8))
# 1. R5 : les quatre runs
runs = {"1: grille, 3 parties": "output/h2/nu0/truth.json", "2: pénalisé, 10 parties": "output/h2/nu0_ridge/truth.json",
        "3: + audits sensibles": "output/h2/nu0_ridge_excite/truth.json", "4: + J_A sur 3 graines": "output/h2/nu0_ridge_ja3/truth.json"}
names, civ, mae = [], [], []
for k, f in runs.items():
    t = json.load(open(f)); names.append(k); civ.append(abs(t["psi_error"]["industry.speed_civ"])); mae.append(t["unaudited"]["mae_hat"])
x = np.arange(len(names))
ax[0, 0].bar(x - 0.2, civ, 0.4, color="#c0392b", label="|erreur| sur ψ_civ"); ax[0, 0].set_xticks(x); ax[0, 0].set_xticklabels(names, rotation=15, fontsize=7)
ax[0, 0].set_title("Jeu synthétique de contrôle : 4 runs"); ax[0, 0].legend(loc="upper left", fontsize=8)
a2 = ax[0, 0].twinx(); a2.bar(x + 0.2, mae, 0.4, color="#2471a3", label="erreur sur politiques non auditées"); a2.axhline(0.0265, color="gray", ls="--"); a2.legend(loc="upper right", fontsize=8)
a2.text(3.4, 0.0272, "ψ=1", fontsize=7, ha="right")
# 2. balayage ψ_civ
s = json.load(open("output/examples/identif_sweep.json")); m = np.array(s["mean"])
for i in range(m.shape[0]): ax[0, 1].plot(s["civ"], m[i], "o-", ms=3)
ax[0, 1].axvspan(1.12, 1.25, color="orange", alpha=0.15); ax[0, 1].set_xlabel("ψ_civ"); ax[0, 1].set_ylabel("score du moteur (6 politiques)")
ax[0, 1].set_title("ψ_civ est détectable (bruit moyenne de 10 parties : 0,0013)")
# 3. adversaires
a = json.load(open("output/adv_bench.json"))["5"]
lab = ["hist", "moy", "rob"]; w = 0.25
for j, (k, c) in enumerate((("J_hist", "#7f8c8d"), ("worst_in", "#2471a3"), ("worst_out", "#c0392b"))):
    ax[1, 0].bar(np.arange(3) + (j - 1) * w, [a[l][k] for l in lab], w, color=c, label={"J_hist": "contre l'adversaire historique", "worst_in": "pire humain dans la plage", "worst_out": "pire humain hors plage"}[k])
ax[1, 0].set_xticks(range(3)); ax[1, 0].set_xticklabels(["contre l'historique", "contre la moyenne μ", "robuste (max-min)"], fontsize=8)
ax[1, 0].set_title("Adversaires : prix et gain de la robustesse (m=5)"); ax[1, 0].legend(fontsize=7)
# 4. certificat
c = json.load(open("output/generic_r2b/summary.json"))["r2c"]
ks = list(c); ax[1, 1].bar(range(len(ks)), [c[k]["cert_median"] for k in ks], color="#c0392b", label="certificat 2δ̂ (médiane)")
ax[1, 1].bar(range(len(ks)), [c[k]["regret_median"] for k in ks], color="#27ae60", label="regret observé")
ax[1, 1].axhline(1, color="k", ls="--"); ax[1, 1].text(0, 1.03, "étendue de Z = 1 : au-dessus, le certificat est vide", fontsize=7)
ax[1, 1].set_xticks(range(len(ks))); ax[1, 1].set_xticklabels(ks, fontsize=7); ax[1, 1].legend(fontsize=8); ax[1, 1].set_title("Certificat de la borne contre regret réel")
plt.tight_layout(); plt.savefig("output/examples/resume_resultats.png", dpi=120)
