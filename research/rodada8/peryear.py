from rules import *
import eng
for n in ["R8-VOL4h-48h-sem-hedge(ref)","R8-CAPIT-1h-3sd-5x-24h","R8-LIMDIP-1ATR-1d"]:
    tr,b=RULES[n](); d,t=sim(tr,"projeto",beta_hedge=b)
    out=[]
    for y in range(2021,2027):
        eng.PER["y"]=(f"{y}-01-01",f"{y+1}-01-01"); s=stats(d,t,"y"); out.append(f"{y}: {s['ret_ano']:+.0f}% ({s['ret_op']:+.2f}%/op)")
    print(n," | ".join(out))
for y in range(2021,2027):
    eng.PER["y"]=(f"{y}-01-01",f"{y+1}-01-01"); print(y,"B&H",eng.bh("y")["ret_ano"])
