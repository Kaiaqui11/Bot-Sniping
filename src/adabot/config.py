"""Leitura da configuracao (TOML). Sem segredos aqui: chaves ficam em variaveis de ambiente."""
from __future__ import annotations

import hashlib
import json
import tomllib
from dataclasses import dataclass, field
from decimal import Decimal
from pathlib import Path

from .decimals import D
from .risk import CostModel
from .strategies.catalog import PARES_SUGERIDOS, catalogo
from .strategies.spec import VariantSpec

MODOS = ("backtest", "paper", "testnet", "live")
ACOES_EMERGENCIA = ("vender_a_mercado", "manter_e_alertar")
LIVE_OBRIGATORIOS = ("capital_bot", "risco_por_operacao", "exposicao_maxima", "risco_aberto_maximo",
                     "perda_diaria_maxima", "queda_maxima", "acao_emergencia", "variantes")

# Variantes ligadas por padrao no paper: so o horizonte diario (D1), em todos os pares configurados.
# Auditoria de 17/12/2026 (docs/auditoria/STATISTICAL_VALIDATION.md): nas 11 moedas escolhidas como
# em jan/2021, as familias H4-2R e H4-CANAL tiveram expectativa ~0R depois dos custos, e a carteira
# com elas perdeu dinheiro; ETH-H4-2.5R falhou na reserva final. Para voltar ao padrao antigo, liste
# as variantes em [estrategia] variantes.
PAPER_PADRAO_SUFIXOS = ("-D1-CANAL", "-D1-TSMOM")


@dataclass
class LiveLimits:
    capital_bot: Decimal
    risco_por_operacao: Decimal
    exposicao_maxima: Decimal
    risco_aberto_maximo: Decimal
    perda_diaria_maxima: Decimal
    queda_maxima: Decimal
    acao_emergencia: str
    variantes: tuple[str, ...]


@dataclass
class Config:
    modo: str = "paper"
    simbolos: tuple[str, ...] = PARES_SUGERIDOS
    base_url: str = "https://api.binance.com"
    banco: str = "data/adabot.sqlite"
    fuso_relatorios: str = "America/Sao_Paulo"
    patrimonio_inicial: Decimal = D("1000")
    risco_por_operacao: Decimal = D("0.0025")
    exposicao_maxima: Decimal = D("1")
    risco_aberto_maximo: Decimal = D("0.01")
    max_posicoes: int = 6
    variantes_ativas: tuple[str, ...] = ()
    reserva_final: Decimal = D("0.2")
    blocos: int = 4
    refinar_com: str = "5m"
    custos: CostModel = field(default_factory=CostModel)
    tipo_stop: str = "STOP_LOSS_LIMIT"
    folga_stop_limite: Decimal = D("0.01")
    tentativas_protecao: int = 3
    acao_emergencia: str = "vender_a_mercado"
    intervalo_loop_s: int = 15
    prefixo: str = "ab1"
    atraso_max_dados_s: int = 300
    max_desvio_relogio_ms: int = 1000
    heartbeat_s: int = 300
    log_arquivo: str = "logs/adabot.log"
    log_max_mb: int = 10
    log_copias: int = 10
    live: LiveLimits | None = None
    live_bruto: dict = field(default_factory=dict)
    origem: str = "padrao"

    def catalogo(self) -> dict[str, VariantSpec]:
        return catalogo(self.simbolos)

    def variantes_para_rodar(self) -> list[VariantSpec]:
        cat = self.catalogo()
        nomes = self.live.variantes if (self.modo == "live" and self.live) else self.variantes_ativas
        if not nomes:
            nomes = tuple(n for n in cat if n.endswith(PAPER_PADRAO_SUFIXOS))
        faltando = [n for n in nomes if n not in cat]
        if faltando:
            raise ValueError(f"variantes desconhecidas: {faltando}. Veja `adabot variantes`.")
        return [cat[n] for n in nomes]

    def live_hash(self) -> str:
        blob = json.dumps({"live": self.live_bruto, "tipo_stop": self.tipo_stop,
                           "folga": str(self.folga_stop_limite), "simbolos": self.simbolos},
                          sort_keys=True, default=str)
        return hashlib.sha256(blob.encode()).hexdigest()[:16]


def _dec(section: dict, key: str, default):
    return D(str(section.get(key, default)))


def load(path: str | Path | None) -> Config:
    cfg = Config()
    if not path:
        return cfg
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(f"arquivo de configuracao nao encontrado: {p}")
    with open(p, "rb") as f:
        t = tomllib.load(f)
    cfg.origem = str(p)
    cfg.modo = t.get("modo", {}).get("modo", cfg.modo)
    if cfg.modo not in MODOS:
        raise ValueError(f"modo invalido {cfg.modo}; use {MODOS}")
    m = t.get("mercado", {})
    sims = m.get("simbolos") or ([m["simbolo"]] if "simbolo" in m else list(cfg.simbolos))
    cfg.simbolos = tuple(s.upper() for s in sims)
    cfg.base_url = m.get("base_url", cfg.base_url)
    cfg.banco = m.get("banco", cfg.banco)
    cfg.fuso_relatorios = m.get("fuso_relatorios", cfg.fuso_relatorios)
    r = t.get("risco", {})
    cfg.patrimonio_inicial = _dec(r, "patrimonio_inicial", cfg.patrimonio_inicial)
    cfg.risco_por_operacao = _dec(r, "risco_por_operacao", cfg.risco_por_operacao)
    cfg.exposicao_maxima = _dec(r, "exposicao_maxima", cfg.exposicao_maxima)
    cfg.risco_aberto_maximo = _dec(r, "risco_aberto_maximo", cfg.risco_aberto_maximo)
    cfg.max_posicoes = int(r.get("max_posicoes", cfg.max_posicoes))
    cfg.variantes_ativas = tuple(t.get("estrategia", {}).get("variantes", ()))
    c = t.get("custos", {})
    d = CostModel()
    cfg.custos = CostModel(
        taker_fee=_dec(c, "taxa_taker", d.taker_fee), maker_fee=_dec(c, "taxa_maker", d.maker_fee),
        half_spread=_dec(c, "meio_spread", d.half_spread),
        entry_slippage=_dec(c, "deslizamento_entrada", d.entry_slippage),
        stop_slippage=_dec(c, "deslizamento_stop", d.stop_slippage))
    b = t.get("backtest", {})
    cfg.reserva_final = _dec(b, "reserva_final", cfg.reserva_final)
    cfg.blocos = int(b.get("blocos", cfg.blocos))
    cfg.refinar_com = b.get("refinar_com", cfg.refinar_com)
    e = t.get("execucao", {})
    cfg.tipo_stop = e.get("tipo_stop", cfg.tipo_stop)
    if cfg.tipo_stop not in ("STOP_LOSS_LIMIT", "STOP_LOSS"):
        raise ValueError("tipo_stop deve ser STOP_LOSS_LIMIT ou STOP_LOSS")
    cfg.folga_stop_limite = _dec(e, "folga_stop_limite", cfg.folga_stop_limite)
    cfg.tentativas_protecao = int(e.get("tentativas_protecao", cfg.tentativas_protecao))
    cfg.acao_emergencia = e.get("acao_emergencia", cfg.acao_emergencia)
    cfg.intervalo_loop_s = int(e.get("intervalo_loop_s", cfg.intervalo_loop_s))
    cfg.prefixo = e.get("prefixo", cfg.prefixo)
    cfg.atraso_max_dados_s = int(e.get("atraso_max_dados_s", cfg.atraso_max_dados_s))
    cfg.heartbeat_s = int(e.get("heartbeat_s", cfg.heartbeat_s))
    lg = t.get("logs", {})
    cfg.log_arquivo = lg.get("arquivo", cfg.log_arquivo)
    cfg.log_max_mb = int(lg.get("max_mb", cfg.log_max_mb))
    cfg.log_copias = int(lg.get("copias", cfg.log_copias))
    lv = t.get("live", {})
    cfg.live_bruto = lv
    if cfg.modo == "live":
        cfg.live = validate_live(lv)
        cfg.acao_emergencia = cfg.live.acao_emergencia
    if cfg.acao_emergencia not in ACOES_EMERGENCIA:
        raise ValueError(f"acao_emergencia deve ser uma de {ACOES_EMERGENCIA}")
    return cfg


def validate_live(lv: dict) -> LiveLimits:
    """O modo real exige que VOCE escreva cada limite; nao ha valor padrao."""
    faltando = [k for k in LIVE_OBRIGATORIOS if k not in lv]
    if faltando:
        raise ValueError("modo live exige em [live]: " + ", ".join(faltando))
    lim = LiveLimits(
        capital_bot=D(str(lv["capital_bot"])), risco_por_operacao=D(str(lv["risco_por_operacao"])),
        exposicao_maxima=D(str(lv["exposicao_maxima"])), risco_aberto_maximo=D(str(lv["risco_aberto_maximo"])),
        perda_diaria_maxima=D(str(lv["perda_diaria_maxima"])), queda_maxima=D(str(lv["queda_maxima"])),
        acao_emergencia=lv["acao_emergencia"], variantes=tuple(lv["variantes"]))
    if lim.capital_bot <= 0:
        raise ValueError("capital_bot deve ser positivo")
    for k in ("risco_por_operacao", "exposicao_maxima", "risco_aberto_maximo", "perda_diaria_maxima", "queda_maxima"):
        v = getattr(lim, k)
        if not (0 < v <= 1):
            raise ValueError(f"{k} deve estar entre 0 e 1 (fracao), recebido {v}")
    if lim.risco_por_operacao > D("0.02"):
        raise ValueError("risco_por_operacao acima de 2% recusado por seguranca")
    if lim.acao_emergencia not in ACOES_EMERGENCIA:
        raise ValueError(f"acao_emergencia deve ser uma de {ACOES_EMERGENCIA}")
    if not lim.variantes:
        raise ValueError("liste em [live].variantes as variantes escolhidas")
    return lim
