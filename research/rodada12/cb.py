import urllib.request,json,time,pandas as pd
rows=[]; t=pd.Timestamp("2020-12-01",tz="UTC"); end=pd.Timestamp("2026-12-01",tz="UTC")
while t<end:
    t2=min(t+pd.Timedelta(hours=300),end)
    u=f"https://api.exchange.coinbase.com/products/BTC-USD/candles?granularity=3600&start={t.isoformat()}&end={t2.isoformat()}"
    for a in range(5):
        try: d=json.load(urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":"research-client"}),timeout=60)); break
        except Exception as e: time.sleep(2+2*a); d=None
    if d: rows+=d
    t=t2; time.sleep(0.25)
df=pd.DataFrame(rows,columns=["t","l","h","o","c","v"]).drop_duplicates("t").sort_values("t")
df.index=pd.to_datetime(df.t,unit="s",utc=True); df.to_pickle("npy/cb_btc.pkl"); print(len(df),df.index[0],df.index[-1])
