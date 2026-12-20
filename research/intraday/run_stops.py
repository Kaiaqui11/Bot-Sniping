"""Variantes intradiarias com stop mais largo (2x e 3x a distancia original) e risco de 0,25% ou 1%.
Uso: python run_stops.py PASTA_NPY saida.csv"""
import sys, csv, time
import numpy as np
from engine import Market, SYMS, portfolio, DAY, T0_MS
from strategies import catalogo

SPLIT = (1735689600000 - T0_MS) // 60000
mk = {s: Market(s, f"{sys.argv[1]}/{s}_1m.npy") for s in SYMS}
END = min(m.n for m in mk.values())
COMBO = ["ROMP-1h-12h-2.5R", "ROMP-1h-24h-2.5R", "REV-12h-2R"]
CAT = catalogo()
base = {}
for nome, fam, fn in CAT:
    base[nome] = [c for s in SYMS for c in fn(mk[s])]
cb = []
for vn in COMBO:
    for c in base[vn]:
        c = dict(c); c["key"] = (vn, c["sym"]); c["var"] = vn; cb.append(c)
base["COMBO-3"] = cb
rng = np.random.default_rng(7)
rows = []
for nome, cands in base.items():
    t = time.time()
    for W in (1, 2, 3):
        cw = []
        for c in cands:
            c = dict(c)
            tick = mk[c["sym"]].tick
            c["stop"] = np.floor((c["entry_ref"] - W * (c["entry_ref"] - c["stop"])) / tick) * tick
            if c["stop"] > 0: cw.append(c)
        for risk, cap in ((0.0025, 0.01), (0.01, 0.04)):
            for per, lo, hi in (("dev", 31 * DAY, SPLIT), ("teste", SPLIT, END)):
                cs = [c for c in cw if lo <= c["entry_min"] < hi]
                days = (hi - lo) / DAY
                out = dict(variante=nome, stop_x=W, risco_pct=risk * 100, periodo=per)
                for cost, brk in (("projeto", True), ("realista", True), ("projeto", False)):
                    tr, sk, eq = portfolio(cs, mk, cost, risk=risk, max_open_risk=cap, breaker=brk)
                    tag = {("projeto", True): "", ("realista", True): "_realista", ("projeto", False): "_sem_disjuntor"}[(cost, brk)]
                    out["lucro" + tag] = round(eq - 1000, 2)
                    if tag == "":
                        r = np.array([x["r"] for x in tr]) if tr else np.zeros(1)
                        bs = rng.choice(r, (1000, len(r))).mean(1)
                        e = np.concatenate([[1000], [x["patrimonio_apos"] for x in sorted(tr, key=lambda x: x["exit_min"])]])
                        out.update(ops_dia=round(len(tr) / days, 2), acerto=round((r > 0).mean() * 100, 1),
                                   saida_stop_pct=round(np.mean([x["motivo"] == "stop" for x in tr]) * 100, 1) if tr else 0,
                                   dist_stop_pct=round(np.median([x["dist"] for x in tr]) * 100, 2) if tr else 0,
                                   custo_do_1R_pct=round(np.median([x["cost_share"] for x in tr]) * 100, 1) if tr else 0,
                                   exp_r=round(r.mean(), 3), ic90_lo=round(np.percentile(bs, 5), 3),
                                   ic90_hi=round(np.percentile(bs, 95), 3),
                                   queda_pct=round((1 - e / np.maximum.accumulate(e)).max() * 100, 1),
                                   pulos_custo=sk["custo"], pulos_disjuntor=sk["disjuntor"])
                    elif tag == "_realista":
                        out["exp_r_realista"] = round(np.mean([x["r"] for x in tr]), 3) if tr else 0
                rows.append(out)
    print(nome, f"{time.time()-t:.0f}s", flush=True)
keys = ["variante", "stop_x", "risco_pct", "periodo", "ops_dia", "acerto", "saida_stop_pct", "dist_stop_pct",
        "custo_do_1R_pct", "exp_r", "ic90_lo", "ic90_hi", "lucro", "queda_pct", "lucro_realista", "exp_r_realista",
        "lucro_sem_disjuntor", "pulos_custo", "pulos_disjuntor"]
with open(sys.argv[2], "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=keys); w.writeheader(); w.writerows(rows)
