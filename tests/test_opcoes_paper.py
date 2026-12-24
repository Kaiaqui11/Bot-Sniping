from decimal import Decimal as D

import pytest

from opcoes_paper.deribit import Deribit, ErroDeribit
from opcoes_paper.robo import DIA, HORA, IMPRESSAO, SEMANA, Robo, premio_modelo, ultima_sexta_08h

SEXTA = 1798185600000  # 2026-12-25 08:00 UTC


class Falsa:
    def __init__(self, t):
        self.t, self.preco = t, {"BTC": D(48100), "ETH": D(1560)}
        self.entregas, self.erro, self.bid = {}, False, D("0.98")

    def agora_ms(self):
        return self.t

    def indice(self, m):
        if self.erro:
            raise ErroDeribit("fora do ar")
        return self.preco[m]

    def opcoes(self, m, venc):
        ks = (47000, 48000, 49000) if m == "BTC" else (1550, 1570, 1600)
        return {D(k): {"C": f"{m}-{venc}-{k}-C", "P": f"{m}-{venc}-{k}-P"} for k in ks}

    def livro(self, nome):
        justo = D(1000) if nome.startswith("BTC") else D(40)
        return dict(best_bid_price=justo * self.bid, best_bid_amount=D(5), best_ask_price=justo * D("1.02"),
                    best_ask_amount=D(5), mark_price=justo, bid_iv=D(55))

    def dvol_fechamento(self, m, dia):
        assert dia == ultima_sexta_08h(self.t) - 8 * HORA - DIA     # candle de quinta, ja fechado
        return D(63)

    def entrega(self, m, dia):
        return self.entregas.get((m, dia))


@pytest.fixture
def cen(tmp_path):
    api = Falsa(SEXTA - HORA)
    return api, Robo(api, tmp_path / "o.sqlite"), tmp_path / "o.sqlite"


def test_regras_congeladas():
    assert IMPRESSAO == "9b504fd1d8ddebcb"


def test_calendario():
    assert ultima_sexta_08h(SEXTA) == SEXTA
    assert ultima_sexta_08h(SEXTA - 1) == SEXTA - SEMANA
    assert ultima_sexta_08h(SEXTA + SEMANA - 1) == SEXTA


def test_ciclo_completo_sem_duplicar(cen):
    api, r, banco = cen
    r.ciclo()
    assert r.ops() == []                                    # antes da hora nao vende
    api.t = SEXTA + 60_000
    r.ciclo()
    r.ciclo()
    r = Robo(api, banco)                                    # reinicio com posicao aberta
    r.ciclo()
    b, e = r.ops("aberta")
    assert (b["strike"], e["strike"]) == ("48000", "1550")  # empate 1550/1570 -> menor
    q = D(100) / D(48100)
    assert D(b["qtd"]) == q
    assert D(b["premio"]) == 1960 * q
    assert D(b["taxa_entrada"]) == 2 * D("0.0003") * 48100 * q
    # vence com o servidor desligado; a entrega de ETH atrasa e segura a entrada nova
    api.t = SEXTA + SEMANA + 60_000
    api.entregas = {("BTC", "2027-01-01"): D(50000)}
    r.ciclo()
    assert [o["moeda"] for o in r.ops("aberta")] == ["ETH"]
    api.entregas["ETH", "2027-01-01"] = D(1550)
    r.ciclo()
    b, e = r.ops("liquidada")
    assert D(b["pago"]) == 2000 * q and D(b["taxa_entrega"]) == D("0.00015") * 50000 * q
    esperado = (1960 - 2 * D("0.0003") * 48100 - 2000 - D("0.00015") * 50000) * q
    assert abs(D(b["resultado"]) - esperado) < D("1e-20")   # arredondamento da 28a casa
    assert D(e["pago"]) == 0 and D(e["taxa_entrega"]) == 0
    novas = r.ops("aberta")
    assert len(novas) == 2 and all(D(o["patrimonio_base"]) == r.caixa() != 1000 for o in novas)
    assert banco.with_suffix(".copia.sqlite").exists()
    assert "Premio medio recebido" in r.status()


def test_resultado_modelo_igual_ao_backtest(cen):
    from math import erf, sqrt
    api, r, _ = cen
    r.ciclo()
    api.t = SEXTA
    r.ciclo()
    api.t += SEMANA
    api.entregas = {("BTC", "2027-01-01"): D(46000), ("ETH", "2027-01-01"): D(1500)}
    r.ciclo()
    S, ST = 48100, 46000
    N = lambda x: 0.5 * (1 + erf(x / sqrt(2)))
    s = (0.63 - 0.01) * sqrt(7 / 365)
    prem = 2 * S * (N(s / 2) - N(-s / 2))
    esperado = 1000 * 0.10 * (prem - abs(ST - S) - (min(0.0003 * S, 0.125 * prem / 2) * 2 + 0.00015 * S * 2)) / S
    assert float(r.ops("liquidada")[0]["resultado_modelo"]) == pytest.approx(esperado, rel=1e-9)
    assert float(premio_modelo(D(63))) == pytest.approx(prem / S)


def test_livro_ruim_espera_e_janela_fecha(cen):
    api, r, _ = cen
    r.ciclo()
    api.t, api.bid = SEXTA + 1, D("0.5")
    r.ciclo()
    api.erro = True
    r.ciclo()
    assert r.ops() == []
    api.erro, api.bid, api.t = False, D("0.98"), SEXTA + 4 * HORA
    r.ciclo()
    r.ciclo()
    assert r.ops() == []
    assert r.con.execute("SELECT COUNT(*) FROM eventos WHERE tipo='semana_perdida'").fetchone()[0] == 1


def test_pausa_impede_entrada_mas_liquida(cen):
    api, r, _ = cen
    api.t = SEXTA
    r.ciclo()
    r.grava("pausado", 1)
    api.t += SEMANA
    api.entregas = {(m, "2027-01-01"): api.preco[m] for m in ("BTC", "ETH")}
    r.ciclo()
    assert len(r.ops("liquidada")) == 2 and r.ops("aberta") == []


def test_marcacao_a_mercado(cen):
    api, r, _ = cen
    api.t = SEXTA
    r.ciclo()
    r.ciclo()
    linhas = r.con.execute("SELECT patrimonio FROM marcacoes").fetchall()
    assert len(linhas) == 1                                 # no maximo uma a cada 15 minutos
    aberto = sum(D(o["premio"]) - D(o["taxa_entrada"]) - 2 * D(j) * D(o["qtd"])
                 for o, j in zip(r.ops(), (1000, 40)))
    assert D(linhas[0]["patrimonio"]) == 1000 + aberto


def test_entrega_antiga_pagina_a_api():
    dias = [f"2026-{m:02d}-{d:02d}" for m in range(12, 0, -1) for d in range(28, 0, -1)]

    class S:
        def get(self, url, params, timeout):
            d = [{"date": x, "delivery_price": D(i)} for i, x in enumerate(dias)]
            o = params["offset"]
            return type("R", (), {"json": lambda _, **k: {"result": {"data": d[o:o + 100]}}})()
    assert Deribit(sessao=S()).entrega("BTC", dias[250]) == 250
    assert Deribit(sessao=S()).entrega("BTC", "2025-01-01") is None
