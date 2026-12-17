"""Estrategias de tendencia (funcoes puras, iguais em backtest, paper e live).

Cada variante e descrita por um `VariantSpec` (dados, sem codigo). As funcoes
de `signals.py` recebem apenas candles JA FECHADOS e nunca olham o futuro.
O catalogo pre-registrado esta em `catalog.py`.
"""
from .spec import VariantSpec  # noqa: F401
from .signals import EntrySignal, entry_signal, regime_ok, signal_exit, trailing_stop  # noqa: F401
