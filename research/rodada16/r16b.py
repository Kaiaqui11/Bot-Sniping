import numpy as np, pandas as pd, pickle
from eng import *
from r15 import simx
import xs
def st(x,a,b):
    x=x[(x.index>=pd.Timestamp(a,tz="UTC"))&(x.index<pd.Timestamp(b,tz="UTC"))]; eq=(1+x).cumprod()
    return dict(ret_ano=round((eq.iloc[-1]**(365/len(x))-1)*100,1),sharpe=round(x.mean()/x.std()*np.sqrt(365),2),queda=round((eq/eq.cummax()-1).min()*100,1))
# ---- breadth ----
C=xs.C; R=xs.R
btc=C["BTCUSDT"]; rb=btc.pct_change().fillna(0)
def breadth(ma,sm):
    above=(C>C.rolling(ma,min_periods=int(ma*0.8)).mean()).astype(float).where(C.notna())
    D=[]
    for d in C.index:
        U=xs.universe(d,30)
        D.append(above.loc[d,U].mean()*100 if len(U)>=10 else np.nan)
    return pd.Series(D,index=C.index).rolling(sm).mean()
out={}
for nm,(ma,sm) in {"BRDTH-30":(30,10),"BRDTH-26S":(182,30)}.items():
    D=breadth(ma,sm); pos=pd.Series(0.0,index=C.index); state=0; low=False; high=False
    for i,d in enumerate(C.index):
        x=D.iloc[i]
        if np.isnan(x): pos.iloc[i]=state; continue
        if x<20: low=True
        if x>80: high=True
        if state==0 and low and x>20: state=1; low=False; high=False
        elif state==1 and high and x<80: state=0; high=False; low=False
        pos.iloc[i]=state
    p=pos.shift(1).fillna(0)*rb-pos.diff().abs().fillna(0)*0.00175
    out[nm]=p
    print(nm,"busca",st(p,"2021-02-01","2024-01-01"),"val",st(p,"2024-01-01","2025-01-01"),"| BTC B&H busca",st(rb,"2021-02-01","2024-01-01"),"val",st(rb,"2024-01-01","2025-01-01"),"| tempo comprado busca %.0f%%"%(pos["2021-02-01":"2023-12-31"].mean()*100))
# ---- point & figure ----
o,h,l,c,v,end=bars(24); nb=len(c); box=np.log(1.02)
tr={"PF-L":[],"PF-LS":[]}
for s in range(NS):
    lc=np.log(c[:,s]); col=None; top=bot=None; prevX=None; prevO=None; sig=np.zeros(nb)
    for i in range(nb):
        x=lc[i]
        if np.isnan(x): continue
        if col is None: col=1; top=bot=x; continue
        if col==1:
            if x>=top+box: top=top+box*np.floor((x-top)/box)
            elif x<=top-3*box:
                prevX=top; col=-1; bot=top-box*np.floor((top-x)/box)
        else:
            if x<=bot-box: bot=bot-box*np.floor((bot-x)/box)
            elif x>=bot+3*box:
                prevO=bot; col=1; top=bot+box*np.floor((x-bot)/box)
        if col==1 and prevX is not None and top>prevX: sig[i]=1
        if col==-1 and prevO is not None and bot<prevO: sig[i]=-1
    state=0; ent=None
    for i in range(1,nb-1):
        new=1 if sig[i]==1 else (-1 if sig[i]==-1 else state)
        if new!=state:
            if state!=0:
                e=end[ent]+1; x_=end[i]+1
                if state==1: tr["PF-L"].append((s,e,None,x_,None,1,COST["projeto"]))
                tr["PF-LS"].append((s,e,None,x_,None,state,0.001))
            state=new; ent=i
for nm,t in tr.items():
    d,tt=simx(t); print(nm,"busca",stats(d,tt,"busca"),"val",stats(d,tt,"validacao"))
pickle.dump((out,tr),open("npy/res16b.pkl","wb"))
