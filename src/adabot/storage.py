"""Persistencia em SQLite (modo WAL). Um arquivo, sem servidor.

Candles tem chave primaria (symbol, interval, open_time): regravar o mesmo
candle substitui a linha, entao atualizacoes nunca duplicam registros.
Precos e volumes sao guardados como TEXTO decimal, exatamente como a Binance
envia, para nao perder precisao.
"""
from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path

from .decimals import D

SCHEMA = """
CREATE TABLE IF NOT EXISTS candles (
  symbol TEXT NOT NULL,
  interval TEXT NOT NULL,
  open_time INTEGER NOT NULL,      -- ms UTC
  close_time INTEGER NOT NULL,     -- ms UTC
  open TEXT NOT NULL, high TEXT NOT NULL, low TEXT NOT NULL, close TEXT NOT NULL,
  volume TEXT NOT NULL,            -- em ADA
  quote_volume TEXT NOT NULL,      -- em BRL
  trades INTEGER NOT NULL,
  source TEXT NOT NULL,
  fetched_at INTEGER NOT NULL,     -- ms UTC
  PRIMARY KEY (symbol, interval, open_time)
);
CREATE TABLE IF NOT EXISTS fetch_log (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  symbol TEXT, interval TEXT, source TEXT,
  requested_start INTEGER, requested_end INTEGER,
  received INTEGER, inserted INTEGER, duplicates_in_response INTEGER,
  skipped_open_candle INTEGER, run_at INTEGER
);
CREATE TABLE IF NOT EXISTS exchange_info_snapshots (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  symbol TEXT, server_time INTEGER, fetched_at INTEGER, raw_json TEXT
);
"""


@dataclass(frozen=True)
class Candle:
    open_time: int
    close_time: int
    open: Decimal
    high: Decimal
    low: Decimal
    close: Decimal
    volume: Decimal
    quote_volume: Decimal = Decimal(0)
    trades: int = 0


def connect(path: str | Path) -> sqlite3.Connection:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(str(path))
    con.execute("PRAGMA journal_mode=WAL")
    con.execute("PRAGMA synchronous=FULL")
    con.executescript(SCHEMA)
    return con


def upsert_candles(con: sqlite3.Connection, symbol: str, interval: str, rows: list[list],
                   source: str, fetched_at: int) -> int:
    """Grava candles brutos da Binance. Retorna quantos eram novos."""
    before = con.execute("SELECT COUNT(*) FROM candles WHERE symbol=? AND interval=?",
                         (symbol, interval)).fetchone()[0]
    con.executemany(
        """INSERT INTO candles VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)
           ON CONFLICT(symbol, interval, open_time) DO UPDATE SET
             close_time=excluded.close_time, open=excluded.open, high=excluded.high,
             low=excluded.low, close=excluded.close, volume=excluded.volume,
             quote_volume=excluded.quote_volume, trades=excluded.trades,
             source=excluded.source, fetched_at=excluded.fetched_at""",
        [(symbol, interval, int(k[0]), int(k[6]), k[1], k[2], k[3], k[4], k[5], k[7],
          int(k[8]), source, fetched_at) for k in rows])
    con.commit()
    after = con.execute("SELECT COUNT(*) FROM candles WHERE symbol=? AND interval=?",
                        (symbol, interval)).fetchone()[0]
    return after - before


def load_candles(con: sqlite3.Connection, symbol: str, interval: str,
                 start_ms: int | None = None, end_ms: int | None = None) -> list[Candle]:
    q = ("SELECT open_time, close_time, open, high, low, close, volume, quote_volume, trades "
         "FROM candles WHERE symbol=? AND interval=?")
    args: list = [symbol, interval]
    if start_ms is not None:
        q += " AND open_time>=?"
        args.append(start_ms)
    if end_ms is not None:
        q += " AND open_time<=?"
        args.append(end_ms)
    q += " ORDER BY open_time"
    return [Candle(r[0], r[1], D(r[2]), D(r[3]), D(r[4]), D(r[5]), D(r[6]), D(r[7]), r[8])
            for r in con.execute(q, args)]
