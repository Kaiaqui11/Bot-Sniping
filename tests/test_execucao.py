"""Cenarios de falha exigidos (Instrucoes do projeto, secao 6).

Cada teste confere o ESTADO FINAL: quantidade em carteira, protecao ativa,
ordens abertas e ausencia de compra ou venda duplicada.
"""
import json
import sqlite3
from decimal import Decimal as D

import pytest

from adabot.engine.executor import ExecConfig, Executor
from adabot.engine.store import Store
from adabot.exchange.sim import SimExchange
from adabot.market_rules import parse_symbol_rules
from adabot.risk import CostModel, plan_trade
from adabot.strategies.catalog import catalogo
from adabot.strategies.signals import EntrySignal
from conftest import FIX

SYM = "ADAUSDT"
CAT = catalogo()
SPEC_OCO = CAT["ADA-H4-2R"]       # saida com alvo -> OCO
SPEC_CANAL = CAT["ADA-H4-CANAL"]  # saida por canal -> so stop


class Clock:
    def __init__(self, t=1_765_000_000_000):
        self.t = t

    def __call__(self):
        self.t += 1000
        return self.t


@pytest.fixture
def rules():
    info = json.loads((FIX / "exchangeinfo_ADAUSDT_20261207.json").read_text())
    return parse_symbol_rules(info, SYM)


@pytest.fixture
def env(rules):
    clock = Clock()
    con = sqlite3.connect(":memory:")
    sim = SimExchange({"USDT": "1000", "ADA": "0"}, clock=clock, base_assets={SYM: ("ADA", "USDT")})
    sim.set_price(SYM, "0.4000", "0.4001")
    alerts = []

    def make(acao="vender_a_mercado"):
        store = Store(con, clock=clock)
        cfg = ExecConfig(modo="paper", acao_emergencia=acao, espera_consulta_s=0)
        return Executor(sim, store, {SYM: rules}, cfg, alert=lambda lvl, m: alerts.append((lvl, m)),
                        sleep=lambda s: None, clock=clock)

    return sim, make, alerts


def _signal(stop="0.3880"):
    return EntrySignal("x", SYM, 0, 0, D("0.4000"), D("0.3990"), D(stop))


def _plan(spec, rules, stop="0.3880"):
    p = plan_trade(D("1000"), D("1000"), D("0.4001"), D(stop), rules, CostModel(), multiples=spec.alvos,
                   max_cost_share=spec.piso_custo)
    assert p.ok, p.reasons
    return p


def ada(sim):
    f, l = sim.balances["ADA"]
    return f + l


def buys(sim):
    return [o for o in sim.orders.values() if o["side"] == "BUY"]


def sells_filled(sim):
    return [o for o in sim.orders.values() if o["side"] == "SELL" and o["executedQty"] > 0]


def open_orders(sim):
    return sim.open_orders(SYM)


# --------------------------------------------------------------------------- 1
def test_compra_executada_com_resposta_perdida(env, rules):
    sim, make, alerts = env
    ex = make()
    sim.faults = [{"op": "new_order", "phase": "after", "count": 1}]   # aceita e "perde" a resposta
    pos = ex.open_position(SPEC_OCO, _signal(), _plan(SPEC_OCO, rules))
    assert pos.status == "open" and pos.protected == 1
    assert len(buys(sim)) == 1, "compra nao pode ser reenviada"
    assert ada(sim) == pos.qty_net
    oo = open_orders(sim)
    assert len(oo) == 2 and all(D(o["origQty"]) == pos.qty_protected for o in oo)
    assert {o["type"] for o in oo} == {"STOP_LOSS_LIMIT", "LIMIT_MAKER"}
    assert not sells_filled(sim)
    assert ex.store.blocks() == {}


def test_compra_aceita_e_processo_cai_antes_da_resposta(env, rules):
    """O servidor cai depois de enviar a compra: no reinicio, a reconciliacao encontra a
    compra pelo clientOrderId, protege e nao compra de novo."""
    sim, make, alerts = env
    ex = make()
    sim.faults = [{"op": "new_order", "phase": "after", "count": 1}]
    ex._resolve_order = lambda *a: (_ for _ in ()).throw(SystemExit("queda"))  # morre na consulta
    with pytest.raises(SystemExit):
        ex.open_position(SPEC_OCO, _signal(), _plan(SPEC_OCO, rules))
    ex2 = make()
    assert ex2.reconcile() == []
    pos = ex2.store.positions()[0]
    assert pos.status == "open" and pos.protected == 1
    assert len(buys(sim)) == 1
    assert ada(sim) == pos.qty_net
    assert len(open_orders(sim)) == 2


def test_compra_nao_chegou_a_binance(env, rules):
    sim, make, alerts = env
    ex = make()
    sim.faults = [{"op": "new_order", "phase": "before", "count": 1}]  # timeout antes de chegar
    assert ex.open_position(SPEC_OCO, _signal(), _plan(SPEC_OCO, rules)) is None
    assert buys(sim) == [] and ada(sim) == 0 and open_orders(sim) == []
    assert ex.store.positions()[0].status == "cancelled"


# --------------------------------------------------------------------------- 2
def test_execucao_parcial(env, rules):
    sim, make, alerts = env
    ex = make()
    plan = _plan(SPEC_OCO, rules)
    sim.market_fill_ratio = D("0.5")
    pos = ex.open_position(SPEC_OCO, _signal(), plan)
    assert pos.qty_bought < plan.qty_buy
    assert pos.qty_net == pos.qty_bought * D("0.999")
    assert pos.qty_protected == rules.round_qty_down(pos.qty_net)
    assert pos.dust == pos.qty_net - pos.qty_protected
    oo = open_orders(sim)
    assert len(oo) == 2 and all(D(o["origQty"]) == pos.qty_protected for o in oo)
    assert len(buys(sim)) == 1, "o restante da entrada nao e perseguido"
    assert any("PARCIAL" in m for _, m in alerts)


# --------------------------------------------------------------------------- 3
def test_falha_ao_instalar_stop_vende_a_mercado(env, rules):
    sim, make, alerts = env
    ex = make("vender_a_mercado")
    sim.faults = [{"op": "new_oco", "phase": "before", "mode": "reject", "count": 99}]
    pos = ex.open_position(SPEC_OCO, _signal(), _plan(SPEC_OCO, rules))
    pos = ex.store.position(pos.id)
    assert pos.status == "closed" and pos.exit_reason == "emergencia_sem_protecao"
    assert ada(sim) == pos.dust < D("0.1"), "so resta residuo abaixo do passo"
    assert open_orders(sim) == []
    assert len(buys(sim)) == 1 and len(sells_filled(sim)) == 1
    assert "protecao_falhou" in ex.store.blocks()
    assert any(lvl == "critical" for lvl, _ in alerts)


def test_falha_ao_instalar_stop_mantem_e_alerta(env, rules):
    sim, make, alerts = env
    ex = make("manter_e_alertar")
    sim.faults = [{"op": "new_order", "phase": "before", "mode": "reject", "count": 3}]

    # a compra precisa passar: injeta a falha so depois dela
    plan = _plan(SPEC_CANAL, rules)
    real_new = sim.new_order

    def new_order(*a, **k):
        if k.get("type", a[2] if len(a) > 2 else None) == "MARKET" or (len(a) > 2 and a[2] == "MARKET"):
            saved, sim.faults = sim.faults, []
            try:
                return real_new(*a, **k)
            finally:
                sim.faults = saved
        return real_new(*a, **k)

    sim.new_order = new_order
    pos = ex.open_position(SPEC_CANAL, _signal(), plan)
    pos = ex.store.position(pos.id)
    assert pos.status == "open" and pos.protected == 0
    assert "protecao_falhou" in ex.store.blocks()
    assert open_orders(sim) == [] and ada(sim) == pos.qty_net
    # a Binance volta a aceitar: o acompanhamento protege e libera o bloqueio
    sim.faults = []
    assert ex.monitor(pos) == "reprotegida"
    pos = ex.store.position(pos.id)
    assert pos.protected == 1 and "protecao_falhou" not in ex.store.blocks()
    oo = open_orders(sim)
    assert len(oo) == 1 and D(oo[0]["origQty"]) == pos.qty_protected
    assert len(buys(sim)) == 1 and not sells_filled(sim)


# --------------------------------------------------------------------------- 4
def test_reinicio_com_posicao_aberta(env, rules):
    sim, make, alerts = env
    ex = make()
    pos = ex.open_position(SPEC_OCO, _signal(), _plan(SPEC_OCO, rules))
    n_calls = len([c for c in sim.calls if c[0] in ("new_order", "new_oco_sell")])
    ex2 = make()          # "reinicio": novo processo, mesmo banco, mesma corretora
    assert ex2.reconcile() == []
    pos2 = ex2.store.position(pos.id)
    assert pos2.status == "open" and pos2.protected == 1
    assert pos2.protection_id == pos.protection_id, "protecao existente e preservada"
    assert len([c for c in sim.calls if c[0] in ("new_order", "new_oco_sell")]) == n_calls
    assert len(open_orders(sim)) == 2 and ada(sim) == pos.qty_net
    assert ex2.store.blocks() == {}


# --------------------------------------------------------------------------- 5
def test_alvo_executado_com_servidor_desligado(env, rules):
    sim, make, alerts = env
    ex = make()
    pos = ex.open_position(SPEC_OCO, _signal(), _plan(SPEC_OCO, rules))
    target = pos.target
    sim.set_price(SYM, target + D("0.0010"), target + D("0.0011"))   # executa com o robo desligado
    ex2 = make()
    assert ex2.reconcile() == []
    pos2 = ex2.store.position(pos.id)
    assert pos2.status == "closed" and pos2.exit_reason == "alvo"
    assert pos2.pnl >= D("2") * pos2.planned_r * D("0.99")
    assert ada(sim) == pos2.dust < D("0.1")
    assert open_orders(sim) == []
    assert len(buys(sim)) == 1 and len(sells_filled(sim)) == 1, "sem venda duplicada"
    # nova reconciliacao nao contabiliza de novo
    ex2.reconcile()
    assert ex2.store.position(pos.id).pnl == pos2.pnl


def test_stop_executado_com_servidor_desligado(env, rules):
    sim, make, alerts = env
    ex = make()
    pos = ex.open_position(SPEC_OCO, _signal(), _plan(SPEC_OCO, rules))
    sim.set_price(SYM, "0.3870", "0.3871")   # abaixo do stop 0.3880, acima do limite
    ex2 = make()
    ex2.reconcile()
    p = ex2.store.position(pos.id)
    assert p.status == "closed" and p.exit_reason == "stop"
    assert D("-1.3") < p.pnl_r < D("-0.9")
    assert open_orders(sim) == [] and len(sells_filled(sim)) == 1


# --------------------------------------------------------------------------- extras
def test_canal_sobe_stop_e_sai(env, rules):
    sim, make, alerts = env
    ex = make()
    pos = ex.open_position(SPEC_CANAL, _signal(), _plan(SPEC_CANAL, rules))
    sim.set_price(SYM, "0.4300", "0.4301")
    assert ex.raise_stop(pos, D("0.4100"), D("0.4300"))
    p = ex.store.position(pos.id)
    assert p.stop == D("0.4100") and p.protected == 1
    oo = open_orders(sim)
    assert len(oo) == 1 and D(oo[0]["stopPrice"]) == D("0.4100")
    sim.set_price(SYM, "0.4090", "0.4091")
    assert ex.monitor(p) == "fechada"
    p = ex.store.position(p.id)
    assert p.pnl > 0 and open_orders(sim) == []


def test_saida_por_sinal_cancela_protecao_e_vende(env, rules):
    sim, make, alerts = env
    ex = make()
    pos = ex.open_position(SPEC_CANAL, _signal(), _plan(SPEC_CANAL, rules))
    ex.exit_now(pos, "saida_sinal")
    p = ex.store.position(pos.id)
    assert p.status == "closed" and p.exit_reason == "saida_sinal"
    assert open_orders(sim) == [] and ada(sim) < D("0.1")


def test_stop_atravessado_vende_a_mercado(env, rules):
    sim, make, alerts = env
    ex = make()
    pos = ex.open_position(SPEC_CANAL, _signal(), _plan(SPEC_CANAL, rules))
    sim.set_price(SYM, "0.3700", "0.3701")    # gap abaixo do limite: stop-limite nao executa
    assert len(open_orders(sim)) == 1
    assert ex.monitor(ex.store.position(pos.id), bid=D("0.3700")) == "fechada"
    p = ex.store.position(pos.id)
    assert p.status == "closed" and p.pnl_r < -1, "perda maior que 1R e registrada"
    assert open_orders(sim) == [] and ada(sim) < D("0.1")


def test_saldo_manual_preservado_e_divergencia(env, rules):
    sim, make, alerts = env
    sim.balances["ADA"] = [D("500"), D("0")]      # ADA comprada a mao pelo usuario
    ex = make()
    pos = ex.open_position(SPEC_OCO, _signal(), _plan(SPEC_OCO, rules))
    ex.exit_now(ex.store.position(pos.id), "comando_encerrar")
    assert ada(sim) == D("500") + ex.store.position(pos.id).dust, "so vende a quantidade do robo"
    # divergencia: usuario vende ADA do robo por fora
    pos = ex.open_position(SPEC_CANAL, _signal(), _plan(SPEC_CANAL, rules))
    sim.balances["ADA"] = [D("0"), sim.balances["ADA"][1] - D("50")]
    assert ex.reconcile_balances()
    assert "divergencia_saldo" in ex.store.blocks()


def test_ordem_desconhecida_bloqueia(env, rules):
    sim, make, alerts = env
    ex = make()
    sim.balances["ADA"] = [D("100"), D("0")]
    sim.new_order(SYM, "SELL", "LIMIT_MAKER", D("50"), price=D("0.5"), newClientOrderId="ab1-999-S1-1")
    probs = ex.reconcile()
    assert any("outra instancia" in p for p in probs)
    assert "estado_incerto" in ex.store.blocks()


# ---------------------------------------------------------------- auditoria 17/12/2026
def test_stop_longe_usa_stop_a_mercado_em_vez_de_cair_na_emergencia(env, rules):
    """Achado A1: stop mais de 20% abaixo do preco deixa o preco-limite do STOP_LOSS_LIMIT fora do
    filtro PERCENT_PRICE_BY_SIDE (askMultiplierDown 0,8 no ADAUSDT). Antes a protecao era recusada
    3 vezes e o robo vendia a mercado na emergencia. Agora usa STOP_LOSS e a posicao fica protegida."""
    sim, make, alerts = env
    sim.sell_bands["ADAUSDT"] = (D("0.8"), D("2"))
    ex = make()
    stop = "0.3100"   # 22,5% abaixo de 0,40: limite 1% abaixo = 0,3069 < 0,8 x 0,40005
    p = plan_trade(D("1000"), D("1000"), D("0.4001"), D(stop), rules, CostModel(), multiples=SPEC_CANAL.alvos)
    assert p.ok, p.reasons
    assert p.stop_market_fallback
    pos = ex.open_position(SPEC_CANAL, _signal(stop), p)
    assert pos.status == "open" and pos.protected == 1
    stops = [o for o in sim.orders.values() if o["side"] == "SELL" and o["status"] == "NEW"]
    assert len(stops) == 1 and stops[0]["type"] == "STOP_LOSS"
    assert stops[0]["origQty"] == D(pos.qty_protected)
    assert len(buys(sim)) == 1 and not sells_filled(sim)
    assert not any(lvl == "critical" for lvl, _ in alerts)


def test_stop_perto_continua_stop_limitado_com_filtro(env, rules):
    sim, make, alerts = env
    sim.sell_bands["ADAUSDT"] = (D("0.8"), D("2"))
    ex = make()
    pos = ex.open_position(SPEC_OCO, _signal(), _plan(SPEC_OCO, rules))
    assert pos.protected == 1
    legs = [o for o in sim.orders.values() if o["side"] == "SELL" and o["status"] == "NEW"]
    assert {o["type"] for o in legs} == {"STOP_LOSS_LIMIT", "LIMIT_MAKER"}


# --------------------------------------------------------------------------- paper 2
def test_tsmom_alvo_2_5r_instala_oco_e_fecha_no_alvo(env, rules):
    """Hipotese do paper 2 (ADA-D1-TSMOM-2.5R): protecao OCO com alvo 2,5R liquido."""
    sim, make, alerts = env
    spec = CAT["ADA-D1-TSMOM-2.5R"]
    ex = make()
    pos = ex.open_position(spec, _signal(), _plan(spec, rules))
    assert pos.status == "open" and pos.protected == 1
    assert {o["type"] for o in open_orders(sim)} == {"STOP_LOSS_LIMIT", "LIMIT_MAKER"}
    sim.set_price(SYM, pos.target + D("0.0010"), pos.target + D("0.0011"))
    ex2 = make()
    assert ex2.reconcile() == []
    pos2 = ex2.store.position(pos.id)
    assert pos2.status == "closed" and pos2.exit_reason == "alvo"
    assert pos2.pnl >= D("2.5") * pos2.planned_r * D("0.99")
    assert open_orders(sim) == [] and len(buys(sim)) == 1 and len(sells_filled(sim)) == 1
