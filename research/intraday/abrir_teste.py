"""Abre o periodo de teste (uma vez) para variantes que passaram nos gates estatisticos da busca e da
validacao, mas nao no de frequencia (>= 1 op/dia). Uso: python abrir_teste.py PASTA_NPY LOTE NOME [NOME...]"""
import sys
import numpy as np
from engine import Market, SYMS, portfolio, DAY
import busca

mk = {s: Market(s, f"{sys.argv[1]}/{s}_1m.npy") for s in SYMS}
V = dict({"1": busca.lote1, "2": busca.lote2}[sys.argv[2]](mk))
lo, hi = busca.PERIODOS[2][1], busca.PERIODOS[2][2]
for nome in sys.argv[3:]:
    cs = [c for s in SYMS for c in V[nome](s) if lo <= c["entry_min"] < hi]
    for cost in ("projeto", "realista", "desliz_x2", "sem_custo"):
        tr, sk, eq = portfolio(cs, mk, cost, cost_cap=1.0)
        st = busca.stats(tr, (hi - lo) / DAY)
        p = np.array([x["pnl"] for x in tr])
        e = np.concatenate([[1000], [x["patrimonio_apos"] for x in sorted(tr, key=lambda x: x["exit_min"])]])
        print(nome, cost, st, "lucro", round(eq - 1000, 2), "sem top5", round(eq - 1000 - np.sort(p)[-5:].sum(), 2),
              "queda%", round((1 - e / np.maximum.accumulate(e)).max() * 100, 1), flush=True)
