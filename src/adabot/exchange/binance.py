"""Cliente assinado da Binance Spot (live e Spot Testnet).

Documentacao oficial: https://developers.binance.com/docs/binance-spot-api-docs/rest-api
(conferida em 17/12/2026 no repositorio oficial binance/binance-spot-api-docs).

Endpoints usados:
  GET    /api/v3/time                      relogio do servidor
  GET    /api/v3/account                   saldos e permissoes (peso 20)
  GET    /api/v3/account/commission        taxas da conta para o simbolo
  POST   /api/v3/order                     compra a mercado, stop, venda a mercado
  GET    /api/v3/order                     consulta por origClientOrderId (peso 4)
  DELETE /api/v3/order                     cancela
  POST   /api/v3/order/cancelReplace       sobe o stop (STOP_ON_FAILURE)
  POST   /api/v3/orderList/oco             protecao alvo + stop (aboveType/belowType)
  GET    /api/v3/orderList                 consulta a lista pelo listClientOrderId
  DELETE /api/v3/orderList                 cancela a lista inteira
  GET    /api/v3/openOrders                ordens abertas do simbolo
  GET    /api/v3/myTrades                  execucoes de uma ordem (comissoes reais)

Assinatura HMAC-SHA256 da query string (chave e segredo vem de variaveis de
ambiente, nunca do arquivo de configuracao). Timeout, erro de rede e 5XX viram
`Unknown` (estado desconhecido); codigos -2013 viram `NoSuchOrder`.
"""
from __future__ import annotations

import hashlib
import hmac
import logging
import time
from decimal import Decimal
from urllib.parse import urlencode

import requests

from .base import NoSuchOrder, Rejected, Unknown

log = logging.getLogger(__name__)

LIVE_URL = "https://api.binance.com"
TESTNET_URL = "https://testnet.binance.vision"


def _s(v):
    if isinstance(v, Decimal):
        return f"{v.normalize():f}"
    return str(v)


class BinanceExchange:
    def __init__(self, api_key: str, api_secret: str, base_url: str = LIVE_URL,
                 recv_window: int = 5000, timeout: float = 10.0, session: requests.Session | None = None):
        if not api_key or not api_secret:
            raise ValueError("chave e segredo da API ausentes (variaveis de ambiente)")
        self.key, self.secret = api_key, api_secret.encode()
        self.base_url = base_url.rstrip("/")
        self.recv_window = recv_window
        self.timeout = timeout
        self.s = session or requests.Session()
        self.s.headers["X-MBX-APIKEY"] = api_key
        self.s.headers["User-Agent"] = "adabot/0.2"
        self.time_offset = 0       # serverTime - relogio local (ms)
        self.used_weight = 0

    # ------------------------------------------------------------ transporte
    def sync_time(self) -> int:
        st = self.server_time_ms()
        self.time_offset = st - int(time.time() * 1000)
        return self.time_offset

    def _request(self, method: str, path: str, params: dict | None = None, signed: bool = True):
        p = {k: _s(v) for k, v in (params or {}).items() if v is not None}
        if signed:
            p["timestamp"] = str(int(time.time() * 1000) + self.time_offset)
            p["recvWindow"] = str(self.recv_window)
            q = urlencode(p)
            p_sig = hmac.new(self.secret, q.encode(), hashlib.sha256).hexdigest()
            q += "&signature=" + p_sig
        else:
            q = urlencode(p)
        url = f"{self.base_url}{path}?{q}" if q else f"{self.base_url}{path}"
        try:
            r = self.s.request(method, url, timeout=self.timeout)
        except requests.RequestException as e:
            raise Unknown(f"{method} {path}: {e}") from e
        w = r.headers.get("X-MBX-USED-WEIGHT-1M")
        if w is not None:
            self.used_weight = int(w)
            if self.used_weight > 4200:   # 70% de 6000
                log.warning("peso usado %s/min; desacelerando", w)
                time.sleep(5)
        if r.status_code in (429, 418):
            wait = int(r.headers.get("Retry-After", "60"))
            log.error("limite da API (%s); aguardando %ss", r.status_code, wait)
            time.sleep(min(wait, 300))
            raise Unknown(f"limite da API {r.status_code}")
        if r.status_code >= 500:
            raise Unknown(f"HTTP {r.status_code} em {path}: {r.text[:200]}")
        try:
            body = r.json()
        except ValueError:
            raise Unknown(f"resposta invalida HTTP {r.status_code}: {r.text[:200]}")
        if r.status_code == 409:   # cancelReplace parcialmente bem-sucedido
            return body
        if r.status_code != 200:
            code = int(body.get("code", -1)) if isinstance(body, dict) else -1
            msg = body.get("msg", "") if isinstance(body, dict) else str(body)
            if code == -2013 or "does not exist" in msg:
                raise NoSuchOrder(msg)
            if code == -1021:   # timestamp fora da janela: ressincroniza e trata como desconhecido
                self.sync_time()
                raise Unknown(f"relogio fora da janela (-1021): {msg}")
            raise Rejected(code, msg)
        return body

    # ------------------------------------------------------------ consulta
    def server_time_ms(self) -> int:
        return int(self._request("GET", "/api/v3/time", signed=False)["serverTime"])

    def book_ticker(self, symbol: str) -> dict:
        return self._request("GET", "/api/v3/ticker/bookTicker", {"symbol": symbol}, signed=False)

    def account(self) -> dict:
        return self._request("GET", "/api/v3/account", {"omitZeroBalances": "true"})

    def commission(self, symbol: str) -> dict:
        return self._request("GET", "/api/v3/account/commission", {"symbol": symbol})

    def get_order(self, symbol, client_id):
        return self._request("GET", "/api/v3/order", {"symbol": symbol, "origClientOrderId": client_id})

    def get_order_list(self, list_client_id):
        return self._request("GET", "/api/v3/orderList", {"origClientOrderId": list_client_id})

    def open_orders(self, symbol=None):
        return self._request("GET", "/api/v3/openOrders", {"symbol": symbol} if symbol else {})

    def my_trades(self, symbol, order_id):
        return self._request("GET", "/api/v3/myTrades", {"symbol": symbol, "orderId": order_id})

    # ------------------------------------------------------------ ordens
    def new_order(self, symbol, side, type, quantity, price=None, stopPrice=None,
                  timeInForce=None, newClientOrderId=None):
        p = {"symbol": symbol, "side": side, "type": type, "quantity": quantity,
             "newClientOrderId": newClientOrderId, "newOrderRespType": "FULL"}
        if price is not None and type != "MARKET":
            p["price"] = price
        if stopPrice is not None:
            p["stopPrice"] = stopPrice
        if type in ("STOP_LOSS_LIMIT", "LIMIT", "TAKE_PROFIT_LIMIT"):
            p["timeInForce"] = timeInForce or "GTC"
        return self._request("POST", "/api/v3/order", p)

    def new_oco_sell(self, symbol, quantity, above_price, below_stop, below_price, below_type,
                     list_client_id, above_client_id, below_client_id):
        p = {"symbol": symbol, "side": "SELL", "quantity": quantity,
             "listClientOrderId": list_client_id,
             "aboveType": "LIMIT_MAKER", "abovePrice": above_price, "aboveClientOrderId": above_client_id,
             "belowType": below_type, "belowStopPrice": below_stop, "belowClientOrderId": below_client_id,
             "newOrderRespType": "FULL"}
        if below_type == "STOP_LOSS_LIMIT":
            p["belowPrice"] = below_price
            p["belowTimeInForce"] = "GTC"
        return self._request("POST", "/api/v3/orderList/oco", p)

    def cancel_order(self, symbol, client_id):
        return self._request("DELETE", "/api/v3/order", {"symbol": symbol, "origClientOrderId": client_id})

    def cancel_order_list(self, symbol, list_client_id):
        return self._request("DELETE", "/api/v3/orderList",
                             {"symbol": symbol, "listClientOrderId": list_client_id})

    def cancel_replace(self, symbol, cancel_client_id, new: dict):
        p = {"symbol": symbol, "cancelReplaceMode": "STOP_ON_FAILURE",
             "cancelOrigClientOrderId": cancel_client_id, "newOrderRespType": "FULL"}
        p.update({k: v for k, v in new.items() if v is not None})
        if p.get("type") in ("STOP_LOSS_LIMIT",):
            p.setdefault("timeInForce", "GTC")
        body = self._request("POST", "/api/v3/order/cancelReplace", p)
        if body.get("cancelResult") == "FAILURE":
            raise Rejected(-2021, f"cancelReplace: cancelamento falhou: {body}")
        if body.get("newOrderResult") != "SUCCESS":
            raise Rejected(-2021, f"cancelReplace: nova ordem falhou depois do cancelamento: {body}")
        return body
