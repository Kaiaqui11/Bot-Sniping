import pandas as pd,numpy as np,warnings; warnings.filterwarnings("ignore")
import trend as T
C=pd.read_pickle("npy/yf_c.pkl"); C.index=C.index.tz_convert(None).normalize()
C=C.groupby(C.index).last().ffill(limit=5)
# dias sem negociacao em todos -> fora; retornos de dias sem preco = 0 (ffill)
SPREAD=pd.Series({"XAU":0.0002,"XAG":0.0005,"SP500":0.0002,"NASDAQ100":0.0002,"DAX":0.0002,"NIKKEI":0.0002,"BRENT":0.0005,"TNOTE10":0.0002})
PER={"busca":("2012-01-01","2021-01-01"),"validacao":("2021-01-01","2024-01-01"),"teste":("2024-01-01","2026-12-01")}
import sys
pers=sys.argv[1].split(",") if len(sys.argv)>1 else ["busca","validacao"]
def run(rule,lo):
    w,r=T.positions(C,rule,lo)
    w1=w.shift(1).fillna(0); pnl=(w1*r.fillna(0)).sum(1)
    turn=(w-w.shift(1).fillna(0)).abs()
    cost=(turn*SPREAD).sum(1)+(w1.clip(lower=0)*0.04+(-w1).clip(lower=0)*0.01).sum(1)/252
    return pnl-cost,w
bh=C.pct_change().fillna(0).mean(1)
for p in pers: print("REF-comprar-manter-igual-peso",p,T.st(bh,*PER[p]))
for rule,lo,n in [("M1",False,"M1-EWMAC8/32-LS"),("M1",True,"M2-EWMAC8/32-long"),("M3",False,"M3-EWMAC-lento-LS"),("M3",True,"M4-EWMAC-lento-long"),("M5",False,"M5-TSMOM12m-LS"),("M5",True,"M6-TSMOM12m-long")]:
    d,w=run(rule,lo)
    for p in pers: print(n,p,T.st(d,*PER[p]),"exposicao media",round(w.abs().sum(1)[(w.index>=PER[p][0])&(w.index<PER[p][1])].mean(),2))
    d.to_pickle(f"npy/res10_{n.replace('/','-')}.pkl")
