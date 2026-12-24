"""Leitura dos dados PUBLICOS da Deribit. Nao ha chave de API nem funcao que envie ordem."""
from __future__ import annotations

import time
from decimal import Decimal

import requests

BASE = "https://www.deribit.com/api/v2/public/"


class ErroDeribit(RuntimeError):
    pass


class Deribit:
    def __init__(self, base: str = BASE, sessao=None, tentativas: int = 3):
        self.base, self.s, self.tentativas = base, sessao or requests.Session(), tentativas

    def _get(self, metodo: str, **p):
        erro = None
        for t in range(self.tentativas):
            if t:
                time.sleep(2 * t)
            try:
                j = self.s.get(self.base + metodo, params=p, timeout=20).json(parse_float=Decimal)
            except (requests.RequestException, ValueError) as e:
                erro = e
                continue
            if "result" in j:
                return j["result"]
            erro = j.get("error")
        raise ErroDeribit(f"{metodo} {p}: {erro}")

    def agora_ms(self) -> int:
        """Hora do servidor da Deribit: o relogio do PC nao participa de nenhuma decisao."""
        return int(self._get("get_time"))

    def indice(self, moeda: str) -> Decimal:
        return Decimal(self._get("get_index_price", index_name=f"{moeda.lower()}_usdc")["index_price"])

    def opcoes(self, moeda: str, vencimento_ms: int) -> dict[Decimal, dict[str, str]]:
        """{strike: {"C": instrumento, "P": instrumento}} das opcoes em USDC com esse vencimento."""
        out: dict[Decimal, dict[str, str]] = {}
        for i in self._get("get_instruments", currency="USDC", kind="option", expired="false"):
            if (i["price_index"] == f"{moeda.lower()}_usdc" and i["expiration_timestamp"] == vencimento_ms
                    and i["is_active"]):
                out.setdefault(Decimal(f'{Decimal(i["strike"]).normalize():f}'), {})["C" if i["option_type"] == "call" else "P"] = \
                    i["instrument_name"]
        return {k: v for k, v in out.items() if len(v) == 2}

    def livro(self, instrumento: str) -> dict:
        return self._get("get_order_book", instrument_name=instrumento, depth=1)

    def dvol_fechamento(self, moeda: str, dia_ms: int) -> Decimal | None:
        """Fechamento do candle diario do DVOL que comeca em dia_ms (00:00 UTC)."""
        r = self._get("get_volatility_index_data", currency=moeda, start_timestamp=dia_ms,
                      end_timestamp=dia_ms, resolution="1D")
        return next((Decimal(x[4]) for x in r["data"] if x[0] == dia_ms), None)

    def entrega(self, moeda: str, dia: str) -> Decimal | None:
        """Preco oficial de liquidacao (media do indice entre 07:30 e 08:00 UTC) do dia AAAA-MM-DD."""
        off = 0
        while True:
            d = self._get("get_delivery_prices", index_name=f"{moeda.lower()}_usdc", offset=off, count=100)["data"]
            for x in d:
                if x["date"] == dia:
                    return Decimal(x["delivery_price"])
            if not d or d[-1]["date"] < dia:
                return None
            off += len(d)
