"""Confere o backtest DO ROBO (Decimal, src/adabot) com a pesquisa (float, 1 min) para a variante do paper 4.
Uso: python conferir_robo.py PASTA_NPY_SPOT
Regras dos pares: tickSize da pesquisa e stepSize aproximado (so para esta conferencia)."""
import copy, json, sys
from decimal import Decimal as D
from pathlib import Path
import numpy as np
from adabot import backtest as bt
from adabot.market_rules import parse_symbol_rules
from adabot.risk import CostModel
from adabot.risk_guard import GuardConfig
from adabot.storage import Candle
from adabot.strategies.catalog import catalogo
import busca
from engine import Market, DAY, T0_MS

U = busca.SYMS + busca.EXTRAS
base = json.loads((Path(__file__).resolve().parents[2] / "src/adabot/resources/exchangeinfo_ADAUSDT_20261207.json").read_text())


def regras(sym, tick, price):
    ei = copy.deepcopy(base)
    s = ei["symbols"][0]; s["symbol"] = sym
    step = 10.0 ** (np.floor(np.log10(5 / price)) - 2)
    for f in s["filters"]:
        if f["filterType"] == "PRICE_FILTER": f["tickSize"] = f"{tick:.10f}"; f["minPrice"] = f"{tick:.10f}"; f["maxPrice"] = "10000000"
        if f["filterType"] in ("LOT_SIZE", "MARKET_LOT_SIZE"):
            f["stepSize"] = f"{step:.10f}"; f["minQty"] = f"{step:.10f}"; f["maxQty"] = "900000000"
    return parse_symbol_rules(ei, sym)


def candles(mk, m):
    o, h, l, c, v, g = mk.bars(m)
    qv = mk.v[:len(c) * m].reshape(len(c), m).sum(1)
    out = []
    for j in range(len(c)):
        if g[j] >= 1: continue
        t = T0_MS + j * m * 60000
        out.append(Candle(t, t + m * 60000 - 1, D(str(float(o[j]))), D(str(float(h[j]))), D(str(float(l[j]))), D(str(float(c[j]))),
                          D(str(float(qv[j]))), D(str(float(qv[j])))))
    return out


mks = {s: Market(s, f"{sys.argv[1]}/{s}_1m.npy") for s in U}
cat = catalogo(tuple(U))
specs = [cat[f"{s.replace('USDT', '')}-H4-VOL-4R"] for s in U]
bars = {(s, "4h"): candles(mks[s], 240) for s in U}
daily = {s: candles(mks[s], DAY) for s in U}
rules = {s: regras(s, mks[s].tick, float(np.nanmedian(mks[s].c[:43200]))) for s in U}
costs = CostModel(taker_fee=D("0.001") * D("0.75"), maker_fee=D("0.001") * D("0.75"), fee_in_bnb=True)
g = GuardConfig(fechar_posicoes_no_bloqueio=False)
for nome, lo, hi in busca.PERIODOS[:2]:
    a, b = T0_MS + lo * 60000, T0_MS + hi * 60000
    bb = {k: [x for x in v if x.open_time < b] for k, v in bars.items()}
    r = bt.run_portfolio(specs, bb, daily, rules, costs, max_positions=20, max_open_risk=D("0.01"),
                         trade_from_ms=a, guard=g, shadow=False)
    tr = [t for t in r.trades if not t.motivo_saida.startswith("aberta")]
    rr = np.array([float(t.resultado_r) for t in tr])
    dias = (b - a) / 86_400_000
    mot = {}
    for t in tr: mot[t.motivo_saida] = mot.get(t.motivo_saida, 0) + 1
    print(nome, "ops", len(tr), "ops/dia", round(len(tr) / dias, 2), "media R", round(rr.mean(), 3),
          "t", round(rr.mean() / rr.std(ddof=1) * np.sqrt(len(rr)), 2), "lucro", round(float(r.final_equity) - 1000, 2), mot)
