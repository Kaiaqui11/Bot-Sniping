"""Rodada 8 - regras PRE-REGISTRADAS (lista fixada antes de rodar). Todas usam so candles fechados."""
import numpy as np, pandas as pd
from eng import *
T=len(IDX)
def roll_med_same_slot(v,per_day,days=30):
    """mediana do volume do mesmo horario nos `days` dias anteriores (exclui o candle atual)."""
    out=np.full_like(v,np.nan)
    for h in range(per_day):
        x=pd.DataFrame(v[h::per_day]); out[h::per_day]=x.rolling(days,min_periods=20).median().shift(1).values
    return out
def zret(c,n):
    lr=np.log(c[1:]/c[:-1]); lr=np.vstack([np.full((1,NS),np.nan),lr])
    sd=pd.DataFrame(lr).rolling(n,min_periods=n//2).std().shift(1).values
    return lr,lr/sd
# --- diario (00:00 UTC) ---
do,dh,dl,dc,dv,dend=bars(24)
ma=lambda x,n: pd.DataFrame(x).rolling(n,min_periods=n).mean().values
trend28=np.full_like(dc,False,dtype=bool); trend28[28:]=dc[28:]>dc[:-28]
def day_trend_at_hour(t):  # tendencia 28d com o ultimo dia FECHADO antes da hora t
    d=t//24-1; return trend28[d] if d>=0 else np.zeros(NS,bool)

def capit(k,zmin,vmult,hold,need_trend=False):
    o,h,l,c,v,end=bars(k); lr,z=zret(c,30*24//k); med=roll_med_same_slot(v,24//k)
    tr=[]
    sig=(z<-zmin)&(v>vmult*med)
    for j,s in zip(*np.nonzero(sig)):
        e=end[j]+1
        if need_trend and not day_trend_at_hour(e)[s]: continue
        tr.append((s,e,e+hold,None))
    return tr
def vol_up(k=4,zmin=1,vmult=3,hold=48):
    o,h,l,c,v,end=bars(k); lr,z=zret(c,30*24//k); med=roll_med_same_slot(v,24//k)
    tr=[]
    for j,s in zip(*np.nonzero((z>zmin)&(v>vmult*med))):
        e=end[j]+1
        if day_trend_at_hour(e)[s]: tr.append((s,e,e+hold,None))
    return tr
def xs_rev(look_d,hold_d,n=3):
    tr=[]; lr=np.log(dc[look_d:]/dc[:-look_d]); lr=np.vstack([np.full((look_d,NS),np.nan),lr])
    for d in range(30,len(dc)-hold_d-1,hold_d):
        x=lr[d]; ok=~np.isnan(x)&~np.isnan(dc[d-30])
        if ok.sum()<8: continue
        idx=np.where(ok)[0][np.argsort(x[ok])[:n]]
        e=(d+1)*24
        for s in idx: tr.append((s,e,e+24*hold_d,None))
    return tr
def connors():
    tr=[]; m200=ma(dc,200); m5=ma(dc,5)
    low10=pd.DataFrame(dc).rolling(10).min().shift(1).values
    for s in range(NS):
        d=200
        while d<len(dc)-1:
            if dc[d,s]<low10[d,s] and dc[d,s]>m200[d,s]:
                x=d+1
                while x<len(dc)-1 and x<d+10 and not dc[x,s]>m5[x,s]: x+=1
                tr.append((s,(d+1)*24,(x+1)*24,None)); d=x+1
            else: d+=1
    return tr
def atr(n=14):
    pc=np.vstack([np.full((1,NS),np.nan),dc[:-1]])
    trr=np.nanmax(np.stack([dh-dl,np.abs(dh-pc),np.abs(dl-pc)]),0)
    return pd.DataFrame(trr).rolling(n).mean().values
def limit_dip(k_atr,hold_days,need_trend):
    """ordem limitada colocada as 00:00 UTC em fech_ontem - k*ATR14. Executa se uma HORA do dia negociar
    ABAIXO do limite (mais 1 tick ~0,01%); entra na hora em que executou, ao preco limite; sai na abertura
    00:00 UTC apos `hold_days` dias (1 = fechamento do proprio dia)."""
    A=atr(); tr=[]
    for d in range(30,len(dc)-hold_days-1):
        lim=dc[d-1]-k_atr*A[d-1]
        for s in range(NS):
            if np.isnan(lim[s]) or lim[s]<=0: continue
            if need_trend and not trend28[d-1,s]: continue
            hrs=np.arange(d*24,(d+1)*24); hit=np.nonzero(L[hrs,s]<lim[s]*0.9999)[0]
            if len(hit)==0: continue
            hh=hrs[hit[0]]
            if O[hh,s]<lim[s]:  # abriu abaixo do limite: executa na abertura (preco melhor)
                tr.append((s,hh,(d+hold_days)*24,O[hh,s]))
            else: tr.append((s,hh,(d+hold_days)*24,lim[s]))
    return tr
def btc_shock(zmin=2,hold=6):
    lr,z=zret(C,720); tr=[]
    for t in np.nonzero(z[:,BTC]>zmin)[0]:
        if t+1+hold>=T: continue
        b=lr[t,BTC]
        for s in range(NS):
            if s==BTC or np.isnan(lr[t,s]): continue
            if lr[t,s]<0.5*b: tr.append((s,t+1,t+1+hold,None))
    return tr
def ewmac_trades():
    """tendencia 8/32 dias (rodada 4) aproximada como operacoes: comprado enquanto EWMA8>EWMA32."""
    f=pd.DataFrame(dc).ewm(span=8).mean().values; s_=pd.DataFrame(dc).ewm(span=32).mean().values
    on=f>s_; tr=[]
    for s in range(NS):
        d=40
        while d<len(dc)-1:
            if on[d,s]:
                x=d
                while x<len(dc)-1 and on[x,s]: x+=1
                tr.append((s,(d+1)*24,(x+1)*24,None)); d=x+1
            else: d+=1
    return tr

RULES={
 "R8-CAPIT-1h-3sd-5x-24h": lambda: (capit(1,3,5,24),None),
 "R8-CAPIT-1h-3sd-5x-72h": lambda: (capit(1,3,5,72),None),
 "R8-CAPIT-4h-2sd-3x-72h": lambda: (capit(4,2,3,72),None),
 "R8-CAPIT-4h-2sd-3x-72h-tend": lambda: (capit(4,2,3,72,True),None),
 "R8-VOL4h-48h-sem-hedge(ref)": lambda: (vol_up(),None),
 "R8-VOL4h-48h-hedge-BTC": lambda: (vol_up(),1.0),
 "R8-XSREV-1d-1d-top3": lambda: (xs_rev(1,1),None),
 "R8-XSREV-7d-7d-top3": lambda: (xs_rev(7,7),None),
 "R8-XSREV-7d-7d-top3-hedge": lambda: (xs_rev(7,7),1.0),
 "R8-CONNORS-D1": lambda: (connors(),None),
 "R8-LIMDIP-1ATR-1d": lambda: (limit_dip(1.0,1,False),None),
 "R8-LIMDIP-1ATR-1d-tend": lambda: (limit_dip(1.0,1,True),None),
 "R8-LIMDIP-1.5ATR-2d": lambda: (limit_dip(1.5,2,False),None),
 "R8-BTCSHOCK-laggards-6h": lambda: (btc_shock(),None),
}
