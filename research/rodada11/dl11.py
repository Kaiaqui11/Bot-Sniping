import urllib.request,json,time,pandas as pd
def get(u):
    for t in range(4):
        try: return json.load(urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":"research-client"}),timeout=60))
        except Exception as e: print(e); time.sleep(5)
out={}
for cur in ("BTC","ETH"):
    rows=[]; end=1796083200000
    while True:
        j=get(f"https://www.deribit.com/api/v2/public/get_volatility_index_data?currency={cur}&start_timestamp=1609459200000&end_timestamp={end}&resolution=1D")
        d=j["result"]["data"]
        if not d: break
        rows+=d; first=min(x[0] for x in d)
        if first<=1609459200000 or len(d)<10: break
        end=first-1; time.sleep(1)
    s=pd.DataFrame(rows,columns=["t","o","h","l","c"]).drop_duplicates("t").sort_values("t")
    s.index=pd.to_datetime(s.t,unit="ms",utc=True); out[cur]=s.c; print(cur,len(s),s.index[0],s.index[-1])
pd.DataFrame(out).to_pickle("npy/dvol.pkl")
j=get("https://stablecoins.llama.fi/stablecoincharts/all")
st=pd.Series({pd.to_datetime(int(x["date"]),unit="s",utc=True):x["totalCirculatingUSD"].get("peggedUSD",0) for x in j})
st.sort_index().to_pickle("npy/stable.pkl"); print("stable",len(st),st.index[0],st.index[-1],round(st.iloc[-1]/1e9,1),"bi")
