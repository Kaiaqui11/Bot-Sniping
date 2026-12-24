import numpy as np, pandas as pd
from eng import *
from r15 import simx
import r11
bd=pd.read_pickle("npy/bookdepth_h.pkl"); bd.index.name="h"
T=len(IDX); tz=IDX.tz
D={k:bd.reset_index().pivot_table(index="h",columns="s",values=k).reindex(columns=S) for k in ("D1","D5")}
for k in D: D[k].index=D[k].index.tz_localize("UTC"); D[k]=D[k].reindex(IDX)
Z={k:((D[k]-D[k].rolling(720,min_periods=360).mean())/D[k].rolling(720,min_periods=360).std()).values for k in D}
# diagnostico (so busca = 2023)
ins=(IDX>=pd.Timestamp("2023-01-01",tz=tz))&(IDX<pd.Timestamp("2024-01-01",tz=tz))
print("DIAGNOSTICO busca 2023: retorno medio futuro (abertura h+1 -> h+1+H) por decil de z")
for k in Z:
    for Hh in (1,4,24):
        fwd=np.full_like(O,np.nan); fwd[:-(Hh+1)]=O[Hh+1:]/O[1:-Hh]-1
        z=Z[k][ins].ravel(); f=fwd[ins].ravel(); ok=~np.isnan(z)&~np.isnan(f)
        q=pd.qcut(z[ok],10,labels=False); m=pd.Series(f[ok]).groupby(q).mean()*100
        ic=np.corrcoef(z[ok],f[ok])[0,1]
        print(k,f"{Hh}h IC={ic:.3f}","decil1 %.3f%% decil10 %.3f%% | z>=2 %.3f%% (n=%d) z<=-2 %.3f%% (n=%d)"%(m.iloc[0],m.iloc[-1],np.mean(f[ok][z[ok]>=2])*100,(z[ok]>=2).sum(),np.mean(f[ok][z[ok]<=-2])*100,(z[ok]<=-2).sum()))
def per(p):
    P={"busca":("2023-01-01","2024-01-01"),"validacao":("2024-01-01","2025-01-01")}; return P
import eng
eng.PER["busca"]=("2023-01-01","2024-01-01")
def ev(k,both,cost_long):
    z=Z[k]; tr=[]
    for s in range(NS):
        busy=-1
        for h in np.where(z[:,s]>=2)[0]:
            e=h+1; 
            if e<=busy or e+24>=T: continue
            tr.append((s,e,None,e+24,None,1,cost_long)); busy=e+23
        if both:
            for h in np.where(z[:,s]<=-2)[0]:
                e=h+1
                if e+24>=T: continue
                tr.append((s,e,None,e+24,None,-1,0.001))
    return tr
out={}
for k in ("D1","D5"):
    out[f"OBI{k[1]}-L"]=ev(k,False,COST["projeto"])
    trs=ev(k,True,0.001); out[f"OBI{k[1]}-LS"]=trs
for nm,tr in out.items():
    d,t=simx(tr); print(nm,"| busca 2023",stats(d,t,"busca"),"| val",stats(d,t,"validacao"),flush=True)
# XS semanal
D5d=D["D5"].groupby(IDX.floor("D")).mean()
wk=D5d.resample("W-MON",label="left",closed="left").mean()
tr=[]
mon=[i for i in range(T) if IDX[i].weekday()==0 and IDX[i].hour==0]
for i in mon:
    t0=IDX[i]; prev=wk[wk.index<t0-pd.Timedelta(days=6)]
    if len(prev)==0: continue
    row=prev.iloc[-1].dropna()
    if len(row)<12 or i+168>=T: continue
    s_=row.sort_values()
    for nm_ in s_.index[-4:]: tr.append((S.index(nm_),i,None,i+168,None,1,0.001))
    for nm_ in s_.index[:4]: tr.append((S.index(nm_),i,None,i+168,None,-1,0.001))
d,t=simx(tr,w=0.125); print("OBI5-XS | busca 2023",stats(d,t,"busca"),"| val",stats(d,t,"validacao"))
print("B&H 20 busca 2023",bh("busca"),"val",bh("validacao"))
