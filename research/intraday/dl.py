import sys, os, urllib.request, concurrent.futures as cf, hashlib
import os as _o
MERC=_o.environ.get("MERCADO","spot")  # spot | futures (USDT-M)
B="https://s3-ap-northeast-1.amazonaws.com/data.binance.vision/data/"+("spot" if MERC=="spot" else "futures/um")+"/monthly/klines"
syms=(sys.argv[2].split(",") if len(sys.argv)>2 else "ADAUSDT BTCUSDT ETHUSDT SOLUSDT XRPUSDT BNBUSDT".split())
iv="1m"; out=sys.argv[1] if len(sys.argv)>1 else "dados_1m_zip"
jobs=[]
for s in syms:
    for y in range(2021,2027):
        for m in range(1,13):
            if (y,m)>(2026,11): break
            jobs.append((s,y,m))
def get(j):
    s,y,m=j; fn=f"{s}-{iv}-{y}-{m:02d}.zip"; p=f"{out}/{s}/{fn}"
    if os.path.exists(p) and os.path.getsize(p)>0: return "skip"
    os.makedirs(f"{out}/{s}",exist_ok=True)
    for t in range(4):
        try:
            d=urllib.request.urlopen(f"{B}/{s}/{iv}/{fn}",timeout=60).read()
            c=urllib.request.urlopen(f"{B}/{s}/{iv}/{fn}.CHECKSUM",timeout=60).read().decode().split()[0]
            if hashlib.sha256(d).hexdigest()!=c: raise Exception("sha")
            open(p,"wb").write(d); return "ok"
        except Exception as e: err=e
    return f"FAIL {fn} {err}"
with cf.ThreadPoolExecutor(16) as ex:
    for r in ex.map(get,jobs):
        if r.startswith("FAIL"): print(r)
print("done",len(jobs))
