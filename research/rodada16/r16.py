"""Rodada 16: harmonicos (Carney), Landry (pullback, bow tie) + regras de Pring/Murphy se novas."""
import numpy as np, pandas as pd, pickle
from eng import *
import r14
from r15 import simx, manage, stop_entry, cost_of
from r14 import sma, ema, adx
T=len(IDX)

def zigzag(h,l,w=3):
    """pivos alternados (indice do candle, preco, tipo +1 topo/-1 fundo, candle de confirmacao)"""
    nb,ns=h.shape; out=[[] for _ in range(ns)]
    Hm=pd.DataFrame(h).rolling(2*w+1,center=True).max().values; Lm=pd.DataFrame(l).rolling(2*w+1,center=True).min().values
    for s in range(ns):
        piv=[]
        for i in range(w,nb-w):
            isH=h[i,s]==Hm[i,s]; isL=l[i,s]==Lm[i,s]
            for typ,ok,px in ((1,isH,h[i,s]),(-1,isL,l[i,s])):
                if not ok or np.isnan(px): continue
                if piv and piv[-1][2]==typ:
                    if (typ==1 and px>piv[-1][1]) or (typ==-1 and px<piv[-1][1]): piv[-1]=(i,px,typ,i+w)
                else: piv.append((i,px,typ,i+w))
        out[s]=piv
    return out

def harmonic(k,side,maxbars=30):
    o,h,l,c,v,end=bars(k); nb=len(c); Z=zigzag(h,l,3); tr=[]
    for s in range(NS):
        P=Z[s]; busy=-1
        for n in range(3,len(P)):
            X,A,B,C=P[n-3],P[n-2],P[n-1],P[n]
            # alta: X fundo, A topo, B fundo, C topo (side=1); baixa espelho
            if side==1 and not (X[2]==-1 and A[2]==1): continue
            if side==-1 and not (X[2]==1 and A[2]==-1): continue
            xa=abs(A[1]-X[1]); ab=abs(A[1]-B[1]); bc=abs(C[1]-B[1])
            if xa<=0 or ab<=0: continue
            rb=ab/xa; rc=bc/ab
            if not (0.382<=rc<=0.886): continue
            kinds=[]
            if 0.568<=rb<=0.668: kinds.append(0.786)   # Gartley: B ~0,618
            if 0.382<=rb<0.568: kinds.append(0.886)    # Bat: B < 0,618 (0,382-0,50)
            for kd in kinds:
                D=A[1]-side*kd*xa
                bcp=abs(C[1]-D)/bc if bc>0 else 0
                if kd==0.786 and bcp>1.618: continue
                if kd==0.886 and bcp<1.618: continue
                start=C[3]+1
                nxt=P[n+1][0] if n+1<len(P) else nb   # ate o proximo pivo ser formado... usamos ate 40 candles
                for j in range(start,min(nb-1,start+40)):
                    # invalidado se passa de X antes de D ou se supera C
                    if side==1 and (h[j,s]>C[1]): break
                    if side==-1 and (l[j,s]<C[1]): break
                    hit=(l[j,s]<=D) if side==1 else (h[j,s]>=D)
                    if hit:
                        h0=end[j]-k+1; e=None
                        for hh in range(h0,end[j]+1):
                            if (side==1 and L[hh,s]<=D) or (side==-1 and H[hh,s]>=D): e=hh; pe=min(D,O[hh,s]) if side==1 else max(D,O[hh,s]); break
                        if e is None or e<=busy: break
                        st=X[1]*(1-side*0.002); tg=D+side*0.618*abs(A[1]-D)
                        x,px=manage(s,e,pe,side,st,tg,end[min(j+maxbars,nb-1)])
                        tr.append((s,e,pe,x,px,side,cost_of(side))); busy=x-1
                        break
    return tr

def landry():
    o,h,l,c,v,end=bars(24); nb=len(c); A,pdi,mdi,atr=adx(h,l,c)
    res={}
    # pullback
    hi43=pd.DataFrame(h).rolling(43).max().values
    tr=[]
    for s in range(NS):
        busy=-1; lastnh=-999
        for i in range(50,nb-2):
            if h[i,s]>=hi43[i,s]: lastnh=i; continue
            wdt=i-lastnh
            if not (3<=wdt<=7): continue
            if not (A[lastnh,s]>=30 and pdi[lastnh,s]>mdi[lastnh,s]): continue
            se=stop_entry(s,i+1,h[i,s],1,24,end)
            if se is None: continue
            e,pe=se
            if e<=busy: continue
            st=max(np.nanmin(l[lastnh:i+1,s]),pe*0.95)
            x,px=trail_exit(s,e,pe,st,end,l,i+1,nb)
            tr.append((s,e,pe,x,px,1,COST["projeto"])); busy=x-1; lastnh=-999
    res["LANDRY-PB"]=tr
    # bow tie
    s10=sma(c,10); e20=ema(c,20); e30=ema(c,30)
    up=(s10>e20)&(e20>e30); dn=(s10<e20)&(e20<e30)
    tr=[]
    for s in range(NS):
        busy=-1
        for i in range(40,nb-3):
            if not up[i,s]: continue
            if not np.any(dn[i-4:i-1,s]) or up[i-1,s] and up[i-2,s] and up[i-3,s] and False: pass
            if not (np.any(dn[i-4:i,s]) and not up[i-1,s]): continue   # mudou de ordem de baixa para alta em ate 4 dias
            # espera minima menor que a anterior (correcao) nos dias seguintes
            for j in range(i,min(nb-2,i+10)):
                if c[j,s]<e20[j,s]: break
                if l[j,s]<l[j-1,s]:
                    se=stop_entry(s,j+1,h[j,s],1,24,end)
                    if se is None: continue
                    e,pe=se
                    if e<=busy: break
                    st=max(np.nanmin(l[i-4:j+1,s]),pe*0.95)
                    x,px=trail_exit(s,e,pe,st,end,l,j+1,nb)
                    tr.append((s,e,pe,x,px,1,COST["projeto"])); busy=x-1; break
    res["LANDRY-BOWTIE"]=tr
    return res

def trail_exit(s,e,pe,st,end,l,jd,nb):
    """stop inicial; sai no fechamento do 2o dia se nao estiver no lucro; depois stop movel na minima de 2 dias; prazo 20 dias"""
    for d in range(jd,min(nb-1,jd+20)):
        h0=max(e,end[d]-23)
        for hh in range(h0,end[d]+1):
            if L[hh,s]<=st: return hh+1,(min(st,O[hh,s]) if hh>e else st)
        if d==jd+1 and C[end[d],s]<=pe: return end[d]+1,None
        st=max(st,min(l[d,s],l[d-1,s]))
    return end[min(jd+20,nb-1)]+1,None

if __name__=="__main__":
    res={}
    for k,tf in ((24,"D"),(4,"4h")):
        res[f"HARM-{tf}-L"]=harmonic(k,1); res[f"HARM-{tf}-S"]=harmonic(k,-1)
    res.update(landry())
    pickle.dump(res,open("npy/res16.pkl","wb"))
    for kk,tr in res.items():
        d,t=simx(tr); b,va=stats(d,t,"busca"),stats(d,t,"validacao"); print(kk,"|",b,"|",va,flush=True)
