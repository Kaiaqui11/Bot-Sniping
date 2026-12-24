import zipfile,glob,os,numpy as np,pandas as pd
F={}
for f in glob.glob("fund/*.zip"):
    s=os.path.basename(f).split("-fundingRate-")[0]
    with zipfile.ZipFile(f) as z: d=pd.read_csv(z.open(z.namelist()[0]))
    d.columns=[c.lower() for c in d.columns]
    tcol=[c for c in d.columns if "time" in c][0]; rcol=[c for c in d.columns if "rate" in c and "interval" not in c][-1]
    F.setdefault(s,[]).append(pd.Series(d[rcol].astype(float).values,pd.to_datetime(d[tcol].astype("int64"),unit="ms",utc=True)))
out={}
for s,ps in F.items():
    x=pd.concat(ps); x=x[~x.index.duplicated()].sort_index(); out[s]=x.groupby(x.index.floor("D")).sum()
pd.DataFrame(out).sort_index().to_pickle("npy/fund_d.pkl"); print(len(out))
