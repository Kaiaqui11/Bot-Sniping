"""Estrategia B: rompimento de tendencia em 4 horas.

Regras (Instrucoes do Projeto, secao 3B):
  - Sinal quando um candle FECHADO fecha acima da maior maxima dos 20 candles anteriores.
  - Entrada no primeiro preco executavel depois da confirmacao (no backtest:
    abertura do candle seguinte).
  - Stop inicial um tickSize abaixo da menor minima dos 5 candles anteriores ao
    candle de sinal (o candle de sinal nao entra na conta).

Funcao pura: recebe somente candles ja fechados e nao olha o futuro.
Usada igualmente no backtest, no paper e no live.
"""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Sequence

from ..storage import Candle

NAME = "rompimento_4h"
INTERVAL = "4h"
BREAKOUT_LOOKBACK = 20
STOP_LOOKBACK = 5


@dataclass(frozen=True)
class Signal:
    strategy: str
    signal_open_time: int      # open_time do candle de sinal
    signal_close_time: int
    close: Decimal
    breakout_level: Decimal    # maior maxima dos 20 anteriores
    stop_trigger: Decimal      # menor minima dos 5 anteriores - 1 tick


def check_signal(closed: Sequence[Candle], tick: Decimal,
                 lookback: int = BREAKOUT_LOOKBACK, stop_lookback: int = STOP_LOOKBACK) -> Signal | None:
    """Avalia o ULTIMO candle da lista (que deve estar fechado)."""
    need = max(lookback, stop_lookback) + 1
    if len(closed) < need:
        return None
    last = closed[-1]
    prev = closed[-1 - lookback:-1]
    level = max(c.high for c in prev)
    if last.close <= level:
        return None
    stop_ref = min(c.low for c in closed[-1 - stop_lookback:-1])
    return Signal(NAME, last.open_time, last.close_time, last.close, level, stop_ref - tick)
