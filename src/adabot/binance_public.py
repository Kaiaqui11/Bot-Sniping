"""Cliente REST publico da Binance Spot (sem chaves).

Endpoints usados (docs oficiais: https://developers.binance.com/docs/binance-spot-api-docs/rest-api):
  GET /api/v3/time              peso 1
  GET /api/v3/exchangeInfo      peso 20
  GET /api/v3/klines            peso 2 (limite maximo 1000 candles por chamada)
  GET /api/v3/ticker/bookTicker peso 2

Respeita os limites: le o cabecalho X-MBX-USED-WEIGHT-1M, desacelera antes de
chegar ao teto, e trata 429/418 respeitando Retry-After.
"""
from __future__ import annotations

import logging
import time
from typing import Any

import requests

log = logging.getLogger(__name__)

DEFAULT_BASE_URL = "https://api.binance.com"
# Alternativa oficial somente para dados de mercado publicos:
MARKET_DATA_URL = "https://data-api.binance.vision"


class BinanceHTTPError(RuntimeError):
    def __init__(self, status: int, body: str):
        super().__init__(f"HTTP {status}: {body[:300]}")
        self.status = status
        self.body = body


class PublicClient:
    def __init__(self, base_url: str = DEFAULT_BASE_URL, timeout: float = 10.0,
                 weight_limit_per_min: int = 6000, safety_fraction: float = 0.7,
                 max_retries: int = 5, session: requests.Session | None = None):
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.weight_limit = weight_limit_per_min
        self.safety = safety_fraction
        self.max_retries = max_retries
        self.s = session or requests.Session()
        self.s.headers["User-Agent"] = "adabot/0.1"
        self.used_weight = 0

    def _get(self, path: str, params: dict | None = None) -> Any:
        url = self.base_url + path
        delay = 1.0
        for attempt in range(1, self.max_retries + 1):
            try:
                r = self.s.get(url, params=params, timeout=self.timeout)
            except requests.RequestException as e:
                log.warning("falha de rede em %s (tentativa %d): %s", path, attempt, e)
                time.sleep(delay)
                delay = min(delay * 2, 30)
                continue
            w = r.headers.get("X-MBX-USED-WEIGHT-1M")
            if w is not None:
                self.used_weight = int(w)
                if self.used_weight > self.weight_limit * self.safety:
                    log.info("peso usado %s/min, pausando 10s", w)
                    time.sleep(10)
            if r.status_code in (429, 418):
                wait = int(r.headers.get("Retry-After", "60"))
                log.warning("limite da API (%s); aguardando %ss", r.status_code, wait)
                time.sleep(wait)
                continue
            if 500 <= r.status_code < 600:
                log.warning("erro %s da Binance em %s; repetindo", r.status_code, path)
                time.sleep(delay)
                delay = min(delay * 2, 30)
                continue
            if r.status_code != 200:
                raise BinanceHTTPError(r.status_code, r.text)
            return r.json()
        raise BinanceHTTPError(-1, f"sem resposta valida apos {self.max_retries} tentativas: {path}")

    def server_time_ms(self) -> int:
        return int(self._get("/api/v3/time")["serverTime"])

    def exchange_info(self, symbol: str) -> dict:
        return self._get("/api/v3/exchangeInfo", {"symbol": symbol})

    def book_ticker(self, symbol: str) -> dict:
        return self._get("/api/v3/ticker/bookTicker", {"symbol": symbol})

    def klines(self, symbol: str, interval: str, start_ms: int | None = None,
               end_ms: int | None = None, limit: int = 1000) -> list[list]:
        p: dict[str, Any] = {"symbol": symbol, "interval": interval, "limit": limit}
        if start_ms is not None:
            p["startTime"] = start_ms
        if end_ms is not None:
            p["endTime"] = end_ms
        return self._get("/api/v3/klines", p)
