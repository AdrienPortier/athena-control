import json, numpy as np, matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
R=json.load(open("output/generic/results.json"))
dims=sorted({r["D"] for r in R}); nus=sorted({r["nu"] for r in R})
fig,ax=plt.subplots(2,3,figsize=(14,7.5),sharex=True)
col={3:"tab:blue",6:"tab:orange",12:"tab:green"}
summ=[]
for j,(key,title) in enumerate((("psi_err","max |ψ̂_k − ψ*|"),("sup_disc","sup discrepancy |J_H − J_A(ψ̂_k)| (1500 test policies)"),("regret","gap to the optimum J_H* − J_H(θ̂_k)"))):
    for i,nu in enumerate(nus):
        a=ax[i][j]
        for D in dims:
            rs=[r for r in R if r["D"]==D and r["nu"]==nu]
            M=np.array([[x[key] for x in r["rows"]] for r in rs]); ks=np.arange(M.shape[1])
            a.plot(ks,np.median(M,0),"o-",color=col[D],label=f"D={D}"); a.fill_between(ks,np.percentile(M,25,0),np.percentile(M,75,0),color=col[D],alpha=.15)
            if key=="regret":
                a.axhline(np.median([r["regret_nocal"] for r in rs]),color=col[D],ls="--",lw=1)
                a.axhline(np.median([r["regret_direct"] for r in rs]),color=col[D],ls=":",lw=1.5)
        if key=="sup_disc" and nu>0: a.axhline(nu,color="k",ls="--",lw=1,label="ν")
        a.set_title(f"{title}\nν={nu}",fontsize=9); a.set_xlabel("iteration k"); a.legend(fontsize=7)
fig.suptitle("Generic benchmark (median and quartiles over %d repetitions; gap to the optimum panels: dashed = no calibration, dotted = direct search in the game, same budget)"%len(rs),fontsize=10)
plt.tight_layout(); plt.savefig("output/generic/convergence.png",dpi=110)
for D in dims:
    for nu in nus:
        rs=[r for r in R if r["D"]==D and r["nu"]==nu]; f=lambda k:float(np.median([r["rows"][-1][k] for r in rs]))
        summ.append((D,nu,len(rs),rs[0]["B"],f("psi_err"),f("sup_disc"),f("regret"),float(np.median([r["regret_nocal"] for r in rs])),float(np.median([r["regret_direct"] for r in rs]))))
        print("D=%d nu=%.2f n=%d B=%d psi_err=%.3f sup_disc=%.3f regret=%.3f nocal=%.3f direct=%.3f"%summ[-1])
json.dump(summ,open("output/generic/summary.json","w"))
