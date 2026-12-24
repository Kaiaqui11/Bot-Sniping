import zipfile, glob, pandas as pd
d={}
for p in ["eurusd","gbpjpy","xauusd"]:
    fr=[]
    for f in sorted(glob.glob(f"/home/user/hd/raw/{p}_*.zip")):
        with zipfile.ZipFile(f) as z:
            n=[x for x in z.namelist() if x.endswith(".csv")][0]
            fr.append(pd.read_csv(z.open(n),sep=";",header=None,names=["t","o","h","l","c","v"]))
    x=pd.concat(fr); x.index=pd.to_datetime(x.t,format="%Y%m%d %H%M%S")+pd.Timedelta("5h"); x=x[~x.index.duplicated()].sort_index()
    k=x.resample("5min").agg({"o":"first","h":"max","l":"min","c":"last"}).dropna()
    d[p.upper()]=k; print(p,len(k),k.index[0],k.index[-1])
pd.to_pickle(d,"npy/fx5.pkl")
