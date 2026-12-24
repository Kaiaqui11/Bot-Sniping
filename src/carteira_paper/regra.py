"""Regra EWMAC-rapida-8/32d-6p, igual a research/referencias/estrategias.py (rodada 4), em aritmetica decimal.

Uma vez por dia, com os fechamentos diarios (00:00 UTC), diz que fracao do patrimonio deve estar em cada moeda.
REGRA CONGELADA: mudar qualquer valor de REGRAS muda a impressao e reinicia o teste.
"""
from __future__ import annotations

import hashlib
import json
from decimal import Decimal as D

REGRAS = {
    "regra": "EWMAC-rapida-8/32d-6p",
    "pares": ["ADAUSDT", "BTCUSDT", "ETHUSDT", "SOLUSDT", "XRPUSDT", "BNBUSDT"],
    "patrimonio_inicial": "1000",       # USDT ficticios
    "media_rapida_dias": 8,
    "media_lenta_dias": 32,
    "escala": "5.3",                    # fator do Carver para 8/32: previsao media perto de 10
    "previsao_maxima": "20",
    "alvo_oscilacao_anual": "0.25",
    "janela_oscilacao_dias": 25,
    "diversificacao": "raiz(6)/2",
    "soma_maxima": "1",                 # sem alavancagem
    "faixa_sem_ajuste": "0.01",         # so negocia se o peso estiver a mais de 1% do patrimonio do alvo
    "taxa": "0.00075",                  # por lado, paga em BNB
    "preco": "livro de ofertas real (compra na venda, venda na compra)",
    "queda_que_bloqueia_compras": "0.25",   # seguranca; nunca atingida no historico (pior: 22%)
    "exposicao_cesta_referencia": "0.19",   # exposicao media da regra em 2021-2026
}
IMPRESSAO = hashlib.sha256(json.dumps(REGRAS, sort_keys=True).encode()).hexdigest()[:16]

PARES = REGRAS["pares"]
N_CANDLES = 400     # a media de 32 dias esquece o inicio: o peso do 1o candle fica abaixo de 1e-10
_ANO = D(365).sqrt()


def media_exp(x: list[D], n: int) -> D:
    a = D(2) / (n + 1)
    m = x[0]
    for v in x[1:]:
        m = a * v + (1 - a) * m
    return m


def oscilacao_diaria(fech: list[D]) -> D:
    """Desvio-padrao (populacional) dos ultimos 25 retornos diarios."""
    n = REGRAS["janela_oscilacao_dias"]
    u = fech[-n - 1:]
    r = [b / a - 1 for a, b in zip(u, u[1:])]
    m = sum(r) / n
    return (sum((v - m) ** 2 for v in r) / n).sqrt()


def previsao(fech: list[D]) -> D:
    """0 = fora; 10 = posicao normal; 20 = o dobro (teto). Nunca negativa: Spot nao vende a descoberto."""
    s = oscilacao_diaria(fech)
    if s == 0:
        return D(0)
    dif = media_exp(fech, REGRAS["media_rapida_dias"]) - media_exp(fech, REGRAS["media_lenta_dias"])
    f = dif / (fech[-1] * s) * D(REGRAS["escala"])
    return min(max(f, D(0)), D(REGRAS["previsao_maxima"]))


def pesos(fechamentos: dict[str, list[D]]) -> dict[str, D]:
    n = D(len(fechamentos))
    w = {}
    for par, f in fechamentos.items():
        p = previsao(f)
        w[par] = D(0) if p == 0 else (p / 10 * D(REGRAS["alvo_oscilacao_anual"])
                                      / (oscilacao_diaria(f) * _ANO) / n * n.sqrt() / 2)
    soma = sum(w.values())
    teto = D(REGRAS["soma_maxima"])
    return {k: v * teto / soma for k, v in w.items()} if soma > teto else w
