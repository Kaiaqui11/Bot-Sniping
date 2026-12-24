"""Roda o CODIGO DO ROBO do paper (carteira_paper) sobre o historico e compara com o backtest da rodada 4.

O robo recebe, de hora em hora, uma Binance falsa montada com os candles de 1 h: 400 fechamentos diarios, um livro de
ofertas com 0,10% de diferenca para cada lado do preco (mais a taxa de 0,075% = os 0,175% do backtest) e os lotes e
valores minimos reais dos 6 pares. O backtest usa pesos fracionados, sem lote nem minimo.

Uso: python simular_robo.py spot1h.npz [busca|validacao|teste] [CAPITAL]
     (spot1h.npz: research/referencias/carregar.py, com os 6 pares)
"""
import json, sys
from decimal import Decimal as D
from pathlib import Path

import numpy as np

RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ / "src"), str(RAIZ / "research/referencias")]
import estrategias as e  # noqa: E402
from adabot.market_rules import parse_symbol_rules  # noqa: E402
from carteira_paper import robo  # noqa: E402
from carteira_paper.regra import N_CANDLES, PARES  # noqa: E402

INFO = json.loads((RAIZ / "tests/fixtures/exchangeinfo_6PARES_20261224.json").read_text())


class Historico:
    def __init__(self, d, desvio="0.001"):
        self.c = {p: [D(repr(float(x))) for x in d.c[:, d.syms.index(p)]] for p in PARES}
        self.r = {p: parse_symbol_rules(INFO, p) for p in PARES}
        self.desvio, self.h = D(desvio), 0

    def agora_ms(self):
        return e.T0 + self.h * robo.HORA + 6000

    def fechamentos(self, p, dia):
        fim = (dia - e.T0) // robo.DIA
        x = self.c[p][23:fim * 24:24][-N_CANDLES:]
        assert len(x) == min(fim, N_CANDLES)
        return x

    def livro(self, p):
        m = self.c[p][self.h - 1]
        return {"bids": [(m * (1 - self.desvio), D("1e12"))], "asks": [(m * (1 + self.desvio), D("1e12"))]}

    def regras(self, p):
        return self.r[p]


def main():
    d = e.Dados(sys.argv[1], list(PARES))
    per = sys.argv[2] if len(sys.argv) > 2 else "teste"
    capital = D(sys.argv[3]) if len(sys.argv) > 3 else D(1000)
    a, b = next((x, y) for n, x, y in e.PER if n == per)
    W = e.ewmac(d, None, [8], [32], [5.3], mask=np.ones(6, bool))
    m0 = e.metricas(*e.simular(d, W, a, b, e.C_SPOT), b - a)

    robo.INICIAL = capital
    robo.REGRAS["patrimonio_inicial"] = str(capital)
    h = Historico(d)
    r = robo.Robo(h, ":memory:")
    r.copia = lambda: None
    for h.h in range(a, b + 1):
        r.ciclo()
    pat = np.array([float(x["patrimonio"]) for x in r.con.execute("SELECT patrimonio FROM marcacoes ORDER BY t_ms")])
    eq = np.concatenate([np.ones(b - a + 1 - len(pat)), pat / float(capital)])
    m1 = e.metricas(eq[1:] / eq[:-1] - 1, 0, 0, 0, b - a)
    pior = 0.0
    for x in r.con.execute("SELECT dia_ms, alvos FROM decisoes"):
        al = json.loads(x["alvos"]); i = (x["dia_ms"] - e.T0) // robo.HORA - 1
        pior = max(pior, max(abs(float(al[p]) - W[i, k]) for k, p in enumerate(d.syms)))
    ex, pul = (r.con.execute("SELECT * FROM ordens WHERE status=?", (s,)).fetchall() for s in ("executada", "pulada"))
    v = np.array([float(o["valor"]) for o in ex])
    print(f"== {per}, capital {capital}")
    for k in ("ret_anual", "sharpe", "queda_max"):
        print(f"{k:10} backtest {m0[k]:+.4f}   robo {m1[k]:+.4f}")
    print(f"maior diferenca de peso-alvo {pior:.1e}; ordens/dia backtest {m0['ops_dia']:.3f} robo {len(ex) / ((b - a) / 24):.3f}")
    print(f"ordens {len(ex)}: menor {v.min():.2f}, mediana {np.median(v):.2f}, maior {v.max():.2f} USDT; puladas {len(pul)}: "
          f"{sorted({(o['par'], o['lado'], (o['motivo'] or '')[:60]) for o in pul})[:6]}")
    print(f"custo por lado {r.custo_por_lado() * 100:.3f}%; bloqueado: {r.meta('bloqueado', '0')}; "
          f"quedas { {k: round(float(x), 4) for k, x in r.quedas().items()} }")


if __name__ == "__main__":
    main()
