import zipfile, glob, numpy as np, pandas as pd, sys
for s in (sys.argv[3].split(",") if len(sys.argv) > 3 else "ADAUSDT BTCUSDT ETHUSDT SOLUSDT XRPUSDT BNBUSDT".split()):
    parts=[]
    for f in sorted(glob.glob(f"{sys.argv[1]}/{s}/*.zip")):
        with zipfile.ZipFile(f) as z:
            df=pd.read_csv(z.open(z.namelist()[0]),header=None,usecols=[0,1,2,3,4,7])
        if not str(df.iloc[0,0]).isdigit(): df=df.iloc[1:]
        df=df.astype(float)
        t=df[0].values
        t=np.where(t>1e14,t/1000,t)  # us -> ms
        df[0]=t.astype(np.int64)
        parts.append(df)
    d=pd.concat(parts); d.columns=["t","o","h","l","c","qv"]
    n0=len(d); d=d.drop_duplicates("t").sort_values("t")
    full=np.arange(d.t.iloc[0],d.t.iloc[-1]+1,60000)
    gaps=len(full)-len(d)
    np.save(f"{sys.argv[2]}/{s}_1m.npy", d.values)
    print(s,len(d),"dups",n0-len(d),"faltando",gaps, pd.to_datetime(d.t.iloc[0],unit='ms'),pd.to_datetime(d.t.iloc[-1],unit='ms'))
