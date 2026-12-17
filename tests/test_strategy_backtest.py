from decimal import Decimal as D

from adabot import backtest as bt
from adabot.risk import CostModel
from adabot.strategies.breakout_4h import check_signal
from conftest import mk


def base_series(n=25, price="0.4000"):
    # candles laterais: maxima 0.4050, minima 0.3950
    return [mk(i, price, "0.4050", "0.3950", price) for i in range(n)]


def test_sinal_rompimento_e_stop():
    cs = base_series()
    cs[-3] = mk(22, "0.4000", "0.4050", "0.3900", "0.4000")   # menor minima dos 5 anteriores
    cs.append(mk(25, "0.4000", "0.4200", "0.4000", "0.4100"))  # fecha acima de 0.4050
    s = check_signal(cs, D("0.0001"))
    assert s is not None
    assert s.breakout_level == D("0.4050")
    assert s.stop_trigger == D("0.3899")


def test_sem_sinal_quando_fecha_no_nivel():
    cs = base_series() + [mk(25, "0.4000", "0.4100", "0.4000", "0.4050")]
    assert check_signal(cs, D("0.0001")) is None


def test_sem_olhar_o_futuro():
    cs = base_series() + [mk(25, "0.4000", "0.4200", "0.4000", "0.4100")]
    s1 = check_signal(cs, D("0.0001"))
    futuro = cs + [mk(26, "0.1", "9", "0.1", "5")]
    s2 = check_signal(futuro[:len(cs)], D("0.0001"))
    assert s1 == s2


def _scenario(after):
    cs = base_series()
    cs.append(mk(25, "0.4000", "0.4200", "0.4000", "0.4100"))  # sinal; stop = 0.3949
    return cs + [mk(26 + i, *x) for i, x in enumerate(after)]


def test_backtest_alvo_2r(usdt_rules):
    cs = _scenario([("0.4100", "0.4150", "0.4050", "0.4120"),   # entrada na abertura
                    ("0.4120", "0.5000", "0.4100", "0.4900")])  # atravessa o alvo
    r = bt.run(cs, usdt_rules, CostModel(), D("2"))
    assert len(r.trades) == 1
    t = r.trades[0]
    assert t.motivo_saida == "alvo"
    assert t.resultado >= D("5.00")
    assert t.resultado_r >= D("2")
    assert t.stop_disparo == D("0.3949")


def test_backtest_ambiguo_conservador(usdt_rules):
    cs = _scenario([("0.4100", "0.5000", "0.3000", "0.4100")])  # stop e alvo no mesmo candle
    r = bt.run(cs, usdt_rules, CostModel(), D("2.5"))
    t = r.trades[0]
    assert t.ambiguo and t.motivo_saida == "stop_ambiguo"
    assert t.resultado < 0
    assert bt.summarize(r)["ambiguos_stop_primeiro"] == 1


def test_backtest_gap_abaixo_do_stop(usdt_rules):
    cs = _scenario([("0.4100", "0.4150", "0.4050", "0.4100"),
                    ("0.3500", "0.3600", "0.3400", "0.3500")])  # abre abaixo do stop
    r = bt.run(cs, usdt_rules, CostModel(), D("2"))
    t = r.trades[0]
    assert t.motivo_saida == "stop_gap"
    assert t.resultado_r < D("-1")          # perda maior que 1R registrada
    assert bt.summarize(r)["perdas_maiores_que_1r"] == 1


def test_uma_posicao_por_vez(usdt_rules):
    cs = _scenario([("0.4100", "0.4300", "0.4050", "0.4250"),   # novo rompimento com posicao aberta
                    ("0.4250", "0.4400", "0.4200", "0.4350")])
    r = bt.run(cs, usdt_rules, CostModel(), D("2.5"))
    assert len(r.trades) == 1 and r.open_at_end


def test_csv(tmp_path, usdt_rules):
    cs = _scenario([("0.4100", "0.5000", "0.4050", "0.4900")])
    r = bt.run(cs, usdt_rules, CostModel(), D("2"))
    p = tmp_path / "ops.csv"
    bt.write_trades_csv(p, [r])
    lines = p.read_text(encoding="utf-8").splitlines()
    assert lines[0].startswith("variante;sinal_utc")
    assert len(lines) == 2
