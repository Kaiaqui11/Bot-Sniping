import urllib.request,re,os,sys,time,concurrent.futures as cf
B="https://s3-ap-northeast-1.amazonaws.com/data.binance.vision"
syms=sys.argv[1].split(","); out="met"; os.makedirs(out,exist_ok=True)
def keys(pre):
    o=[];mk=""
    while True:
        for t in range(6):
            try: x=urllib.request.urlopen(f"{B}?prefix={pre}"+(f"&marker={mk}" if mk else ""),timeout=60).read().decode(); break
            except Exception: time.sleep(3+3*t)
        k=[a for a in re.findall(r"<Key>([^<]+)</Key>",x) if a.endswith(".zip")]; o+=k
        if "<IsTruncated>true" in x: mk=re.findall(r"<Key>([^<]+)</Key>",x)[-1]
        else: return o
def get(k):
    p=f"{out}/"+k.split("/")[-1]
    if os.path.exists(p): return 0
    for t in range(5):
        try: d=urllib.request.urlopen(f"{B}/{k}",timeout=60).read(); open(p,"wb").write(d); return 1
        except Exception as e: time.sleep(2+2*t); err=e
    print("FAIL",k,err); return 0
ks=[]
for s in syms: ks+=keys(f"data/futures/um/daily/metrics/{s}/")
print("arquivos",len(ks),flush=True)
with cf.ThreadPoolExecutor(32) as ex: print("baixados",sum(ex.map(get,ks)))
