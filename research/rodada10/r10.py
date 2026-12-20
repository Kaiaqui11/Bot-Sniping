import numpy as np,pandas as pd,warnings; warnings.filterwarnings("ignore")
PER={"busca":("2021-02-01","2024-01-01"),"validacao":("2024-01-01","2025-01-01"),"teste":("2025-01-01","2026-12-01")}
def st(x,a,b):
    x=x[(x.index>=a)&(x.index<b)]; eq=(1+x).cumprod(); y=len(x)/365
    return dict(ret_ano=round((eq.iloc[-1]**(1/y)-1)*100,1),sharpe=round(x.mean()/x.std()*np.sqrt(365),2) if x.std()>0 else 0,queda=round((eq/eq.cummax()-1).min()*100,1))
def show(n,x,pers=("busca","validacao")):
    for p in pers: print(n,p,st(x,*PER[p]),flush=True)
# ---------- 2. volatilidade BTC ----------
H=pd.read_pickle("npy/c.pkl"); btc=H["BTCUSDT"].groupby(H.index.floor("D")).last()
r=btc.pct_change().fillna(0); vol=r.rolling(30).std()*np.sqrt(365)
mon=btc.index.weekday==0
def wk(w):  # so muda o peso nas segundas (decidido no fechamento)
    w=w.where(mon).ffill().fillna(0); return w
def run_w(w,c=0.00175):
    w=wk(w); return w.shift(1).fillna(0)*r - w.diff().abs().fillna(0)*c
med=vol.rolling(365,min_periods=200).median().shift(1)
ma200=btc.rolling(200).mean()
W={"V1":(0.40/vol).clip(upper=1),"V2":(vol<med).astype(float),"V3":((vol<med)&(btc>ma200)).astype(float)}
show("REF-BTC-comprar-manter",r)
for k,w in W.items(): show(k,run_w(w))
# ---------- 3. listagens vendidas ----------
C=pd.read_pickle("npy/f_c.pkl"); O=pd.read_pickle("npy/f_o.pkl"); Hh=pd.read_pickle("npy/f_h.pkl")
FU=pd.read_pickle("npy/fund_d.pkl").reindex(index=C.index,columns=C.columns).fillna(0)
import xs; EXC=xs.EXC
cols=[c for c in C.columns if c not in EXC and c.endswith("USDT")]
btcp=C["BTCUSDT"]; bma50=btcp.rolling(50).mean()
def listing(hold,need_weak=False,w=0.02,stop=0.5,cost=0.00195):
    pnl=pd.Series(0.0,index=C.index); n=0; outs=[]
    for s in cols:
        x=C[s].dropna()
        if len(x)<5: continue
        first=x.index[0]
        if first<pd.Timestamp("2020-09-01",tz="UTC"): continue   # contratos antigos (anteriores ao inicio dos dados) nao sao listagem
        e=x.index[2]                                             # fechamento do 3o dia
        if need_weak and not (btcp.get(e,np.nan)<bma50.get(e,np.nan)): continue
        p0=x.iloc[2]; days=x.index[3:3+hold]; prev=p0; sl=p0*(1+stop); ret=-cost
        pnl[e]-=w*cost; done=False
        for d in days:
            hi=Hh.at[d,s]; op=O.at[d,s]; cl=C.at[d,s]
            if np.isnan(cl): # deslistou: fecha no ultimo preco
                break
            if hi>=sl:
                px=max(sl,op)*1.01; pnl[d]+=w*(-(px-prev)/p0) - w*cost*px/p0 - w*FU.at[d,s]*0; done=True; break
            pnl[d]+=w*(-(cl-prev)/p0) + w*FU.at[d,s]*prev/p0; prev=cl
        if not done:
            last=days[-1] if len(days) else e
            pnl[last]-=w*cost*prev/p0
        outs.append((e,s,-(prev/p0-1) if not done else -(max(sl,op)*1.01/p0-1)))
    return pnl,pd.DataFrame(outs,columns=["e","s","r"])
for n,(h,wk_) in {"L1-30d":(30,False),"L2-90d":(90,False),"L3-30d-BTCfraco":(30,True)}.items():
    p,t=listing(h,wk_)
    for per in ("busca","validacao"):
        a,b=PER[per]; tt=t[(t.e>=a)&(t.e<b)]
        print(n,per,st(p,a,b),"ops",len(tt),"ret_medio_op",round(tt.r.mean()*100,1),"acerto",round((tt.r>0).mean()*100,1),flush=True)
    p.to_pickle(f"npy/res10_{n}.pkl")
