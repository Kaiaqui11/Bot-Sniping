import requests, zipfile, io, pandas as pd, numpy as np, sys, concurrent.futures as cf, os
S=["ADAUSDT","BTCUSDT","ETHUSDT","SOLUSDT","XRPUSDT","BNBUSDT","DOTUSDT","LINKUSDT","LTCUSDT","BCHUSDT","DOGEUSDT","XLMUSDT","TRXUSDT","ETCUSDT","VETUSDT","ATOMUSDT","FILUSDT","UNIUSDT","AAVEUSDT"]
days=pd.date_range("2023-01-01","2026-11-30")
B="https://s3-ap-northeast-1.amazonaws.com/data.binance.vision/data/futures/um/daily/bookDepth"
ses=requests.Session()
def one(a):
    s,d=a; ds=d.strftime("%Y-%m-%d")
    for t in range(4):
        try:
            r=ses.get(f"{B}/{s}/{s}-bookDepth-{ds}.zip",timeout=60)
            if r.status_code==404: return None
            z=zipfile.ZipFile(io.BytesIO(r.content)); df=pd.read_csv(z.open(z.namelist()[0]))
            df["timestamp"]=pd.to_datetime(df.timestamp); df["h"]=df.timestamp.dt.floor("h")
            p=df.pivot_table(index="h",columns="percentage",values="notional",aggfunc="mean")
            out=pd.DataFrame({"D1":(p[-1]-p[1])/(p[-1]+p[1]),"D5":(p[-5]-p[5])/(p[-5]+p[5])}); out["s"]=s
            return out
        except Exception as e: pass
    return None
jobs=[(s,d) for s in S for d in days]
res=[]
with cf.ThreadPoolExecutor(24) as ex:
    for i,r in enumerate(ex.map(one,jobs)):
        if r is not None: res.append(r)
        if i%2000==0: print(i,len(jobs),flush=True)
pd.concat(res).to_pickle("/home/user/r8/npy/bookdepth_h.pkl"); print("ok")
