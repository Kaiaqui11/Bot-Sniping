"""Lote 2: tendencia com volatilidade alvo, carteira diaria. Posicao decidida no fechamento do dia d vale para o retorno do dia d+1."""
import numpy as np, pandas as pd
def ewmac_fc(c,f,s,vol):
    raw=(c.ewm(span=f).mean()-c.ewm(span=s).mean())/(vol*c)   # em unidades de desvio
    sc=raw/raw.abs().expanding(250).mean().clip(lower=1e-9)       # escala ~1 (expanding, sem futuro)
    return sc.clip(-2,2)
def positions(C,rule,long_only,vol_tgt=0.10,lev_cap=2.0):
    r=C.pct_change(); vol=r.ewm(span=36,min_periods=30).std()   # vol diaria
    if rule=="M1": fc=ewmac_fc(C,8,32,vol)
    elif rule=="M3": fc=sum(ewmac_fc(C,f,4*f,vol) for f in (16,32,64))/3
    elif rule=="M5": fc=np.sign(C/C.shift(252)-1)*1.0
    fc=fc.where(~fc.isna(),0)
    if long_only: fc=fc.clip(lower=0)
    n=C.notna().sum(1).clip(lower=1)
    w=fc.mul(1,axis=0)*(vol_tgt/np.sqrt(252 if rule else 252))/vol   # peso por ativo (fracao do capital)
    w=w.div(n,axis=0)*np.sqrt(n.values[:,None]) if False else w.div(n,axis=0)
    tot=w.abs().sum(1); w=w.mul(np.minimum(1,lev_cap/tot.replace(0,np.nan)).fillna(1),axis=0)
    return w.fillna(0),r
def run(C,rule,long_only,spread,fin_long=0.04,fin_short=0.01,days_year=252):
    w,r=positions(C,rule,long_only)
    w1=w.shift(1).fillna(0)
    pnl=(w1*r.fillna(0)).sum(1)
    turn=(w-w.shift(1).fillna(0)).abs()
    cost=(turn*spread).sum(1)+ (w1.clip(lower=0)*fin_long + (-w1).clip(lower=0)*fin_short).sum(1)/days_year
    return pnl-cost, w
def st(d,a,b,dy=252):
    x=d[(d.index>=a)&(d.index<b)]; eq=(1+x).cumprod(); yrs=len(x)/dy
    return dict(ret_ano=round((eq.iloc[-1]**(1/yrs)-1)*100,1),sharpe=round(x.mean()/x.std()*np.sqrt(dy),2) if x.std()>0 else 0,
                queda=round((eq/eq.cummax()-1).min()*100,1))
