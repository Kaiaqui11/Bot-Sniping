"""Padroes de Lo, Mamaysky e Wang (2000) em janelas de 38 candles."""
import numpy as np
L=38; Hbw=2.0
_i=np.arange(L); _K=np.exp(-0.5*((_i[:,None]-_i[None,:])/Hbw)**2); _K/=_K.sum(1,keepdims=True)
def extrema(p):
    m=_K@p; d=np.sign(np.diff(m)); ex=[]
    for k in range(1,L-1):
        if d[k-1]>0 and d[k]<0: lo,hi=max(0,k-1),min(L,k+2); j=lo+np.argmax(p[lo:hi]); ex.append((j,p[j],+1))
        elif d[k-1]<0 and d[k]>0: lo,hi=max(0,k-1),min(L,k+2); j=lo+np.argmin(p[lo:hi]); ex.append((j,p[j],-1))
    return ex
def classify(p,tol,rtol):
    ex=extrema(p)
    if len(ex)<5: return None
    E=ex[-5:]
    if E[-1][0]<L-4: return None  # ultimo extremo precisa estar nos 3-4 candles finais
    v=[e[1] for e in E]; t=E[0][2]
    near=lambda a,b,tl: abs(a-b)<=tl*(a+b)/2
    if t==+1:  # E1 maximo -> padroes de topo
        if v[2]>v[0] and v[2]>v[4] and near(v[0],v[4],tol) and near(v[1],v[3],tol): return "HS"
        if v[0]<v[2]<v[4] and v[1]>v[3]: return "BTOP"
        if v[0]>v[2]>v[4] and v[1]<v[3]: return "TTOP"
        tops=[v[0],v[2],v[4]]; bots=[v[1],v[3]]
        if max(tops)-min(tops)<=rtol*np.mean(tops) and max(bots)-min(bots)<=rtol*np.mean(bots) and min(tops)>max(bots): return "RTOP"
    else:
        if v[2]<v[0] and v[2]<v[4] and near(v[0],v[4],tol) and near(v[1],v[3],tol): return "IHS"
        if v[0]>v[2]>v[4] and v[1]<v[3]: return "BBOT"
        if v[0]<v[2]<v[4] and v[1]>v[3]: return "TBOT"
        bots=[v[0],v[2],v[4]]; tops=[v[1],v[3]]
        if max(bots)-min(bots)<=rtol*np.mean(bots) and max(tops)-min(tops)<=rtol*np.mean(tops) and min(tops)>max(bots): return "RBOT"
    return None
BUY={"IHS","BBOT","TBOT","RBOT"}; SELL={"HS","BTOP","TTOP","RTOP"}
def scan(c):
    """c: array (n,) de fechamentos. Retorna lista (indice_do_candle_do_sinal, padrao)."""
    out=[]; r=np.diff(np.log(c)); last=-99
    for t in range(L+30,len(c)):
        w=c[t-L+1:t+1]
        if np.isnan(w).any(): continue
        sd=np.nanstd(r[t-30:t])
        if not sd>0: continue
        pat=classify(w,sd,0.5*sd)
        if pat and t-last>=10: out.append((t,pat)); last=t
    return out
