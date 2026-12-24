import numpy as np, pandas as pd
from eng import *
import rules
d8,t8=sim(rules.vol_up(),beta_hedge=1.0)
S={"C1-carry":pd.read_pickle("npy/res_C1.pkl"),"L3-listagens":pd.read_pickle("npy/res10_L3-30d-BTCfraco.pkl"),"VOL4h-hedge":d8}
op=pd.read_pickle("npy/res11_OP1-straddle-semanal.pkl"); op.index=pd.to_datetime(op.index).floor("D")
if op.index.tz is None: op.index=op.index.tz_localize("UTC")
S["OP1-straddle"]=op.groupby(level=0).sum()
idx=pd.date_range("2021-02-01","2026-11-30",tz="UTC")
df=pd.DataFrame({k:v.reindex(idx).fillna(0) for k,v in S.items()})
bs=df[(df.index<"2024-01-01")]; iv=1/bs.std(); w=iv/iv.sum(); print("pesos",w.round(3).to_dict())
p=(df*w).sum(1)
def st(x,a,b):
    x=x[(x.index>=a)&(x.index<b)]; eq=(1+x).cumprod()
    return dict(ret_ano=round((eq.iloc[-1]**(365/len(x))-1)*100,1),sharpe=round(x.mean()/x.std()*np.sqrt(365),2),queda=round((eq/eq.cummax()-1).min()*100,1))
for k in list(df.columns)+["COMBINACAO"]:
    x=p if k=="COMBINACAO" else df[k]
    print(k,"busca",st(x,"2021-02-01","2024-01-01"),"val",st(x,"2024-01-01","2025-01-01"),"teste(contaminado)",st(x,"2025-01-01","2026-12-01"))
print("correlacoes busca\n",bs.corr().round(2))
