import json, glob, numpy as np, matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
R=[]
for f in glob.glob("output/generic_long/*.json"): R+=json.load(open(f))
dims=sorted({r["D"] for r in R}); nus=sorted({r["nu"] for r in R})
col=dict(zip(dims,["tab:blue","tab:orange","tab:green","tab:red"]))
fig,ax=plt.subplots(2,3,figsize=(15,8),sharex=True)
for j,(key,title,logy) in enumerate((("psi_err","max |ψ̂_k − ψ*|",False),("sup_disc","sup discrepancy |J_H − J_A(ψ̂_k)|",True),("regret","gap to the optimum J_H* − J_H(θ̂_k)",True))):
    for i,nu in enumerate(nus):
        a=ax[i][j]
        for D in dims:
            rs=[r for r in R if r["D"]==D and r["nu"]==nu]
            if not rs: continue
            n=min(len(r["rows"]) for r in rs)
            M=np.array([[x[key] for x in r["rows"][:n]] for r in rs]); g=np.array([x["games"] for x in rs[0]["rows"][:n]])
            a.plot(g,np.median(M,0),"-",color=col[D],label=f"D={D} (n={len(rs)})",lw=1.6); a.fill_between(g,np.percentile(M,25,0),np.percentile(M,75,0),color=col[D],alpha=.13)
            if key=="regret": a.axhline(np.median([r["regret_direct"] for r in rs]),color=col[D],ls=":",lw=1.2)
        if key=="sup_disc" and nu>0: a.axhline(nu,color="k",ls="--",lw=1,label="ν")
        a.set_xscale("log")
        if logy: a.set_yscale("log")
        a.set_title(f"{title}   ν={nu}",fontsize=9); a.set_xlabel("games played in the black box (log scale; one iteration = 300 games)"); a.legend(fontsize=7); a.grid(alpha=.2,which="both")
fig.suptitle("Generic benchmark, long runs (median, quartiles); dotted: direct search with the same number of games at the end",fontsize=10)
plt.tight_layout(); plt.savefig("output/generic_long/convergence_long.png",dpi=105)
