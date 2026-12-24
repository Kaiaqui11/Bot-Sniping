"""Rodada 8 - motor de pesquisa em candles de 1h (float64). Carteira: cada operacao usa 5% do patrimonio,
no maximo 1 posicao por moeda (20 moedas -> exposicao maxima 100%, sem alavancagem).
Entrada/saida na ABERTURA do candle seguinte ao sinal. Custos por lado (fracao)."""
import numpy as np, pandas as pd
P={k:pd.read_pickle(f"npy/{k}.pkl") for k in "ohlcv"}
IDX=P["c"].index; S=list(P["c"].columns); NS=len(S); BTC=S.index("BTCUSDT")
O,H,L,C,V=[P[k].values for k in "ohlcv"]
COST={"projeto":0.00175,"realista":0.00105,"desliz_x2":0.00275,"sem_custo":0.0}
HEDGE_COST={"projeto":0.00075,"realista":0.0006,"desliz_x2":0.00105,"sem_custo":0.0}
MAKER={"projeto":0.00075,"realista":0.00075,"desliz_x2":0.00075,"sem_custo":0.0}
R=np.full_like(O,np.nan); R[:-1]=O[1:]/O[:-1]-1  # retorno abertura->abertura da hora t
R=np.nan_to_num(R)
PER={"busca":("2021-02-01","2024-01-01"),"validacao":("2024-01-01","2025-01-01"),"teste":("2025-01-01","2026-12-01")}

def bars(k):
    """candles de k horas alinhados em UTC (k divide 24). Retorna o,h,l,c,v (nb x NS) e indice da hora de fechamento."""
    n=len(IDX)//k*k
    rs=lambda x: x[:n].reshape(-1,k,NS)
    o=rs(O)[:,0]; h=np.nanmax(rs(H),1); l=np.nanmin(rs(L),1); c=rs(C)[:,-1]; v=np.nansum(rs(V),1)
    return o,h,l,c,v,np.arange(n//k)*k+k-1  # ultima hora do candle

def sim(trades,scen="projeto",w=0.05,beta_hedge=None):
    """trades: lista de (s, e, x, preco_entrada_ou_None). e = hora de entrada (abertura), x = hora de saida (abertura).
    Retorna dataframe diario de retornos e lista de retornos liquidos por operacao."""
    c=COST[scen]; T=len(IDX)
    W=np.zeros((T,NS)); adj=np.zeros(T); busy=np.full(NS,-1); rets=[]; used=[]
    for (s,e,x,pe) in sorted(trades,key=lambda z:z[1]):
        if e<=busy[s] or x>=T or x<=e: continue
        busy[s]=x-1; used.append((s,e,x))
        W[e:x,s]+=w
        if pe is None:
            ce=c; ent=O[e,s]
        else:
            ce=MAKER[scen]; ent=pe; adj[e]+=w*(O[e,s]/pe-1)*(1+R[e,s])  # hora de entrada comeca no preco limitado
        adj[e]-=w*ce; adj[x-1]-=w*c
        gross=O[x,s]/ent; rets.append(gross*(1-c)/(1+ce)-1)
        if beta_hedge is not None:
            b=beta_hedge
            W[e:x,BTC]-=w*b; adj[e]-=w*b*HEDGE_COST[scen]; adj[x-1]-=w*b*HEDGE_COST[scen]
            rets[-1]-= b*(O[x,BTC]/O[e,BTC]-1) + 2*b*HEDGE_COST[scen]
    tot=W.sum(1)
    if tot.max()>1.0+1e-9 and beta_hedge is None: raise Exception("exposicao >100%")
    hr=(W*R).sum(1)+adj
    d=pd.Series(hr,index=IDX).groupby(IDX.floor("D")).apply(lambda x: np.prod(1+x)-1)
    tr=pd.DataFrame(used,columns=["s","e","x"]); tr["r"]=rets; tr["t"]=IDX[tr.e]
    return d,tr

def stats(d,tr,per):
    a,b=PER[per]; dd=d[(d.index>=a)&(d.index<b)]; t=tr[(tr.t>=a)&(tr.t<b)]
    yrs=len(dd)/365; eq=(1+dd).cumprod()
    ann=eq.iloc[-1]**(1/yrs)-1 if len(dd) else np.nan
    sh=dd.mean()/dd.std()*np.sqrt(365) if dd.std()>0 else 0
    mdd=(eq/eq.cummax()-1).min()
    tt=dd.mean()/dd.std()*np.sqrt(len(dd)) if dd.std()>0 else 0
    return dict(ops=len(t),ops_dia=round(len(t)/len(dd),2),ret_op=round(t.r.mean()*100,3) if len(t) else np.nan,
                acerto=round((t.r>0).mean()*100,1) if len(t) else np.nan,ret_ano=round(ann*100,1),sharpe=round(sh,2),
                t=round(tt,2),queda=round(mdd*100,1))

def bh(per):
    a,b=PER[per]; r=pd.DataFrame(R,index=IDX)
    valid=~np.isnan(O)&~np.isnan(np.roll(O,-1,0))
    rr=np.where(valid,R,0); n=valid.sum(1); hr=np.where(n>0,rr.sum(1)/np.maximum(n,1),0)
    d=pd.Series(hr,index=IDX).groupby(IDX.floor("D")).apply(lambda x: np.prod(1+x)-1)
    dd=d[(d.index>=a)&(d.index<b)]; eq=(1+dd).cumprod(); yrs=len(dd)/365
    return dict(ret_ano=round((eq.iloc[-1]**(1/yrs)-1)*100,1),sharpe=round(dd.mean()/dd.std()*np.sqrt(365),2),queda=round((eq/eq.cummax()-1).min()*100,1))
