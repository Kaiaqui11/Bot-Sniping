"""Coleta e validacao de candles do ADABRL.

- Baixa somente candles FECHADOS (close_time < serverTime da Binance).
- Atualizacao incremental: retoma do ultimo candle salvo (sem duplicar).
- Valida lacunas e duplicatas e registra a fonte de cada lote.
"""
from __future__ import annotations

import logging
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone

from .binance_public import PublicClient
from .storage import upsert_candles

log = logging.getLogger(__name__)

INTERVAL_MS = {
    "1m": 60_000, "5m": 300_000, "15m": 900_000, "1h": 3_600_000,
    "4h": 14_400_000, "1d": 86_400_000,
}


def ms_to_iso(ms: int) -> str:
    return datetime.fromtimestamp(ms / 1000, tz=timezone.utc).strftime("%Y-%m-%d %H:%M UTC")


def parse_date_ms(s: str) -> int:
    """Aceita 'AAAA-MM-DD' ou 'AAAA-MM-DDTHH:MM' em UTC."""
    for fmt in ("%Y-%m-%d", "%Y-%m-%dT%H:%M"):
        try:
            return int(datetime.strptime(s, fmt).replace(tzinfo=timezone.utc).timestamp() * 1000)
        except ValueError:
            pass
    raise ValueError(f"data invalida: {s} (use AAAA-MM-DD)")


@dataclass
class DownloadResult:
    interval: str
    requested_start: int
    requested_end: int
    received: int = 0
    inserted: int = 0
    duplicates_in_response: int = 0
    skipped_open_candle: int = 0
    first_open: int | None = None
    last_open: int | None = None


def download(con, client: PublicClient, symbol: str, interval: str,
             start_ms: int, end_ms: int | None = None, resume: bool = True) -> DownloadResult:
    step = INTERVAL_MS[interval]
    server_now = client.server_time_ms()
    end_ms = min(end_ms or server_now, server_now)
    if resume:
        row = con.execute("SELECT MAX(open_time) FROM candles WHERE symbol=? AND interval=?",
                          (symbol, interval)).fetchone()
        if row[0] is not None and row[0] + step > start_ms:
            # Regrava o ultimo candle salvo e segue dali.
            start_ms = max(start_ms, row[0])
    res = DownloadResult(interval, start_ms, end_ms)
    cursor = start_ms
    seen: set[int] = set()
    while cursor <= end_ms:
        batch = client.klines(symbol, interval, start_ms=cursor, end_ms=end_ms, limit=1000)
        if not batch:
            break
        closed = []
        for k in batch:
            ot, ct = int(k[0]), int(k[6])
            if ct >= server_now:
                res.skipped_open_candle += 1
                continue
            if ot in seen:
                res.duplicates_in_response += 1
                continue
            seen.add(ot)
            closed.append(k)
        res.received += len(batch)
        if closed:
            res.inserted += upsert_candles(con, symbol, interval, closed,
                                           client.base_url, int(time.time() * 1000))
            res.first_open = res.first_open or int(closed[0][0])
            res.last_open = int(closed[-1][0])
        next_cursor = int(batch[-1][0]) + step
        if next_cursor <= cursor:
            break
        cursor = next_cursor
        if len(batch) < 1000:
            break
    con.execute(
        "INSERT INTO fetch_log (symbol, interval, source, requested_start, requested_end, received,"
        " inserted, duplicates_in_response, skipped_open_candle, run_at) VALUES (?,?,?,?,?,?,?,?,?,?)",
        (symbol, interval, client.base_url, res.requested_start, res.requested_end, res.received,
         res.inserted, res.duplicates_in_response, res.skipped_open_candle, int(time.time() * 1000)))
    con.commit()
    return res


@dataclass
class GapReport:
    interval: str
    count: int
    first_open: int | None
    last_open: int | None
    expected: int
    missing: int
    gaps: list[tuple[int, int, int]] = field(default_factory=list)  # (apos, antes, faltando)
    misaligned: int = 0

    def lines(self) -> list[str]:
        if not self.count:
            return [f"[{self.interval}] nenhum candle armazenado"]
        out = [f"[{self.interval}] {self.count} candles de {ms_to_iso(self.first_open)} "
               f"a {ms_to_iso(self.last_open)}; esperados {self.expected}; "
               f"faltando {self.missing} em {len(self.gaps)} lacuna(s); "
               f"desalinhados {self.misaligned}"]
        for a, b, n in self.gaps[:20]:
            out.append(f"   lacuna: {n} candle(s) entre {ms_to_iso(a)} e {ms_to_iso(b)}")
        if len(self.gaps) > 20:
            out.append(f"   ... mais {len(self.gaps) - 20} lacunas")
        return out


def validate(con, symbol: str, interval: str) -> GapReport:
    """Verifica continuidade. Duplicatas sao impossiveis pela chave primaria."""
    step = INTERVAL_MS[interval]
    times = [r[0] for r in con.execute(
        "SELECT open_time FROM candles WHERE symbol=? AND interval=? ORDER BY open_time",
        (symbol, interval))]
    if not times:
        return GapReport(interval, 0, None, None, 0, 0)
    gaps, missing = [], 0
    misaligned = sum(1 for t in times if t % step != 0)
    for a, b in zip(times, times[1:]):
        if b - a > step:
            n = (b - a) // step - 1
            gaps.append((a, b, n))
            missing += n
    expected = (times[-1] - times[0]) // step + 1
    return GapReport(interval, len(times), times[0], times[-1], expected, missing, gaps, misaligned)
