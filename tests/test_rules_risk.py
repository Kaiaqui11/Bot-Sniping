from decimal import Decimal as D

from adabot.decimals import ceil_to_step, floor_to_step
from adabot.market_rules import readiness_report
from adabot.risk import CostModel, plan_trade


def test_arredondamento():
    assert floor_to_step(D("12.3456"), D("0.1")) == D("12.3")
    assert ceil_to_step(D("0.30001"), D("0.0001")) == D("0.3001")
    assert floor_to_step(D("5"), D("0")) == D("5")


def test_regras_reais_adabrl(adabrl_rules):
    r = adabrl_rules
    assert r.status == "TRADING" and r.oco_allowed and r.spot_allowed
    assert r.tick_size == D("0.001") and r.step_size == D("0.1")
    assert r.min_qty == D("0.1") and r.min_notional == D("10")
    assert "STOP_LOSS_LIMIT" in r.order_types
    assert readiness_report(r) == []


def test_par_suspenso(adabrl_rules):
    from dataclasses import replace
    r = replace(adabrl_rules, status="BREAK")
    assert any("BREAK" in p for p in readiness_report(r))


def test_exemplo_2_50_ate_alvos(usdt_rules):
    c = CostModel()
    p = plan_trade(D("1000"), D("1000"), D("0.4000"), D("0.3880"), usdt_rules, c)
    assert p.ok, p.reasons
    assert p.risk_budget == D("2.5")
    assert p.risk_1r <= D("2.5")
    assert p.risk_1r > D("2.45")            # arredondamento nao desperdica muito orcamento
    assert p.qty_buy % usdt_rules.step_size == 0
    assert p.qty_sell % usdt_rules.step_size == 0
    t2, t25 = p.targets[D("2")], p.targets[D("2.5")]
    assert t2.net >= D("5.00") and t25.net >= D("6.25")
    assert t2.price % usdt_rules.tick_size == 0
    # um tick abaixo nao atingiria o liquido desejado (alvo e o minimo necessario)
    below = p.qty_sell * (t2.price - usdt_rules.tick_size) * (1 - c.maker_fee) - p.spend
    assert below < D("5.00")
    # conferencia independente do 1R
    stop_fill = D("0.3880") * (1 - c.stop_slippage)
    assert p.spend - p.qty_sell * stop_fill * (1 - c.taker_fee) == p.risk_1r


def test_inviavel_por_valor_minimo(usdt_rules):
    # stop muito distante -> posicao pequena demais para o NOTIONAL minimo
    p = plan_trade(D("1000"), D("1000"), D("0.4000"), D("0.1500"), usdt_rules, CostModel())
    assert not p.ok
    assert any("NOTIONAL" in r for r in p.reasons)


def test_inviavel_stop_acima_da_entrada(usdt_rules):
    p = plan_trade(D("1000"), D("1000"), D("0.4000"), D("0.4100"), usdt_rules, CostModel())
    assert not p.ok and "stop" in p.reasons[0]


def test_limitado_pelo_saldo(usdt_rules):
    # stop muito proximo pediria posicao maior que o saldo
    p = plan_trade(D("1000"), D("100"), D("0.4000"), D("0.3999"), usdt_rules, CostModel())
    assert p.capped_by_cash
    assert p.spend <= D("100")


def test_regras_reais_adausdt():
    import json
    from pathlib import Path
    from adabot.market_rules import parse_symbol_rules
    info = json.loads((Path(__file__).parent / "fixtures" / "exchangeinfo_ADAUSDT_20261207.json").read_text())
    r = parse_symbol_rules(info, "ADAUSDT")
    assert r.status == "TRADING" and r.oco_allowed and r.quote_asset == "USDT"
    assert (r.tick_size, r.step_size, r.min_qty, r.min_notional) == (D("0.0001"), D("0.1"), D("0.1"), D("5"))
    assert readiness_report(r) == []
