import numpy as np, pandas as pd
import xs
from xs import C,R,QV,universe,bt
def stat(p,a,b):
    x=p[(p.index>=pd.Timestamp(a,tz="UTC"))&(p.index<pd.Timestamp(b,tz="UTC"))]; eq=(1+x).cumprod()
    return dict(ret_ano=round((eq.iloc[-1]**(365/len(x))-1)*100,1),sharpe=round(x.mean()/x.std()*np.sqrt(365),2),queda=round((eq/eq.cummax()-1).min()*100,1))
r=R.fillna(0); b=r["BTCUSDT"]
beta=(r.rolling(90,min_periods=60).cov(b)).div(b.rolling(90,min_periods=60).var(),axis=0)
vol=R.rolling(90,min_periods=60).std()
adv30=QV.rolling(30,min_periods=20).mean()
amih=(R.abs()/QV.replace(0,np.nan)).rolling(30,min_periods=20).mean()
def qsplit(m,q=0.2):
    s=m.dropna().sort_values(); k=max(1,int(len(s)*q)); return s.index[:k],s.index[-k:]
def bab(d,cur):
    U=universe(d,30); bt_=beta.loc[d,U].dropna()
    if len(bt_)<10: return None
    lo,hi=qsplit(bt_); bl=max(bt_[lo].mean(),0.2); bh=bt_[hi].mean()
    wl=min(0.5/bl,2.0)/len(lo); wh=min(0.5/bh,2.0)/len(hi)
    return pd.concat([pd.Series(wl,index=lo),pd.Series(-wh,index=hi)])
def lowvol(d,cur):
    U=universe(d,30); v=vol.loc[d,U].dropna()
    if len(v)<10: return None
    return pd.Series(1/6,index=v.sort_values().index[:6])
def ls_on(metric,N=100,long_only=False):
    def f(d,cur):
        U=universe(d,N); m=metric.loc[d,U].dropna()
        if len(m)<30: return None
        lo,hi=qsplit(m)
        if long_only: return pd.Series(1/len(lo),index=lo)
        return pd.concat([pd.Series(0.5/len(lo),index=lo),pd.Series(-0.5/len(hi),index=hi)])
    return f
def ew(N):
    def f(d,cur):
        U=universe(d,N); return pd.Series(1/len(U),index=U) if len(U)>=10 else None
    return f
rules={"BAB-30":(bab,0.001,True),"LOWVOL-30":(lowvol,0.00175,False),
 "SIZE-100":(ls_on(adv30),0.001,True),        # menor volume comprado (ponta baixa = lo)
 "ILLIQ-100":(ls_on(-amih),0.001,True),       # mais iliquido = maior amihud -> -amih menor = lo comprado
 "SIZE-100-long":(ls_on(adv30,long_only=True),0.00175,False),
 "REF-B&H-30":(ew(30),0.00175,False),"REF-B&H-100":(ew(100),0.00175,False)}
for k,(f,c,fu) in rules.items():
    p,W=bt(f,cost=c,funding=fu)
    print(k,"busca",stat(p,"2021-02-01","2024-01-01"),"val",stat(p,"2024-01-01","2025-01-01"),flush=True)
