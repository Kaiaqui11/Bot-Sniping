import sys,numpy as np,pandas as pd,warnings; warnings.filterwarnings("ignore")
import xs
PER={"busca":("2021-02-01","2024-01-01"),"validacao":("2024-01-01","2025-01-01"),"teste":("2025-01-01","2026-12-01")}
def st(x,a,b):
    x=x[(x.index>=a)&(x.index<b)]; eq=(1+x).cumprod(); y=len(x)/365
    return dict(ret_ano=round((eq.iloc[-1]**(1/y)-1)*100,1),sharpe=round(x.mean()/x.std()*np.sqrt(365),2) if x.std()>0 else 0,queda=round((eq/eq.cummax()-1).min()*100,1))
def bh_univ(N=30):
    def f(d,cur):
        U=xs.universe(d,N); return pd.Series(1/len(U),index=U)
    return f
R={
 "X1-top5-4sem-30-socomprado": (xs.mom_w(28,30,long_only=True),xs.CS,False),
 "X2-LS-quintil-4sem-30": (xs.mom_w(28,30),xs.CP,True),
 "X3-LS-residual-4sem-30": (xs.mom_w(28,30,resid=True),xs.CP,True),
 "X4-LS-quintil-1sem-30": (xs.mom_w(7,30),xs.CP,True),
 "X5-LS-quintil-4sem-50": (xs.mom_w(28,50),xs.CP,True),
 "T1-tendencia-lenta-10": (xs.trend_w(),xs.CP,True),
 "REF-comprar-manter-30": (bh_univ(30),xs.CS,False),
}
pers=sys.argv[2].split(",") if len(sys.argv)>2 else ["busca","validacao"]
rows=[]
for n,(f,c,fund) in R.items():
    if len(sys.argv)>1 and sys.argv[1]!="all" and sys.argv[1] not in n: continue
    reb="W-MON"
    pnl,W=xs.bt(f,reb=reb,cost=c,funding=fund)
    to=(W-W.shift(1).fillna(0)).abs().sum(1)
    for p in pers:
        a,b=PER[p]; r=dict(regra=n,periodo=p,**st(pnl,a,b),giro_ano=round(to[(to.index>=a)&(to.index<b)].sum()/((pd.Timestamp(b)-pd.Timestamp(a)).days/365),1))
        rows.append(r); print(r,flush=True)
    pnl.to_pickle(f"npy/res_{n}.pkl")
pd.DataFrame(rows).to_csv(f"res9_{sys.argv[1] if len(sys.argv)>1 else 'all'}.csv",index=False)
