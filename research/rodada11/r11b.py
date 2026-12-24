import numpy as np,pandas as pd,warnings; warnings.filterwarnings("ignore")
from math import erf,sqrt
N=lambda x:0.5*(1+erf(x/sqrt(2)))
H=pd.read_pickle("npy/c.pkl"); O=pd.read_pickle("npy/o.pkl")
DV=pd.read_pickle("npy/dvol.pkl")
PER={"busca":("2021-04-01","2024-01-01"),"validacao":("2024-01-01","2025-01-01"),"teste":("2025-01-01","2026-12-01")}
def stw(x,a,b,k=52):
    x=x[(x.index>=a)&(x.index<b)]; eq=(1+x).cumprod(); y=(x.index[-1]-x.index[0]).days/365
    return dict(ops=len(x),ret_ano=round((eq.iloc[-1]**(1/y)-1)*100,1),sharpe=round(x.mean()/x.std()*np.sqrt(k),2),queda=round((eq/eq.cummax()-1).min()*100,1),pior_semana=round(x.min()*100,1))
fr=[t for t in O.index if t.weekday()==4 and t.hour==8 and t>=pd.Timestamp("2021-04-01",tz="UTC")]
def straddle(filter_vrp=False,w=0.10):
    rows=[]
    for t0 in fr:
        t1=t0+pd.Timedelta(days=7)
        if t1 not in O.index: break
        r=0
        for a in ("BTC","ETH"):
            S=O.at[t0,a+"USDT"]; ST=O.at[t1,a+"USDT"]
            d=t0.normalize()-pd.Timedelta(days=1)
            if d not in DV.index or np.isnan(S) or np.isnan(ST): continue
            iv=DV.at[d,a]/100-0.01
            if filter_vrp:
                px=H[a+"USDT"][:t0]; rv=np.log(px.iloc[-720:]).diff().std()*np.sqrt(24*365)
                if iv-rv<0.05: continue
            sT=iv*sqrt(7/365); prem=2*S*(N(sT/2)-N(-sT/2))
            fee=min(0.0003*S,0.125*prem/2)*2 + 0.00015*S*2
            r+=w*(prem-abs(ST-S)-fee)/S
        rows.append((t0,r))
    return pd.Series(dict(rows))
for n,f in (("OP1-straddle-semanal",False),("OP2-straddle-so-com-premio-de-vol",True)):
    s=straddle(f)
    for p in ("busca","validacao"): print(n,p,stw(s,*PER[p]),flush=True)
    s.to_pickle(f"npy/res11_{n}.pkl")
# ---- ST1 stablecoins ----
ST=pd.read_pickle("npy/stable.pkl"); ST.index=ST.index.normalize()
btc=H["BTCUSDT"].groupby(H.index.floor("D")).last(); r=btc.pct_change().fillna(0)
sig=(ST/ST.shift(28)-1).reindex(btc.index).ffill().shift(2)   # 2 dias de folga: so usa dado ja publicado
w=(sig>0).astype(float).where(btc.index.weekday==0).ffill().fillna(0)
pnl=w.shift(1).fillna(0)*r-w.diff().abs().fillna(0)*0.00175
def std_(x,a,b):
    x=x[(x.index>=a)&(x.index<b)]; eq=(1+x).cumprod(); y=len(x)/365
    return dict(ret_ano=round((eq.iloc[-1]**(1/y)-1)*100,1),sharpe=round(x.mean()/x.std()*np.sqrt(365),2),queda=round((eq/eq.cummax()-1).min()*100,1))
P2={"busca":("2021-02-01","2024-01-01"),"validacao":("2024-01-01","2025-01-01")}
for p,(a,b) in P2.items(): print("ST1-stablecoins-4sem",p,std_(pnl,a,b),"| BTC comprar-manter",std_(r,a,b), "| tempo comprado",round(w[(w.index>=a)&(w.index<b)].mean()*100),"%")
pnl.to_pickle("npy/res11_ST1.pkl")
