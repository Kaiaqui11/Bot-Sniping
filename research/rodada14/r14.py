"""Rodada 14: regras dos PDFs enviados (Clear, Stanzione, Noronha) + spring de Wyckoff."""
import numpy as np, pandas as pd
from eng import *
import r11
T=len(IDX)
def ema(x,n):
    out=np.full_like(x,np.nan); a=2/(n+1); prev=np.full(x.shape[1],np.nan)
    for i in range(len(x)):
        xi=x[i]; prev=np.where(np.isnan(prev),xi,np.where(np.isnan(xi),prev,a*xi+(1-a)*prev)); out[i]=prev
    return out
def sma(x,n): return pd.DataFrame(x).rolling(n).mean().values
def wilder(x,n):
    out=np.full_like(x,np.nan); prev=np.full(x.shape[1],np.nan); a=1/n
    for i in range(len(x)):
        xi=x[i]; prev=np.where(np.isnan(prev),xi,np.where(np.isnan(xi),prev,a*xi+(1-a)*prev)); out[i]=prev
    return out
def rsi(c,n=14):
    d=np.diff(c,axis=0,prepend=np.nan); up=wilder(np.where(d>0,d,0.0)*np.where(np.isnan(d),np.nan,1),n); dn=wilder(np.where(d<0,-d,0.0)*np.where(np.isnan(d),np.nan,1),n)
    return 100-100/(1+up/np.where(dn==0,np.nan,dn))
def adx(h,l,c,n=14):
    pc=np.roll(c,1,0); pc[0]=np.nan
    tr=np.fmax(h-l,np.fmax(abs(h-pc),abs(l-pc)))
    uh=h-np.roll(h,1,0); dl=np.roll(l,1,0)-l; uh[0]=dl[0]=np.nan
    pdm=np.where((uh>dl)&(uh>0),uh,0.0); mdm=np.where((dl>uh)&(dl>0),dl,0.0)
    atr=wilder(tr,n); pdi=100*wilder(pdm,n)/atr; mdi=100*wilder(mdm,n)/atr
    dx=100*abs(pdi-mdi)/(pdi+mdi); return wilder(dx,n),pdi,mdi,atr
def xup(a,b): return (a>b)&(np.roll(a,1,0)<=np.roll(b,1,0))
def xdn(a,b): return (a<b)&(np.roll(a,1,0)>=np.roll(b,1,0))

def sig_trades(ent,exitsig,end,maxh):
    """entrada no candle seguinte ao sinal; saida no candle seguinte ao sinal de saida ou apos maxh candles."""
    tr=[]; nb=len(ent)
    for s in range(NS):
        i=0; E=np.where(ent[:,s])[0]
        for i0 in E:
            if i0<i: continue
            j=i0+1
            while j<nb-1 and j-i0<maxh and not exitsig[j,s]: j+=1
            e=end[i0]+1; x=end[min(j,nb-1)]+1
            if x<T and x>e: tr.append((s,e,x,None))
            i=j+1
    return tr

def stop_trades(ent,stop,target,end,maxh,trail=None,side=1):
    """entrada na abertura da hora seguinte ao fechamento do candle; stop/alvo conferidos hora a hora (stop primeiro);
    saida na abertura da hora seguinte ao toque. trail: matriz de stop movel por candle (opcional)."""
    tr=[]; nb=len(ent); k=end[1]-end[0]
    for s in range(NS):
        busy=-1
        for i0 in np.where(ent[:,s])[0]:
            e=end[i0]+1
            if e<=busy or e>=T-1: continue
            st=stop[i0,s]; tg=target[i0,s] if target is not None else np.nan
            if np.isnan(st): continue
            lim=min(T-2,end[min(i0+maxh,nb-1)]); x=lim+1
            for hh in range(e,lim+1):
                if trail is not None:
                    bi=(hh-end[0])//k-1
                    if 0<=bi<nb and not np.isnan(trail[bi,s]): st=max(st,trail[bi,s]) if side==1 else min(st,trail[bi,s])
                if side==1:
                    if L[hh,s]<=st or (not np.isnan(tg) and H[hh,s]>=tg): x=hh+1; break
                else:
                    if H[hh,s]>=st or (not np.isnan(tg) and L[hh,s]<=tg): x=hh+1; break
            tr.append((s,e,x,None if side==1 else -1)); busy=x-1
    return tr

def pivots(h,l,w=3):
    """topo/fundo = maxima/minima de 2w+1 candles; conhecido so w candles depois. Retorna arrays com o valor
    do pivo colocado no candle de confirmacao."""
    nb=len(h); ph=np.full_like(h,np.nan); pl=np.full_like(l,np.nan)
    Hm=pd.DataFrame(h).rolling(2*w+1,center=True).max().values; Lm=pd.DataFrame(l).rolling(2*w+1,center=True).min().values
    isH=(h==Hm); isL=(l==Lm)
    for i in range(w,nb-w):
        ph[i+w]=np.where(isH[i],h[i],np.nan); pl[i+w]=np.where(isL[i],l[i],np.nan)
    return ph,pl
def last_n(p,n):
    """para cada candle, os ultimos n pivos confirmados (mais recente primeiro) e o indice do candle de confirmacao."""
    nb,ns=p.shape; vals=np.full((nb,ns,n),np.nan); idx=np.full((nb,ns,n),-1)
    cur=np.full((ns,n),np.nan); ci=np.full((ns,n),-1)
    for i in range(nb):
        m=~np.isnan(p[i])
        if m.any():
            cur[m,1:]=cur[m,:-1]; ci[m,1:]=ci[m,:-1]; cur[m,0]=p[i,m]; ci[m,0]=i
        vals[i]=cur; idx[i]=ci
    return vals,idx

def run_all():
    res={}
    for tf,k in (("D",24),("4h",4)):
        o,h,l,c,v,end=bars(k)
        R14=rsi(c); ex20=np.zeros_like(c,bool)
        res[f"IFR14-{tf}"]=sig_trades(xup(R14,np.full_like(R14,30)), R14>70, end,20)
        ll=pd.DataFrame(l).rolling(14).min().values; hh=pd.DataFrame(h).rolling(14).max().values
        K=100*(c-ll)/(hh-ll); Dd=sma(K,3)
        res[f"ESTOC-{tf}"]=sig_trades(xup(K,Dd)&(K<20), xdn(K,Dd)&(K>80), end,20)
        A,pdi,mdi,atr=adx(h,l,c); Aprev=np.roll(A,1,0)
        trend=~((A<pdi)&(A<mdi)) & ~((A<Aprev)&(A<=32))
        m3,m8,m20=sma(c,3),sma(c,8),sma(c,20)
        ag=(xup(m3,m8)&(xdn(m20,m8)|np.roll(xdn(m20,m8),1,0))) | (np.roll(xup(m3,m8),1,0)&xdn(m20,m8))
        res[f"DIDI-{tf}"]=sig_trades(ag&trend&(pdi>mdi), xdn(m3,m8), end,60)
        tx=ema(ema(ema(c,9),9),9); trix=100*(tx/np.roll(tx,1,0)-1); tm=sma(trix,4)
        notrend=(A<Aprev)&(A<=32)
        res[f"TRIX-{tf}"]=sig_trades(xup(trix,tm)&notrend, xdn(trix,tm), end,60)
        mb=sma(c,20); sd=pd.DataFrame(c).rolling(20).std().values; up=mb+2*sd; wd=4*sd/mb
        res[f"BOLL-{tf}"]=sig_trades((c>up)&(np.roll(c,1,0)<=np.roll(up,1,0))&(wd>np.roll(wd,5,0)), c<mb, end,60)
        dc=np.sign(np.diff(c,axis=0,prepend=np.nan)); obv=np.nancumsum(np.nan_to_num(dc)*np.nan_to_num(v),0)
        obvmax=pd.DataFrame(obv).rolling(20).max().values
        res[f"OBV-{tf}"]=sig_trades((obv>=obvmax)&(np.roll(obv,1,0)<np.roll(obvmax,1,0))&(c>mb), c<mb, end,60)
    # padroes graficos, diario
    o,h,l,c,v,end=bars(24); A,pdi,mdi,atr=adx(h,l,c)
    ph,pl=pivots(h,l,3); HV,HI=last_n(ph,2); LV,LI=last_n(pl,2); nb=len(c)
    ent=np.zeros_like(c,bool); stp=np.full_like(c,np.nan); tgt=np.full_like(c,np.nan)
    entS=np.zeros_like(c,bool); stpS=np.full_like(c,np.nan); tgtS=np.full_like(c,np.nan)
    entT=np.zeros_like(c,bool); stpT=np.full_like(c,np.nan); tgtT=np.full_like(c,np.nan)
    entW=np.zeros_like(c,bool); trailW=np.full_like(c,np.nan); stpW=np.full_like(c,np.nan)
    used_db={}
    for i in range(30,nb):
        for s in range(NS):
            if np.isnan(c[i,s]) or np.isnan(atr[i,s]): continue
            a=atr[i,s]; l1,l2=LV[i,s]; h1,h2=HV[i,s]; li1,li2=LI[i,s]; hi1,hi2=HI[i,s]
            # fundo duplo: dois ultimos fundos, topo entre eles = pescoco
            if li2>=0 and abs(l1-l2)<a and li1-li2<=60 and hi1>li2-3 and hi1<li1+0 and not np.isnan(h1):
                neck=h1
                if c[i,s]>neck and c[i-1,s]<=neck and used_db.get(("b",s))!=li1:
                    ent[i,s]=True; stp[i,s]=min(l1,l2); tgt[i,s]=neck+(neck-min(l1,l2)); used_db[("b",s)]=li1
            if hi2>=0 and abs(h1-h2)<a and hi1-hi2<=60 and li1>hi2-3 and li1<hi1 and not np.isnan(l1):
                neck=l1
                if c[i,s]<neck and c[i-1,s]>=neck and used_db.get(("t",s))!=hi1:
                    entS[i,s]=True; stpS[i,s]=max(h1,h2); tgtS[i,s]=neck-(max(h1,h2)-neck); used_db[("t",s)]=hi1
            # triangulo ascendente
            if hi2>=0 and li2>=0 and abs(h1-h2)<0.5*a and l1>l2 and li1>hi2:
                res_=max(h1,h2)
                if c[i,s]>res_ and c[i-1,s]<=res_ and used_db.get(("a",s))!=hi1:
                    entT[i,s]=True; stpT[i,s]=l1; tgtT[i,s]=c[i,s]+(res_-l2); used_db[("a",s)]=hi1
            # Dow: fundo ascendente e fechamento acima do ultimo topo
            if li2>=0 and hi1>=0 and l1>l2 and c[i,s]>h1 and c[i-1,s]<=h1:
                entW[i,s]=True; stpW[i,s]=l1
            if li1>=0: trailW[i,s]=l1
    res["FUNDO-DUPLO-D"]=stop_trades(ent,stp,tgt,end,30)
    res["TOPO-DUPLO-D(venda)"]=stop_trades(entS,stpS,tgtS,end,30,side=-1)
    res["TRIANG-ASC-D"]=stop_trades(entT,stpT,tgtT,end,30)
    res["DOW-D"]=stop_trades(entW,stpW,None,end,60,trail=trailW)
    # spring
    lo30=pd.DataFrame(l).rolling(30).min().shift(1).values; hi30=pd.DataFrame(h).rolling(30).max().shift(1).values
    vm=pd.DataFrame(v).rolling(20).mean().shift(1).values
    spr=((hi30/lo30-1)<0.25)&(l<lo30)&(c>lo30)&(v>1.5*vm)
    res["SPRING-D"]=stop_trades(spr,l*0.999,hi30,end,30)
    return res

def evaluate(res,pers=("busca","validacao")):
    out={}
    for k,tr in res.items():
        if any(t[3]==-1 for t in tr):
            d,t=r11.sim_side([(s,e,x,-1) for s,e,x,_ in tr],0.001)
        else:
            d,t=sim(tr)
        out[k]={p:stats(d,t,p) for p in pers}; out[k]["_d"]=d; out[k]["_t"]=t
    return out
if __name__=="__main__":
    import pickle
    res=run_all(); ev=evaluate(res)
    pickle.dump(res,open("npy/res14.pkl","wb"))
    print("B&H busca",bh("busca"),"val",bh("validacao"))
    for k,v in ev.items(): print(k,"| busca",v["busca"],"| val",v["validacao"])
