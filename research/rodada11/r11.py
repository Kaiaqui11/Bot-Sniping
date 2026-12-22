import numpy as np,pandas as pd,warnings,sys; warnings.filterwarnings("ignore")
import eng
from eng import IDX,S,NS,O,C,R,stats,bars
from rules import zret,roll_med_same_slot
eng.PER.update({"busca":("2022-01-01","2024-01-01"),"validacao":("2024-01-01","2025-01-01"),"teste":("2025-01-01","2026-12-01")})
OI=pd.read_pickle("npy/oi_h.pkl").reindex(index=IDX,columns=S).values
LS=pd.read_pickle("npy/ls_d.pkl").reindex(columns=S)
FD=pd.read_pickle("npy/fund_d.pkl").reindex(columns=S).fillna(0)
FH=FD.reindex(IDX.floor("D")).values/24.0   # funding por hora (aprox.)
FH=np.nan_to_num(FH)
T=len(IDX)
def sim_side(trades,cost,w=0.05):
    W=np.zeros((T,NS)); adj=np.zeros(T); busy=np.full(NS,-1); used=[];rets=[]
    for (s,e,x,side) in sorted(trades,key=lambda z:z[1]):
        if e<=busy[s] or x>=T: continue
        busy[s]=x-1; W[e:x,s]+=side*w; adj[e]-=w*cost; adj[x-1]-=w*cost
        f=FH[e:x,s].sum()
        r=side*(O[x,s]/O[e,s]-1)-2*cost-side*f; rets.append(r); used.append((s,e,x))
    hr=(W*R).sum(1)+adj-(W*FH).sum(1)
    d=pd.Series(hr,index=IDX).groupby(IDX.floor("D")).apply(lambda x: np.prod(1+x)-1)
    tr=pd.DataFrame(used,columns=["s","e","x"]); tr["r"]=rets; tr["t"]=IDX[tr.e]; return d,tr
o,h,l,c,v,end=bars(4); lr,z=zret(c,180)
oi4=OI[end]; doi=np.full_like(oi4,np.nan); doi[1:]=oi4[1:]/oi4[:-1]-1
def ev(mask,side,hold):
    tr=[]
    for j,s in zip(*np.nonzero(mask)):
        e=end[j]+1
        if e+hold<T: tr.append((s,e,e+hold,side))
    return tr
with np.errstate(invalid="ignore"):
    O1=ev((z<-2)&(doi<-0.03),+1,48)
    O2=ev((z>2)&(doi>0.05),-1,48)
# O3 multidao: z de 30 dias da razao diaria; decide no fim do dia -> entra 00:00 do dia seguinte
zl=((LS-LS.rolling(30,min_periods=20).mean().shift(1))/LS.rolling(30,min_periods=20).std().shift(1))
O3=[]
pos={t:i for i,t in enumerate(IDX)}
for d_,row in zl.iterrows():
    e=pos.get(d_+pd.Timedelta(days=1))
    if e is None or e+24>=T: continue
    for s,val in row.items():
        if val>2: O3.append((S.index(s),e,e+24,-1))
        elif val<-2: O3.append((S.index(s),e,e+24,+1))
RULES={"O1-flush-OI-compra-48h":(O1,0.00175),"O2-superaquecido-venda-48h":(O2,0.001),"O3-multidao-contraria-24h":(O3,0.001)}
pers=sys.argv[1].split(",") if len(sys.argv)>1 else ["busca","validacao"]
for n,(tr,c) in RULES.items():
    for nm,cc in (("projeto",c),("sem_custo",0.0)):
        d,t=sim_side(tr,cc)
        for p in pers: print(n,nm,p,stats(d,t,p),flush=True)
for p in pers: print("REF comprar-manter 20",p,eng.bh(p))
