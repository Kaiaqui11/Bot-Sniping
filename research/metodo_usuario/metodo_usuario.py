"""Deteccao objetiva das 3 pecas do metodo do usuario (volume, suporte/resistencia, candle).
Preparado ANTES de qualquer resultado. Parametros finais (tempo grafico, entrada, stop, saida) dependem das respostas dele."""
import numpy as np, pandas as pd

def zonas_sr(h,l,c,atr,w=3,tol_atr=0.5,min_toques=2,validade=200):
    """Suporte/resistencia por pivos: fundo = minima menor que as w de cada lado (conhecido w candles depois).
    Pivos a menos de tol_atr*ATR uns dos outros formam uma zona; zona vale com >= min_toques e expira apos `validade`
    candles ou quando um fechamento a atravessa. Retorna, para cada candle i, o suporte e a resistencia mais proximos
    ativos (nivel medio da zona) e quantos toques cada um tem."""
    nb,ns=c.shape
    Lm=pd.DataFrame(l).rolling(2*w+1,center=True).min().values; Hm=pd.DataFrame(h).rolling(2*w+1,center=True).max().values
    sup=np.full((nb,ns),np.nan); res=np.full((nb,ns),np.nan); nts=np.zeros((nb,ns)); ntr=np.zeros((nb,ns))
    for s in range(ns):
        zs=[]  # [nivel, toques, ultimo_indice, tipo]
        for i in range(nb):
            j=i-w   # pivo confirmado agora
            if j>=w:
                for tipo,ok,px in (("S",l[j,s]==Lm[j,s],l[j,s]),("R",h[j,s]==Hm[j,s],h[j,s])):
                    if not ok or np.isnan(px) or np.isnan(atr[i,s]): continue
                    for z in zs:
                        if abs(z[0]-px)<=tol_atr*atr[i,s]:
                            z[0]=(z[0]*z[1]+px)/(z[1]+1); z[1]+=1; z[2]=i; break
                    else: zs.append([px,1,i,tipo])
            if np.isnan(c[i,s]): continue
            zs=[z for z in zs if i-z[2]<=validade]
            below=[z for z in zs if z[1]>=min_toques and z[0]<c[i,s]]
            above=[z for z in zs if z[1]>=min_toques and z[0]>c[i,s]]
            if below: zb=max(below,key=lambda z:z[0]); sup[i,s]=zb[0]; nts[i,s]=zb[1]
            if above: za=min(above,key=lambda z:z[0]); res[i,s]=za[0]; ntr[i,s]=za[1]
    return sup,res,nts,ntr

def volume_relativo(v,janela=20):
    """volume do candle / mediana dos `janela` candles anteriores (para intradiario usar a mediana do mesmo horario)."""
    med=pd.DataFrame(v).rolling(janela,min_periods=janela//2).median().shift(1).values
    return v/np.where(med>0,med,np.nan)

def candles(o,h,l,c):
    """padroes de reversao de alta (compra) mais citados: engolfo, martelo/pin bar (cauda >= 2x corpo, fecha no terco de cima)."""
    P=lambda a,n=1: np.roll(a,n,0)
    body=abs(c-o); rg=h-l
    engolfo=(P(c)<P(o))&(c>o)&(o<=P(c))&(c>=P(o))&(body>P(body))
    martelo=(rg>0)&(np.minimum(o,c)>=l+2/3*rg)&((np.minimum(o,c)-l)>=2*body)
    engolfo_baixa=(P(c)>P(o))&(c<o)&(o>=P(c))&(c<=P(o))&(body>P(body))
    estrela_cadente=(rg>0)&(np.maximum(o,c)<=h-2/3*rg)&((h-np.maximum(o,c))>=2*body)
    return dict(engolfo=engolfo,martelo=martelo,engolfo_baixa=engolfo_baixa,estrela_cadente=estrela_cadente)

def sinal_compra(o,h,l,c,v,atr,perto_atr=0.5,vol_min=1.5):
    """Rascunho da regra combinada (a confirmar com o usuario): candle de reversao de alta (engolfo ou martelo) cuja minima
    encosta no suporte (a menos de perto_atr*ATR), com volume >= vol_min x o normal. Entrada, stop e saida ficam para depois."""
    sup,res,nts,ntr=zonas_sr(h,l,c,atr)
    cd=candles(o,h,l,c); vr=volume_relativo(v)
    toca=(l-sup)<=perto_atr*atr
    return (cd["engolfo"]|cd["martelo"])&toca&(vr>=vol_min)&~np.isnan(sup), sup, res

# ---- Versão descrita pelo usuário em 24/12 (continuação), parâmetros finais pendentes ----
def candle_forte(o,h,l,c,atr,k_corpo=1.5,frac_corpo=0.6):
    """candle de forte movimento: corpo >= k_corpo x ATR(14) e corpo >= frac_corpo da amplitude. +1 verde, -1 vermelho."""
    body=c-o; rg=h-l
    forte=(np.abs(body)>=k_corpo*atr)&(rg>0)&(np.abs(body)>=frac_corpo*rg)
    return np.where(forte,np.sign(body),0)

def sinal_continuacao(o,h,l,c,atr5,tend1h,tendD,**kw):
    """5 min: candle forte seguido de outro candle (fechado) da mesma cor -> entra na direção, se a tendência em 1h
    e no diário (ex.: fechamento acima/abaixo da média de 20 períodos, já fechados) concorda. +1 compra, -1 venda."""
    f=candle_forte(o,h,l,c,atr5,**kw)
    prev=np.roll(f,1,0); prev[0]=0
    conf=np.sign(c-o)
    s=np.where((prev!=0)&(conf==prev),prev,0)
    return np.where((s==tend1h)&(s==tendD),s,0)
