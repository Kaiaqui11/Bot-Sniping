"""Roda as 22 variantes nos periodos de desenvolvimento e de teste. Uso: python run.py DIR_DADOS DIR_SAIDA"""
import sys, json, time, pickle
import numpy as np
from engine import Market, SYMS, portfolio, DAY, T0_MS
from strategies import catalogo

data, out = sys.argv[1], sys.argv[2]
SPLIT = (1735689600000 - T0_MS) // 60000  # 2025-01-01 00:00 UTC em minutos
mk = {s: Market(s, f"{data}/{s}_1m.npy") for s in SYMS}
END = min(m.n for m in mk.values())
only = sys.argv[3].split(",") if len(sys.argv) > 3 else None
res = {}
CAT = catalogo()
COMBO = ["ROMP-1h-12h-2.5R", "ROMP-1h-24h-2.5R", "REV-12h-2R"]  # escolhidos SO pelo dev (exp > 0)
def combo_fn(_mk, cache={}):
    raise RuntimeError
CAT.append(("COMBO-3", "COMBO", None))
for nome, fam, fn in CAT:
    if only and nome not in only: continue
    t = time.time()
    if fn is None:
        cands = []
        for vn, _, vf in CAT:
            if vn in COMBO:
                for s in SYMS:
                    for c in vf(mk[s]):
                        c["key"] = (vn, s); c["var"] = vn; cands.append(c)
    else:
        cands = [c for s in SYMS for c in fn(mk[s])]
    row = {"familia": fam, "candidatos": len(cands)}
    for per, lo, hi in (("dev", 0, SPLIT), ("teste", SPLIT, END)):
        cs = [c for c in cands if lo + 31 * DAY <= c["entry_min"] < hi] if per == "dev" else \
             [c for c in cands if lo <= c["entry_min"] < hi]
        for cost in ("projeto", "realista", "desliz_x2", "sem_custo"):
            for brk in (True, False):
                if cost != "projeto" and not brk: continue
                tr, sk, eq = portfolio(cs, mk, cost, breaker=brk)
                row[(per, cost, brk)] = dict(trades=tr, skipped=sk, eq=eq,
                                             days=(hi - lo - (31 * DAY if per == "dev" else 0)) / DAY)
    res[nome] = row
    d = row[("dev", "projeto", True)]
    r = np.array([x["r"] for x in d["trades"]]) if d["trades"] else np.zeros(1)
    print(f"{nome:22s} cand={len(cands):6d} dev ops/dia={len(d['trades'])/d['days']:.2f} expR={r.mean():+.3f} "
          f"lucro={d['eq']-1000:+8.2f} skip={d['skipped']} {time.time()-t:.0f}s", flush=True)
pickle.dump(res, open(f"{out}/res{'_'+'_'.join(only) if only else ''}.pkl", "wb"))
