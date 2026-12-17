"""Camada de execucao de ordens.

Tres implementacoes com a MESMA interface (metodos e formato de resposta da Binance Spot):
  * BinanceExchange  -> live (api.binance.com) e Spot Testnet (testnet.binance.vision)
  * SimExchange      -> paper trading com precos reais e testes com falhas injetadas
O executor (engine/executor.py) so conhece esta interface.
"""
from .base import ExchangeError, NoSuchOrder, Rejected, Unknown  # noqa: F401
