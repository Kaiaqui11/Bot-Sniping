import zipfile, glob, numpy as np, pandas as pd, sys
S="ADAUSDT BTCUSDT ETHUSDT SOLUSDT XRPUSDT BNBUSDT DOTUSDT LINKUSDT LTCUSDT BCHUSDT DOGEUSDT XLMUSDT TRXUSDT ETCUSDT VETUSDT ATOMUSDT FILUSDT UNIUSDT AAVEUSDT EOSUSDT".split()
idx=pd.date_range("2020-01-01","2026-11-30 23:00",freq="h",tz="UTC")
out={k:pd.DataFrame(index=idx,columns=S,dtype=float) for k in "ohlcv"}
rep=[]
for s in S:
    parts=[]
    for f in sorted(glob.glob(f"zip/{s}/*.zip")):
        with zipfile.ZipFile(f) as z:
            df=pd.read_csv(z.open(z.namelist()[0]),header=None,usecols=[0,1,2,3,4,7])
        if not str(df.iloc[0,0]).isdigit(): df=df.iloc[1:]
        df=df.astype(float); t=df[0].values; df[0]=np.where(t>1e14,t/1000,t).astype(np.int64); parts.append(df)
    d=pd.concat(parts); n0=len(d); d=d.drop_duplicates(0).set_index(0).sort_index()
    d.index=pd.to_datetime(d.index,unit="ms",utc=True)
    d=d[d.index.isin(idx)]
    for k,c in zip("ohlcv",[1,2,3,4,7]): out[k].loc[d.index,s]=d[c].values
    first=d.index[0]; exp=len(idx[(idx>=first)&(idx<=d.index[-1])])
    rep.append((s,str(first),str(d.index[-1]),n0-len(d),exp-len(d)))
for k in out: out[k].to_pickle(f"npy/{k}.pkl")
for r in rep: print(*r)
