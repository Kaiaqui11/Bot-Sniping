"""Gera as tabelas do relatorio a partir de res.pkl. Uso: python report.py res.pkl DIR_DADOS saida.csv"""
import sys, pickle, csv
import numpy as np
from engine import Market, SYMS, DAY, T0_MS

res = pickle.load(open(sys.argv[1], "rb"))
rng = np.random.default_rng(7)

def m(d):
    tr = d["trades"]
    if not tr:
        return dict(ops=0, ops_dia=0, acerto=0, exp_r=0, ic90_lo=0, ic90_hi=0, lucro=0, queda=0, taxas=0, sem_top5=0, amb=0)
    r = np.array([x["r"] for x in tr]); p = np.array([x["pnl"] for x in tr])
    bs = rng.choice(r, (2000, len(r))).mean(1)
    eq = np.array([x["patrimonio_apos"] for x in sorted(tr, key=lambda x: x["exit_min"])])
    eq = np.concatenate([[1000], eq]); dd = (1 - eq / np.maximum.accumulate(eq)).max()
    top5 = np.sort(p)[-5:].sum()
    return dict(ops=len(r), ops_dia=len(r) / d["days"], acerto=(r > 0).mean() * 100, exp_r=r.mean(),
                ic90_lo=np.percentile(bs, 5), ic90_hi=np.percentile(bs, 95), lucro=d["eq"] - 1000,
                queda=dd * 100, taxas=sum(x["fees"] for x in tr), sem_top5=d["eq"] - 1000 - top5,
                amb=sum(x["amb"] for x in tr))

rows = []
for nome, row in res.items():
    for per in ("dev", "teste"):
        a = m(row[(per, "projeto", True)])
        out = dict(variante=nome, familia=row["familia"], periodo=per, **{k: round(v, 3) for k, v in a.items()})
        out["lucro_realista"] = round(row[(per, "realista", True)]["eq"] - 1000, 2)
        out["lucro_desliz_x2"] = round(row[(per, "desliz_x2", True)]["eq"] - 1000, 2)
        out["lucro_sem_custo"] = round(row[(per, "sem_custo", True)]["eq"] - 1000, 2)
        b = m(row[(per, "projeto", False)])
        out["lucro_sem_disjuntor"] = round(b["lucro"], 2); out["ops_dia_sem_disjuntor"] = round(b["ops_dia"], 2)
        rr = row[(per, "sem_custo", True)]["trades"]
        out["exp_r_sem_custo"] = round(np.mean([x["r"] for x in rr]), 3) if rr else 0
        out["exp_r_realista"] = round(np.mean([x["r"] for x in row[(per, "realista", True)]["trades"]]), 3) if row[(per, "realista", True)]["trades"] else 0
        out.update({"pulos_" + k: v for k, v in row[(per, "projeto", True)]["skipped"].items()})
        rows.append(out)
with open(sys.argv[3], "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)

# referencias: comprar e manter (pesos iguais) e ficar em USDT
SPLIT = (1735689600000 - T0_MS) // 60000
for per, lo, hi in (("dev", 31 * DAY, SPLIT), ("teste", SPLIT, None)):
    rets = []
    for s in SYMS:
        a = np.load(f"{sys.argv[2]}/{s}_1m.npy", mmap_mode="r")
        c = a[:, 4]; t = ((a[:, 0] - T0_MS) // 60000)
        i0 = np.searchsorted(t, lo); i1 = len(t) - 1 if hi is None else np.searchsorted(t, hi) - 1
        rets.append(c[i1] / c[i0] - 1)
    print(per, "comprar e manter (6 pares, pesos iguais):", round(1000 * np.mean(rets), 2), "USDT;",
          {s: round(r * 100, 1) for s, r in zip(SYMS, rets)})
