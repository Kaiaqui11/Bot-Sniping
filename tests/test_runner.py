"""Laco principal (paper) de ponta a ponta com dados sinteticos e corretora simulada.

Confere: entradas pelas mesmas regras do backtest, protecao instalada, stop que sobe,
bloqueios (pausa, dados atrasados), comandos e reinicio sem compra duplicada."""
import json
import sqlite3
from decimal import Decimal as D

from adabot.config import Config
from adabot.engine.runner import Runner
from adabot.exchange.sim import SimExchange
from adabot.storage import connect
from conftest import FIX, synth_rows

H = 3_600_000


class FakePublic:
    base_url = "sintetico"

    def __init__(self, rows, clock):
        self.rows, self.clock = rows, clock
        self.down = False

    def server_time_ms(self):
        return self.clock()

    def exchange_info(self, symbol):
        return json.loads((FIX / "exchangeinfo_SINTETICO_ADAUSDT.json").read_text())

    def book_ticker(self, symbol):
        if self.down:
            raise ConnectionError("sem rede")
        now = self.clock()
        last = [r for r in self.rows["1h"] if r[6] < now][-1]
        p = D(last[4])
        return {"bidPrice": f"{p}", "askPrice": f"{p + D('0.0001')}"}

    def klines(self, symbol, interval, start_ms=None, end_ms=None, limit=1000):
        if self.down:
            raise ConnectionError("sem rede")
        now = self.clock()
        out = [r for r in self.rows[interval] if r[0] >= (start_ms or 0) and r[0] <= (end_ms or now)
               and r[0] <= now]
        return out[:limit]


class Clock:
    def __init__(self, t):
        self.t = t

    def __call__(self):
        return self.t


def _runner(con, rows, clock, sim):
    cfg = Config(simbolos=("ADAUSDT",), variantes_ativas=("ADA-H4-CANAL", "ADA-H4-2R", "ADA-D1-CANAL",
                                                           "ADA-D1-TSMOM", "ADA-H1-CANAL"),
                 max_posicoes=5, risco_aberto_maximo=D("0.02"))
    r = Runner(cfg, con, FakePublic(rows, clock), sim, clock=clock, sleep=lambda s: None)
    return r


def test_laco_paper_ponta_a_ponta(tmp_path):
    rows = synth_rows(11, 160, 0.5, drift=0.0006, vol=0.006)
    t0 = rows["1h"][0][0]
    clock = Clock(t0 + 90 * 24 * H + 5000)
    con = connect(tmp_path / "db.sqlite")
    sim = SimExchange({"USDT": "1000"}, base_assets={"ADAUSDT": ("ADA", "USDT")}, clock=clock)
    r = _runner(con, rows, clock, sim)
    r.startup()
    for _ in range(24 * 40):
        clock.t += H
        r.step()
    st = r.store
    pos = st.positions()
    assert pos, "a tendencia sintetica deve gerar entradas"
    assert {p.variante for p in pos} >= {"ADA-H1-CANAL"}
    # toda posicao aberta tem protecao ativa cobrindo a quantidade, e o saldo bate
    opens = [p for p in st.open_positions() if p.status == "open"]
    oo = sim.open_orders("ADAUSDT")
    for p in opens:
        assert p.protected == 1
        mine = [o for o in oo if o["clientOrderId"].startswith(f"ab1-{p.id}-")]
        assert mine and all(D(o["origQty"]) == p.qty_protected for o in mine)
    total_bot = sum((p.qty_protected for p in opens), D(0))
    assert sum(sim.balances["ADA"]) >= total_bot
    assert any(e["kind"] == "stop_subiu" for e in st.events(limit=10000))
    assert not [e for e in st.events(limit=10000) if e["kind"] == "erro_interno"]
    # uma posicao por variante
    for v in {p.variante for p in opens}:
        assert sum(1 for p in opens if p.variante == v) == 1

    # reinicio: novo processo, mesmo banco; nenhuma ordem nova so por reiniciar
    n_orders = len(sim.orders)
    con.close()
    con2 = connect(tmp_path / "db.sqlite")
    sim2 = SimExchange({"USDT": "0"}, base_assets={"ADAUSDT": ("ADA", "USDT")}, clock=clock)
    r2 = _runner(con2, rows, clock, sim2)
    r2.startup()                                   # recarrega o estado do paper e reconcilia
    assert len(sim2.orders) == n_orders
    assert "estado_incerto" not in r2.store.blocks()


def test_pausa_dados_atrasados_e_encerrar(tmp_path):
    rows = synth_rows(11, 160, 0.5, drift=0.0006, vol=0.006)
    t0 = rows["1h"][0][0]
    clock = Clock(t0 + 90 * 24 * H + 5000)
    con = connect(tmp_path / "db.sqlite")
    sim = SimExchange({"USDT": "1000"}, base_assets={"ADAUSDT": ("ADA", "USDT")}, clock=clock)
    r = _runner(con, rows, clock, sim)
    r.startup()
    r.store.command("pausar")
    for _ in range(24 * 20):
        clock.t += H
        r.step()
    assert not r.store.positions(), "pausado: nenhuma entrada"
    assert any(e["kind"] == "sinal_ignorado" for e in r.store.events(limit=10000))
    r.store.command("retomar")
    for _ in range(24 * 15):
        clock.t += H
        r.step()
    assert r.store.open_positions()
    # interrupcao de dados: bloqueia entradas e continua protegendo
    r.public.down = True
    clock.t += 3 * H
    r.step()
    assert "dados_atrasados" in r.store.blocks()
    r.public.down = False
    r.store.command("encerrar", "todas")
    clock.t += H
    r.step()
    assert not [p for p in r.store.open_positions() if p.status == "open"]
    assert [o for o in sim.open_orders("ADAUSDT") if o["clientOrderId"].startswith("ab1-")] == []
    assert sum(sim.balances["ADA"]) < D("1")


def test_saida_por_prazo_no_laco(tmp_path):
    """Variante com prazo maximo: o laco ao vivo encerra a posicao depois de N candles, como o backtest."""
    from dataclasses import replace
    rows = synth_rows(11, 160, 0.5, drift=0.0006, vol=0.006)
    t0 = rows["1h"][0][0]
    clock = Clock(t0 + 90 * 24 * H + 5000)
    con = connect(tmp_path / "db.sqlite")
    sim = SimExchange({"USDT": "1000"}, base_assets={"ADAUSDT": ("ADA", "USDT")}, clock=clock)
    cfg = Config(simbolos=("ADAUSDT",), variantes_ativas=("ADA-H1-CANAL",), max_posicoes=1,
                 risco_aberto_maximo=D("0.02"))
    r = Runner(cfg, con, FakePublic(rows, clock), sim, clock=clock, sleep=lambda s: None)
    r.specs = [replace(s, prazo_max_candles=3) for s in r.specs]
    r.startup()
    for _ in range(24 * 40):
        clock.t += H
        r.step()
    fechadas = [p for p in r.store.positions() if p.status == "closed" and p.exit_reason == "saida_prazo"]
    assert fechadas, "o prazo de 3 candles deve encerrar posicoes"
    for p in fechadas:
        assert (p.closed_ms - p.opened_ms) <= 4 * H     # nunca passa de 3 candles completos + o da entrada
    assert not [e for e in r.store.events(limit=10000) if e["kind"] == "erro_interno"]
    assert not sim.open_orders("ADAUSDT") or r.store.open_positions()
