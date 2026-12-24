"""Descricao de uma variante de estrategia.

Uma variante = (ativo, tempo grafico, regra de entrada, stop inicial, forma de saida, filtros).
Os campos sao explicados em linguagem simples no README, secao "Parametros".
"""
from __future__ import annotations

from dataclasses import dataclass, replace
from decimal import Decimal

from ..decimals import D

TIPOS = ("rompimento", "momentum", "volume")
SAIDAS = ("alvo", "canal", "sinal")
STOPS = ("minima", "atr")
INTERVALOS = ("1h", "4h", "1d")


@dataclass(frozen=True)
class VariantSpec:
    nome: str
    simbolo: str = "ADAUSDT"
    intervalo: str = "4h"
    tipo: str = "rompimento"          # rompimento (canal de Donchian) | momentum (retorno de N dias) | volume
    entrada_n: int = 20               # rompimento: maxima dos N candles anteriores; momentum: N dias
    stop: str = "minima"              # minima: 1 tick abaixo da menor minima de stop_n candles; atr: atr_mult x ATR
    stop_n: int = 5
    atr_n: int = 20
    atr_mult: Decimal = D("2")
    atr_fonte: str = "diario"         # diario: ATR de candles diarios | proprio: ATR do tempo grafico da variante
    saida: str = "alvo"               # alvo (OCO com alvo kR) | canal (stop que sobe com a minima de saida_n) | sinal
    alvo_r: Decimal = D("2")
    saida_n: int = 10
    filtro_regime_dias: int = 0       # 0 = desligado; 28 = so compra se o retorno de 28 dias > 0
    prazo_max_candles: int = 0        # 0 = sem prazo; N = vende a mercado na abertura depois de N candles na posicao
    vol_mult: Decimal = D("3")        # volume: candle com volume > vol_mult x mediana do mesmo horario
    vol_dias: int = 30                # volume: dias usados na mediana do mesmo horario e no desvio dos retornos
    ret_desvios: Decimal = D("1")     # volume: alta do candle > ret_desvios x desvio-padrao dos retornos
    piso_custo: Decimal = D("0.30")   # custo maximo como fracao do 1R
    habilitada: bool = True
    evidencia: str = ""               # texto curto para relatorios

    def __post_init__(self):
        if self.tipo not in TIPOS:
            raise ValueError(f"{self.nome}: tipo invalido {self.tipo}")
        if self.saida not in SAIDAS:
            raise ValueError(f"{self.nome}: saida invalida {self.saida}")
        if self.stop not in STOPS:
            raise ValueError(f"{self.nome}: stop invalido {self.stop}")
        if self.intervalo not in INTERVALOS:
            raise ValueError(f"{self.nome}: intervalo invalido {self.intervalo}")
        if self.tipo == "volume" and self.intervalo not in ("1h", "4h"):
            raise ValueError(f"{self.nome}: volume usa candles de 1h ou 4h")
        if self.atr_fonte not in ("diario", "proprio"):
            raise ValueError(f"{self.nome}: atr_fonte invalida {self.atr_fonte}")
        if self.prazo_max_candles < 0:
            raise ValueError(f"{self.nome}: prazo_max_candles deve ser >= 0")
        if self.tipo == "momentum" and self.intervalo != "1d":
            raise ValueError(f"{self.nome}: momentum usa candles diarios (1d)")
        if self.saida == "sinal" and self.tipo != "momentum":
            raise ValueError(f"{self.nome}: saida por sinal so existe para momentum")
        if self.saida == "alvo" and D(self.alvo_r) <= 0:
            raise ValueError(f"{self.nome}: alvo_r deve ser positivo")
        for campo in ("entrada_n", "stop_n", "atr_n", "saida_n"):
            if getattr(self, campo) < 1:
                raise ValueError(f"{self.nome}: {campo} deve ser >= 1")

    @property
    def alvos(self) -> tuple[Decimal, ...]:
        return (D(self.alvo_r),) if self.saida == "alvo" else ()

    @property
    def historico_necessario(self) -> int:
        """Quantos candles fechados do proprio intervalo a regra precisa."""
        base = max(self.entrada_n, self.stop_n, self.saida_n, self.atr_n) + 2
        if self.tipo == "volume":
            por_dia = {"1h": 24, "4h": 6}[self.intervalo]
            base = max(base, self.vol_dias * por_dia + 2)
        return base

    def com(self, **kw) -> "VariantSpec":
        return replace(self, **kw)

    def descricao(self) -> str:
        if self.tipo == "rompimento":
            e = f"fecha acima da maxima dos {self.entrada_n} candles de {self.intervalo} anteriores"
        elif self.tipo == "volume":
            e = (f"candle de {self.intervalo} sobe mais de {D(self.ret_desvios).normalize():f} desvio(s) com volume > "
                 f"{D(self.vol_mult).normalize():f}x a mediana do mesmo horario em {self.vol_dias} dias")
        else:
            e = f"retorno de {self.entrada_n} dias passa de <=0 para >0"
        s = (f"stop 1 tick abaixo da minima dos {self.stop_n} candles anteriores"
             if self.stop == "minima" else f"stop {self.atr_mult} x ATR de {self.atr_n} "
             f"{'dias' if self.atr_fonte == 'diario' else 'candles de ' + self.intervalo} abaixo")
        x = {"alvo": f"alvo liquido {D(self.alvo_r).normalize():f}R (OCO)",
             "canal": f"stop sobe com a minima dos ultimos {self.saida_n} candles (sem alvo)",
             "sinal": f"sai quando o retorno de {self.entrada_n} dias fica <= 0"}[self.saida]
        r = (f"; so compra com retorno de {self.filtro_regime_dias} dias > 0"
             if self.filtro_regime_dias else "")
        pz = f"; vende apos {self.prazo_max_candles} candles" if self.prazo_max_candles else ""
        return f"{self.simbolo} {self.intervalo}: {e}; {s}; {x}{r}{pz}"
