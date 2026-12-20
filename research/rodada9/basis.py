import numpy as np,pandas as pd
QC=pd.read_pickle("npy/q_c.pkl"); H=pd.read_pickle("npy/c.pkl")
SP=H.groupby(H.index.floor("D")).last()   # fechamento diario Spot (hora 23)
CS,CF,MARG=0.00175,0.001,1.3
def run(asset,thr=0.05,mind=30):
    qs=sorted([c for c in QC.columns if c.startswith(asset+"USDT_")],key=lambda c:c.split("_")[1])
    S=SP[asset+"USDT"]; days=S.index; daily=pd.Series(0.0,index=days); trades=[]
    i=0; pos=None
    while i<len(days):
        d=days[i]
        if pos is None:
            for q in qs:
                exp=pd.Timestamp("20"+q.split("_")[1],tz="UTC")
                dte=(exp-d).days
                if dte<mind or q not in QC or d not in QC.index or np.isnan(QC.at[d,q]): continue
                F=QC.at[d,q]; s=S.get(d,np.nan)
                if np.isnan(s): break
                ann=(F/s-1)*365/dte
                if ann>thr:
                    pos=dict(q=q,exp=exp,s0=s,f0=F,d0=d,ann=ann)
                    daily[d]-=(CS+CF)/MARG
                break
            i+=1; continue
        # posicao aberta: marcacao diaria por unidade de notional
        prev=days[i-1]; q=pos["q"]
        last=(pos["exp"]-d).days<=0
        f_now=QC.at[d,q] if (d in QC.index and not np.isnan(QC.at[d,q])) else S[d]
        if last: f_now=S[d]
        fp=QC.at[prev,q] if not np.isnan(QC.at[prev,q]) else S[prev]
        daily[d]+=((S[d]-S[prev])-(f_now-fp))/pos["s0"]/MARG
        if last:
            daily[d]-=CS/MARG; trades.append((pos["d0"],d,pos["ann"])); pos=None
        i+=1
    return daily,trades
def st(x,a,b):
    x=x[(x.index>=a)&(x.index<b)]; eq=(1+x).cumprod(); y=len(x)/365
    return dict(ret_ano=round((eq.iloc[-1]**(1/y)-1)*100,2),sharpe=round(x.mean()/x.std()*np.sqrt(365),2) if x.std()>0 else 0,queda=round((eq/eq.cummax()-1).min()*100,2))
PER={"busca":("2021-02-01","2024-01-01"),"validacao":("2024-01-01","2025-01-01")}
db,tb=run("BTC"); de,te=run("ETH"); d=(db+de)/2
for p,(a,b) in PER.items(): print("C2 basis BTC+ETH",p,st(d,a,b),"| ops",sum(a<=str(t[0])<b for t in tb+te))
print("premios na entrada:",[(str(t[0].date()),round(t[2]*100,1)) for t in tb][:20])
d.to_pickle("npy/res_C2.pkl")
