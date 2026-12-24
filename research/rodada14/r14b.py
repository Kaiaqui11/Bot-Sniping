import numpy as np, pandas as pd, pickle
from eng import *
import r11, r14
o,h,l,c,v,end=bars(24); A,pdi,mdi,atr=r14.adx(h,l,c)
ph,pl=r14.pivots(h,l,3); HV,HI=r14.last_n(ph,2); LV,LI=r14.last_n(pl,2); nb=len(c)
Z=lambda: (np.zeros_like(c,bool),np.full_like(c,np.nan),np.full_like(c,np.nan))
P={"FUNDO-DUPLO":Z(),"TOPO-DUPLO(venda)":Z(),"TRIANG-ASC":Z()}
used={}
for i in range(30,nb):
    for s in range(NS):
        if np.isnan(c[i,s]) or np.isnan(atr[i,s]): continue
        a=atr[i,s]; l1,l2=LV[i,s]; h1,h2=HV[i,s]; li1,li2=LI[i,s]; hi1,hi2=HI[i,s]
        if li2>=0 and abs(l1-l2)<a and li1-li2<=60 and hi1>li2-3 and hi1<li1 and not np.isnan(h1):
            n=h1
            if c[i,s]>n and c[i-1,s]<=n and used.get(("b",s))!=li1:
                e,st,tg=P["FUNDO-DUPLO"]; e[i,s]=1; st[i,s]=min(l1,l2); tg[i,s]=2*n-min(l1,l2); used[("b",s)]=li1
        if hi2>=0 and abs(h1-h2)<a and hi1-hi2<=60 and li1>hi2-3 and li1<hi1 and not np.isnan(l1):
            n=l1
            if c[i,s]<n and c[i-1,s]>=n and used.get(("t",s))!=hi1:
                e,st,tg=P["TOPO-DUPLO(venda)"]; e[i,s]=1; st[i,s]=max(h1,h2); tg[i,s]=2*n-max(h1,h2); used[("t",s)]=hi1
        if hi2>=0 and li2>=0 and abs(h1-h2)<0.5*a and l1>l2 and li1>hi2:
            rr=max(h1,h2)
            if c[i,s]>rr and c[i-1,s]<=rr and used.get(("a",s))!=hi1:
                e,st,tg=P["TRIANG-ASC"]; e[i,s]=1; st[i,s]=l1; tg[i,s]=c[i,s]+(rr-l2); used[("a",s)]=hi1
lo30=pd.DataFrame(l).rolling(30).min().shift(1).values; hi30=pd.DataFrame(h).rolling(30).max().shift(1).values
vm=pd.DataFrame(v).rolling(20).mean().shift(1).values
P["SPRING"]=(((hi30/lo30-1)<0.25)&(l<lo30)&(c>lo30)&(v>1.5*vm), l*0.999, hi30)
m50=r14.sma(c,50); m200=r14.sma(c,200); b=c[:,[BTC]]
upF=(b>m200[:,[BTC]])&(c>m50); dnF=np.repeat(b<m50[:,[BTC]],NS,1)
volF=v>1.5*pd.DataFrame(v).rolling(20).mean().shift(1).values
out={}
for k,(e,st,tg) in P.items():
    side=-1 if "venda" in k else 1
    for fn,f in (("base",np.ones_like(e,bool)),("F1-tend",dnF if side==-1 else upF),("F2-vol",volF),("F1+F2",(dnF if side==-1 else upF)&volF)):
        if k=="SPRING" and fn in ("F2-vol",): continue
        tr=r14.stop_trades(e&f,st,tg,end,30,side=side)
        for sc in ("projeto","sem_custo"):
            if side==-1: d,t=r11.sim_side([(s,e_,x,-1) for s,e_,x,_ in tr],0.001 if sc=="projeto" else 0)
            else: d,t=sim(tr,sc)
            out[(k,fn,sc)]={p:stats(d,t,p) for p in ("busca","validacao")}
for (k,fn,sc),r in out.items():
    bb,vv=r["busca"],r["validacao"]
    print(f"| {k} | {fn} | {sc} | {bb['ops']} | {bb['acerto']}% | {bb['ret_op']}% | {bb['ret_ano']}% | {bb['sharpe']} | {vv['ops']} | {vv['ret_op']}% | {vv['ret_ano']}% | {vv['sharpe']} |")
