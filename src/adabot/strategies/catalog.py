"""Catalogo PRE-REGISTRADO de variantes (fixado antes de ver resultados).

Tres horizontes de tendencia, do mais lento (mais evidencia, menos operacoes)
ao mais rapido (menos evidencia, mais operacoes), e duas formas de saida
comparaveis em cada um: alvo fixo (2R e 2,5R, regra original do projeto) e
saida sem alvo (canal ou sinal, a forma usada nos estudos de tendencia).

| codigo      | horizonte tipico | evidencia                                   |
|-------------|------------------|---------------------------------------------|
| D1-*        | semanas          | moderada/forte (rompimento diario; TSMOM)   |
| H4-*        | 2 a 5 dias       | fraca/moderada (mesma ideia, mais rapida)   |
| H1-*        | 1 a 2 dias       | fraca; custo pesa muito (experimental)      |

Os numeros sao explicados no README, secao "Parametros".
"""
from __future__ import annotations

from ..decimals import D
from .spec import VariantSpec

# Pares extras sugeridos para diversificar (mais operacoes, mesma regra).
# Desligados por padrao: o par principal do projeto e ADAUSDT.
PARES_SUGERIDOS = ("ADAUSDT", "BTCUSDT", "ETHUSDT", "SOLUSDT", "XRPUSDT", "BNBUSDT")


def _short(symbol: str) -> str:
    return symbol.replace("USDT", "")


def variantes_padrao(simbolo: str = "ADAUSDT") -> list[VariantSpec]:
    s = _short(simbolo)
    v = []
    # --- Diario (D1): rompimento de 20 dias, stop na minima de 10 dias (Donchian / "Turtles").
    d1 = VariantSpec(nome=f"{s}-D1-2R", simbolo=simbolo, intervalo="1d", entrada_n=20, stop_n=10,
                     saida="alvo", alvo_r=D("2"), saida_n=10,
                     evidencia="rompimento de faixa diario (Gerritsen 2020; Deprez e Fromel 2024)")
    v += [d1, d1.com(nome=f"{s}-D1-2.5R", alvo_r=D("2.5")),
          d1.com(nome=f"{s}-D1-CANAL", saida="canal")]
    # --- Diario (D1): momentum no tempo de 28 dias (Liu e Tsyvinski 2021; Moskowitz et al. 2012).
    v.append(VariantSpec(nome=f"{s}-D1-TSMOM", simbolo=simbolo, intervalo="1d", tipo="momentum",
                         entrada_n=28, stop="atr", atr_n=20, atr_mult=D("2"), saida="sinal",
                         evidencia="momentum no tempo 1-4 semanas em cripto (Liu e Tsyvinski 2021)"))
    # --- 4 horas (H4): rompimento de 20 candles (~3,3 dias) a favor da tendencia de 28 dias.
    h4 = VariantSpec(nome=f"{s}-H4-2R", simbolo=simbolo, intervalo="4h", entrada_n=20, stop_n=5,
                     saida="alvo", alvo_r=D("2"), saida_n=10, filtro_regime_dias=28,
                     evidencia="estrategia B do projeto + filtro de tendencia de 28 dias")
    v += [h4, h4.com(nome=f"{s}-H4-2.5R", alvo_r=D("2.5")),
          h4.com(nome=f"{s}-H4-CANAL", saida="canal", stop_n=10)]
    # --- 1 hora (H1): rompimento de 48 candles (2 dias) a favor da tendencia; experimental.
    h1 = VariantSpec(nome=f"{s}-H1-CANAL", simbolo=simbolo, intervalo="1h", entrada_n=48, stop_n=24,
                     saida="canal", saida_n=24, filtro_regime_dias=28,
                     evidencia="fraca: tendencia rapida; custos decidem (Bysik e Slepaczuk 2026)")
    v += [h1, h1.com(nome=f"{s}-H1-2R", saida="alvo", alvo_r=D("2"))]
    return v


def variantes_hipotese(simbolo: str = "ADAUSDT") -> list[VariantSpec]:
    """Hipoteses PRE-REGISTRADAS depois do catalogo original, para teste so com dados futuros (paper).

    17/12/2026 (paper 2, docs/paper/PAPER_TSMOM_2_5R.md): entrada e stop iguais ao D1-TSMOM, mas a
    saida e um alvo fixo de 2,5R liquido (OCO), sem saida por sinal. Nao foi avaliada no historico
    antes de ser registrada; o historico de desenvolvimento e a reserva ja foram usados.
    """
    s = _short(simbolo)
    base = next(v for v in variantes_padrao(simbolo) if v.nome == f"{s}-D1-TSMOM")
    vol = VariantSpec(nome=f"{s}-H4-VOL-4R", simbolo=simbolo, intervalo="4h", tipo="volume",
                      vol_mult=D("3"), vol_dias=30, ret_desvios=D("1"),
                      stop="atr", atr_n=14, atr_mult=D("2"), atr_fonte="proprio",
                      saida="alvo", alvo_r=D("4"), filtro_regime_dias=28, prazo_max_candles=30,
                      evidencia="hipotese 18/12/2026 (paper 4): volume anormal de 4h, swing ate 5 dias "
                                "(docs/pesquisa/BUSCA_RODADA4_SWING.md; Gervais et al. 2001)")
    return [base.com(nome=f"{s}-D1-TSMOM-2.5R", saida="alvo", alvo_r=D("2.5"),
                     evidencia="hipotese 17/12/2026: entrada TSMOM + alvo fixo 2,5R (estudo de saidas)"), vol]


def catalogo(simbolos=("ADAUSDT",)) -> dict[str, VariantSpec]:
    out: dict[str, VariantSpec] = {}
    for sym in simbolos:
        for spec in variantes_padrao(sym) + variantes_hipotese(sym):
            out[spec.nome] = spec
    return out
