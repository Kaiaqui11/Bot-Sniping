"""Taxa paga em BNB (25% de desconto): plano de risco, simulador e contabilidade da posicao."""
import json
import sqlite3
from decimal import Decimal as D

import pytest

from adabot.config import load as load_config
from adabot.engine.executor import ExecConfig, Executor
from adabot.engine.store import Store
from adabot.exchange.sim import SimExchange
from adabot.market_rules import parse_symbol_rules
from adabot.risk import CostModel, plan_trade
from adabot.strategies.catalog import catalogo
from adabot.strategies.signals import EntrySignal
from conftest import FIX

SYM = "ADAUSDT"
BNB_FEES = CostModel(taker_fee=D("0.00075"), maker_fee=D("0.00075"), fee_in_bnb=True)


@pytest.fixture
def rules():
    info = json.loads((FIX / "exchangeinfo_ADAUSDT_20261207.json").read_text())
    return parse_symbol_rules(info, SYM)


def test_config_aplica_desconto_de_25(tmp_path):
    p = tmp_path / "c.toml"
    p.write_text('[custos]\ntaxa_em_bnb = true\ntaxa_taker = 0.001\ntaxa_maker = 0.001\n')
    c = load_config(str(p)).custos
    assert c.fee_in_bnb and c.taker_fee == D("0.00075") and c.maker_fee == D("0.00075")
    p.write_text('[custos]\ntaxa_taker = 0.001\n')
    c = load_config(str(p)).custos
    assert not c.fee_in_bnb and c.taker_fee == D("0.001")


def test_plano_com_bnb_nao_deixa_residuo(rules):
    p = plan_trade(D("1000"), D("1000"), D("0.4001"), D("0.3800"), rules, BNB_FEES, multiples=())
    assert p.ok, p.reasons
    assert p.qty_net == p.qty_buy == p.qty_sell and p.dust == 0 and p.entry_fee_ada == 0
    assert p.spend == p.qty_buy * p.entry_price * (1 + BNB_FEES.taker_fee)
    assert p.entry_fee_quote == p.qty_buy * p.entry_price * BNB_FEES.taker_fee
    assert 0 < p.risk_1r <= p.risk_budget
    # Mesma operacao com taxa cheia cobrada em ADA: 1R por unidade e maior (custa mais).
    q = plan_trade(D("1000"), D("1000"), D("0.4001"), D("0.3800"), rules, CostModel(), multiples=())
    assert p.loss_per_unit < q.loss_per_unit


def test_alvos_liquidos_com_bnb(rules):
    p = plan_trade(D("1000"), D("1000"), D("0.4001"), D("0.3880"), rules, BNB_FEES,
                   multiples=(D("2"), D("2.5")))
    assert p.ok, p.reasons
    for k, t in p.targets.items():
        assert t.net >= k * p.planned_r


def test_paper_cobra_taxa_em_bnb_e_contabiliza_em_usdt(rules):
    t = [1_765_000_000_000]

    def clock():
        t[0] += 1000
        return t[0]
    con = sqlite3.connect(":memory:")
    sim = SimExchange({"USDT": "1000"}, taker_fee=BNB_FEES.taker_fee, maker_fee=BNB_FEES.maker_fee,
                      clock=clock, base_assets={SYM: ("ADA", "USDT"), "BNBUSDT": ("BNB", "USDT")},
                      fee_asset="BNB")
    sim.set_price("BNBUSDT", "600", "600")
    sim.set_price(SYM, "0.4000", "0.4001")
    ex = Executor(sim, Store(con, clock=clock), {SYM: rules},
                  ExecConfig(modo="paper", espera_consulta_s=0), alert=lambda *a: None,
                  sleep=lambda s: None, clock=clock)
    spec = catalogo()["ADA-D1-TSMOM"]
    plan = plan_trade(D("1000"), D("1000"), D("0.4001"), D("0.3800"), rules, BNB_FEES, multiples=spec.alvos)
    pos = ex.open_position(spec, EntrySignal("x", SYM, 0, 0, D("0.4"), D("0.399"), D("0.38")), plan)
    assert pos.status == "open" and pos.protected == 1
    # Recebeu a quantidade inteira: nada de poeira, protecao cobre tudo.
    assert D(pos.qty_net) == D(pos.qty_bought) == D(pos.qty_protected) and D(pos.dust) == 0
    fees = json.loads(pos.fees_json)
    assert list(fees) == ["BNB"]
    gross = D(pos.qty_bought) * D(pos.avg_price)
    assert D(pos.spend) == pytest.approx(gross * (1 + BNB_FEES.taker_fee))
    assert sim.balances["ADA"][0] + sim.balances["ADA"][1] == D(pos.qty_bought)
    # Stop executa: resultado = receita - gasto, com as duas taxas em BNB convertidas para USDT.
    sim.set_price(SYM, "0.3700", "0.3701")
    ex.monitor(ex.store.position(pos.id), D("0.3700"))
    pos = ex.store.position(pos.id)
    assert pos.status == "closed"
    sold = [o for o in sim.orders.values() if o["side"] == "SELL" and o["executedQty"] > 0][0]
    sell_gross = D(sold["cummulativeQuoteQty"])
    assert D(pos.pnl) == pytest.approx(sell_gross * (1 - BNB_FEES.taker_fee) - D(pos.spend))
    assert sim.fee_spent > 0 and sim.balances["ADA"] == [0, 0]


def test_laco_paper_tsmom_com_taxa_em_bnb(tmp_path):
    """Paper so com D1-TSMOM e taxa em BNB: o robo busca o preco do BNB, protege a quantidade
    inteira e nenhuma comissao sai da ADA."""
    from adabot.config import Config
    from adabot.engine.runner import Runner
    from adabot.storage import connect
    from conftest import synth_rows
    from test_runner import H, Clock, FakePublic

    rows = synth_rows(3, 160, 0.5, drift=0.0, vol=0.01)
    clock = Clock(rows["1h"][0][0] + 60 * 24 * H + 5000)
    con = connect(tmp_path / "db.sqlite")
    sim = SimExchange({"USDT": "1000"}, taker_fee=BNB_FEES.taker_fee, maker_fee=BNB_FEES.maker_fee,
                      base_assets={"ADAUSDT": ("ADA", "USDT"), "BNBUSDT": ("BNB", "USDT")},
                      clock=clock, fee_asset="BNB")
    cfg = Config(simbolos=("ADAUSDT",), variantes_ativas=("ADA-D1-TSMOM",), custos=BNB_FEES,
                 fechar_posicoes_no_bloqueio=False)
    r = Runner(cfg, con, FakePublic(rows, clock), sim, clock=clock, sleep=lambda s: None)
    r.startup()
    for _ in range(24 * 90):
        clock.t += H
        r.step()
    pos = r.store.positions()
    assert pos and {p.variante for p in pos} == {"ADA-D1-TSMOM"}
    assert "BNBUSDT" in r.prices
    for p in pos:
        if p.status in ("open", "closed"):
            assert D(p.qty_protected) == D(p.qty_bought) and D(p.dust) == 0
            assert set(json.loads(p.fees_json)) == {"BNB"}
    assert sim.fee_spent > 0
    assert not [e for e in r.store.events(limit=10000) if e["kind"] == "erro_interno"]


def test_regras_congeladas_registram_inicio_e_detectam_mudanca(tmp_path):
    from adabot.config import load
    from adabot.engine.runner import Runner
    from adabot.storage import connect
    from conftest import synth_rows
    from test_runner import H, Clock, FakePublic
    import shutil
    from pathlib import Path

    cfgp = tmp_path / "c.toml"
    shutil.copy(Path(__file__).parent.parent / "config-paper-tsmom.toml", cfgp)
    rows = synth_rows(3, 160, 0.5, drift=0.0, vol=0.01)
    clock = Clock(rows["1h"][0][0] + 60 * 24 * H + 5000)
    con = connect(tmp_path / "db.sqlite")

    def run(cfg):
        r = Runner(cfg, con, FakePublic(rows, clock), SimExchange({"USDT": "1000"}, clock=clock),
                   clock=clock, sleep=lambda s: None)
        r._registrar_regras()
        return r.store
    cfg = load(str(cfgp))
    st = run(cfg)
    imp, ini = st.get("regras_impressao"), st.get("regras_inicio_utc")
    assert imp and ini.endswith("UTC")
    clock.t += 5 * 24 * H
    assert run(load(str(cfgp))).get("regras_inicio_utc") == ini      # reinicio nao zera o teste
    cfgp.write_text(cfgp.read_text().replace("risco_por_operacao = 0.0025", "risco_por_operacao = 0.005"))
    st = run(load(str(cfgp)))
    assert st.get("regras_impressao") != imp and st.get("regras_inicio_utc") != ini
