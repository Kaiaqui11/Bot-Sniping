"""Leitura da configuracao (TOML). Sem segredos aqui: chaves ficam em variaveis de ambiente."""
from __future__ import annotations

import tomllib
from dataclasses import dataclass, field
from decimal import Decimal
from pathlib import Path

from .decimals import D
from .risk import CostModel


@dataclass
class Config:
    simbolo: str = "ADAUSDT"
    base_url: str = "https://api.binance.com"
    banco: str = "data/adabot.sqlite"
    fuso_relatorios: str = "America/Sao_Paulo"
    modo: str = "paper"            # backtest | paper | live  (live exige ativacao explicita, etapa futura)
    patrimonio_inicial: Decimal = D("1000")
    risco_por_operacao: Decimal = D("0.0025")
    exposicao_maxima: Decimal = D("1")
    alvos_r: tuple = (D("2"), D("2.5"))
    reserva_final: Decimal = D("0.2")
    custos: CostModel = field(default_factory=CostModel)


def load(path: str | Path | None) -> Config:
    cfg = Config()
    if not path:
        return cfg
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(f"arquivo de configuracao nao encontrado: {p}")
    with open(p, "rb") as f:
        t = tomllib.load(f)
    m = t.get("mercado", {})
    cfg.simbolo = m.get("simbolo", cfg.simbolo).upper()
    cfg.base_url = m.get("base_url", cfg.base_url)
    cfg.banco = m.get("banco", cfg.banco)
    cfg.fuso_relatorios = m.get("fuso_relatorios", cfg.fuso_relatorios)
    cfg.modo = t.get("modo", {}).get("modo", cfg.modo)
    if cfg.modo == "live":
        raise ValueError("modo live ainda nao implementado nesta etapa; use paper ou backtest")
    r = t.get("risco", {})
    cfg.patrimonio_inicial = D(str(r.get("patrimonio_inicial", cfg.patrimonio_inicial)))
    cfg.risco_por_operacao = D(str(r.get("risco_por_operacao", cfg.risco_por_operacao)))
    cfg.exposicao_maxima = D(str(r.get("exposicao_maxima", cfg.exposicao_maxima)))
    cfg.alvos_r = tuple(D(str(x)) for x in r.get("alvos_r", cfg.alvos_r))
    c = t.get("custos", {})
    d = CostModel()
    cfg.custos = CostModel(
        taker_fee=D(str(c.get("taxa_taker", d.taker_fee))),
        maker_fee=D(str(c.get("taxa_maker", d.maker_fee))),
        half_spread=D(str(c.get("meio_spread", d.half_spread))),
        entry_slippage=D(str(c.get("deslizamento_entrada", d.entry_slippage))),
        stop_slippage=D(str(c.get("deslizamento_stop", d.stop_slippage))),
    )
    cfg.reserva_final = D(str(t.get("backtest", {}).get("reserva_final", cfg.reserva_final)))
    return cfg
