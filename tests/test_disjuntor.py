"""Disjuntor diario de perdas (risk_guard.py) e sua integracao com o Runner.

Os 12 cenarios obrigatorios do pedido de 17/12/2026 estao marcados com [Tn]. Cada teste confere
o estado final: contadores, bloqueio, posicoes e ausencia de dupla contagem."""
from decimal import Decimal as D

import pytest

from adabot.config import Config
from adabot.engine.runner import Runner
from adabot.exchange.sim import SimExchange
from adabot.risk_guard import (CONSECUTIVE_LOSS_LIMIT, DAILY_LOSS_LIMIT, LOSS_COUNT_LIMIT, RECOVERY_PENDING,
                               RISK_BUDGET_EXHAUSTED, GuardConfig, RiskGuard, risco_do_perfil)
from adabot.storage import connect
from adabot.strategies.signals import EntrySignal
from conftest import synth_rows
from test_runner import H, Clock, FakePublic

T0 = 1_765_000_000_000 - (1_765_000_000_000 % 86_400_000) + 3_600_000   # 01:00 UTC de um dia qualquer


def guard(modelo="consecutivas", diaria="0.02", **kw):
    g = RiskGuard(GuardConfig(modelo=modelo, perda_diaria_max=D(diaria) if diaria else None, **kw))
    g.novo_dia_se_preciso(T0)
    assert g.confirmar_recuperacao(D("1000"), {"ok": True}) == []
    return g


def seq(g, results, t=T0):
    for i, r in enumerate(results):
        g.registrar_fechamento(i + 1, t + i * 60_000, D(r))
    return g


# ---------------------------------------------------------------- sequencia de resultados
def test_T1_tres_perdas_seguidas_bloqueiam():
    g = seq(guard(), ["-1", "-1", "-1"])
    assert g.st.bloqueio == CONSECUTIVE_LOSS_LIMIT
    ok, _, why = g.autorizar(D("2.5"), D("997"), D("0"), T0 + 3_600_000)
    assert not ok and CONSECUTIVE_LOSS_LIMIT in why


def test_T2_perda_perda_ganho_perda_deixa_contador_em_1():
    g = seq(guard(), ["-1", "-1", "2", "-1"])
    assert g.st.perdas_seguidas == 1 and g.st.bloqueio is None and g.st.perdas_no_dia == 3


def test_T3_alternado_nao_bloqueia_no_consecutivo_mas_bloqueia_no_total():
    a = seq(guard("consecutivas"), ["-1", "1", "-1", "1", "-1"])
    b = seq(guard("total"), ["-1", "1", "-1", "1", "-1"])
    assert a.st.bloqueio is None and a.st.perdas_seguidas == 1
    assert b.st.bloqueio == LOSS_COUNT_LIMIT


def test_T4_zero_exato_mantem_o_contador():
    g = seq(guard(), ["-1", "0", "-1", "-1"])
    assert g.st.bloqueio == CONSECUTIVE_LOSS_LIMIT and g.st.perdas_seguidas == 3


def test_lucro_depois_do_bloqueio_nao_desbloqueia():
    g = seq(guard(), ["-1", "-1", "-1", "50"])
    assert g.bloqueado(T0 + 7_200_000)
    assert g.st.perdas_seguidas == 0          # a sequencia zera, mas o dia continua bloqueado


def test_fechamento_contado_uma_vez_so():
    g = guard()
    g.registrar_fechamento(7, T0, D("-1"))
    assert g.registrar_fechamento(7, T0, D("-1")) == []
    assert g.st.perdas_seguidas == 1


def test_T10_limite_financeiro_antes_da_3a_perda():
    g = guard(diaria="0.02")
    g.registrar_fechamento(1, T0, D("-15"))
    assert g.checar_financeiro(D("985"), T0) == [] and g.st.bloqueio is None
    g.registrar_fechamento(2, T0 + 1, D("-6"))
    msgs = g.checar_financeiro(D("979"), T0 + 1)         # perdeu 21 >= 2% de 1000
    assert msgs and g.st.bloqueio == DAILY_LOSS_LIMIT and g.st.perdas_seguidas == 2


def test_limite_financeiro_conta_perda_nao_realizada():
    g = guard(diaria="0.02")
    g.checar_financeiro(D("979.9"), T0)                  # nada fechou, mas a posicao aberta caiu 20,1
    assert g.st.bloqueio == DAILY_LOSS_LIMIT


def test_T11_ordem_maior_que_o_orcamento_reduz_ou_recusa():
    g = guard(diaria="0.02", folga_gap=D("0.10"))
    # sem perdas: orcamento 20; risco normal 10 (1%) * 1,1 = 11 cabe inteiro
    ok, f, _ = g.autorizar(D("10"), D("1000"), D("0"), T0)
    assert ok and f == 1
    # 12 reservados por posicoes abertas: sobram 8 -> reduz para 8/11
    ok, f, why = g.autorizar(D("10"), D("1000"), D("12"), T0)
    assert ok and f < 1 and abs(f * D("11") - D("8")) < D("0.0001") and "reduzido" in why
    # sobram 2 -> so caberia 18% do normal (< 25% minimo): recusa
    ok, f, why = g.autorizar(D("10"), D("1000"), D("18"), T0)
    assert not ok and RISK_BUDGET_EXHAUSTED in why
    # orcamento zerado pela perda ja sofrida
    ok, _, why = g.autorizar(D("2.5"), D("980.5"), D("0"), T0)
    assert not ok and RISK_BUDGET_EXHAUSTED in why


def test_T9_virada_do_dia_so_libera_depois_da_conferencia():
    g = seq(guard(), ["-1", "-1", "-1"])
    assert g.st.bloqueio
    nxt = T0 + 86_400_000
    assert g.novo_dia_se_preciso(nxt)
    assert g.st.bloqueio is None and g.st.perdas_seguidas == 0
    ok, _, why = g.autorizar(D("2.5"), D("997"), D("0"), nxt)
    assert not ok and RECOVERY_PENDING in why
    assert g.confirmar_recuperacao(D("997"), {"reconciliacao": False, "dados": True}) == ["reconciliacao"]
    assert g.autorizar(D("2.5"), D("997"), D("0"), nxt)[0] is False
    assert g.confirmar_recuperacao(D("997"), {"reconciliacao": True, "dados": True}) == []
    ok, f, _ = g.autorizar(D("2.5"), D("997"), D("0"), nxt)
    assert ok and f == 1                                   # risco normal, sem "recuperar" nada
    assert g.st.patrimonio_inicio_dia == "997"


def test_reducao_progressiva_so_reduz():
    g = guard(reducao_progressiva=True)
    fs = []
    for i in range(3):
        fs.append(g.autorizar(D("2.5"), D("1000"), D("0"), T0)[1])
        g.registrar_fechamento(i + 1, T0 + i, D("-1"))
    assert fs == [1, D("0.75"), D("0.5")]
    assert g.st.bloqueio == CONSECUTIVE_LOSS_LIMIT


def test_perfis_e_teto_de_2pct():
    assert risco_do_perfil("intermediario", None) == D("0.01")
    assert risco_do_perfil(None, D("0.02")) == D("0.02")
    with pytest.raises(ValueError):
        risco_do_perfil(None, D("0.021"))
    with pytest.raises(ValueError):
        risco_do_perfil("agressivo", D("0.01"))


def test_incompatibilidade_de_limites_e_avisada_nao_corrigida():
    cfg = Config(risco_por_operacao=D("0.02"), perda_diaria_maxima=D("0.02"), risco_aberto_maximo=D("0.01"))
    avisos = cfg.avisos_de_risco()
    assert any("passa do limite diario" in a for a in avisos)
    assert any("nenhuma entrada" in a for a in avisos)
    assert cfg.risco_por_operacao == D("0.02") and cfg.perda_diaria_maxima == D("0.02")


# ---------------------------------------------------------------- integracao com o Runner (paper)
def _env(tmp_path, clock=None, db="db.sqlite", **cfgkw):
    rows = synth_rows(11, 160, 0.5, drift=0.0006, vol=0.006)
    t0 = rows["1h"][0][0]
    clock = clock or Clock(t0 + 90 * 24 * H + 5000)
    con = connect(tmp_path / db)
    sim = SimExchange({"USDT": "1000"}, base_assets={"ADAUSDT": ("ADA", "USDT")}, clock=clock)
    cfg = Config(simbolos=("ADAUSDT",), variantes_ativas=("ADA-D1-CANAL",), max_posicoes=5,
                 risco_aberto_maximo=D("0.05"), **cfgkw)
    r = Runner(cfg, con, FakePublic(rows, clock), sim, clock=clock, sleep=lambda s: None)
    r.startup()
    r.guard_cycle()
    return r, clock, sim, con, rows


def _closed(r, sym, pnl, ms, var="ADA-D1-CANAL"):
    st = r.store
    pid = st.new_position(var, sym, r.cfg.modo, {}, D("0.4"), None, D("2.5"))
    st.update_position(pid, status="closed", pnl=D(pnl), pnl_r=D(pnl) / D("2.5"), closed_ms=ms,
                       exit_reason="stop")
    return pid


def _sig(r):
    px = r.prices["ADAUSDT"][0]
    return EntrySignal("ADA-D1-CANAL", "ADAUSDT", r.clock() - 86_400_000, r.clock() - 1, px, px,
                       (px * D("0.95")).quantize(D("0.0001")))


def test_T5_tres_perdas_simultaneas_em_ativos_diferentes_bloqueiam_tudo(tmp_path):
    r, clock, *_ = _env(tmp_path)
    assert not r.guard.st.recuperacao_pendente
    now = clock()
    for sym in ("ADAUSDT", "BTCUSDT", "ETHUSDT"):
        _closed(r, sym, "-2", now)
    r.guard_cycle()
    assert r.guard.st.bloqueio == CONSECUTIVE_LOSS_LIMIT
    assert r.store.uncounted_closes("paper") == []
    ev = [e for e in r.store.events(limit=100) if e["kind"] == "bloqueio_diario"]
    assert len(ev) == 1


def test_T6_reinicio_depois_de_2_perdas_preserva_contador(tmp_path):
    r, clock, sim, con, rows = _env(tmp_path)
    _closed(r, "ADAUSDT", "-2", clock())
    _closed(r, "BTCUSDT", "-2", clock())
    r.guard_cycle()
    assert r.guard.st.perdas_seguidas == 2
    r2 = Runner(r.cfg, con, FakePublic(rows, clock), sim, clock=clock, sleep=lambda s: None)
    r2.startup()
    r2.guard_cycle()
    assert r2.guard.st.perdas_seguidas == 2 and r2.guard.st.bloqueio is None
    _closed(r2, "ETHUSDT", "-2", clock())
    r2.guard_cycle()
    assert r2.guard.st.bloqueio == CONSECUTIVE_LOSS_LIMIT


def test_T7_T8_reinicio_depois_do_bloqueio_preserva_e_recusa_entrada(tmp_path):
    r, clock, sim, con, rows = _env(tmp_path)
    for s in ("A", "B", "C"):
        _closed(r, s, "-2", clock())
    r.guard_cycle()
    assert r.guard.st.bloqueio
    r2 = Runner(r.cfg, con, FakePublic(rows, clock), sim, clock=clock, sleep=lambda s: None)
    r2.startup()
    r2.guard_cycle()
    assert r2.guard.st.bloqueio == CONSECUTIVE_LOSS_LIMIT
    n_orders = len(sim.orders)
    assert r2.try_enter(r2.specs[0], _sig(r2)) is None
    assert len(sim.orders) == n_orders and not r2.store.open_positions()
    assert len(r2.store.shadows()) == 1          # a entrada recusada vira operacao-sombra
    painel = r2.store.get("painel_risco")
    assert CONSECUTIVE_LOSS_LIMIT in painel


def test_bloqueio_encerra_posicoes_abertas_e_mantem_protecao_ate_vender(tmp_path):
    r, clock, sim, *_ = _env(tmp_path)
    pos = r.try_enter(r.specs[0], _sig(r))
    assert pos is not None and r.store.position(pos.id).protected
    for s in ("A", "B", "C"):
        _closed(r, s, "-2", clock())
    r.guard_cycle()
    p = r.store.position(pos.id)
    assert p.status == "closed" and p.exit_reason == "bloqueio_diario"
    assert sim.open_orders("ADAUSDT") == []
    # a propria saida forcada e contada pelo disjuntor uma unica vez
    r.guard_cycle()
    assert pos.id in r.guard.st.contados and r.guard.st.contados.count(pos.id) == 1


def test_bloqueio_sem_fechar_mantem_protecao(tmp_path):
    r, clock, sim, *_ = _env(tmp_path, fechar_posicoes_no_bloqueio=False)
    pos = r.try_enter(r.specs[0], _sig(r))
    for s in ("A", "B", "C"):
        _closed(r, s, "-2", clock())
    r.guard_cycle()
    p = r.store.position(pos.id)
    assert p.status == "open" and p.protected and sim.open_orders("ADAUSDT")


def test_T9_virada_do_dia_no_runner_espera_reconciliacao(tmp_path):
    r, clock, *_ = _env(tmp_path)
    for s in ("A", "B", "C"):
        _closed(r, s, "-2", clock())
    r.guard_cycle()
    assert r.guard.st.bloqueio
    clock.t += 86_400_000
    r.update_prices()
    r.store.block("estado_incerto", "teste: corretora nao respondeu")
    real_reconcile = r.executor.reconcile
    r.executor.reconcile = lambda: ["corretora indisponivel"]
    r.guard_cycle()
    assert r.guard.st.bloqueio is None and r.guard.st.recuperacao_pendente
    assert r.try_enter(r.specs[0], _sig(r)) is None
    r.executor.reconcile = real_reconcile
    clock.t += 61_000
    r.update_prices()
    r.guard_cycle()
    assert not r.guard.st.recuperacao_pendente and r.guard.st.perdas_seguidas == 0


def test_T12_execucao_parcial_nao_conta_duas_vezes(tmp_path):
    r, clock, *_ = _env(tmp_path)
    st = r.store
    pid = st.new_position("ADA-D1-CANAL", "ADAUSDT", "paper", {}, D("0.4"), None, D("2.5"))
    st.update_position(pid, status="open", pnl=D("-1"))          # saida parcial: ainda aberta
    r.guard_cycle()
    assert pid not in r.guard.st.contados and r.guard.st.perdas_seguidas == 0
    st.update_position(pid, status="closed", pnl=D("-2"), closed_ms=clock())
    r.guard_cycle()
    r.guard_cycle()
    assert r.guard.st.contados.count(pid) == 1 and r.guard.st.perdas_seguidas == 1


def test_orcamento_diario_reduz_a_posicao_no_runner(tmp_path):
    r, clock, sim, *_ = _env(tmp_path, risco_por_operacao=D("0.02"), perda_diaria_maxima=D("0.02"))
    pos = r.try_enter(r.specs[0], _sig(r))
    assert pos is not None
    p = r.store.position(pos.id)
    # 2% de risco + 10% de folga nao cabe em 2% de limite: a posicao sai menor, nunca maior
    assert D(p.planned_r) * D("1.10") <= D("20") + D("0.01")
    assert any(e["kind"] == "risco_reduzido" for e in r.store.events(limit=50))
    assert any(e["kind"] == "limites_incompativeis" for e in r.store.events(limit=200))


def test_painel_aparece_no_status(tmp_path, capsys):
    from adabot.cli import main
    r, clock, *_ = _env(tmp_path)
    for s in ("A", "B", "C"):
        _closed(r, s, "-2", clock())
    r.guard_cycle()
    cfgp = tmp_path / "c.toml"
    cfgp.write_text(f'[mercado]\nbanco = "{(tmp_path / "db.sqlite").as_posix()}"\nsimbolos=["ADAUSDT"]\n')
    assert main(["--config", str(cfgp), "status"]) == 0
    out = capsys.readouterr().out
    assert "disjuntor diario" in out and "BLOQUEADO: CONSECUTIVE_LOSS_LIMIT" in out and "perdas seguidas 3" in out


def test_pausa_de_pesquisa_atravessa_a_meia_noite():
    g = guard(pausa_ms=6 * 3_600_000)
    t = T0 - 3_600_000 + 86_400_000 - 2 * 3_600_000    # 22:00 UTC
    for i in range(3):
        g.registrar_fechamento(i + 1, t, D("-1"))
    assert g.st.bloqueio
    g.novo_dia_se_preciso(t + 3 * 3_600_000)            # 01:00 do dia seguinte: pausa ainda vale
    assert g.st.bloqueio and g.bloqueado(t + 3 * 3_600_000)
    assert not g.bloqueado(t + 6 * 3_600_000 + 1)
