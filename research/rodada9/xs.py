"""Caminho 3 (momentum relativo semanal) e T1 (tendencia lenta cripto) e C1 (carry amplo). Diario, perpetuos."""
import numpy as np,pandas as pd,sys
C=pd.read_pickle("npy/f_c.pkl"); QV=pd.read_pickle("npy/f_qv.pkl"); FU=pd.read_pickle("npy/fund_d.pkl").reindex(C.index).fillna(0)
EXC={"USDCUSDT","BUSDUSDT","TUSDUSDT","FDUSDUSDT","USDPUSDT","DAIUSDT","XAUUSDT","XAGUSDT","PAXGUSDT","XAUTUSDT","SPYUSDT","QQQUSDT","AAPLUSDT","AMZNUSDT","GOOGLUSDT","METAUSDT","NVDAUSDT","TSLAUSDT","MSTRUSDT","COINUSDT","HOODUSDT","CLUSDT","NATGASUSDT","BTCDOMUSDT","DEFIUSDT","USDEUSDT","EURUSDT","GBPUSDT","AUDUSDT"}
C=C[[c for c in C.columns if c not in EXC and c.endswith("USDT")]]
C=C[C.index>="2020-01-01"]; QV=QV.reindex(index=C.index,columns=C.columns); FU=FU.reindex(columns=C.columns).fillna(0)
R=C.pct_change(fill_method=None)
# lacunas/deslistagem: retorno do ultimo dia antes de sumir = 0 (conservador nao adicionado); salto absurdo limitado
R=R.clip(-0.9,3.0)
age=C.notna().cumsum()
ADV=QV.rolling(30,min_periods=20).mean().shift(1)
CP,CS=0.001,0.00175
def universe(d,N):
    a=ADV.loc[d]; ok=(age.loc[d]>=60)&a.notna()&C.loc[d].notna()
    return a[ok].sort_values(ascending=False).index[:N]
def bt(weights_fn,reb="W-MON",cost=CP,funding=True):
    days=C.index; W=pd.DataFrame(0.0,index=days,columns=C.columns); cur=pd.Series(0.0,index=C.columns)
    rebs=set(pd.date_range(days[0],days[-1],freq=reb,tz="UTC")) if reb else set(days)
    for d in days:
        if d in rebs and d>=pd.Timestamp("2020-06-01",tz="UTC"):
            new=weights_fn(d,cur)
            if new is not None: cur=new.reindex(C.columns).fillna(0)
        W.loc[d]=cur.values
    Wp=W.shift(1).fillna(0)   # peso decidido no fechamento do dia d vale para o retorno do dia d+1
    pnl=(Wp*R.fillna(0)).sum(1)
    # perpetuo vendido recebe funding positivo; comprado paga
    if funding: pnl-= (Wp*FU).sum(1)
    turn=(W-W.shift(1).fillna(0)).abs().sum(1)
    return pnl-turn*cost, W
def mom_w(look,N,q=0.2,resid=False,long_only=False,top=5):
    lr=np.log(C).diff()
    beta=None
    if resid:
        b=lr["BTCUSDT"]; cov=lr.rolling(90,min_periods=60).cov(b); var=b.rolling(90,min_periods=60).var(); beta=cov.div(var,axis=0)
    def f(d,cur):
        U=universe(d,N)
        if len(U)<10: return None
        m=C.loc[d,U]/C.shift(look).loc[d,U]-1
        if resid:
            mb=C.loc[d,"BTCUSDT"]/C.shift(look).loc[d,"BTCUSDT"]-1; m=m-beta.loc[d,U].fillna(1)*mb
        m=m.dropna()
        if long_only:
            w=pd.Series(1/top,index=m.sort_values().index[-top:]); return w
        k=max(1,int(len(m)*q)); s=m.sort_values()
        w=pd.concat([pd.Series(0.5/k,index=s.index[-k:]),pd.Series(-0.5/k,index=s.index[:k])]); return w
    return f
def trend_w(N=10,vt=0.20,band=0.1):
    vol=R.ewm(span=36,min_periods=30).std()*np.sqrt(365)
    def fc(f): return (C.ewm(span=f).mean()-C.ewm(span=4*f).mean())/(C*R.ewm(span=36).std())
    raw=sum(fc(f) for f in (16,32,64))/3; sc=(raw/raw.abs().expanding(200).mean()).clip(-2,2)
    def f(d,cur):
        U=universe(d,N); w=(sc.loc[d,U]*vt/vol.loc[d,U]/len(U)).fillna(0)
        tot=w.abs().sum()
        if tot>2: w*=2/tot
        old=cur.reindex(U).fillna(0)
        if (w-old).abs().sum()<band*max(tot,1e-9): return None
        return w
    return f
SPOT=set(open("spot_syms.txt").read().split())
def has_spot(p):
    import re
    b=re.sub(r"^(1000000|1000|1M)","",p)
    return p in SPOT or b in SPOT
def carry_w(N=50,inn=0.15,out=0.05,maxn=10):
    f7=FU.rolling(7).mean()*365   # funding anualizado (soma diaria x 365)
    def f(d,cur):
        U=universe(d,N); a=f7.loc[d,[u for u in U if has_spot(u)]].dropna()
        held=[s for s in cur.index if cur[s]>0]
        keep=[s for s in held if f7.loc[d,s]>out and s in U]
        cand=[s for s in a.sort_values(ascending=False).index if a[s]>inn and s not in keep]
        sel=keep+cand[:max(0,maxn-len(keep))]
        return pd.Series(0.1,index=sel) if sel else pd.Series(dtype=float)
    return f
