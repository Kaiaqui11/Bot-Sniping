from decimal import Decimal as D

from adabot import backtest as bt
from adabot.risk import CostModel
from adabot.strategies.catalog import catalogo, variantes_padrao
from adabot.strategies.signals import atr, entry_signal, regime_ok, signal_exit, trailing_stop
from adabot.strategies.spec import VariantSpec
from conftest import mk, synth_rows, to_candles

TICK = D("0.0001")
B = VariantSpec(nome="B", intervalo="4h", entrada_n=20, stop_n=5, saida="alvo", alvo_r=D("2"))


def base_series(n=25, price="0.4000"):
    # candles laterais: maxima 0.4050, minima 0.3950
    return [mk(i, price, "0.4050", "0.3950", price) for i in range(n)]


def test_sinal_rompimento_e_stop():
    cs = base_series()
    cs[-3] = mk(22, "0.4000", "0.4050", "0.3900", "0.4000")   # menor minima dos 5 anteriores
    cs.append(mk(25, "0.4000", "0.4200", "0.4000", "0.4100"))  # fecha acima de 0.4050
    s = entry_signal(B, cs, [], TICK)
    assert s is not None
    assert s.level == D("0.4050")
    assert s.stop_trigger == D("0.3899")


def test_sem_sinal_quando_fecha_no_nivel():
    cs = base_series() + [mk(25, "0.4000", "0.4100", "0.4000", "0.4050")]
    assert entry_signal(B, cs, [], TICK) is None


def test_sem_olhar_o_futuro():
    cs = base_series() + [mk(25, "0.4000", "0.4200", "0.4000", "0.4100")]
    s1 = entry_signal(B, cs, [], TICK)
    futuro = cs + [mk(26, "0.1", "9", "0.1", "5")]
    assert entry_signal(B, futuro[:len(cs)], [], TICK) == s1


def test_filtro_de_regime_28_dias():
    spec = B.com(filtro_regime_dias=28)
    up = [mk(i, "1", "1", "1", str(1 + i / 100), step=86_400_000) for i in range(30)]
    down = [mk(i, "1", "1", "1", str(2 - i / 100), step=86_400_000) for i in range(30)]
    assert regime_ok(spec, up) and not regime_ok(spec, down)
    assert not regime_ok(spec, up[:10]), "sem dados suficientes nao compra"
    cs = base_series() + [mk(25, "0.4000", "0.4200", "0.4000", "0.4100")]
    assert entry_signal(spec, cs, up, TICK) is not None
    assert entry_signal(spec, cs, down, TICK) is None


def test_stop_de_canal_so_sobe():
    spec = B.com(saida="canal", saida_n=3)
    bars = [mk(i, "1", "1.2", str(lo), "1.1") for i, lo in enumerate(["0.90", "0.95", "0.97", "0.99"])]
    assert trailing_stop(spec, bars, TICK, D("0.80")) == D("0.9499")
    assert trailing_stop(spec, bars, TICK, D("0.96")) is None


def test_momentum_cruzamento_e_saida():
    spec = catalogo()["ADA-D1-TSMOM"]
    closes = [1.0] * 30 + [0.9] * 29 + [1.05]           # retorno de 28 dias cruza para > 0 no ultimo
    bars = [mk(i, str(c), str(c * 1.01), str(c * 0.99), str(c), step=86_400_000) for i, c in enumerate(closes)]
    s = entry_signal(spec, bars, bars, TICK)
    assert s is not None and s.stop_trigger < D("1.05")
    a = atr(bars, 20)
    assert s.stop_trigger == ((D("1.05") - 2 * a) / TICK).to_integral_value(rounding="ROUND_FLOOR") * TICK
    assert entry_signal(spec, bars + [mk(60, "1.05", "1.06", "1.04", "1.06", step=86_400_000)], bars, TICK) is None
    falling = bars + [mk(60 + i, "0.8", "0.8", "0.8", "0.8", step=86_400_000) for i in range(3)]
    assert signal_exit(spec, falling)


def test_catalogo_pre_registrado():
    vs = variantes_padrao("BTCUSDT")
    assert len(vs) == 9 and all(v.simbolo == "BTCUSDT" for v in vs)
    saidas = {v.nome.split("-", 1)[1]: v.saida for v in vs}
    assert saidas["D1-2R"] == "alvo" and saidas["D1-CANAL"] == "canal" and saidas["D1-TSMOM"] == "sinal"
    assert len(catalogo(("ADAUSDT", "BTCUSDT", "ETHUSDT"))) == 33   # 9 originais + 2 hipoteses por par


def test_hipotese_tsmom_alvo_2_5r():
    base, h = catalogo()["ADA-D1-TSMOM"], catalogo()["ADA-D1-TSMOM-2.5R"]
    assert h.saida == "alvo" and h.alvos == (D("2.5"),)
    # entrada e stop identicos ao D1-TSMOM: mesmo sinal nos mesmos candles
    closes = [1.0] * 30 + [0.9] * 29 + [1.05]
    bars = [mk(i, str(c), str(c * 1.01), str(c * 0.99), str(c), step=86_400_000) for i, c in enumerate(closes)]
    sb, sh = entry_signal(base, bars, bars, TICK), entry_signal(h, bars, bars, TICK)
    assert sb is not None and sh is not None and sb.stop_trigger == sh.stop_trigger
    # sem saida por sinal: so alvo ou stop
    falling = bars + [mk(60 + i, "0.8", "0.8", "0.8", "0.8", step=86_400_000) for i in range(3)]
    assert not signal_exit(h, falling)
    # fora do padrao do paper (que liga so -D1-CANAL e -D1-TSMOM)
    from adabot.config import PAPER_PADRAO_SUFIXOS
    assert not h.nome.endswith(PAPER_PADRAO_SUFIXOS)


def _scenario(after):
    cs = base_series()
    cs.append(mk(25, "0.4000", "0.4200", "0.4000", "0.4100"))  # sinal; stop = 0.3949
    return cs + [mk(26 + i, *x) for i, x in enumerate(after)]


def test_backtest_alvo_2r(usdt_rules):
    cs = _scenario([("0.4100", "0.4150", "0.4050", "0.4120"),   # entrada na abertura
                    ("0.4120", "0.5000", "0.4100", "0.4900")])  # atravessa o alvo
    r = bt.run(cs, usdt_rules, CostModel(), B)
    assert len(r.trades) == 1
    t = r.trades[0]
    assert t.motivo_saida == "alvo"
    assert t.resultado >= D("5.00")
    assert t.resultado_r >= D("2")
    assert t.stop_inicial == D("0.3949")


def test_backtest_ambiguo_conservador(usdt_rules):
    cs = _scenario([("0.4100", "0.5000", "0.3000", "0.4100")])  # stop e alvo no mesmo candle
    r = bt.run(cs, usdt_rules, CostModel(), B.com(alvo_r=D("2.5")))
    t = r.trades[0]
    assert t.ambiguo and t.motivo_saida == "stop_ambiguo"
    assert t.resultado < 0
    assert bt.summarize(r)["ambiguos_stop_primeiro"] == 1


def test_backtest_ambiguo_resolvido_com_5m(usdt_rules):
    cs = _scenario([("0.4100", "0.5000", "0.3000", "0.4100")])
    c = cs[-1]
    step = 300_000
    # dentro do candle de 4h: primeiro sobe ate 0.50 (alvo), depois cai
    sub = [mk(0, "0.4100", "0.5000", "0.4090", "0.4900", step=step, t0=c.open_time),
           mk(1, "0.4900", "0.4900", "0.3000", "0.3100", step=step, t0=c.open_time)]
    r = bt.run(cs, usdt_rules, CostModel(), B, refine=sub)
    t = r.trades[0]
    assert t.motivo_saida == "alvo" and t.ambiguo_resolvido
    s = bt.summarize(r)
    assert s["ambiguos_stop_primeiro"] == 0 and s["ambiguos_resolvidos_5m"] == 1


def test_backtest_gap_abaixo_do_stop(usdt_rules):
    cs = _scenario([("0.4100", "0.4150", "0.4050", "0.4100"),
                    ("0.3500", "0.3600", "0.3400", "0.3500")])  # abre abaixo do stop
    r = bt.run(cs, usdt_rules, CostModel(), B)
    t = r.trades[0]
    assert t.motivo_saida == "stop_gap"
    assert t.resultado_r < D("-1")          # perda maior que 1R registrada
    assert bt.summarize(r)["perdas_maiores_que_1r"] == 1


def test_backtest_canal_deixa_o_lucro_correr(usdt_rules):
    spec = B.com(saida="canal", saida_n=2)
    up = [("0.4100", "0.4300", "0.4080", "0.4290"), ("0.4290", "0.4600", "0.4280", "0.4590"),
          ("0.4590", "0.5000", "0.4580", "0.4990"), ("0.4990", "0.5600", "0.4980", "0.5590"),
          ("0.5590", "0.5600", "0.4000", "0.4100")]
    r = bt.run(_scenario(up), usdt_rules, CostModel(), spec)
    t = r.trades[0]
    assert t.motivo_saida in ("stop", "stop_gap")
    assert t.stop_final > t.stop_inicial
    assert t.resultado_r > D("2.5"), "sem alvo fixo, o ganho passa de 2,5R"


def test_piso_de_custo_recusa_stop_curto(usdt_rules):
    cs = base_series(25, "0.4000")
    cs = [mk(i, "0.4000", "0.4010", "0.3995", "0.4000") for i in range(25)]
    cs.append(mk(25, "0.4000", "0.4030", "0.4000", "0.4020"))
    cs.append(mk(26, "0.4020", "0.4030", "0.4010", "0.4020"))
    r = bt.run(cs, usdt_rules, CostModel(), B)
    assert not r.trades and "piso de stop por custo" in r.skipped[0][2]


def test_uma_posicao_por_vez(usdt_rules):
    cs = _scenario([("0.4100", "0.4300", "0.4050", "0.4250"),   # novo rompimento com posicao aberta
                    ("0.4250", "0.4400", "0.4200", "0.4350")])
    r = bt.run(cs, usdt_rules, CostModel(), B.com(alvo_r=D("2.5")))
    assert len(r.trades) == 1 and r.open_at_end == 1


def test_carteira_respeita_risco_aberto(usdt_rules):
    rows = synth_rows(3, 400, 0.5, drift=0.0004)
    h4, d1 = to_candles(rows["4h"]), to_candles(rows["1d"])
    specs = [s for s in variantes_padrao() if s.intervalo in ("4h", "1d")]
    bars = {("ADAUSDT", "4h"): h4, ("ADAUSDT", "1d"): d1}
    free = bt.run_portfolio(specs, bars, {"ADAUSDT": d1}, {"ADAUSDT": usdt_rules}, CostModel())
    capped = bt.run_portfolio(specs, bars, {"ADAUSDT": d1}, {"ADAUSDT": usdt_rules}, CostModel(),
                              max_open_risk=D("0.005"))
    assert any("risco aberto" in s[2] for s in capped.skipped)
    assert len(capped.trades) < len(free.trades)
    # nunca usa mais dinheiro do que tem (Spot, sem alavancagem)
    assert all(v > 0 for _, v in capped.equity_curve)


def test_metricas_e_deflacionado():
    sr = bt.deflated_sharpe(0.1, 0.0, 3.0, 500, [0.1, 0.0, -0.05, 0.02])
    assert 0 <= sr <= 1
    assert bt.deflated_sharpe(0.1, 0, 3, 5, [0.1, 0.2]) is None


def test_csv(tmp_path, usdt_rules):
    cs = _scenario([("0.4100", "0.5000", "0.4050", "0.4900")])
    r = bt.run(cs, usdt_rules, CostModel(), B)
    p = tmp_path / "ops.csv"
    bt.write_trades_csv(p, [r])
    lines = p.read_text(encoding="utf-8").splitlines()
    assert lines[0].startswith("grupo;variante;simbolo;sinal_utc")
    assert len(lines) == 2


# ---------------------------------------------------------------- auditoria 17/12/2026
def _synth(seed=11, days=240):
    raw = synth_rows(seed, days, 0.40, drift=0.0004, vol=0.012)
    return {iv: to_candles(r) for iv, r in raw.items()}


def test_backtest_sem_vazamento_do_futuro_em_toda_a_serie(usdt_rules):
    """Propriedade: cortar o historico em T nao muda nenhuma operacao que FECHOU antes de T.
    Se alguma regra olhasse candles futuros, mudar/omitir o futuro mudaria o passado."""
    d = _synth()
    for nome in ("ADA-H4-CANAL", "ADA-H4-2R", "ADA-D1-TSMOM"):
        spec = catalogo()[nome]
        bars = d["4h"] if spec.intervalo == "4h" else d["1d"]
        full = bt.run(bars, usdt_rules, CostModel(), spec, daily=d["1d"])
        cut_ms = bars[len(bars) * 2 // 3].open_time
        part = bt.run([b for b in bars if b.close_time < cut_ms], usdt_rules, CostModel(), spec,
                      daily=[c for c in d["1d"] if c.close_time < cut_ms])
        fechadas = lambda r: [(t.entrada_utc, t.saida_utc, t.resultado) for t in r.trades
                              if t.saida_ms and t.saida_ms < cut_ms - 1 and not t.motivo_saida.startswith("aberta")]
        assert fechadas(part) == fechadas(full), nome


def test_poeira_nao_vira_lucro(usdt_rules):
    """Achado C1: o lucro (patrimonio final - inicial) tem de ser a soma dos resultados das
    operacoes; a poeira abaixo do stepSize vale zero, como no live, e aparece a parte."""
    d = _synth(seed=5)
    spec = catalogo()["ADA-H4-CANAL"]
    r = bt.run(d["4h"], usdt_rules, CostModel(), spec, daily=d["1d"])
    assert len(r.trades) >= 3
    s = bt.summarize(r)
    if r.open_at_end == 0:
        assert abs(s["lucro_liquido"] - s["soma_resultados"]) < D("0.000001")
    assert s["residuo_valor"] >= 0


def test_reprova_expectativa_negativa():
    row = {"operacoes_fechadas": 200, "expectativa_r": D("-0.05"), "exp_r_ic90_inf": -0.2,
           "lucro_sem_top5": D("10")}
    falhas = bt.passes_gate(row, {"lucro_liquido": D("50")})
    assert any("expectativa" in f for f in falhas)


def test_bootstrap_reprodutivel_e_coerente():
    xs = [1.0, -1.0, 2.0, -1.0, -1.0, 3.0, -1.0, 0.5, -1.0, 2.5] * 5
    a = bt.bootstrap_mean_ci(xs, reps=2000, block=3)
    b = bt.bootstrap_mean_ci(xs, reps=2000, block=3)
    assert a == b
    m = sum(xs) / len(xs)
    assert a[0] < m < a[1]


def test_limites_de_perda_bloqueiam_entradas_no_backtest(usdt_rules):
    d = _synth(seed=3)
    spec = catalogo()["ADA-H4-CANAL"]
    k = {(spec.simbolo, spec.intervalo): d["4h"]}
    livre = bt.run_portfolio([spec], k, {spec.simbolo: d["1d"]}, {spec.simbolo: usdt_rules}, CostModel(),
                             max_positions=1)
    travado = bt.run_portfolio([spec], k, {spec.simbolo: d["1d"]}, {spec.simbolo: usdt_rules}, CostModel(),
                               max_positions=1, max_drawdown_block=D("0.000001"))
    assert len(travado.trades) <= len(livre.trades)
    if len(livre.trades) > 1 and any(t.resultado < 0 for t in livre.trades):
        assert any("queda maxima" in w for _, _, w in travado.skipped)

def test_lucro_e_a_soma_das_operacoes_residuo_vale_zero(usdt_rules):
    """O residuo abaixo do stepSize nao pode virar uma posicao comprada escondida no patrimonio."""
    rows = synth_rows(5, 400, 0.5, drift=0.001)
    h4, d1 = to_candles(rows["4h"]), to_candles(rows["1d"])
    specs = [s for s in variantes_padrao() if s.intervalo in ("4h", "1d")]
    r = bt.run_portfolio(specs, {("ADAUSDT", "4h"): h4, ("ADAUSDT", "1d"): d1}, {"ADAUSDT": d1},
                         {"ADAUSDT": usdt_rules}, CostModel())
    assert r.trades and r.dust_value > 0
    assert abs(r.final_equity - r.start_equity - sum(t.resultado for t in r.trades)) < D("0.000001")


def test_disjuntor_no_backtest_mesma_regra_do_live(usdt_rules):
    """Modelo 'nenhum' = sem disjuntor; com 1 perda ja bloqueia, entradas sao recusadas, as
    recusadas viram operacoes-sombra e o patrimonio continua sendo a soma das operacoes reais."""
    from adabot.risk_guard import GuardConfig
    rows = synth_rows(3, 400, 0.5, drift=0.0002, vol=0.012)
    h4, d1 = to_candles(rows["4h"]), to_candles(rows["1d"])
    specs = [s for s in variantes_padrao() if s.intervalo in ("4h", "1d")]
    args = (specs, {("ADAUSDT", "4h"): h4, ("ADAUSDT", "1d"): d1}, {"ADAUSDT": d1}, {"ADAUSDT": usdt_rules},
            CostModel())
    livre = bt.run_portfolio(*args)
    nada = bt.run_portfolio(*args, guard=GuardConfig(modelo="nenhum"))
    assert [t.resultado for t in livre.trades] == [t.resultado for t in nada.trades]
    duro = bt.run_portfolio(*args, guard=GuardConfig(modelo="consecutivas", max_perdas=1,
                                                     perda_diaria_max=None))
    assert any(t.resultado < 0 for t in livre.trades)
    assert duro.blocks and all(b["estado"] == "CONSECUTIVE_LOSS_LIMIT" for b in duro.blocks)
    assert any("disjuntor" in w for _, _, w in duro.skipped)
    assert any(s["tipo"] == "entrada_recusada" for s in duro.shadow)
    assert abs(duro.final_equity - duro.start_equity - sum(t.resultado for t in duro.trades)) < D("0.000001")
    # bloqueio nunca dispara no mesmo dia em que nao houve perda; saidas forcadas registradas
    forc = [t for t in duro.trades if t.motivo_saida == "bloqueio_diario"]
    assert len(forc) == sum(1 for s in duro.shadow if s["tipo"] == "saida_forcada")
