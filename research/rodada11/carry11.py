import sys,numpy as np,pandas as pd,warnings; warnings.filterwarnings("ignore")
import xs
from run9 import st,PER
f7=xs.FU.rolling(7).mean()*365
def carry_euf(N=50,inn=0.15,maxn=10,on=0.20,off=0.10):
    state={"on":False}
    def f(d,cur):
        U20=xs.universe(d,20); m=f7.loc[d,U20].median()
        if not state["on"] and m>on: state["on"]=True
        elif state["on"] and m<off: state["on"]=False
        if not state["on"]: return pd.Series(dtype=float)
        U=xs.universe(d,N); a=f7.loc[d,[u for u in U if xs.has_spot(u)]].dropna()
        held=[s for s in cur.index if cur[s]>0 and s in a.index and a[s]>0.05]
        cand=[s for s in a.sort_values(ascending=False).index if a[s]>inn and s not in held]
        sel=held+cand[:max(0,maxn-len(held))]
        return pd.Series(0.1,index=sel) if sel else pd.Series(dtype=float)
    return f
import carry9
p=carry9.run.__wrapped__ if hasattr(carry9.run,"__wrapped__") else None
