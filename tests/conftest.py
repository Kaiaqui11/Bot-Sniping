import json
from decimal import Decimal
from pathlib import Path

import pytest

from adabot.market_rules import parse_symbol_rules
from adabot.storage import Candle

FIX = Path(__file__).parent / "fixtures"


@pytest.fixture
def adabrl_rules():
    """Regras REAIS do ADABRL (exchangeInfo consultado em 2026-12-07 22:05 UTC)."""
    info = json.loads((FIX / "exchangeinfo_ADABRL_20261207.json").read_text())
    return parse_symbol_rules(info, "ADABRL")


@pytest.fixture
def usdt_rules():
    """Regras SINTETICAS no formato ADAUSDT, so para testes de logica.
    Nao sao os valores oficiais: rode `adabot verificar-par` para obte-los."""
    info = json.loads((FIX / "exchangeinfo_SINTETICO_ADAUSDT.json").read_text())
    return parse_symbol_rules(info, "ADAUSDT")


def mk(i, o, h, l, c, v="1000", step=14_400_000, t0=1_700_006_400_000):
    t = t0 + i * step
    return Candle(t, t + step - 1, Decimal(o), Decimal(h), Decimal(l), Decimal(c), Decimal(v))


def synth_rows(seed: int, days: int, p0: float, drift: float = 0.0001, vol: float = 0.008,
               t0: int = 1_640_995_200_000, decimals: int = 4):
    """Candles de 1h SINTETICOS (passeio aleatorio) no formato bruto da Binance, e os
    agregados de 4h e 1d coerentes com eles. Sem significado financeiro."""
    import random
    rnd = random.Random(seed)
    step = 3_600_000
    h1, p = [], p0
    for i in range(days * 24):
        o = p
        c = max(o * 0.5, o * (1 + rnd.gauss(drift, vol)))
        h = max(o, c) * (1 + abs(rnd.gauss(0, vol / 3)))
        lo = min(o, c) * (1 - abs(rnd.gauss(0, vol / 3)))
        t = t0 + i * step
        h1.append([t, round(o, decimals), round(h, decimals), round(lo, decimals), round(c, decimals),
                   1000.0, t + step - 1])
        p = round(c, decimals)

    def agg(k):
        out = []
        for j in range(0, len(h1) - k + 1, k):
            g = h1[j:j + k]
            out.append([g[0][0], g[0][1], max(x[2] for x in g), min(x[3] for x in g), g[-1][4],
                        sum(x[5] for x in g), g[-1][6]])
        return out

    fmt = lambda rows: [[r[0], f"{r[1]:.{decimals}f}", f"{r[2]:.{decimals}f}", f"{r[3]:.{decimals}f}",
                         f"{r[4]:.{decimals}f}", f"{r[5]}", r[6], "0", 10] for r in rows]
    return {"1h": fmt(h1), "4h": fmt(agg(4)), "1d": fmt(agg(24))}


def to_candles(rows):
    return [Candle(int(r[0]), int(r[6]), Decimal(r[1]), Decimal(r[2]), Decimal(r[3]), Decimal(r[4]),
                   Decimal(r[5])) for r in rows]
