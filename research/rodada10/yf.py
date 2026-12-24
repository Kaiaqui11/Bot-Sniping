import urllib.request,json,time,pandas as pd,urllib.parse
T={"XAU":"GC=F","XAG":"SI=F","SP500":"^GSPC","NASDAQ100":"^NDX","DAX":"^GDAXI","NIKKEI":"^N225","BRENT":"BZ=F","TNOTE10":"ZN=F"}
out={}
for k,t in T.items():
    u=f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(t)}?period1=1262304000&period2=1796083200&interval=1d"
    req=urllib.request.Request(u,headers={"User-Agent":"Mozilla/5.0"})
    for a in range(4):
        try: j=json.load(urllib.request.urlopen(req,timeout=60)); break
        except Exception as e: print(k,e); time.sleep(10)
    r=j["chart"]["result"][0]; q=r["indicators"]["quote"][0]
    s=pd.Series(q["close"],index=pd.to_datetime(r["timestamp"],unit="s",utc=True).normalize(),dtype=float)
    out[k]=s[~s.index.duplicated()]; print(k,len(s),s.index[0].date(),s.index[-1].date(),int(s.isna().sum()),"faltando"); time.sleep(3)
pd.DataFrame(out).sort_index().to_pickle("npy/yf_c.pkl")
