import sys,numpy as np,pandas as pd,warnings; warnings.filterwarnings("ignore")
import xs
from run9 import st,PER
MARG=1.3
def run(f,pers):
    days=xs.C.index; cur=pd.Series(dtype=float); W=pd.DataFrame(0.0,index=days,columns=xs.C.columns)
    for d in days:
        if d>=pd.Timestamp("2020-06-01",tz="UTC"):
            cur=f(d,cur)
        W.loc[d]=cur.reindex(xs.C.columns).fillna(0).values
    Wn=W/MARG; Wp=Wn.shift(1).fillna(0)
    pnl=(Wp*xs.FU).sum(1)   # perpetuo vendido recebe o funding (negativo = paga)
    turn=(Wn-Wn.shift(1).fillna(0)).abs().sum(1)
    pnl-=turn*(xs.CS+xs.CP)
    n=(W>0).sum(1)
    for p in pers:
        a,b=PER[p]; print(dict(regra="C1-carry-amplo-50",periodo=p,**st(pnl,a,b),posicoes_media=round(n[(n.index>=a)&(n.index<b)].mean(),1)),flush=True)
    return pnl
if __name__=="__main__":
    pnl=run(xs.carry_w(),sys.argv[1].split(",") if len(sys.argv)>1 else ["busca","validacao"]); pnl.to_pickle("npy/res_C1.pkl")
