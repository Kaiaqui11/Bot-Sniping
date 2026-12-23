import numpy as np,pandas as pd,warnings; warnings.filterwarnings("ignore")
O=pd.read_pickle("npy/o.pkl")
FOMC="""2021-01-27 2021-03-17 2021-04-28 2021-06-16 2021-07-28 2021-09-22 2021-11-03 2021-12-15
2022-01-26 2022-03-16 2022-05-04 2022-06-15 2022-07-27 2022-09-21 2022-11-02 2022-12-14
2023-02-01 2023-03-22 2023-05-03 2023-06-14 2023-07-26 2023-09-20 2023-11-01 2023-12-13
2024-01-31 2024-03-20 2024-05-01 2024-06-12 2024-07-31 2024-09-18 2024-11-07 2024-12-18
2025-01-29 2025-03-19 2025-05-07 2025-06-18 2025-07-30 2025-09-17 2025-10-29 2025-12-10
2026-01-28 2026-03-18 2026-04-29 2026-06-17 2026-07-29 2026-09-16 2026-10-28""".split()
import zoneinfo
NY=zoneinfo.ZoneInfo("America/New_York")
def ev(sym,c=0.00175,pers=("busca","validacao")):
    rows=[]
    for d in FOMC:
        t=pd.Timestamp(d+" 14:00",tz=NY).tz_convert("UTC")
        e=t-pd.Timedelta(hours=24)
        if t not in O.index or e not in O.index: continue
        r=O.at[t,sym]/O.at[e,sym]*(1-c)/(1+c)-1
        rows.append((t,r))
    s=pd.Series(dict(rows))
    P={"busca":("2021","2023"),"validacao":("2024","2024"),"teste":("2025","2026")}
    for p in pers:
        a,b=P[p]; x=s[(s.index.year>=int(a))&(s.index.year<=int(b))]
        print(sym,p,"eventos",len(x),"media %",round(x.mean()*100,3),"t",round(x.mean()/x.std()*np.sqrt(len(x)),2),"acerto",round((x>0).mean()*100))
    return s
import sys
pers=tuple(sys.argv[1].split(",")) if len(sys.argv)>1 else ("busca","validacao")
for sym in ("BTCUSDT","ETHUSDT"):
    ev(sym,pers=pers); ev(sym,0.0,pers=("busca",))
# ---- B1/B2 ----
QC=pd.read_pickle("npy/q_c.pkl"); H=pd.read_pickle("npy/c.pkl")
SP=H.groupby(H.index.floor("D")).last()["BTCUSDT"]
prem=pd.Series(index=SP.index,dtype=float)
qs=sorted([c for c in QC.columns if c.startswith("BTCUSDT_")],key=lambda c:c.split("_")[1])
for d in SP.index:
    for q in qs:
        exp=pd.Timestamp("20"+q.split("_")[1],tz="UTC"); dte=(exp-d).days
        if dte<30 or d not in QC.index or np.isnan(QC.at[d,q]): continue
        prem[d]=(QC.at[d,q]/SP[d]-1)*365/dte; break
prem=prem.ffill(limit=3)
r=SP.pct_change().fillna(0); mon=SP.index.weekday==0
def run(w,c=0.00175):
    w=w.where(mon).ffill().fillna(0); return w.shift(1).fillna(0)*r-w.diff().abs().fillna(0)*c, w
def st(x,a,b):
    x=x[(x.index>=a)&(x.index<b)]; eq=(1+x).cumprod(); y=len(x)/365
    return dict(ret_ano=round((eq.iloc[-1]**(1/y)-1)*100,1),sharpe=round(x.mean()/x.std()*np.sqrt(365),2),queda=round((eq/eq.cummax()-1).min()*100,1))
med=prem.rolling(365,min_periods=180).median().shift(1)
w1=(prem<med).astype(float).where(med.notna())
w2=pd.Series(np.nan,index=SP.index); cur=0.0
for d in SP.index:
    p=prem.get(d,np.nan)
    if not np.isnan(p):
        if p<0.05: cur=1.0
        elif p>0.15: cur=0.0
    w2[d]=cur
PER={"busca":("2021-02-01","2024-01-01"),"validacao":("2024-01-01","2025-01-01"),"teste":("2025-01-01","2026-12-01")}
for p in pers:
    if p in PER: print("REF BTC",p,st(r,*PER[p]))
for n,w in (("B1-premio-abaixo-mediana",w1.fillna(0)),("B2-premio-5-15",w2)):
    x,ww=run(w)
    for p in pers:
        if p in PER: print(n,p,st(x,*PER[p]),"tempo comprado",round(ww[(ww.index>=PER[p][0])&(ww.index<PER[p][1])].mean()*100),"%")
