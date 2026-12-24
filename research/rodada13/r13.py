import numpy as np,pandas as pd,warnings,sys,collections; warnings.filterwarnings("ignore")
import eng, lmw
from eng import IDX,S,NS,C,bars,sim,stats
import r11  # sim_side, periodos de busca 2022? -> redefinir abaixo
eng.PER.update({"busca":("2021-02-01","2024-01-01"),"validacao":("2024-01-01","2025-01-01"),"teste":("2025-01-01","2026-12-01")})
T=len(IDX); pers=sys.argv[1].split(",") if len(sys.argv)>1 else ["busca","validacao"]
res={}
for k,hold in ((24,10),(4,12)):
    o,h,l,c,v,end=bars(k); buys=[];sells=[];cnt=collections.Counter()
    for s in range(NS):
        for j,pat in lmw.scan(c[:,s]):
            e=end[j]+1; x=e+hold*k
            if x>=T: continue
            cnt[pat]+=1
            (buys if pat in lmw.BUY else sells).append((s,e,x))
    print(f"candles {k}h: padroes encontrados",dict(cnt))
    tag="D" if k==24 else "4h"
    d,t=sim([(s,e,x,None) for s,e,x in buys],"projeto"); res[f"PAT-{tag}-compra"]=(d,t)
    d2,t2=r11.sim_side([(s,e,x,-1) for s,e,x in sells],0.001); res[f"PAT-{tag}-venda"]=(d2,t2)
    d3,t3=sim([(s,e,x,None) for s,e,x in buys],"sem_custo"); res[f"PAT-{tag}-compra(sem custo)"]=(d3,t3)
    d4,t4=r11.sim_side([(s,e,x,-1) for s,e,x in sells],0.0); res[f"PAT-{tag}-venda(sem custo)"]=(d4,t4)
for n,(d,t) in res.items():
    for p in pers: print(n,p,stats(d,t,p),flush=True)
for p in pers: print("REF comprar-manter 20",p,eng.bh(p))
