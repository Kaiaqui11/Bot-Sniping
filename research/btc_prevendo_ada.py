"""Regressao: retornos passados de ADA, BTC e ETH preveem o retorno seguinte de ADA? (erros HAC Newey-West)
Uso: python -I research/btc_prevendo_ada.py  (ajuste o caminho do banco e o CUT = corte da reserva)"""
import sqlite3, numpy as np, pandas as pd
con = sqlite3.connect("/tmp/aud/hist.sqlite")
def load(sym, iv):
    df = pd.read_sql("select open_time, close from candles where symbol=? and interval=? order by open_time", con, params=(sym, iv))
    df["close"] = df.close.astype(float); return df.set_index("open_time").close
CUT = pd.Timestamp("2025-09-26", tz="UTC").value//10**6  # aprox. corte da reserva (20% finais)
START = pd.Timestamp("2021-01-01", tz="UTC").value//10**6
for iv in ["1h","4h","1d"]:
    a = np.log(load("ADAUSDT", iv)).diff(); b = np.log(load("BTCUSDT", iv)).diff(); e = np.log(load("ETHUSDT", iv)).diff()
    df = pd.DataFrame({"ada": a, "btc": b, "eth": e}).dropna()
    df = df[(df.index >= START) & (df.index < CUT)]
    y = df.ada.shift(-1)
    X = pd.DataFrame({"ada": df.ada, "btc": df.btc, "eth": df.eth})
    d = pd.concat([y.rename("y"), X], axis=1).dropna()
    import numpy.linalg as la
    Xm = np.column_stack([np.ones(len(d)), d[["ada","btc","eth"]].values]); yv = d.y.values
    beta, *_ = la.lstsq(Xm, yv, rcond=None); res = yv - Xm @ beta
    # erros padrao HAC (Newey-West, 5 defasagens)
    n,k = Xm.shape; L=5; XtXi = la.inv(Xm.T@Xm); S = (Xm*res[:,None]).T@(Xm*res[:,None])
    for l in range(1,L+1):
        w=1-l/(L+1); G=(Xm[l:]*res[l:,None]).T@(Xm[:-l]*res[:-l,None]); S+=w*(G+G.T)
    se = np.sqrt(np.diag(XtXi@S@XtXi)); r2 = 1-res.var()/yv.var()
    corr0 = df.ada.corr(df.btc)
    print(f"{iv}: n={n} corr contemporanea ADA-BTC={corr0:.2f} | prever ADA t+1: coef ada={beta[1]:+.4f} (t={beta[1]/se[1]:+.2f}) btc={beta[2]:+.4f} (t={beta[2]/se[2]:+.2f}) eth={beta[3]:+.4f} (t={beta[3]/se[3]:+.2f}) R2={r2*100:.3f}%")
    # ganho economico: |retorno previsto| medio vs custo ida e volta ~0,3%
    pred = Xm@beta
    print(f"     |retorno previsto| medio={np.mean(np.abs(pred-beta[0]))*100:.4f}%  vs custo ida+volta ~0,30%")
