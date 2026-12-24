import json
from decimal import Decimal as D
from pathlib import Path

import pytest

from adabot.market_rules import parse_symbol_rules
from carteira_paper import robo
from carteira_paper.regra import IMPRESSAO, N_CANDLES, PARES, pesos, previsao
from carteira_paper.robo import DIA, HORA, DadosIndisponiveis, Mercado, Robo, preco_medio

INFO = json.loads((Path(__file__).parent / "fixtures/exchangeinfo_6PARES_20261224.json").read_text())
DIA0 = 1798156800000   # 2026-12-25 00:00 UTC
PRECO = {"ADAUSDT": D("0.35"), "BTCUSDT": D(48000), "ETHUSDT": D(1600), "SOLUSDT": D(70), "XRPUSDT": D("0.9"),
         "BNBUSDT": D(500)}


def serie(p, tendencia):
    """400 fechamentos terminando no preco atual; sobe ou cai 1% ao dia, com um vaivem para haver oscilacao."""
    x = [D(1)]
    for i in range(N_CANDLES - 1):
        x.append(x[-1] * (1 + D(tendencia) / 100 + (D("0.03") if i % 2 else D("-0.03"))))
    return [v * PRECO[p] / x[-1] for v in x]


class Falsa:
    def __init__(self, t):
        self.t, self.preco, self.tend = t, dict(PRECO), {p: 1 for p in PARES}
        self.erro, self.info, self.fundo = False, json.loads(json.dumps(INFO)), D("1e9")

    def agora_ms(self):
        return self.t

    def fechamentos(self, p, dia):
        assert dia == self.t // DIA * DIA                   # so candles ja fechados
        return serie(p, self.tend[p])

    def livro(self, p):
        if self.erro:
            raise DadosIndisponiveis("fora do ar")
        m = self.preco[p]
        return {"bids": [(m * D("0.9999"), self.fundo)], "asks": [(m * D("1.0001"), self.fundo)]}

    def regras(self, p):
        return parse_symbol_rules(self.info, p)


@pytest.fixture
def cen(tmp_path):
    api = Falsa(DIA0 - 9 * HORA)
    r = Robo(api, tmp_path / "c.sqlite")
    r.ciclo()
    return api, r, tmp_path / "c.sqlite"


def executadas(r):
    return r.con.execute("SELECT * FROM ordens WHERE status='executada' ORDER BY id").fetchall()


def test_regras_congeladas():
    assert IMPRESSAO == "af57956e942100c9"


def test_regra_igual_ao_backtest_da_rodada_4():
    np = pytest.importorskip("numpy")
    import sys
    sys.path.insert(0, str(Path(__file__).parents[1] / "research/referencias"))
    import estrategias as e
    rng = np.random.default_rng(1)
    c = 100 * np.exp(np.cumsum(rng.normal(0.0002, 0.005, (500 * 24, 6)), axis=0))
    d = type("D", (), dict(c=c, T=len(c), K=6))()
    W = e.ewmac(d, None, [8], [32], [5.3], mask=np.ones(6, bool))
    tetos = 0
    for dia in range(400, 500, 9):
        f = {p: [D(repr(float(x))) for x in c[23:dia * 24:24, k]][-N_CANDLES:] for k, p in enumerate(PARES)}
        w = pesos(f)
        assert [float(w[p]) for p in PARES] == pytest.approx(list(W[dia * 24 - 1]), abs=1e-9)
        tetos += sum(w.values()) > D("0.999")
    assert 0 < tetos < 12                                   # dias com e sem o teto de 100% em cripto


def test_previsao_tem_piso_e_teto():
    assert previsao(serie("BTCUSDT", -1)) == 0
    assert previsao(serie("BTCUSDT", 5)) == 20
    assert previsao([D(5)] * 400) == 0


def test_so_decide_no_primeiro_fechamento_apos_o_inicio(cen):
    api, r, _ = cen
    assert executadas(r) == [] and r.posicoes() == {p: 0 for p in PARES}
    api.t = DIA0 + 1000                                     # candle talvez ainda nao consolidado
    r.ciclo()
    assert executadas(r) == []
    api.t = DIA0 + 6000
    r.ciclo()
    assert len(executadas(r)) == 6
    d = r.con.execute("SELECT alvos FROM decisoes").fetchone()
    for p, w in json.loads(d["alvos"]).items():
        assert abs(r.posicoes()[p] * PRECO[p] / 1000 - D(w)) < D("0.002")


def test_contas_fecham_e_reinicio_nao_duplica(cen):
    api, r, banco = cen
    api.t = DIA0 + 6000
    r.ciclo()
    caixa = 1000 - sum(D(o["valor"]) * (1 + D("0.00075")) for o in executadas(r))
    assert abs(r.caixa() - caixa) < D("1e-20") and r.caixa() >= 0
    antes = (r.posicoes(), r.caixa())
    r = Robo(api, banco)                                    # reinicio no mesmo minuto
    r.ciclo()
    assert (r.posicoes(), r.caixa()) == antes and len(executadas(r)) == 6
    assert D("0.00084") < r.custo_por_lado() < D("0.00086")
    assert banco.with_suffix(".copia.sqlite").exists()


def test_queda_no_meio_da_decisao_nao_deixa_carteira_pela_metade(cen, monkeypatch):
    api, r, banco = cen
    api.t = DIA0 + 6000
    monkeypatch.setattr(robo.Robo, "referencias", lambda *a: 1 / 0)
    with pytest.raises(ZeroDivisionError):
        r.ciclo()
    monkeypatch.undo()
    r = Robo(api, banco)
    assert r.posicoes() == {p: 0 for p in PARES} and r.caixa() == 1000
    r.ciclo()
    assert len(executadas(r)) == 6


def test_sai_quando_a_tendencia_acaba_e_vende_antes_de_comprar(cen):
    api, r, _ = cen
    api.t = DIA0 + 6000
    r.ciclo()
    api.tend["BTCUSDT"] = -1
    api.t += DIA
    r.ciclo()
    assert r.posicoes()["BTCUSDT"] == 0
    novas = [o["lado"] for o in executadas(r)[6:]]
    assert novas == sorted(novas, reverse=True)             # venda ... compra


def test_dentro_da_faixa_nao_negocia(cen):
    api, r, _ = cen
    api.t = DIA0 + 6000
    r.ciclo()
    api.t += DIA
    r.ciclo()
    assert len(executadas(r)) == 6
    assert r.con.execute("SELECT COUNT(*) FROM decisoes").fetchone()[0] == 2


def test_pc_desligado_decide_uma_vez_ao_voltar(cen):
    api, r, _ = cen
    api.t = DIA0 + 3 * DIA + 7 * HORA
    r.ciclo()
    r.ciclo()
    ds = r.con.execute("SELECT dia_ms FROM decisoes").fetchall()
    assert [x["dia_ms"] for x in ds] == [DIA0 + 3 * DIA]


def test_sem_dados_espera_e_tenta_de_novo(cen):
    api, r, _ = cen
    api.t, api.erro = DIA0 + 6000, True
    with pytest.raises(DadosIndisponiveis):
        r.ciclo()
    assert executadas(r) == []
    api.erro = False
    r.ciclo()
    assert len(executadas(r)) == 6


def test_residuo_abaixo_do_minimo_fica_sem_ordem(cen):
    api, r, _ = cen
    with r.con:
        r.con.execute("INSERT INTO posicoes VALUES('ADAUSDT','10')")   # 3,50 USDT
    api.tend = {p: -1 for p in PARES}
    api.t = DIA0 + 6000
    r.ciclo()
    assert r.con.execute("SELECT COUNT(*) FROM ordens").fetchone()[0] == 0
    assert r.posicoes()["ADAUSDT"] == 10


def test_par_suspenso_nao_negocia_os_outros_sim(cen):
    api, r, _ = cen
    api.info["symbols"][3]["status"] = "BREAK"
    api.t = DIA0 + 6000
    r.ciclo()
    assert len(executadas(r)) == 5 and r.posicoes()["SOLUSDT"] == 0


def test_pausa_so_impede_compras(cen):
    api, r, _ = cen
    api.t = DIA0 + 6000
    r.ciclo()
    r.grava("pausado", 1)
    api.tend = {p: -1 for p in PARES}
    api.t += DIA
    r.ciclo()
    assert all(q == 0 for q in r.posicoes().values())
    api.tend = {p: 1 for p in PARES}
    api.t += DIA
    r.ciclo()
    assert all(q == 0 for q in r.posicoes().values())


def test_zerar_vende_tudo_uma_vez(cen):
    api, r, _ = cen
    api.t = DIA0 + 6000
    r.ciclo()
    r.grava("zerar", 1)
    r.ciclo()
    n = len(executadas(r))
    r.ciclo()
    assert n == len(executadas(r)) == 12 and all(q == 0 for q in r.posicoes().values())
    assert r.meta("pausado") == "1"


def test_limite_de_queda_bloqueia_compras(cen):
    api, r, _ = cen
    api.t = DIA0 + 6000
    r.ciclo()
    api.preco = {p: v * D("0.4") for p, v in PRECO.items()}
    api.t += HORA
    r.ciclo()
    assert r.meta("bloqueado") == "1"
    n = len([o for o in executadas(r) if o["lado"] == "compra"])
    api.t += DIA
    r.ciclo()
    assert n == len([o for o in executadas(r) if o["lado"] == "compra"])


def test_referencias_e_marcacao_por_hora(cen):
    api, r, _ = cen
    api.t = DIA0 + 6000
    r.ciclo()
    api.preco = {p: v / 2 for p, v in PRECO.items()}
    api.t += HORA
    r.ciclo()
    r.ciclo()
    ms = r.con.execute("SELECT * FROM marcacoes ORDER BY t_ms").fetchall()
    assert len(ms) == 2
    assert abs(D(ms[1]["comprar_e_manter"]) - 500) < D("1e-9")
    assert abs(D(ms[1]["cesta_fixa"]) - 905) < D("1e-9")     # 19% x -50% = -9,5%
    assert "Comprar e manter" in r.status()


def test_preco_medio_consome_o_livro():
    l = [(D(10), D(1)), (D(12), D(5))]
    assert preco_medio(l, D(2)) == 11
    with pytest.raises(DadosIndisponiveis):
        preco_medio(l, D(7))


def test_mercado_recusa_candles_com_buraco():
    class C:
        falta = 0

        def klines(self, par, inter, start_ms, end_ms, limit):
            assert end_ms == DIA0 - 1 and inter == "1d"
            return [[t, "1", "1", "1", "2"] for t in range(start_ms, end_ms, DIA)][self.falta:]
    c = C()
    assert Mercado(c).fechamentos("BTCUSDT", DIA0) == [2] * N_CANDLES
    c.falta = 1
    with pytest.raises(DadosIndisponiveis):
        Mercado(c).fechamentos("BTCUSDT", DIA0)
