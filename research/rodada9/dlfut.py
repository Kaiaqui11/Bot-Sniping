import urllib.request,re,os,sys,concurrent.futures as cf
B="https://s3-ap-northeast-1.amazonaws.com/data.binance.vision"
kind=sys.argv[1]  # klines/1d | fundingRate
syms=open(sys.argv[2]).read().split(); out=sys.argv[3]
def lst(s):
    pre=f"data/futures/um/monthly/{kind.split('/')[0]}/{s}/"+(kind.split('/')[1]+"/" if "/" in kind else "")
    import time
    for t in range(6):
        try: x=urllib.request.urlopen(f"{B}?prefix={pre}",timeout=60).read().decode(); break
        except Exception: time.sleep(2+3*t)
    else: print("LISTFAIL",s); return []
    return [k for k in re.findall(r"<Key>([^<]+\.zip)</Key>",x)]
def get(k):
    p=f"{out}/"+k.split("/")[-1]
    if os.path.exists(p): return 0
    for t in range(4):
        try: d=urllib.request.urlopen(f"{B}/{k}",timeout=60).read(); open(p,"wb").write(d); return 1
        except Exception as e: err=e
    print("FAIL",k,err); return 0
os.makedirs(out,exist_ok=True)
with cf.ThreadPoolExecutor(12) as ex:
    keys=[k for ks in ex.map(lst,syms) for k in ks]
    print("arquivos",len(keys),flush=True)
    print("baixados",sum(ex.map(get,keys)))
