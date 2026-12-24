"""Rodada 15: regras dos livros comprados + revisao dos papers."""
import numpy as np, pandas as pd, pickle, sys
from eng import *
import r11, r14
from r14 import sma, ema, rsi, adx, xup, xdn
T=len(IDX); FH=r11.FH
DAYS=24

def simx(trades,w=0.05):
    """trades: (s,e,pe,x,px,side,cost). posicao nas horas e..x-1; entra a pe dentro da hora e (None=abertura),
    sai a px dentro da hora x-1 (None = abertura da hora x). perp (cost 0.001) paga/recebe funding."""
    W=np.zeros((T,NS)); adj=np.zeros(T); busy=np.full(NS,-1); used=[]; rets=[]
    for (s,e,pe,x,px,side,c) in sorted(trades,key=lambda z:z[1]):
        if e<=busy[s] or x>=T or x<=e: continue
        busy[s]=x-1; W[e:x,s]+=side*w
        ent=O[e,s] if pe is None else pe; ext=O[x,s] if px is None else px
        if pe is not None: adj[e]+=side*w*(O[e+1,s]/pe-1-R[e,s]) if x-1>e else 0
        if px is not None:
            if x-1>e: adj[x-1]+=side*w*(px/O[x-1,s]-1-R[x-1,s])
            else: adj[e]+=side*w*(px/ent-1-R[e,s])
        elif pe is not None and x-1==e: adj[e]+=side*w*(O[x,s]/pe-1-R[e,s])
        adj[e]-=w*c; adj[x-1]-=w*c
        f=FH[e:x,s].sum() if c<0.0015 else 0.0
        if c<0.0015: adj[e:x]-=side*w*FH[e:x,s]
        rets.append(side*(ext/ent-1)-2*c-side*f); used.append((s,e,x))
    hr=(W*R).sum(1)+adj
    d=pd.Series(hr,index=IDX).groupby(IDX.floor("D")).apply(lambda x: np.prod(1+x)-1)
    tr=pd.DataFrame(used,columns=["s","e","x"]); tr["r"]=rets; tr["t"]=IDX[tr.e] if len(tr) else []
    return d,tr

def manage(s,e,pe,side,stop,target,tmax,bail_k=None,exit_bar_hours=None):
    """acompanha hora a hora desde e. retorna (x,px). bail_k: horas de abertura diaria em que sai se houver lucro."""
    ent=O[e,s] if pe is None else pe
    lim=min(T-2,tmax)
    for hh in range(e,lim+1):
        if hh>e and bail_k is not None and hh%bail_k==0 and side*(O[hh,s]-ent)>0: return hh,None
        if exit_bar_hours is not None and hh in exit_bar_hours: return hh,None
        if side==1:
            if not np.isnan(stop) and L[hh,s]<=stop: return hh+1,(min(stop,O[hh,s]) if hh>e else stop)
            if target is not None and not np.isnan(target) and H[hh,s]>=target: return hh+1,(max(target,O[hh,s]) if hh>e else target)
        else:
            if not np.isnan(stop) and H[hh,s]>=stop: return hh+1,(max(stop,O[hh,s]) if hh>e else stop)
            if target is not None and not np.isnan(target) and L[hh,s]<=target: return hh+1,(min(target,O[hh,s]) if hh>e else target)
    return lim+1,None

def stop_entry(s,j,level,side,k,end):
    """ordem stop valida durante o candle j (k horas). retorna (hora,preco) ou None"""
    h0=end[j]-k+1
    for hh in range(h0,end[j]+1):
        if side==1 and H[hh,s]>=level: return hh,max(level,O[hh,s])
        if side==-1 and L[hh,s]<=level: return hh,min(level,O[hh,s])
    return None

def cost_of(side): return COST["projeto"] if side==1 else 0.001

def run():
    res={}
    o,h,l,c,v,end=bars(24); nb=len(c); rng=h-l
    A,pdi,mdi,atr=adx(h,l,c); atr14=atr
    # ---------- Williams VB ----------
    for side,name in ((1,"WVB-L"),(-1,"WVB-S")):
        tr=[]
        for s in range(NS):
            for j in range(1,nb-1):
                r0=rng[j-1,s]
                if np.isnan(r0) or r0<=0 or np.isnan(o[j,s]): continue
                lvl=o[j,s]+side*r0
                se=stop_entry(s,j,lvl,side,24,end)
                if se is None: continue
                e,pe=se; st=pe-side*0.5*r0
                x,px=manage(s,e,pe,side,st,None,end[min(j+10,nb-1)],bail_k=24)
                tr.append((s,e,pe,x,px,side,cost_of(side)))
        res[name]=tr
    # ---------- Smash day ----------
    for side,name in ((1,"SMASH-L"),(-1,"SMASH-S")):
        tr=[]
        q=(c-l)/np.where(rng>0,rng,np.nan)
        if side==1: sm=(c<np.roll(l,1,0)) | ((c>np.roll(c,1,0))&(q<=0.25)&(c<o))
        else: sm=(c>np.roll(h,1,0)) | ((c<np.roll(c,1,0))&(q>=0.75)&(c>o))
        for s in range(NS):
            for i in np.where(sm[:,s])[0]:
                if i<2 or i>=nb-1: continue
                lvl=h[i,s] if side==1 else l[i,s]
                se=stop_entry(s,i+1,lvl,side,24,end)
                if se is None: continue
                e,pe=se; st=l[i,s] if side==1 else h[i,s]
                x,px=manage(s,e,pe,side,st,None,end[min(i+11,nb-1)],bail_k=24)
                tr.append((s,e,pe,x,px,side,cost_of(side)))
        res[name]=tr
    # ---------- Carter squeeze, Elder impulse: sinais por candle ----------
    def bar_trades(ent,ex,end,side,stopv,maxh):
        tr=[]; nb_=len(ent)
        for s in range(NS):
            busy=-1
            for i in np.where(ent[:,s])[0]:
                if i<=busy or i>=nb_-2: continue
                j=i+1
                while j<nb_-1 and j-i<maxh and not ex[j,s]: j+=1
                e=end[i]+1; xb=end[min(j,nb_-1)]+1
                x,px=manage(s,e,None,side,stopv[i,s] if stopv is not None else np.nan,None,xb-1)
                if x>xb: x,px=xb,None
                tr.append((s,e,None,x,px,side,cost_of(side))); busy=j
        return tr
    for tf,k in (("D",24),("4h",4)):
        o4,h4,l4,c4,v4,e4=bars(k); _,_,_,at=adx(h4,l4,c4)
        mb=sma(c4,20); sd=pd.DataFrame(c4).rolling(20).std().values
        pc=np.roll(c4,1,0); trr=np.fmax(h4-l4,np.fmax(abs(h4-pc),abs(l4-pc))); atr20=sma(trr,20)
        on=(mb+2*sd<mb+1.5*atr20)&(mb-2*sd>mb-1.5*atr20)
        fire=np.roll(on,1,0)&~on
        mom=c4-np.roll(c4,12,0); mup=mom>np.roll(mom,1,0)
        longs=fire&((mom>0)|mup); shorts=fire&(mom<0)&~mup
        res[f"SQZ-{tf}-L"]=bar_trades(longs,~mup,e4,1,c4-2*at,60)
        res[f"SQZ-{tf}-LS"]=bar_trades(longs,~mup,e4,1,c4-2*at,60)+[(s,e,pe,x,px,-1,0.001) for (s,e,pe,x,px,_,_) in bar_trades(shorts,mup,e4,-1,c4+2*at,60)]
        res[f"SQZ-{tf}-LS"]=[t if t[5]==-1 else (t[0],t[1],t[2],t[3],t[4],1,0.001) for t in res[f"SQZ-{tf}-LS"]]
    # Elder
    ow,hw,lw,cw,vw,ew=bars(24*7)
    e26=ema(cw,26); wup=e26>np.roll(e26,1,0); wdn=e26<np.roll(e26,1,0)
    # mapear semana completa mais recente para cada dia
    wk_of_day=np.searchsorted(ew,end,side="right")-1
    WUP=np.where(wk_of_day[:,None]>=1,wup[np.clip(wk_of_day,0,None)],False); WDN=np.where(wk_of_day[:,None]>=1,wdn[np.clip(wk_of_day,0,None)],False)
    e13=ema(c,13); macd=ema(c,12)-ema(c,26); hist=macd-ema(macd,9)
    up=(e13>np.roll(e13,1,0))&(hist>np.roll(hist,1,0)); dn=(e13<np.roll(e13,1,0))&(hist<np.roll(hist,1,0))
    res["IMP-D-L"]=bar_trades(WUP&up&~np.roll(up,1,0),~up,end,1,None,120)
    res["IMP-D-S"]=[(s,e,pe,x,px,-1,0.001) for (s,e,pe,x,px,_,_) in bar_trades(WDN&dn&~np.roll(dn,1,0),~dn,end,-1,None,120)]
    # ---------- O'Neil cup with handle ----------
    m50=sma(c,50); vm50=pd.DataFrame(v).rolling(50).mean().shift(1).values; btcok=(c[:,BTC]>m50[:,BTC])
    tr=[]
    for s in range(NS):
        busy=-1
        for i in range(260,nb-1):
            if i<=busy or not btcok[i] or np.isnan(c[i,s]): continue
            piv=np.nanmax(h[i-10:i,s])
            if not (c[i,s]>piv and c[i-1,s]<=piv and v[i,s]>=1.4*vm50[i,s]): continue
            seg=h[i-250:i-10,s]
            if np.all(np.isnan(seg)): continue
            pk_i=i-250+int(np.nanargmax(seg)); pk=h[pk_i,s]
            if i-pk_i<35 or piv<0.85*pk or piv>pk*1.0001: continue
            low=np.nanmin(l[pk_i:i,s]); depth=(pk-low)/pk
            if not (0.12<=depth<=0.50): continue
            hl=np.nanmin(l[i-10:i,s])
            if not (hl>low+0.5*(pk-low) and hl>m50[i,s]): continue
            e=end[i]+1; ent=O[e,s]
            x,px=manage(s,e,None,1,ent*0.92,ent*1.20,end[min(i+60,nb-1)])
            tr.append((s,e,None,x,px,1,COST["projeto"])); busy=(x-end[0])//24
        res["CWH-D"]=tr
    # ---------- candles ----------
    for tf,k in (("D",24),("4h",4)):
        o4,h4,l4,c4,v4,e4=bars(k); m10=sma(c4,10)
        body=abs(c4-o4); rg=h4-l4; ab=sma(body,10)
        P=lambda a,n=1: np.roll(a,n,0)
        dtr=(P(c4)<P(m10))&(P(c4)<P(c4,6)); utr=(P(c4)>P(m10))&(P(c4)>P(c4,6))
        wh=c4>o4; bk=c4<o4
        pats={
         "ENGOLFO":(dtr&P(bk)&wh&(o4<=P(c4))&(c4>=P(o4))&(body>P(body)), 1,2),
         "MARTELO":(dtr&(np.minimum(o4,c4)>=l4+2/3*rg)&((np.minimum(o4,c4)-l4)>=2*body)&(rg>0),1,1),
         "ESTRELA-MANHA":(dtr&P(bk,2)&(P(body,2)>=P(ab,2))&(P(body)<=0.3*P(body,2))&wh&(c4>(P(o4,2)+P(c4,2))/2),1,3),
         "PIERCING":(dtr&P(bk)&(P(body)>=P(ab))&wh&(o4<=P(c4))&(c4>(P(o4)+P(c4))/2)&(c4<P(o4)),1,2),
         "ENGOLFO-BAIXA":(utr&P(wh)&bk&(o4>=P(c4))&(c4<=P(o4))&(body>P(body)),-1,2),
         "ESTRELA-CADENTE":(utr&(np.maximum(o4,c4)<=h4-2/3*rg)&((h4-np.maximum(o4,c4))>=2*body)&(rg>0),-1,1),
         "ESTRELA-TARDE":(utr&P(wh,2)&(P(body,2)>=P(ab,2))&(P(body)<=0.3*P(body,2))&bk&(c4<(P(o4,2)+P(c4,2))/2),-1,3),
         "NUVEM-NEGRA":(utr&P(wh)&(P(body)>=P(ab))&bk&(o4>=P(c4))&(c4<(P(o4)+P(c4))/2)&(c4>P(o4)),-1,2)}
        for nm,(m,side,nbar) in pats.items():
            lo=pd.DataFrame(l4).rolling(nbar).min().values; hi=pd.DataFrame(h4).rolling(nbar).max().values
            stp=lo if side==1 else hi
            tr=[]
            for s in range(NS):
                busy=-1
                for i in np.where(m[:,s])[0]:
                    if i<12 or i>=len(c4)-2 or end_ok(i)==False: pass
                    e=e4[i]+1
                    if e<=busy or e>=T-2: continue
                    x,px=manage(s,e,None,side,stp[i,s],None,e4[min(i+5,len(c4)-1)])
                    tr.append((s,e,None,x,px,side,cost_of(side))); busy=x-1
            res[f"C-{nm}-{tf}"]=tr
    # ---------- Naked Forex ----------
    lo20=pd.DataFrame(l).rolling(20).min().values; hi20=pd.DataFrame(h).rolling(20).max().values
    mx5=pd.DataFrame(rng).rolling(5).max().shift(1).values
    third=rng/3
    defs={"BIGSH-L":((rng>mx5)&(h>np.roll(h,1,0))&(l<np.roll(l,1,0))&(c>=h-third)&(l<=lo20),1),
          "BIGSH-S":((rng>mx5)&(h>np.roll(h,1,0))&(l<np.roll(l,1,0))&(c<=l+third)&(h>=hi20),-1),
          "KANG-L":((np.minimum(o,c)>=h-third)&(rng>np.roll(rng,1,0))&(rng>np.roll(rng,2,0))&(l<=lo20),1),
          "KANG-S":((np.maximum(o,c)<=l+third)&(rng>np.roll(rng,1,0))&(rng>np.roll(rng,2,0))&(h>=hi20),-1)}
    for nm,(m,side) in defs.items():
        tr=[]
        for s in range(NS):
            busy=-1
            for i in np.where(m[:,s])[0]:
                if i<25 or i>=nb-2: continue
                lvl=h[i,s] if side==1 else l[i,s]
                se=stop_entry(s,i+1,lvl,side,24,end)
                if se is None: continue
                e,pe=se
                if e<=busy: continue
                st=l[i,s] if side==1 else h[i,s]; risk=abs(pe-st)
                x,px=manage(s,e,pe,side,st,pe+side*2*risk,end[min(i+11,nb-1)])
                tr.append((s,e,pe,x,px,side,cost_of(side))); busy=x-1
        res[nm]=tr
    # ---------- Coulling stopping volume ----------
    m20=sma(c,20); vm20=pd.DataFrame(v).rolling(20).mean().shift(1).values; ar=pd.DataFrame(rng).rolling(20).mean().shift(1).values
    m=(c<m20)&(m20<np.roll(m20,5,0))&(v>2*vm20)&(rng>=ar)&(c>=l+0.5*rng)
    tr=[]
    for s in range(NS):
        busy=-1
        for i in np.where(m[:,s])[0]:
            if i<25 or i>=nb-2: continue
            e=end[i]+1
            if e<=busy: continue
            ent=O[e,s]; st=l[i,s]; risk=ent-st
            if risk<=0: continue
            x,px=manage(s,e,None,1,st,ent+2*risk,end[min(i+10,nb-1)])
            tr.append((s,e,None,x,px,1,COST["projeto"])); busy=x-1
    res["VPA-STOP"]=tr
    # ---------- Fitschen bar-scoring ----------
    crit={"rsi3":rsi(c,3),"rsi14":rsi(c,14),"rsi40":rsi(c,40),"ret20":c/np.roll(c,20,0)-1,"vrel":v/vm20}
    fwd=np.full_like(c,np.nan); oo=o
    fwd[:-4]=oo[4:]/oo[1:-3]-1   # entra abertura do dia seguinte, sai 3 dias depois
    dates=IDX[end]; ins=(dates>=pd.Timestamp("2021-02-01",tz=IDX.tz))&(dates<pd.Timestamp("2024-01-01",tz=IDX.tz))
    score=np.zeros_like(c); 
    for nm,x in crit.items():
        xs=x[ins].ravel(); ys=fwd[ins].ravel(); ok=~np.isnan(xs)&~np.isnan(ys)
        edges=np.quantile(xs[ok],np.linspace(0,1,11)); edges[0]=-np.inf; edges[-1]=np.inf
        b=np.clip(np.searchsorted(edges,xs[ok],side="right")-1,0,9)
        means=np.array([ys[ok][b==q].mean() for q in range(10)])
        bb=np.clip(np.searchsorted(edges,np.nan_to_num(x,nan=0),side="right")-1,0,9)
        score+=np.where(np.isnan(x),np.nan,means[bb])
    score/=len(crit)
    sc_in=score[ins].ravel(); sc_in=sc_in[~np.isnan(sc_in)]
    hiq,loq=np.quantile(sc_in,0.9),np.quantile(sc_in,0.1)
    tr=[]
    for s in range(NS):
        busy=-1
        for i in range(60,nb-5):
            if np.isnan(score[i,s]): continue
            side=1 if score[i,s]>=hiq else (-1 if score[i,s]<=loq else 0)
            if side==0: continue
            e=end[i]+1
            if e<=busy: continue
            x=end[i+3]+1
            tr.append((s,e,None,x,None,side,cost_of(side) if side==-1 else COST["projeto"])); busy=x-1
    res["BARSCORE-D"]=tr
    # ---------- revisao paper 3 ----------
    hh20=pd.DataFrame(h).rolling(20).max().shift(1).values; ll10=pd.DataFrame(l).rolling(10).min().shift(1).values
    sig=(c>hh20)
    filt={"ROMP20-2.5R":np.ones_like(sig),"ROMP20-2.5R+ELDER":WUP&np.ones_like(sig),"ROMP20-2.5R+BTC":np.repeat(btcok[:,None],NS,1),
          "ROMP20-2.5R+VOL":v>=1.5*vm50}
    for nm,f in filt.items():
        tr=[]
        for s in range(NS):
            busy=-1
            for i in np.where(sig[:,s]&f[:,s])[0]:
                if i<60 or i>=nb-2: continue
                e=end[i]+1
                if e<=busy: continue
                ent=O[e,s]; st=ll10[i,s]; risk=ent-st
                if risk<=0: continue
                x,px=manage(s,e,None,1,st,ent+2.5*risk,end[min(i+120,nb-1)])
                tr.append((s,e,None,x,px,1,COST["projeto"])); busy=x-1
        res[nm]=tr
    return res

def end_ok(i): return True

def ftd():
    o,h,l,c,v,end=bars(24); b=BTC; cc=c[:,b]; vv=v[:,b]; nb=len(cc)
    sd=pd.Series(cc).pct_change().rolling(60).std().values; ret=np.r_[np.nan,cc[1:]/cc[:-1]-1]
    mx60=pd.Series(cc).rolling(60).max().values
    tr=[]; state="none"; i=61
    while i<nb-1:
        if state=="none":
            if cc[i]<=0.8*mx60[i]: state="corr"; low=l[i,b]; lowi=i; day1=None
            i+=1; continue
        if state=="corr":
            if l[i,b]<low: low=l[i,b]; lowi=i; day1=None
            elif day1 is None and ret[i]>0: day1=i
            if day1 is not None and 3<=i-day1<=9 and ret[i]>=1.5*sd[i] and vv[i]>vv[i-1]:
                e=end[i]+1; dist=[]; j=i+1; x=None
                while j<nb-1:
                    if l[j,b]<low: break
                    if ret[j]<=-0.5*sd[j] and vv[j]>vv[j-1]: dist.append(j)
                    dist=[d for d in dist if j-d<25]
                    if len(dist)>=5: break
                    j+=1
                tr.append((b,e,None,end[j]+1,None,1,COST["projeto"])); state="none"; i=j+1; continue
            if day1 is not None and i-day1>9: day1=None
            if cc[i]>mx60[i]*0.999: state="none"
            i+=1
    return tr

if __name__=="__main__":
    res=run(); res["FTD-BTC"]=ftd()
    pickle.dump(res,open("npy/res15.pkl","wb"))
    out=[]
    for k,tr in res.items():
        w=1.0 if k=="FTD-BTC" else 0.05
        d,t=simx(tr,w=w)
        b,va=stats(d,t,"busca"),stats(d,t,"validacao")
        out.append((k,b,va)); print(k,"|",b,"|",va,flush=True)
    pickle.dump(out,open("npy/out15.pkl","wb"))
