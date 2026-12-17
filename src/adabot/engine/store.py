"""Estado duravel do robo (SQLite, mesmo arquivo dos candles).

Tabelas:
  positions  contabilidade propria das posicoes do robo (nunca mistura saldo manual)
  intents    cada ordem e gravada ANTES do envio, com seu clientOrderId
  events     diario de operacoes (exportavel)
  kv         chaves de estado: pausa, bloqueios, pico de patrimonio, estado do paper
  commands   pedidos vindos da linha de comando (pausar, encerrar...)
"""
from __future__ import annotations

import json
import sqlite3
import time
from dataclasses import dataclass, field, fields
from decimal import Decimal

from ..decimals import D, ZERO

SCHEMA = """
CREATE TABLE IF NOT EXISTS positions (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  variante TEXT NOT NULL, simbolo TEXT NOT NULL, modo TEXT NOT NULL,
  status TEXT NOT NULL,              -- opening | open | closing | closed | cancelled
  entry_cid TEXT, signal_json TEXT,
  qty_bought TEXT DEFAULT '0', qty_net TEXT DEFAULT '0', qty_protected TEXT DEFAULT '0',
  dust TEXT DEFAULT '0', spend TEXT DEFAULT '0', avg_price TEXT DEFAULT '0',
  fees_json TEXT DEFAULT '{}',
  initial_stop TEXT, stop TEXT, stop_limit TEXT, target TEXT, planned_r TEXT,
  protection_kind TEXT DEFAULT 'none',  -- none | oco | stop
  protection_id TEXT, protection_seq INTEGER DEFAULT 0, protected INTEGER DEFAULT 0,
  opened_ms INTEGER, closed_ms INTEGER, exit_reason TEXT,
  proceeds TEXT DEFAULT '0', pnl TEXT DEFAULT '0', pnl_r TEXT DEFAULT '0', exit_fees_json TEXT DEFAULT '{}',
  exit_next INTEGER DEFAULT 0
);
CREATE TABLE IF NOT EXISTS intents (
  cid TEXT PRIMARY KEY, position_id INTEGER, kind TEXT NOT NULL, simbolo TEXT NOT NULL,
  params_json TEXT, status TEXT NOT NULL,   -- created | sent | accepted | rejected | unknown | not_found | done
  created_ms INTEGER, updated_ms INTEGER, response_json TEXT, error TEXT
);
CREATE TABLE IF NOT EXISTS events (
  id INTEGER PRIMARY KEY AUTOINCREMENT, ts INTEGER NOT NULL, level TEXT NOT NULL,
  kind TEXT NOT NULL, position_id INTEGER, msg TEXT NOT NULL, data_json TEXT
);
CREATE TABLE IF NOT EXISTS kv (k TEXT PRIMARY KEY, v TEXT NOT NULL, updated_ms INTEGER);
CREATE TABLE IF NOT EXISTS sombra (
  id INTEGER PRIMARY KEY AUTOINCREMENT, variante TEXT NOT NULL, simbolo TEXT NOT NULL,
  sinal_ms INTEGER, entrada_ms INTEGER, entrada_ref TEXT, stop TEXT, alvo TEXT, risco_r TEXT,
  qtd TEXT, gasto TEXT, motivo_bloqueio TEXT, status TEXT NOT NULL,   -- aberta | fechada
  min_px TEXT, max_px TEXT, saida_ms INTEGER, saida_px TEXT, saida_motivo TEXT,
  resultado TEXT, resultado_r TEXT, mae_r TEXT, mfe_r TEXT
);
CREATE TABLE IF NOT EXISTS commands (
  id INTEGER PRIMARY KEY AUTOINCREMENT, ts INTEGER NOT NULL, cmd TEXT NOT NULL, arg TEXT,
  done_ms INTEGER, result TEXT
);
"""

_DEC = {"qty_bought", "qty_net", "qty_protected", "dust", "spend", "avg_price", "initial_stop", "stop",
        "stop_limit", "target", "planned_r", "proceeds", "pnl", "pnl_r"}


@dataclass
class Position:
    id: int
    variante: str
    simbolo: str
    modo: str
    status: str
    entry_cid: str | None = None
    signal_json: str | None = None
    qty_bought: Decimal = ZERO
    qty_net: Decimal = ZERO
    qty_protected: Decimal = ZERO
    dust: Decimal = ZERO
    spend: Decimal = ZERO
    avg_price: Decimal = ZERO
    fees_json: str = "{}"
    initial_stop: Decimal | None = None
    stop: Decimal | None = None
    stop_limit: Decimal | None = None
    target: Decimal | None = None
    planned_r: Decimal | None = None
    protection_kind: str = "none"
    protection_id: str | None = None
    protection_seq: int = 0
    protected: int = 0
    opened_ms: int | None = None
    closed_ms: int | None = None
    exit_reason: str | None = None
    proceeds: Decimal = ZERO
    pnl: Decimal = ZERO
    pnl_r: Decimal = ZERO
    exit_fees_json: str = "{}"
    exit_next: int = 0
    extra: dict = field(default_factory=dict)


def now_ms() -> int:
    return int(time.time() * 1000)


class Store:
    def __init__(self, con: sqlite3.Connection, clock=now_ms):
        self.con = con
        self.clock = clock
        con.executescript(SCHEMA)
        cols = {r[1] for r in con.execute("PRAGMA table_info(positions)").fetchall()}
        if "contado_risco" not in cols:   # migracao: bancos antigos ganham a coluna (0 = ainda nao contado)
            con.execute("ALTER TABLE positions ADD COLUMN contado_risco INTEGER DEFAULT 0")
            # posicoes fechadas antes desta versao nao entram no disjuntor
            con.execute("UPDATE positions SET contado_risco=1 WHERE status IN ('closed','cancelled')")
        con.commit()

    # ------------------------------------------------------------ posicoes
    def _row_to_pos(self, row, cols) -> Position:
        d = dict(zip(cols, row))
        for k in _DEC:
            if d.get(k) is not None:
                d[k] = D(d[k])
        return Position(**{f.name: d[f.name] for f in fields(Position) if f.name in d})

    def positions(self, where: str = "1=1", args=()) -> list[Position]:
        cur = self.con.execute(f"SELECT * FROM positions WHERE {where} ORDER BY id", args)
        cols = [c[0] for c in cur.description]
        return [self._row_to_pos(r, cols) for r in cur.fetchall()]

    def position(self, pid: int) -> Position | None:
        ps = self.positions("id=?", (pid,))
        return ps[0] if ps else None

    def open_positions(self, modo: str | None = None) -> list[Position]:
        if modo:
            return self.positions("status IN ('opening','open','closing') AND modo=?", (modo,))
        return self.positions("status IN ('opening','open','closing')")

    def new_position(self, variante, simbolo, modo, signal: dict, initial_stop, target, planned_r) -> int:
        cur = self.con.execute(
            "INSERT INTO positions (variante, simbolo, modo, status, signal_json, initial_stop, stop, target,"
            " planned_r, opened_ms) VALUES (?,?,?,?,?,?,?,?,?,?)",
            (variante, simbolo, modo, "opening", json.dumps(signal, default=str), str(initial_stop),
             str(initial_stop), str(target) if target is not None else None, str(planned_r), self.clock()))
        self.con.commit()
        return cur.lastrowid

    def update_position(self, pid: int, **kw):
        sets, args = [], []
        for k, v in kw.items():
            sets.append(f"{k}=?")
            args.append(str(v) if isinstance(v, Decimal) else v)
        args.append(pid)
        self.con.execute(f"UPDATE positions SET {', '.join(sets)} WHERE id=?", args)
        self.con.commit()

    # ------------------------------------------------------------ intencoes de ordem
    def intent_create(self, cid: str, position_id: int | None, kind: str, simbolo: str, params: dict):
        t = self.clock()
        self.con.execute("INSERT INTO intents VALUES (?,?,?,?,?,?,?,?,?,?)",
                         (cid, position_id, kind, simbolo, json.dumps(params, default=str), "created",
                          t, t, None, None))
        self.con.commit()

    def intent_update(self, cid: str, status: str, response=None, error: str | None = None):
        self.con.execute("UPDATE intents SET status=?, updated_ms=?, response_json=COALESCE(?, response_json),"
                         " error=COALESCE(?, error) WHERE cid=?",
                         (status, self.clock(), json.dumps(response, default=str) if response is not None
                          else None, error, cid))
        self.con.commit()

    def intents(self, where="1=1", args=()) -> list[dict]:
        cur = self.con.execute(f"SELECT * FROM intents WHERE {where} ORDER BY created_ms, cid", args)
        cols = [c[0] for c in cur.description]
        return [dict(zip(cols, r)) for r in cur.fetchall()]

    def pending_intents(self) -> list[dict]:
        return self.intents("status IN ('created','sent','unknown')")

    # ------------------------------------------------------------ diario
    def event(self, level: str, kind: str, msg: str, position_id: int | None = None, data=None):
        self.con.execute("INSERT INTO events (ts, level, kind, position_id, msg, data_json) VALUES (?,?,?,?,?,?)",
                         (self.clock(), level, kind, position_id, msg,
                          json.dumps(data, default=str) if data is not None else None))
        self.con.commit()

    def events(self, since_ms: int = 0, limit: int = 1000) -> list[dict]:
        cur = self.con.execute("SELECT * FROM events WHERE ts>=? ORDER BY id DESC LIMIT ?", (since_ms, limit))
        cols = [c[0] for c in cur.description]
        return [dict(zip(cols, r)) for r in cur.fetchall()]

    # ------------------------------------------------------------ chave/valor
    def get(self, k: str, default=None):
        r = self.con.execute("SELECT v FROM kv WHERE k=?", (k,)).fetchone()
        return r[0] if r else default

    def set(self, k: str, v):
        self.con.execute("INSERT INTO kv VALUES (?,?,?) ON CONFLICT(k) DO UPDATE SET v=excluded.v,"
                         " updated_ms=excluded.updated_ms", (k, str(v), self.clock()))
        self.con.commit()

    def delete(self, k: str):
        self.con.execute("DELETE FROM kv WHERE k=?", (k,))
        self.con.commit()

    def blocks(self) -> dict[str, str]:
        """Bloqueios ativos de novas entradas (chave 'bloqueio:<motivo>')."""
        return {r[0][len("bloqueio:"):]: r[1] for r in
                self.con.execute("SELECT k, v FROM kv WHERE k LIKE 'bloqueio:%'").fetchall()}

    def block(self, reason_key: str, msg: str):
        self.set(f"bloqueio:{reason_key}", msg)

    def unblock(self, reason_key: str):
        self.delete(f"bloqueio:{reason_key}")

    # ------------------------------------------------------------ disjuntor de risco
    def uncounted_closes(self, modo: str) -> list[Position]:
        """Posicoes TOTALMENTE fechadas ainda nao contadas pelo disjuntor, em ordem (hora, id)."""
        ps = self.positions("status='closed' AND modo=? AND COALESCE(contado_risco,0)=0", (modo,))
        return sorted(ps, key=lambda p: (p.closed_ms or 0, p.id))

    def guard_commit(self, state_json: str, counted_pos_id: int | None = None):
        """Grava o estado do disjuntor e marca a posicao como contada NA MESMA transacao
        (atomico: uma queda entre os dois nunca conta a mesma perda duas vezes nem a perde)."""
        t = self.clock()
        with self.con:
            self.con.execute("INSERT INTO kv VALUES ('guarda_risco',?,?) ON CONFLICT(k) DO UPDATE SET"
                             " v=excluded.v, updated_ms=excluded.updated_ms", (state_json, t))
            if counted_pos_id is not None:
                self.con.execute("UPDATE positions SET contado_risco=1 WHERE id=?", (counted_pos_id,))

    # ------------------------------------------------------------ operacoes-sombra
    def shadow_open(self, **kw) -> int:
        cols = ", ".join(kw)
        cur = self.con.execute(f"INSERT INTO sombra ({cols}, status) VALUES ({','.join('?' * len(kw))}, 'aberta')",
                               [str(v) if isinstance(v, Decimal) else v for v in kw.values()])
        self.con.commit()
        return cur.lastrowid

    def shadows(self, status: str | None = None) -> list[dict]:
        q = "SELECT * FROM sombra" + (" WHERE status=?" if status else "") + " ORDER BY id"
        cur = self.con.execute(q, (status,) if status else ())
        cols = [c[0] for c in cur.description]
        return [dict(zip(cols, r)) for r in cur.fetchall()]

    def shadow_update(self, sid: int, **kw):
        sets = ", ".join(f"{k}=?" for k in kw)
        self.con.execute(f"UPDATE sombra SET {sets} WHERE id=?",
                         [str(v) if isinstance(v, Decimal) else v for v in kw.values()] + [sid])
        self.con.commit()

    # ------------------------------------------------------------ comandos
    def command(self, cmd: str, arg: str | None = None) -> int:
        cur = self.con.execute("INSERT INTO commands (ts, cmd, arg) VALUES (?,?,?)", (self.clock(), cmd, arg))
        self.con.commit()
        return cur.lastrowid

    def pending_commands(self) -> list[tuple]:
        return self.con.execute("SELECT id, cmd, arg FROM commands WHERE done_ms IS NULL ORDER BY id").fetchall()

    def command_done(self, cid: int, result: str):
        self.con.execute("UPDATE commands SET done_ms=?, result=? WHERE id=?", (self.clock(), result, cid))
        self.con.commit()

    # ------------------------------------------------------------ contabilidade
    def realized_pnl(self, modo: str, since_ms: int = 0) -> Decimal:
        rows = self.con.execute("SELECT pnl FROM positions WHERE status='closed' AND modo=? AND closed_ms>=?",
                                (modo, since_ms)).fetchall()
        return sum((D(r[0]) for r in rows), ZERO)
