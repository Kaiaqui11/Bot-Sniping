import numpy as np, pandas as pd
import xs
btc=xs.C["BTCUSDT"]; rb=btc.pct_change().fillna(0); idx=btc.index
def st(x,a,b):
    x=x[(x.index>=pd.Timestamp(a,tz="UTC"))&(x.index<pd.Timestamp(b,tz="UTC"))]; eq=(1+x).cumprod()
    return dict(ret_ano=round((eq.iloc[-1]**(365/len(x))-1)*100,1),sharpe=round(x.mean()/x.std()*np.sqrt(365),2),queda=round((eq/eq.cummax()-1).min()*100,1),comprado=round((x!=0).mean()*100))
def run(pos):
    pos=pos.reindex(idx).ffill().fillna(0)
    return pos.shift(1).fillna(0)*rb-pos.diff().abs().fillna(0)*0.00175
x=pd.read_pickle("npy/cot_btc.pkl"); x["d"]=pd.to_datetime(x.report_date_as_yyyy_mm_dd).dt.tz_localize("UTC")
for c in ["lev_money_positions_long","lev_money_positions_short","dealer_positions_long_all","dealer_positions_short_all"]: x[c]=x[c].astype(float)
x=x.set_index("d").sort_index()
def cotidx(net):
    mn=net.rolling(52,min_periods=26).min(); mx=net.rolling(52,min_periods=26).max(); return (net-mn)/(mx-mn)*100
def hyst(ix,buy_low):
    st_=0; out=[]
    for v in ix:
        if np.isnan(v): out.append(st_); continue
        if buy_low:
            if v<=20: st_=1
            elif v>=80: st_=0
        else:
            if v>=80: st_=1
            elif v<=20: st_=0
        out.append(st_)
    return pd.Series(out,index=ix.index)
lf=cotidx(x.lev_money_positions_long-x.lev_money_positions_short); dl=cotidx(x.dealer_positions_long_all-x.dealer_positions_short_all)
avail=lambda s: s.set_axis(s.index+pd.Timedelta(days=6))   # terca -> vale a partir da segunda seguinte
res={"COT-LF":run(avail(hyst(lf,True))),"COT-DEALER":run(avail(hyst(dl,False)))}
cm=pd.read_pickle("npy/cm_btc.pkl"); cm["d"]=pd.to_datetime(cm.time).dt.tz_convert("UTC").dt.floor("D"); cm=cm.set_index("d")
mc=cm.CapMrktCurUSD.astype(float); tx=cm.TxCnt.astype(float)
nvt=mc/tx.rolling(90).mean(); thr=nvt.rolling(730,min_periods=500).quantile(0.8).shift(1)
res["NVT-CNT"]=run((nvt<thr).astype(float).where(thr.notna()))
for k,p in res.items(): print(k,"busca",st(p,"2021-02-01","2024-01-01"),"val",st(p,"2024-01-01","2025-01-01"))
print("BTC B&H busca",st(rb,"2021-02-01","2024-01-01"),"val",st(rb,"2024-01-01","2025-01-01"))
