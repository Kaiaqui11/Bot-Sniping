import zipfile,glob,os,re,numpy as np,pandas as pd,sys
def rd(f,cols):
    with zipfile.ZipFile(f) as z: d=pd.read_csv(z.open(z.namelist()[0]),header=None)
    if not str(d.iloc[0,0]).lstrip("-").isdigit(): d=d.iloc[1:]
    return d
src=sys.argv[1]; tag=sys.argv[2]
rows={}
for f in glob.glob(f"{src}/*-1d-*.zip"):
    s=os.path.basename(f).split("-1d-")[0]
    try: d=rd(f,None).iloc[:,[0,1,2,4,7]].astype(float)
    except Exception as e: print("ERR",f,e); continue
    rows.setdefault(s,[]).append(d)
C={};O={};QV={};HH={}
for s,ps in rows.items():
    d=pd.concat(ps).drop_duplicates(0).sort_values(0); t=d[0].values
    ix=pd.to_datetime(np.where(t>1e14,t/1000,t),unit="ms",utc=True).floor("D")
    C[s]=pd.Series(d[4].values,ix); O[s]=pd.Series(d[1].values,ix); QV[s]=pd.Series(d[7].values,ix); HH[s]=pd.Series(d[2].values,ix)
pd.DataFrame(C).sort_index().to_pickle(f"npy/{tag}_c.pkl"); pd.DataFrame(O).sort_index().to_pickle(f"npy/{tag}_o.pkl"); pd.DataFrame(QV).sort_index().to_pickle(f"npy/{tag}_qv.pkl"); pd.DataFrame(HH).sort_index().to_pickle(f"npy/{tag}_h.pkl")
print(tag,len(C))
