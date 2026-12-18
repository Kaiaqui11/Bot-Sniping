"""Regras de entrada e saida. Funcoes puras sobre candles fechados.

Convencoes:
  * `bars`   = candles FECHADOS do intervalo da variante, em ordem; o ultimo e o mais recente.
  * `daily`  = candles diarios FECHADOS ate o momento da decisao (close_time < agora).
  * `tick`   = tickSize do par.
Nenhuma funcao recebe o candle em formacao nem candles futuros.
"""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Sequence

from ..decimals import D, ZERO
from ..storage import Candle
from .spec import VariantSpec


@dataclass(frozen=True)
class EntrySignal:
    variante: str
    simbolo: str
    signal_open_time: int
    signal_close_time: int
    close: Decimal
    level: Decimal          # nivel rompido (ou retorno de N dias no momentum)
    stop_trigger: Decimal   # stop inicial (multiplo do tick)


def daily_return(daily: Sequence[Candle], n: int) -> Decimal | None:
    """Retorno entre o fechamento diario mais recente e o de n dias antes."""
    if len(daily) < n + 1:
        return None
    a, b = daily[-1 - n].close, daily[-1].close
    if a <= 0:
        return None
    return b / a - 1


def regime_ok(spec: VariantSpec, daily: Sequence[Candle]) -> bool:
    """Filtro de regime: so compra se o retorno de `filtro_regime_dias` dias for > 0.
    Sem dados diarios suficientes, NAO compra (conservador)."""
    if not spec.filtro_regime_dias:
        return True
    r = daily_return(daily, spec.filtro_regime_dias)
    return r is not None and r > 0


def volume_signal(spec: VariantSpec, bars: Sequence[Candle]) -> Decimal | None:
    """Volume anormal (Gervais, Kaniel e Mingelgrin 2001; rodadas 1-4 da pesquisa de 18/12/2026).
    O ultimo candle fechado precisa:
      * ter volume > vol_mult x mediana do volume dos candles do MESMO horario (UTC) nos vol_dias dias anteriores
        (minimo de 2/3 dos dias com dados; mediana zero = sem sinal);
      * subir (log do fechamento / fechamento anterior) mais que ret_desvios x desvio-padrao dos retornos dos
        vol_dias x candles_por_dia candles ANTERIORES.
    Retorna o retorno do candle (nivel) ou None."""
    import math
    from statistics import median, pstdev
    por_dia = {"1h": 24, "4h": 6}[spec.intervalo]
    n = spec.vol_dias * por_dia
    if len(bars) < n + 2:
        return None
    last = bars[-1]
    hora = last.open_time % 86_400_000
    inicio = last.open_time - spec.vol_dias * 86_400_000
    vol = (lambda b: float(b.quote_volume) or float(b.volume))   # volume em USDT (como na pesquisa)
    vols = [vol(b) for b in bars[:-1] if b.open_time >= inicio and b.open_time % 86_400_000 == hora]
    if len(vols) < (2 * spec.vol_dias) // 3:
        return None
    med = median(vols)
    if med <= 0 or vol(last) <= float(spec.vol_mult) * med:
        return None
    rets = [math.log(float(b.close) / float(a.close)) for a, b in zip(bars[-n - 2:-2], bars[-n - 1:-1])]
    sd = pstdev(rets)
    r = math.log(float(last.close) / float(bars[-2].close))
    if not (r > float(spec.ret_desvios) * sd):
        return None
    return D(repr(r))


def atr(bars: Sequence[Candle], n: int) -> Decimal | None:
    """Media simples do true range dos ultimos n candles (precisa de n+1 candles)."""
    if len(bars) < n + 1:
        return None
    trs = []
    for prev, c in zip(bars[-n - 1:-1], bars[-n:]):
        trs.append(max(c.high - c.low, abs(c.high - prev.close), abs(c.low - prev.close)))
    return sum(trs, ZERO) / n


def _initial_stop(spec: VariantSpec, bars: Sequence[Candle], daily: Sequence[Candle],
                  ref: Decimal, tick: Decimal) -> Decimal | None:
    if spec.stop == "minima":
        # menor minima dos stop_n candles ANTERIORES ao candle de sinal
        window = bars[-1 - spec.stop_n:-1]
        if len(window) < spec.stop_n:
            return None
        return min(c.low for c in window) - tick
    src = daily if (spec.intervalo != "1d" and spec.atr_fonte == "diario") else bars
    a = atr(src, spec.atr_n)
    if a is None:
        return None
    raw = ref - D(spec.atr_mult) * a
    return (raw / tick).to_integral_value(rounding="ROUND_FLOOR") * tick


def entry_signal(spec: VariantSpec, bars: Sequence[Candle], daily: Sequence[Candle],
                 tick: Decimal) -> EntrySignal | None:
    """Avalia o ULTIMO candle fechado. Retorna o sinal ou None."""
    if len(bars) < spec.historico_necessario - 1:
        return None
    last = bars[-1]
    if spec.tipo == "rompimento":
        prev = bars[-1 - spec.entrada_n:-1]
        if len(prev) < spec.entrada_n:
            return None
        level = max(c.high for c in prev)
        if last.close <= level:
            return None
    elif spec.tipo == "volume":
        level = volume_signal(spec, bars)
        if level is None:
            return None
    else:  # momentum: cruzamento do retorno de N dias de <=0 para >0 (bars sao diarios)
        now = daily_return(bars, spec.entrada_n)
        before = daily_return(bars[:-1], spec.entrada_n)
        if now is None or before is None or not (now > 0 >= before):
            return None
        level = now
    if not regime_ok(spec, daily):
        return None
    stop = _initial_stop(spec, bars, daily, last.close, tick)
    if stop is None or stop <= 0 or stop >= last.close:
        return None
    return EntrySignal(spec.nome, spec.simbolo, last.open_time, last.close_time, last.close, level, stop)


def trailing_stop(spec: VariantSpec, bars: Sequence[Candle], tick: Decimal,
                  current: Decimal) -> Decimal | None:
    """Saida por canal: o stop sobe para 1 tick abaixo da menor minima dos ultimos
    `saida_n` candles fechados. Nunca desce. Retorna o novo stop ou None se nao mudou."""
    if spec.saida != "canal" or len(bars) < spec.saida_n:
        return None
    new = min(c.low for c in bars[-spec.saida_n:]) - tick
    return new if new > current else None


def signal_exit(spec: VariantSpec, bars: Sequence[Candle]) -> bool:
    """Saida por sinal (momentum): retorno de N dias <= 0 no ultimo fechamento diario."""
    if spec.saida != "sinal":
        return False
    r = daily_return(bars, spec.entrada_n)
    return r is not None and r <= 0
