import pandas as pd, numpy as np, sys
K=pd.read_pickle("npy/fx5.pkl"); RT={"EURUSD":0.00012,"GBPJPY":0.020,"XAUUSD":0.40}; SW={"EURUSD":0.02,"GBPJPY":0.02,"XAUUSD":0.06}; RISK=0.0025; TGT=2.5; TMAX=48*12
def trend(k):
    t=k.index
    h=k.c.resample("1h").last().dropna(); hs=h.rolling(20).mean(); th=np.sign(h-hs); th.index=th.index+pd.Timedelta("1h")
    d=k.c.resample("24h",offset="22h").last().dropna(); ds=d.rolling(20).mean(); td=np.sign(d-ds); td.index=td.index+pd.Timedelta("1D")
    hh=k.h.resample("1h").max().dropna(); hl=k.l.resample("1h").min().dropna(); atr=(hh-hl).rolling(14).mean(); atr.index=atr.index+pd.Timedelta("1h")
    ce=t+pd.Timedelta("5min")  # decisão no fechamento do candle
    f=lambda s: s.reindex(s.index.union(ce)).ffill().reindex(ce).values
    return f(th),f(td),f(atr),hh,hl
def manage(o,h,l,c,j,ep,sd,stop,tgt):
    end=min(j+TMAX,len(c)-1)
    for i in range(j,end+1):
        if sd>0:
            if o[i]<=stop and i>j: return i,o[i]
            if l[i]<=stop: return i,stop
            if h[i]>=tgt: return i,tgt
        else:
            if o[i]>=stop and i>j: return i,o[i]
            if h[i]>=stop: return i,stop
            if l[i]<=tgt: return i,tgt
    return end,c[end]
def run(rule):
    tr=[]
    for s,k in K.items():
        o,h,l,c=(k[x].values for x in "ohlc"); t=k.index
        th,td,atr,hh,hl=trend(k); tdir=np.where((th==td)&(th!=0),th,0)
        nxt=0
        if rule=="U1":
            b=c-o; rg=h-l; tr5=np.maximum(rg,np.abs(np.r_[np.nan,c[:-1]]-np.c_[h,l].T).max(0)) if False else rg
            a5=pd.Series(rg).rolling(14).mean().shift(1).values
            forte=(np.abs(b)>=1.5*a5)&(rg>0)&(np.abs(b)>=0.6*rg); col=np.sign(b)
            sig=np.zeros(len(c)); sig[1:]=np.where(forte[:-1]&(col[1:]==col[:-1]),col[1:],0)
            for j in np.nonzero((sig!=0)&(sig==tdir)&~np.isnan(atr))[0]:
                if j<nxt or j+1>=len(c): continue
                sd=sig[j]; ep=c[j]; R=atr[j]; stop=ep-sd*R; tg=ep+sd*TGT*R
                x,px=manage(o,h,l,c,j+1,ep,sd,stop,tg); nxt=x+1
                tr.append((s,t[j],t[x],sd,(sd*(px-ep)-RT[s]-SW[s]*ep*(t[x]-t[j]).total_seconds()/(365*86400))/R,(sd*(px-ep))/R))
        else:  # U2
            Lm=hl.rolling(7,center=True).min(); Hm=hh.rolling(7,center=True).max()
            pl=hl[hl==Lm]; ph=hh[hh==Hm]
            # confirmação: fim da hora j+3 => índice + 4h
            pl.index=pl.index+pd.Timedelta("4h"); ph.index=ph.index+pd.Timedelta("4h")
            ce=t+pd.Timedelta("5min")
            def lastpiv(p):
                v=pd.Series(p.values,index=p.index); tt=pd.Series(p.index,index=p.index)
                u=v.index.union(ce); return v.reindex(u).ffill().reindex(ce).values, tt.reindex(u).ffill().reindex(ce).values
            lv,lt=lastpiv(pl); hv,ht=lastpiv(ph)
            used=set(); j=1
            while j<len(c)-1:
                sd=tdir[j-1]  # tendência conhecida no fechamento do candle anterior
                if sd==0 or np.isnan(atr[j-1]): j+=1; continue
                lev,lt0=(lv[j-1],lt[j-1]) if sd>0 else (hv[j-1],ht[j-1])
                if np.isnan(lev) or (s,lt0,sd) in used or (t[j]-pd.Timestamp(lt0))>pd.Timedelta("24h") or (sd>0 and lev>=c[j-1]) or (sd<0 and lev<=c[j-1]):
                    j+=1; continue
                if (sd>0 and l[j]<=lev) or (sd<0 and h[j]>=lev):
                    used.add((s,lt0,sd)); R=atr[j-1]; ep=lev; stop=ep-sd*R; tg=ep+sd*TGT*R
                    x,px=manage(o,h,l,c,j,ep,sd,stop,tg)
                    tr.append((s,t[j],t[x],sd,(sd*(px-ep)-RT[s]-SW[s]*ep*(t[x]-t[j]).total_seconds()/(365*86400))/R,(sd*(px-ep))/R)); j=x+1
                else: j+=1
    return pd.DataFrame(tr,columns=["s","t0","t1","sd","R","Rbruto"])
def stats(T,a,b):
    x=T[(T.t0>=a)&(T.t0<b)]
    d=(x.groupby(x.t1.dt.floor("1D")).R.sum()*RISK).reindex(pd.date_range(a,pd.Timestamp(b)-pd.Timedelta("1D")),fill_value=0)
    yrs=len(d)/365; ret=(1+d).prod()**(1/yrs)-1; sh=d.mean()/d.std()*np.sqrt(365) if d.std()>0 else 0
    eq=(1+d).cumprod(); dd=(1-eq/eq.cummax()).max()
    return dict(ops=len(x),ops_dia=round(len(x)/len(d),2),acerto=round((x.R>0).mean()*100,1),R_medio=round(x.R.mean(),3),R_bruto=round(x.Rbruto.mean(),3),ret_ano=round(ret*100,2),sharpe=round(sh,2),queda=round(dd*100,1))
if __name__=="__main__":
    for rule in ["U1","U2"]:
        T=run(rule); T.to_pickle(f"npy/mufx_{rule}.pkl")
        for nm,a,b in [("busca","2021-02-01","2024-01-01"),("valid","2024-01-01","2025-01-01")]:
            print(rule,nm,stats(T,a,b),flush=True)
