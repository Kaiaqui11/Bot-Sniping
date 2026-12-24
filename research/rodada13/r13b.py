import numpy as np,pandas as pd,warnings,sys; warnings.filterwarnings("ignore")
import xs
PER={"busca":("2021-02-01","2024-01-01"),"validacao":("2024-01-01","2025-01-01"),"teste":("2025-01-01","2026-12-01")}
def st(x,a,b):
    x=x[(x.index>=a)&(x.index<b)]; eq=(1+x).cumprod(); y=len(x)/365
    return dict(ret_ano=round((eq.iloc[-1]**(1/y)-1)*100,1),sharpe=round(x.mean()/x.std()*np.sqrt(365),2),queda=round((eq/eq.cummax()-1).min()*100,1))
C=xs.C; R=xs.R
def brk(N):
    hi=C.rolling(N,min_periods=N).max(); lo=C.rolling(N,min_periods=N).min()
    f=(C-(hi+lo)/2)/(hi-lo); return f.ewm(span=max(2,N//4)).mean()
raw=(brk(20)+brk(40)+brk(80))/3
sc=(raw/raw.abs().expanding(200).mean()).clip(-2,2)
vol=R.ewm(span=36,min_periods=30).std()*np.sqrt(365)
def w_fn(long_only,N=10,vt=0.20,band=0.1):
    def f(d,cur):
        U=xs.universe(d,N); s=sc.loc[d,U]
        if long_only: s=s.clip(lower=0)
        w=(s*vt/vol.loc[d,U]/len(U)).fillna(0); tot=w.abs().sum()
        if tot>(1 if long_only else 2): w*=(1 if long_only else 2)/tot
        old=cur.reindex(U).fillna(0)
        if (w-old).abs().sum()<band*max(tot,1e-9): return None
        return w
    return f
pers=sys.argv[1].split(",") if len(sys.argv)>1 else ["busca","validacao"]
for n,lo,c,fu in (("CB-long-rompimento-Carver",True,xs.CS,False),("CB-LS-rompimento-Carver",False,xs.CP,True)):
    pnl,W=xs.bt(w_fn(lo),cost=c,funding=fu)
    for p in pers: print(n,p,st(pnl,*PER[p]),"exposicao media",round(W.abs().sum(1)[(W.index>=PER[p][0])&(W.index<PER[p][1])].mean(),2),flush=True)
