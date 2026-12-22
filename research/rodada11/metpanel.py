import zipfile,glob,os,pandas as pd,numpy as np,concurrent.futures as cf
def rd(f):
    try:
        with zipfile.ZipFile(f) as z: d=pd.read_csv(z.open(z.namelist()[0]))
        return d[["create_time","symbol","sum_open_interest","count_long_short_ratio"]]
    except Exception as e: return None
fs=sorted(glob.glob("met/*.zip"))
with cf.ProcessPoolExecutor(4) as ex: parts=[p for p in ex.map(rd,fs,chunksize=200) if p is not None]
d=pd.concat(parts); d["t"]=pd.to_datetime(d.create_time,utc=True)
d=d.drop_duplicates(["symbol","t"])
d["h"]=d.t.dt.floor("h")
oi=d.sort_values("t").groupby(["h","symbol"]).sum_open_interest.last().unstack()   # OI no fim de cada hora (em moedas)
ls=d.groupby([d.t.dt.floor("D"),"symbol"]).count_long_short_ratio.mean().unstack()
oi.to_pickle("npy/oi_h.pkl"); ls.to_pickle("npy/ls_d.pkl")
print(oi.shape, oi.index[0], oi.index[-1], ls.shape, "lacunas OI (horas sem dado, mediana por moeda):", int(oi.isna().sum().median()))
