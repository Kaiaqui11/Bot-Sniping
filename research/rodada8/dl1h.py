import sys, os, urllib.request, concurrent.futures as cf, hashlib
B="https://s3-ap-northeast-1.amazonaws.com/data.binance.vision/data/spot/monthly/klines"
syms=sys.argv[2].split(","); iv=sys.argv[3]; out=sys.argv[1]
jobs=[(s,y,m) for s in syms for y in range(2020,2027) for m in range(1,13) if (y,m)<=(2026,11)]
def get(j):
    s,y,m=j; fn=f"{s}-{iv}-{y}-{m:02d}.zip"; p=f"{out}/{s}/{fn}"
    if os.path.exists(p): return "skip"
    os.makedirs(f"{out}/{s}",exist_ok=True)
    err=None
    for t in range(4):
        try:
            d=urllib.request.urlopen(f"{B}/{s}/{iv}/{fn}",timeout=60).read()
            c=urllib.request.urlopen(f"{B}/{s}/{iv}/{fn}.CHECKSUM",timeout=60).read().decode().split()[0]
            if hashlib.sha256(d).hexdigest()!=c: raise Exception("sha")
            open(p,"wb").write(d); return "ok"
        except urllib.error.HTTPError as e:
            if e.code==404: return "404"
            err=e
        except Exception as e: err=e
    return f"FAIL {fn} {err}"
from collections import Counter
with cf.ThreadPoolExecutor(16) as ex: r=list(ex.map(get,jobs))
print(Counter(x if not x.startswith("FAIL") else "FAIL" for x in r)); [print(x) for x in r if x.startswith("FAIL")]
