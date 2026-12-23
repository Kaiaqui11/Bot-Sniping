import numpy as np,pandas as pd,warnings,sys; warnings.filterwarnings("ignore")
import eng
from eng import IDX,S,C,sim,stats
CB=pd.read_pickle("npy/cb_btc.pkl").c.reindex(IDX)
bn=pd.Series(C[:,eng.BTC],index=IDX)
prem=(CB/bn-1)
p24=prem.rolling(24,min_periods=18).mean()
z=(p24-p24.rolling(720,min_periods=500).mean().shift(1))/p24.rolling(720,min_periods=500).std().shift(1)
tr=[]; T=len(IDX)
for i in np.nonzero((z>2).values)[0]:
    if i+25<T: tr.append((eng.BTC,i+1,i+25,None))
pers=sys.argv[1].split(",") if len(sys.argv)>1 else ["busca","validacao"]
for sc in ("projeto","sem_custo"):
    d,t=sim(tr,sc,w=1.0)
    for p in pers: print("CB1-premio-coinbase-24h",sc,p,stats(d,t,p))
r=pd.Series(eng.R[:,eng.BTC],index=IDX).groupby(IDX.floor("D")).apply(lambda x:np.prod(1+x)-1)
for p in pers:
    a,b=eng.PER[p]; x=r[(r.index>=a)&(r.index<b)]; print("REF BTC",p,"sharpe",round(x.mean()/x.std()*np.sqrt(365),2))
print("premio medio %",round(prem.mean()*100,3),"desvio",round(prem.std()*100,3))
