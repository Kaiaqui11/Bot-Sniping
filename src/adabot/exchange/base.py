"""Erros e contrato da camada de execucao.

Regra central (documentacao oficial da Binance, "HTTP Return Codes"): um 5XX ou
um timeout NAO significa falha; o estado da ordem e DESCONHECIDO e pode ter
sido executada. Por isso o executor sempre persiste a intencao antes de enviar
e consulta a ordem pelo clientOrderId antes de decidir qualquer nova tentativa.
"""
from __future__ import annotations


class ExchangeError(RuntimeError):
    pass


class Unknown(ExchangeError):
    """Timeout, queda de conexao ou 5XX: a ordem pode ou nao ter sido aceita."""


class Rejected(ExchangeError):
    """A Binance recusou com codigo de erro (4XX). Nada foi executado."""

    def __init__(self, code: int, msg: str):
        super().__init__(f"{code}: {msg}")
        self.code = code
        self.msg = msg


class NoSuchOrder(Rejected):
    """-2013 Order does not exist (ou lista inexistente)."""

    def __init__(self, msg: str = "Order does not exist."):
        super().__init__(-2013, msg)


FINAL_STATUSES = ("FILLED", "CANCELED", "REJECTED", "EXPIRED", "EXPIRED_IN_MATCH")
